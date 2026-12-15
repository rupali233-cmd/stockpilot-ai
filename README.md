# StockPilot AI — Agentic E-Commerce Admin & Inventory Management System

**StockPilot AI** is an admin-only inventory management platform built for the fictional D2C clothing brand **UrbanCart**. It combines a Streamlit admin dashboard, a FastAPI REST backend with SQLite + SQLAlchemy, Excel/CSV bulk import/export, a natural-language AI prompt assistant (Gemini API + deterministic fallback), agent-facing JSON APIs with API-key RBAC, and an official Python MCP server.

---

## Tech Stack

- **Frontend:** Streamlit + Plotly
- **Backend:** FastAPI + Uvicorn + Pydantic
- **Database:** SQLite + SQLAlchemy ORM
- **Excel / CSV:** Pandas + OpenPyXL
- **AI Assistant:** Google Gemini (`google-genai`) with rule-based parser fallback
- **MCP Server:** Official Python MCP SDK (`mcp`)
- **Auth & Security:** `bcrypt` + JWT (`pyjwt`) for humans; SHA-256 hashed API keys + permission RBAC for agents

---

## Project Structure

```text
├── backend/
│   ├── main.py           # FastAPI app, Admin CRUD, Excel I/O, AI & Agent JSON APIs
│   ├── models.py         # SQLAlchemy models (Product, Sale, User, AgentAPIKey, ActivityLog)
│   ├── schemas.py        # Pydantic request/response schemas
│   ├── auth.py           # Human JWT RBAC + Agent API-key authentication
│   ├── services.py       # Shared database & Excel business logic
│   ├── ai_assistant.py   # Prompt parser & safe Python function dispatcher
│   ├── seed.py           # Idempotent DB init & UrbanCart seeder (15 products, 20 sales)
│   ├── database.py       # SQLite engine & session factory
│   └── config.py         # Environment variable configuration
├── frontend/
│   └── app.py            # Streamlit UrbanCart Admin Console
├── mcp-server/
│   ├── main.py           # Official Python MCP Server exposing 5 callable tools
│   └── mcp.json          # Sample MCP client configuration
├── sample-data/
│   ├── inventory.csv     # Sample CSV inventory upload file
│   └── inventory.xlsx    # Sample Excel inventory upload file
├── docs/
│   ├── architecture.md   # System architecture diagram & data flow
│   ├── auth-rbac.md      # Human RBAC, Agent API-key auth & MCP permissions
│   └── setup-prompt.md   # Reusable setup prompt & workflow template
├── tests/
│   └── test_app.py       # End-to-end API, RBAC, Excel, AI & MCP tests
├── requirements.txt
└── .env.example
```

---

## Local Setup & Startup

### 1. Environment Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

*(Optional)* Edit `.env` and set `GEMINI_API_KEY` to enable Gemini-powered intent classification. Without a key, the built-in rule-based parser handles all supported prompt operations automatically.

### 2. Initialize Database & Sample Data

```powershell
python -m backend.seed
```

Seeds **15 UrbanCart products**, **20 sales orders**, **2 human RBAC accounts**, and **2 agent API keys**.

### 3. Run FastAPI Backend (Terminal 1)

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

API docs: `http://localhost:8000/docs`

### 4. Run Streamlit Admin Dashboard (Terminal 2)

```powershell
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py
```

Dashboard URL: `http://localhost:8501`

### 5. Run MCP Server (Terminal 3 / MCP Client)

```powershell
# stdio transport (for Claude Desktop, Cursor, Antigravity, MCP Inspector)
.\.venv\Scripts\python.exe mcp-server/main.py --transport stdio

# Streamable HTTP transport
.\.venv\Scripts\python.exe mcp-server/main.py --transport streamable-http
```

---

## MCP Server (`mcp-server/main.py`)

Built using the **Official Python MCP SDK** (`mcp.server.mcpserver.MCPServer`), the MCP server connects directly to `stockpilot.db` via `backend/services.py` and enforces API-key RBAC permissions (`MCP_API_KEY` env var or per-call `api_key` argument).

### Callable MCP Tools

| Tool | Parameters | Required Permission | Description |
|---|---|---|---|
| `get_products` | `category: str = ""`, `search: str = ""`, `api_key: str = ""` | `read:products` | List UrbanCart products with optional filters |
| `get_inventory` | `api_key: str = ""` | `read:products` | Return inventory summary metrics and SKU stock levels |
| `get_low_stock_products` | `api_key: str = ""` | `read:products` | Return SKUs at or below reorder threshold |
| `update_inventory` | `sku: str`, `stock_quantity: int`, `api_key: str = ""` | `write:products` | Update stock quantity for a SKU (blocked for `agent_reader`) |
| `get_sales_summary` | `api_key: str = ""` | `read:sales` | Return revenue, order count, channel mix, and top products |

### Sample MCP Client Config (`mcp-server/mcp.json`)

```json
{
  "mcpServers": {
    "stockpilot-ai": {
      "command": ".venv\\Scripts\\python.exe",
      "args": ["mcp-server\\main.py", "--transport", "stdio"],
      "env": {
        "MCP_API_KEY": "uc_agent_live_demo_key_2026"
      }
    }
  }
}
```

---

## Demo Credentials & API Keys

| Actor | Identifier | Secret / Key | Role & Permissions |
|---|---|---|---|
| Human Admin | `admin` | `urbancart-admin-demo` | `admin` — Full CRUD, Delete, Excel I/O, AI Prompt, Agent Keys |
| Human Manager | `manager` | `urbancart-manager-demo` | `manager` — View, Create, Update, Stock Adjust, Excel I/O, AI Prompt (Delete blocked) |
| Agent (Full) | `X-API-Key` | `uc_agent_live_demo_key_2026` | `agent_admin` — `read:products,write:products,delete:products,read:sales,read:analytics` |
| Agent (Read-Only) | `X-API-Key` | `uc_agent_readonly_key_2026` | `agent_reader` — `read:products,read:sales,read:analytics` |

---

## Example Prompts (AI Assistant)

- `Show all products`
- `Show low-stock products`
- `Add product UC-TEE-099 UrbanCart Studio Tee category T-Shirts price 44 stock 40`
- `Update stock UC-HDY-002 to 60`
- `Update price UC-TEE-001 to 39.99`
- `Calculate total revenue`
- `Show sales dashboard`

---

## Sample Agent JSON Requests (`curl`)

```bash
# List products
curl -H "X-API-Key: uc_agent_live_demo_key_2026" http://localhost:8000/api/agent/products

# Low-stock alerts
curl -H "X-API-Key: uc_agent_live_demo_key_2026" http://localhost:8000/api/agent/low-stock

# Sales summary
curl -H "X-API-Key: uc_agent_live_demo_key_2026" http://localhost:8000/api/agent/sales-summary

# Update stock (allowed for agent_admin, returns HTTP 403 for agent_reader)
curl -X POST http://localhost:8000/api/agent/update-stock \
  -H "Content-Type: application/json" \
  -H "X-API-Key: uc_agent_live_demo_key_2026" \
  -d '{"sku": "UC-HDY-002", "stock_quantity": 30}'
```
