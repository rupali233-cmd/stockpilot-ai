# Reusable Setup Prompt & Agentic Storefront Workflow

This document captures the repeatable prompt and workflow used to take a D2C brand specification + product catalog upload and generate both the admin inventory platform and its agentic JSON / MCP layer.

## Reusable Setup Prompt

```text
You are a Senior Full-Stack & Agentic Systems Engineer.
Given:
1. Brand Name & Catalog URL: UrbanCart (D2C Apparel)
2. Inventory Data Source: sample-data/inventory.csv (or .xlsx)
3. Tech Stack: FastAPI + SQLAlchemy (SQLite) + Streamlit + Official Python MCP SDK

Execute the following pipeline:
Step 1: Inspect the brand catalog schema (sku, name, category, size, color, price, cost_price, stock_quantity, reorder_level, supplier) and generate normalized SQLAlchemy ORM models (Product, Sale, User, AgentAPIKey, ActivityLog).
Step 2: Seed initial brand products, historical sales orders, human RBAC accounts (admin, manager), and scoped agent API keys.
Step 3: Expose human-facing Admin REST endpoints (CRUD, Excel/CSV import-export with duplicate SKU validation, analytics, and safe natural-language prompt dispatcher using predefined Python functions).
Step 4: Expose an agentic JSON serving layer (/api/agent/products, /api/agent/inventory, /api/agent/low-stock, /api/agent/sales-summary, /api/agent/update-stock) gated by API-key authentication and permission checks.
Step 5: Expose an MCP server (mcp-server/main.py) wrapping the same service layer so external AI agents can inspect catalog/sales and update stock over stdio or HTTP.
Step 6: Launch the Streamlit Admin Console wired to the FastAPI backend.
```

## Repeatable Local Workflow

1. Place a brand's catalog file in `sample-data/inventory.csv` (or `.xlsx`).
2. Run `python -m backend.seed` to initialize SQLite tables and credentials.
3. Start `uvicorn backend.main:app --port 8000` to serve both Admin APIs and Agentic JSON APIs.
4. Start `streamlit run frontend/app.py` to open the Admin Console and upload additional catalog sheets via **Excel & CSV Import/Export**.
5. Connect external AI clients to `mcp-server/main.py` using `mcp-server/mcp.json`.
