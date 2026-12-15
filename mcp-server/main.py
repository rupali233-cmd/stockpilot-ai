"""StockPilot AI MCP Server built with the Official Python MCP SDK (v2)."""

import argparse
import os
from pathlib import Path
import sys
from typing import Any

# Ensure project root is importable when running mcp-server/main.py directly
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from mcp.server.mcpserver import MCPServer

from backend import services
from backend.auth import hash_api_key
from backend.config import settings
from backend.database import SessionLocal
from backend.models import AgentAPIKey
from backend.seed import init_db

mcp = MCPServer(
    name="StockPilot AI MCP",
    instructions=(
        "MCP tools for UrbanCart e-commerce inventory management. "
        "Supports reading products, inventory summaries, low-stock alerts, sales analytics, "
        "and updating stock levels with API-key RBAC enforcement."
    ),
)


def _authorize_mcp_agent(db, api_key: str, required_permission: str) -> AgentAPIKey:
    """Authenticate an MCP caller using an agent API key and verify RBAC permission."""
    raw_key = (api_key or os.getenv("MCP_API_KEY") or settings.SEED_AGENT_API_KEY).strip()
    agent = (
        db.query(AgentAPIKey)
        .filter(
            AgentAPIKey.key_hash == hash_api_key(raw_key),
            AgentAPIKey.is_active.is_(True),
        )
        .first()
    )
    if not agent:
        raise PermissionError("Invalid or inactive MCP agent API key.")

    perms = {p.strip() for p in agent.permissions.split(",") if p.strip()}
    if required_permission not in perms:
        raise PermissionError(
            f"Agent '{agent.agent_name}' (role={agent.role}) lacks permission '{required_permission}'."
        )
    return agent


@mcp.tool()
def get_products(
    category: str = "", search: str = "", api_key: str = ""
) -> dict[str, Any]:
    """List UrbanCart products with optional category and keyword search filters."""
    db = SessionLocal()
    try:
        agent = _authorize_mcp_agent(db, api_key, "read:products")
        products = services.list_products(
            db, search=search or None, category=category or None
        )
        return {
            "brand": "UrbanCart",
            "agent": agent.agent_name,
            "count": len(products),
            "products": [services.product_to_dict(p) for p in products],
        }
    except PermissionError as exc:
        return {"error": str(exc), "authorized": False}
    finally:
        db.close()


@mcp.tool()
def get_inventory(api_key: str = "") -> dict[str, Any]:
    """Return aggregate UrbanCart inventory metrics and SKU stock levels."""
    db = SessionLocal()
    try:
        agent = _authorize_mcp_agent(db, api_key, "read:products")
        summary = services.get_inventory_summary(db)
        products = services.list_products(db)
        return {
            "agent": agent.agent_name,
            "summary": summary,
            "items": [
                {
                    "sku": p.sku,
                    "name": p.name,
                    "category": p.category,
                    "stock_quantity": p.stock_quantity,
                    "reorder_level": p.reorder_level,
                    "status": p.status,
                }
                for p in products
            ],
        }
    except PermissionError as exc:
        return {"error": str(exc), "authorized": False}
    finally:
        db.close()


@mcp.tool()
def get_low_stock_products(api_key: str = "") -> dict[str, Any]:
    """Return UrbanCart products currently at or below their reorder threshold."""
    db = SessionLocal()
    try:
        agent = _authorize_mcp_agent(db, api_key, "read:products")
        items = services.list_products(db, low_stock_only=True)
        return {
            "agent": agent.agent_name,
            "alert_count": len(items),
            "low_stock_products": [services.product_to_dict(p) for p in items],
        }
    except PermissionError as exc:
        return {"error": str(exc), "authorized": False}
    finally:
        db.close()


@mcp.tool()
def update_inventory(
    sku: str, stock_quantity: int, api_key: str = ""
) -> dict[str, Any]:
    """Update stock_quantity for an UrbanCart SKU (requires write:products permission)."""
    db = SessionLocal()
    try:
        agent = _authorize_mcp_agent(db, api_key, "write:products")
        updated = services.update_stock_by_sku(
            db,
            sku=sku,
            stock_quantity=stock_quantity,
            actor_type="mcp",
            actor_name=agent.agent_name,
        )
        return {
            "updated": True,
            "agent": agent.agent_name,
            "product": services.product_to_dict(updated),
        }
    except (PermissionError, LookupError, ValueError) as exc:
        return {"updated": False, "error": str(exc)}
    finally:
        db.close()


@mcp.tool()
def get_sales_summary(api_key: str = "") -> dict[str, Any]:
    """Return UrbanCart total revenue, order counts, channel mix, and top products."""
    db = SessionLocal()
    try:
        agent = _authorize_mcp_agent(db, api_key, "read:sales")
        summary = services.get_sales_summary(db)
        return {"agent": agent.agent_name, **summary}
    except PermissionError as exc:
        return {"error": str(exc), "authorized": False}
    finally:
        db.close()


if __name__ == "__main__":
    init_db()
    parser = argparse.ArgumentParser(description="Run StockPilot AI MCP Server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "sse", "streamable-http"],
        default="stdio",
        help="MCP transport protocol (default: stdio)",
    )
    args = parser.parse_args()
    mcp.run(transport=args.transport)
