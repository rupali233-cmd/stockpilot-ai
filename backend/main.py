"""FastAPI backend for StockPilot AI (UrbanCart Admin & Agentic Inventory API)."""

from contextlib import asynccontextmanager
import io

from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import pandas as pd
from sqlalchemy.orm import Session

from backend import ai_assistant, services
from backend.auth import (
    authenticate_user,
    create_access_token,
    get_current_user,
    require_agent_permission,
    require_human_roles,
)
from backend.database import get_db
from backend.models import ActivityLog, AgentAPIKey, Sale, User
from backend.schemas import (
    ActivityLogOut,
    AgentStockUpdateRequest,
    LoginRequest,
    ProductCreate,
    ProductOut,
    ProductUpdate,
    PromptRequest,
    PromptResponse,
    SaleOut,
    StockUpdateRequest,
    TokenResponse,
    UserOut,
)
from backend.seed import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Ensure database tables and seed data exist on startup."""
    init_db()
    yield


app = FastAPI(
    title="StockPilot AI — UrbanCart Inventory API",
    description="Admin CRUD, Excel I/O, Natural-Language Prompt Assistant, and Agentic JSON REST APIs.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check():
    """Public liveness check."""
    return {"status": "ok", "app": "StockPilot AI", "brand": "UrbanCart"}


# ---------------------------------------------------------------------------
# Human Authentication & RBAC
# ---------------------------------------------------------------------------


@app.post("/api/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    """Authenticate Admin or Manager user and issue JWT token."""
    user = authenticate_user(db, payload.username.strip(), payload.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )
    token = create_access_token(user)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@app.get("/api/auth/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    """Return the authenticated human user's profile and role."""
    return current_user


# ---------------------------------------------------------------------------
# Human Admin & Manager: Product CRUD
# ---------------------------------------------------------------------------


@app.get("/api/products", response_model=list[ProductOut])
def get_products(
    search: str | None = Query(default=None),
    category: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    low_stock_only: bool = Query(default=False),
    _user: User = Depends(require_human_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    """List UrbanCart products with search and filters."""
    return services.list_products(
        db,
        search=search,
        category=category,
        status_filter=status_filter,
        low_stock_only=low_stock_only,
    )


@app.post("/api/products", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def add_product(
    payload: ProductCreate,
    current_user: User = Depends(require_human_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    """Create a new UrbanCart product."""
    try:
        return services.create_product(
            db, payload, actor_type="human", actor_name=current_user.username
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@app.put("/api/products/{product_id}", response_model=ProductOut)
def edit_product(
    product_id: int,
    payload: ProductUpdate,
    current_user: User = Depends(require_human_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    """Update an existing product."""
    try:
        return services.update_product(
            db, product_id, payload, actor_type="human", actor_name=current_user.username
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@app.patch("/api/products/{product_id}/stock", response_model=ProductOut)
def patch_product_stock(
    product_id: int,
    payload: StockUpdateRequest,
    current_user: User = Depends(require_human_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    """Update product stock quantity directly."""
    try:
        return services.update_product(
            db,
            product_id,
            ProductUpdate(stock_quantity=payload.stock_quantity),
            actor_type="human",
            actor_name=current_user.username,
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@app.delete("/api/products/{product_id}")
def remove_product(
    product_id: int,
    current_user: User = Depends(require_human_roles("admin")),
    db: Session = Depends(get_db),
):
    """Delete a product (Admin role only)."""
    try:
        sku = services.delete_product(
            db, product_id, actor_type="human", actor_name=current_user.username
        )
        return {"deleted": True, "sku": sku}
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


# ---------------------------------------------------------------------------
# Analytics & Activity Logs
# ---------------------------------------------------------------------------


@app.get("/api/analytics/summary")
def analytics_summary(
    _user: User = Depends(require_human_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    """Return combined inventory and sales analytics for the Admin dashboard."""
    return {
        "inventory": services.get_inventory_summary(db),
        "sales": services.get_sales_summary(db),
    }


@app.get("/api/analytics/sales", response_model=list[SaleOut])
def list_sales(
    _user: User = Depends(require_human_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    """Return recent sales transactions."""
    return db.query(Sale).order_by(Sale.sale_date.desc()).all()


@app.get("/api/logs", response_model=list[ActivityLogOut])
def list_activity_logs(
    limit: int = Query(default=30, ge=1, le=200),
    _user: User = Depends(require_human_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    """Return recent audit activity logs."""
    return (
        db.query(ActivityLog)
        .order_by(ActivityLog.created_at.desc())
        .limit(limit)
        .all()
    )


@app.get("/api/admin/agent-keys")
def list_agent_keys(
    _user: User = Depends(require_human_roles("admin")),
    db: Session = Depends(get_db),
):
    """List registered AI agent keys metadata (Admin role only)."""
    keys = db.query(AgentAPIKey).order_by(AgentAPIKey.id.asc()).all()
    return [
        {
            "id": k.id,
            "agent_name": k.agent_name,
            "key_prefix": k.key_prefix,
            "role": k.role,
            "permissions": k.permissions,
            "is_active": k.is_active,
            "last_used_at": k.last_used_at.isoformat() if k.last_used_at else None,
        }
        for k in keys
    ]


# ---------------------------------------------------------------------------
# Excel & CSV Upload / Download
# ---------------------------------------------------------------------------


@app.post("/api/excel/upload")
async def upload_inventory_file(
    file: UploadFile = File(...),
    current_user: User = Depends(require_human_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    """Import products from CSV or XLSX with duplicate SKU validation."""
    filename = (file.filename or "").lower()
    raw_bytes = await file.read()
    try:
        if filename.endswith(".csv"):
            df = pd.read_csv(io.BytesIO(raw_bytes))
        elif filename.endswith(".xlsx") or filename.endswith(".xls"):
            df = pd.read_excel(io.BytesIO(raw_bytes), engine="openpyxl")
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported file type. Upload a .csv or .xlsx file.",
            )
        report = services.import_products_dataframe(
            db, df, actor_name=current_user.username
        )
        return {"filename": file.filename, **report}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse uploaded file: {exc}",
        )


@app.get("/api/excel/download")
def download_inventory_file(
    format: str = Query(default="csv", pattern="^(csv|xlsx)$"),
    _user: User = Depends(require_human_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    """Download the live product inventory as CSV or XLSX."""
    df = services.export_products_dataframe(db)
    if format == "csv":
        buffer = io.StringIO()
        df.to_csv(buffer, index=False)
        return StreamingResponse(
            iter([buffer.getvalue()]),
            media_type="text/csv",
            headers={
                "Content-Disposition": "attachment; filename=urbancart_inventory.csv"
            },
        )

    xlsx_buffer = io.BytesIO()
    with pd.ExcelWriter(xlsx_buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="UrbanCart_Inventory")
    xlsx_buffer.seek(0)
    return StreamingResponse(
        xlsx_buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": "attachment; filename=urbancart_inventory.xlsx"
        },
    )


# ---------------------------------------------------------------------------
# AI Prompt Assistant
# ---------------------------------------------------------------------------


@app.post("/api/ai/prompt", response_model=PromptResponse)
def run_ai_prompt(
    payload: PromptRequest,
    current_user: User = Depends(require_human_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    """Execute natural-language inventory prompts via safe predefined Python functions."""
    return ai_assistant.execute_prompt(
        db, payload.prompt, actor_name=current_user.username
    )


# ---------------------------------------------------------------------------
# Agent-Facing JSON REST APIs (API-Key Auth + Permission RBAC)
# ---------------------------------------------------------------------------


@app.get("/api/agent/products")
def agent_get_products(
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    agent: AgentAPIKey = Depends(require_agent_permission("read:products")),
    db: Session = Depends(get_db),
):
    """Agent JSON endpoint: list UrbanCart product catalog."""
    products = services.list_products(db, search=search, category=category)
    return {
        "brand": "UrbanCart",
        "authenticated_agent": agent.agent_name,
        "agent_role": agent.role,
        "count": len(products),
        "products": [services.product_to_dict(p) for p in products],
    }


@app.get("/api/agent/inventory")
def agent_get_inventory(
    agent: AgentAPIKey = Depends(require_agent_permission("read:products")),
    db: Session = Depends(get_db),
):
    """Agent JSON endpoint: inventory summary and SKU stock levels."""
    summary = services.get_inventory_summary(db)
    products = services.list_products(db)
    return {
        "authenticated_agent": agent.agent_name,
        "agent_role": agent.role,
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


@app.get("/api/agent/low-stock")
def agent_get_low_stock(
    agent: AgentAPIKey = Depends(require_agent_permission("read:products")),
    db: Session = Depends(get_db),
):
    """Agent JSON endpoint: products at or below reorder threshold."""
    items = services.list_products(db, low_stock_only=True)
    return {
        "authenticated_agent": agent.agent_name,
        "agent_role": agent.role,
        "alert_count": len(items),
        "low_stock_products": [services.product_to_dict(p) for p in items],
    }


@app.get("/api/agent/sales-summary")
def agent_get_sales_summary(
    agent: AgentAPIKey = Depends(require_agent_permission("read:sales")),
    db: Session = Depends(get_db),
):
    """Agent JSON endpoint: revenue and channel sales analytics."""
    summary = services.get_sales_summary(db)
    return {
        "authenticated_agent": agent.agent_name,
        "agent_role": agent.role,
        **summary,
    }


@app.post("/api/agent/update-stock")
def agent_update_stock(
    payload: AgentStockUpdateRequest,
    agent: AgentAPIKey = Depends(require_agent_permission("write:products")),
    db: Session = Depends(get_db),
):
    """Agent JSON endpoint: update stock for a SKU (requires write:products)."""
    try:
        updated = services.update_stock_by_sku(
            db,
            sku=payload.sku,
            stock_quantity=payload.stock_quantity,
            delta=payload.delta,
            actor_type="agent",
            actor_name=agent.agent_name,
        )
        return {
            "updated": True,
            "authenticated_agent": agent.agent_name,
            "product": services.product_to_dict(updated),
        }
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
