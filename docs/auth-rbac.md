# Authentication & Role-Based Access Control (RBAC)

StockPilot AI enforces separate authentication and permission boundaries for **human operators** and **autonomous AI agents / MCP callers**.

## 1. Human Authentication & RBAC

- **Mechanism**: Passwords are hashed with `bcrypt` in `users`. Login (`POST /api/auth/login`) returns a signed `HS256` JWT containing `sub`, `username`, and `role`.
- **Roles**:
  - `admin`: Full access across catalog CRUD (including `DELETE /api/products/{id}`), Excel upload/download, AI assistant, analytics, audit logs, and `GET /api/admin/agent-keys`.
  - `manager`: Access to view, create, and update products, adjust stock, upload/download Excel/CSV, run AI prompts, and view analytics. Blocked (`403 Forbidden`) from deleting products or viewing admin agent keys.

## 2. Agent Authentication & API-Key RBAC

- **Mechanism**: Agents authenticate via `X-API-Key` (or `Authorization: Bearer <key>`). Raw keys are hashed with SHA-256 and matched against active records in `agent_api_keys`.
- **Demo Keys & Scopes**:
  - `uc_agent_live_demo_key_2026` (`agent_admin`): `read:products,write:products,delete:products,read:sales,read:analytics`
  - `uc_agent_readonly_key_2026` (`agent_reader`): `read:products,read:sales,read:analytics`
- **Permission Enforcement**:
  - `GET /api/agent/products`, `/inventory`, `/low-stock` require `read:products`.
  - `GET /api/agent/sales-summary` requires `read:sales`.
  - `POST /api/agent/update-stock` requires `write:products` (returns `403 Forbidden` for `agent_reader`).

## 3. MCP Server Authentication

Each MCP tool in `mcp-server/main.py` validates the caller's `api_key` argument (or `MCP_API_KEY` environment variable) against `agent_api_keys` before executing read or write database operations. All actions are recorded in `activity_logs` with `actor_type="mcp"`.
