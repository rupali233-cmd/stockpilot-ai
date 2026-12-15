# StockPilot AI — System Architecture

StockPilot AI separates presentation, business logic, AI orchestration, agentic JSON serving, and MCP tool exposure around a shared SQLite database (`stockpilot.db`) managed through SQLAlchemy ORM and `backend/services.py`.

```mermaid
flowchart LR
    Human["Human Admin / Manager"] -->|Browser| UI["Streamlit Admin UI (frontend/app.py)"]
    UI -->|JWT Bearer Auth| API["FastAPI Backend (backend/main.py)"]

    Agent["External AI Agent"] -->|X-API-Key| AgentAPI["Agent JSON Endpoints (/api/agent/*)"]
    MCPClient["MCP Host / Client"] -->|stdio / HTTP| MCP["MCP Server (mcp-server/main.py)"]

    API --> Services["Shared Services (backend/services.py)"]
    API --> AI["AI Prompt Assistant (backend/ai_assistant.py)"]
    AI -->|Gemini API or Rule Parser| Services
    AgentAPI --> API
    MCP -->|API-Key RBAC| Services

    Services --> ORM["SQLAlchemy Models (backend/models.py)"]
    ORM --> DB[("SQLite Database (stockpilot.db)")]
```

## Layers

1. **Frontend (`frontend/app.py`)**: SaaS admin interface for UrbanCart with KPI metrics, Plotly sales/inventory charts, product CRUD, CSV/XLSX bulk import/export, natural-language prompt assistant, and an integrated Agent API tester.
2. **Backend (`backend/main.py`)**: FastAPI REST server enforcing JWT RBAC for human endpoints and `X-API-Key` permission checks for `/api/agent/*` endpoints.
3. **AI Layer (`backend/ai_assistant.py`)**: Translates natural language into structured intents via Gemini (when `GEMINI_API_KEY` is configured) or a deterministic regex/rule parser, then invokes predefined Python functions in `backend/services.py` (never executing AI-generated SQL).
4. **MCP Server (`mcp-server/main.py`)**: Exposes `get_products`, `get_inventory`, `get_low_stock_products`, `update_inventory`, and `get_sales_summary` via the Official Python MCP SDK directly against `stockpilot.db`.
