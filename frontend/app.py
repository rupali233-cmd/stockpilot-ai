"""StockPilot AI — UrbanCart Agentic E-Commerce Admin & Inventory Dashboard."""

import os
from pathlib import Path
import sys

from dotenv import load_dotenv
import httpx
import pandas as pd
import plotly.express as px
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

st.set_page_config(
    page_title="StockPilot AI | UrbanCart Admin",
    page_icon="🧥",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _resolve_backend_url() -> str:
    """Resolve backend URL from environment variable or Streamlit Cloud secrets."""
    env_url = os.getenv("BACKEND_URL")
    if env_url:
        return env_url.rstrip("/")
    try:
        secret_url = st.secrets.get("BACKEND_URL")
        if secret_url:
            return str(secret_url).rstrip("/")
    except Exception:
        pass
    return "http://localhost:8000"


BACKEND_URL = _resolve_backend_url()

# ---------------------------------------------------------------------------
# Custom SaaS Styling (Clean White + Dark Navy + Purple/Blue Accents)
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
    .stApp {
        background-color: #FFFFFF;
        color: #0F172A;
    }
    section[data-testid="stSidebar"] {
        background-color: #F8FAFC;
        border-right: 1px solid #E2E8F0;
    }
    h1, h2, h3, h4 {
        color: #0F172A !important;
        font-weight: 700 !important;
    }
    .brand-header {
        background: linear-gradient(135deg, #6D28D9 0%, #2563EB 100%);
        padding: 1rem 1.25rem;
        border-radius: 12px;
        color: #FFFFFF;
        margin-bottom: 1rem;
    }
    .brand-header h2 {
        color: #FFFFFF !important;
        margin: 0;
        font-size: 1.35rem;
    }
    .brand-header p {
        color: #E0E7FF;
        margin: 0.25rem 0 0 0;
        font-size: 0.85rem;
    }
    .kpi-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-top: 4px solid #6D28D9;
        border-radius: 12px;
        padding: 1rem 1.2rem;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
    }
    .kpi-card.blue {
        border-top-color: #2563EB;
    }
    .kpi-label {
        font-size: 0.82rem;
        color: #475569;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }
    .kpi-value {
        font-size: 1.85rem;
        font-weight: 800;
        color: #0F172A;
        margin-top: 0.25rem;
    }
    .kpi-sub {
        font-size: 0.8rem;
        color: #64748B;
        margin-top: 0.2rem;
    }
    .role-pill {
        display: inline-block;
        padding: 0.2rem 0.6rem;
        border-radius: 999px;
        font-size: 0.75rem;
        font-weight: 700;
        background: #EDE9FE;
        color: #5B21B6;
        border: 1px solid #C4B5FD;
    }
    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #6D28D9 0%, #2563EB 100%);
        border: none;
        color: #FFFFFF;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# API Client Helpers
# ---------------------------------------------------------------------------
def api_headers() -> dict[str, str]:
    token = st.session_state.get("token", "")
    return {"Authorization": f"Bearer {token}"} if token else {}


def api_request(
    method: str,
    path: str,
    *,
    params: dict | None = None,
    json_body: dict | None = None,
    files: dict | None = None,
    extra_headers: dict[str, str] | None = None,
    use_user_auth: bool = True,
) -> httpx.Response:
    headers = api_headers() if use_user_auth else {}
    if extra_headers:
        headers.update(extra_headers)
    url = f"{BACKEND_URL}{path}"
    with httpx.Client(timeout=20.0) as client:
        return client.request(
            method, url, params=params, json=json_body, files=files, headers=headers
        )


def login_user(username: str, password: str) -> tuple[bool, str]:
    try:
        resp = api_request(
            "POST",
            "/api/auth/login",
            json_body={"username": username, "password": password},
            use_user_auth=False,
        )
        if resp.status_code == 200:
            data = resp.json()
            st.session_state["token"] = data["access_token"]
            st.session_state["user"] = data["user"]
            return True, "Signed in successfully."
        return False, resp.json().get("detail", "Login failed.")
    except httpx.RequestError:
        return (
            False,
            f"Cannot reach FastAPI backend at {BACKEND_URL}. Start it with: uvicorn backend.main:app --reload",
        )


def fetch_products(search: str = "", category: str = "All", status_f: str = "All") -> list[dict]:
    params = {}
    if search:
        params["search"] = search
    if category and category != "All":
        params["category"] = category
    if status_f and status_f != "All":
        params["status"] = status_f
    resp = api_request("GET", "/api/products", params=params)
    if resp.status_code == 200:
        return resp.json()
    return []


def fetch_analytics() -> dict:
    resp = api_request("GET", "/api/analytics/summary")
    if resp.status_code == 200:
        return resp.json()
    return {}


# ---------------------------------------------------------------------------
# Login View
# ---------------------------------------------------------------------------
def render_login():
    col_l, col_mid, col_r = st.columns([1, 1.3, 1])
    with col_mid:
        st.markdown(
            """
            <div class="brand-header">
                <h2>StockPilot AI</h2>
                <p>UrbanCart — Agentic E-Commerce Inventory &amp; Admin Platform</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.subheader("Sign In to Admin Console")
        st.caption("Authenticate with Admin or Inventory Manager RBAC credentials.")

        with st.form("login_form"):
            username = st.text_input("Username", value=st.session_state.get("prefill_user", "admin"))
            password = st.text_input(
                "Password",
                type="password",
                value=st.session_state.get("prefill_pass", "urbancart-admin-demo"),
            )
            submitted = st.form_submit_button("Sign In", type="primary", use_container_width=True)

        if submitted:
            ok, msg = login_user(username, password)
            if ok:
                st.rerun()
            else:
                st.error(msg)

        st.divider()
        st.markdown("**Demo RBAC Credentials**")
        c1, c2 = st.columns(2)
        with c1:
            if st.button("Fill Admin Demo", use_container_width=True):
                st.session_state["prefill_user"] = "admin"
                st.session_state["prefill_pass"] = "urbancart-admin-demo"
                st.rerun()
            st.caption("`admin` / `urbancart-admin-demo`\nFull CRUD + Delete + Keys")
        with c2:
            if st.button("Fill Manager Demo", use_container_width=True):
                st.session_state["prefill_user"] = "manager"
                st.session_state["prefill_pass"] = "urbancart-manager-demo"
                st.rerun()
            st.caption("`manager` / `urbancart-manager-demo`\nRead/Create/Update (No Delete)")


# ---------------------------------------------------------------------------
# Page 1: Overview & Analytics
# ---------------------------------------------------------------------------
def render_overview():
    st.title("UrbanCart Inventory & Sales Overview")
    st.caption("Live SQLite metrics across catalog inventory, low-stock alerts, and sales channels.")

    analytics = fetch_analytics()
    inv = analytics.get("inventory", {})
    sales = analytics.get("sales", {})

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.markdown(
            f"""<div class="kpi-card">
                <div class="kpi-label">Total Products</div>
                <div class="kpi-value">{inv.get('total_products', 0)}</div>
                <div class="kpi-sub">Active SKUs in UrbanCart</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with k2:
        st.markdown(
            f"""<div class="kpi-card blue">
                <div class="kpi-label">Total Inventory</div>
                <div class="kpi-value">{inv.get('total_units', 0):,}</div>
                <div class="kpi-sub">Retail Value: ${inv.get('total_retail_value', 0):,.2f}</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with k3:
        st.markdown(
            f"""<div class="kpi-card">
                <div class="kpi-label">Low-Stock Alerts</div>
                <div class="kpi-value">{inv.get('alert_count', 0)}</div>
                <div class="kpi-sub">{inv.get('low_stock_count', 0)} low · {inv.get('out_of_stock_count', 0)} out of stock</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with k4:
        st.markdown(
            f"""<div class="kpi-card blue">
                <div class="kpi-label">Total Revenue</div>
                <div class="kpi-value">${sales.get('total_revenue', 0):,.2f}</div>
                <div class="kpi-sub">{sales.get('total_orders', 0)} orders · {sales.get('total_units_sold', 0)} units sold</div>
            </div>""",
            unsafe_allow_html=True,
        )

    st.write("")
    c_left, c_right = st.columns(2)

    with c_left:
        st.subheader("Daily Revenue Trend")
        daily_df = pd.DataFrame(sales.get("daily_revenue", []))
        if not daily_df.empty:
            fig = px.area(
                daily_df,
                x="date",
                y="revenue",
                markers=True,
                color_discrete_sequence=["#2563EB"],
            )
            fig.update_layout(
                plot_bgcolor="#FFFFFF",
                paper_bgcolor="#FFFFFF",
                margin=dict(l=10, r=10, t=10, b=10),
                height=310,
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No sales data available.")

    with c_right:
        st.subheader("Revenue by Sales Channel")
        ch_df = pd.DataFrame(sales.get("by_channel", []))
        if not ch_df.empty:
            fig2 = px.bar(
                ch_df,
                x="channel",
                y="revenue",
                color="channel",
                color_discrete_sequence=["#6D28D9", "#2563EB", "#0EA5E9", "#8B5CF6"],
            )
            fig2.update_layout(
                showlegend=False,
                plot_bgcolor="#FFFFFF",
                paper_bgcolor="#FFFFFF",
                margin=dict(l=10, r=10, t=10, b=10),
                height=310,
            )
            st.plotly_chart(fig2, use_container_width=True)
        else:
            st.info("No channel data available.")

    st.subheader("Inventory by Category")
    cat_df = pd.DataFrame(inv.get("categories", []))
    if not cat_df.empty:
        fig3 = px.bar(
            cat_df,
            x="category",
            y="units",
            text="units",
            color_discrete_sequence=["#6D28D9"],
        )
        fig3.update_layout(
            plot_bgcolor="#FFFFFF",
            paper_bgcolor="#FFFFFF",
            margin=dict(l=10, r=10, t=10, b=10),
            height=270,
        )
        st.plotly_chart(fig3, use_container_width=True)

    st.subheader("Product Catalog & Filters")
    all_products = fetch_products()
    categories = ["All"] + sorted({p["category"] for p in all_products})
    f1, f2, f3 = st.columns([2, 1, 1])
    search_q = f1.text_input("Search by SKU, name, color, or supplier", placeholder="e.g. Hoodie or UC-HDY-002")
    cat_f = f2.selectbox("Category", categories)
    stat_f = f3.selectbox("Status", ["All", "active", "low_stock", "out_of_stock"])

    filtered = fetch_products(search=search_q, category=cat_f, status_f=stat_f)
    if filtered:
        df = pd.DataFrame(filtered)[
            ["sku", "name", "category", "size", "color", "price", "stock_quantity", "reorder_level", "status", "supplier"]
        ]
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("No products match the selected filters.")


# ---------------------------------------------------------------------------
# Page 2: Product & Inventory CRUD
# ---------------------------------------------------------------------------
def render_crud():
    user = st.session_state["user"]
    st.title("Product & Inventory Management (CRUD)")
    st.caption("All changes persist immediately to SQLite via FastAPI.")

    products = fetch_products()
    tab_view, tab_add, tab_edit, tab_stock, tab_delete = st.tabs(
        ["View Catalog", "Add Product", "Update Product", "Quick Stock Update", "Delete Product"]
    )

    with tab_view:
        f1, f2 = st.columns([2, 1])
        q = f1.text_input("Filter catalog", key="crud_search", placeholder="Search SKU or name...")
        only_low = f2.checkbox("Show only low-stock / out-of-stock")
        rows = [
            p for p in products
            if (not q or q.lower() in p["sku"].lower() or q.lower() in p["name"].lower())
            and (not only_low or p["stock_quantity"] <= p["reorder_level"])
        ]
        if rows:
            st.dataframe(
                pd.DataFrame(rows)[
                    ["id", "sku", "name", "category", "size", "color", "price", "cost_price", "stock_quantity", "reorder_level", "status"]
                ],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No matching products.")

    with tab_add:
        st.subheader("Add New UrbanCart Product")
        with st.form("add_product_form", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            sku = c1.text_input("SKU *", placeholder="UC-TEE-099")
            name = c2.text_input("Product Name *", placeholder="UrbanCart Studio Tee")
            category = c3.selectbox("Category", ["T-Shirts", "Hoodies", "Denim", "Outerwear", "Bottoms", "Shirts", "Accessories", "Knitwear"])

            c4, c5, c6 = st.columns(3)
            size = c4.text_input("Size", value="M")
            color = c5.text_input("Color", value="Black")
            supplier = c6.text_input("Supplier", value="UrbanCart Studio")

            c7, c8, c9, c10 = st.columns(4)
            price = c7.number_input("Price ($)", min_value=1.0, value=49.0, step=1.0)
            cost_price = c8.number_input("Cost Price ($)", min_value=0.0, value=18.0, step=1.0)
            stock_quantity = c9.number_input("Initial Stock", min_value=0, value=30, step=1)
            reorder_level = c10.number_input("Reorder Level", min_value=0, value=15, step=1)

            submitted = st.form_submit_button("Create Product", type="primary")
        if submitted:
            if not sku.strip() or not name.strip():
                st.error("SKU and Product Name are required.")
            else:
                resp = api_request(
                    "POST",
                    "/api/products",
                    json_body={
                        "sku": sku,
                        "name": name,
                        "category": category,
                        "size": size,
                        "color": color,
                        "price": price,
                        "cost_price": cost_price,
                        "stock_quantity": int(stock_quantity),
                        "reorder_level": int(reorder_level),
                        "supplier": supplier,
                    },
                )
                if resp.status_code == 201:
                    st.success(f"Created product {resp.json()['sku']}!")
                    st.rerun()
                else:
                    st.error(resp.json().get("detail", "Failed to create product."))

    with tab_edit:
        st.subheader("Update Existing Product")
        if not products:
            st.info("No products available.")
        else:
            options = {f"{p['sku']} — {p['name']}": p for p in products}
            selected_label = st.selectbox("Select Product to Edit", list(options.keys()))
            target = options[selected_label]
            with st.form("edit_product_form"):
                c1, c2 = st.columns(2)
                e_name = c1.text_input("Product Name", value=target["name"])
                e_cat = c2.text_input("Category", value=target["category"])
                c3, c4, c5 = st.columns(3)
                e_size = c3.text_input("Size", value=target["size"])
                e_color = c4.text_input("Color", value=target["color"])
                e_sup = c5.text_input("Supplier", value=target["supplier"])
                c6, c7, c8, c9 = st.columns(4)
                e_price = c6.number_input("Price ($)", min_value=0.5, value=float(target["price"]))
                e_cost = c7.number_input("Cost ($)", min_value=0.0, value=float(target["cost_price"]))
                e_stock = c8.number_input("Stock Qty", min_value=0, value=int(target["stock_quantity"]))
                e_reorder = c9.number_input("Reorder Level", min_value=0, value=int(target["reorder_level"]))
                save_btn = st.form_submit_button("Save Changes", type="primary")
            if save_btn:
                resp = api_request(
                    "PUT",
                    f"/api/products/{target['id']}",
                    json_body={
                        "name": e_name,
                        "category": e_cat,
                        "size": e_size,
                        "color": e_color,
                        "supplier": e_sup,
                        "price": e_price,
                        "cost_price": e_cost,
                        "stock_quantity": int(e_stock),
                        "reorder_level": int(e_reorder),
                    },
                )
                if resp.status_code == 200:
                    st.success(f"Updated {target['sku']}!")
                    st.rerun()
                else:
                    st.error(resp.json().get("detail", "Update failed."))

    with tab_stock:
        st.subheader("Quick Stock Adjustment")
        if products:
            options = {f"{p['sku']} — {p['name']} (Current: {p['stock_quantity']})": p for p in products}
            sel = st.selectbox("Select SKU", list(options.keys()), key="stock_sel")
            prod = options[sel]
            new_qty = st.number_input("New Stock Quantity", min_value=0, value=int(prod["stock_quantity"]), step=1)
            if st.button("Update Stock", type="primary"):
                resp = api_request("PATCH", f"/api/products/{prod['id']}/stock", json_body={"stock_quantity": int(new_qty)})
                if resp.status_code == 200:
                    st.success(f"Stock updated for {prod['sku']} -> {new_qty} units.")
                    st.rerun()
                else:
                    st.error(resp.json().get("detail", "Stock update failed."))

    with tab_delete:
        st.subheader("Delete Product (Admin Role Only)")
        if user["role"] != "admin":
            st.warning(f"You are logged in as `{user['role']}`. Deleting products is restricted to `admin` users.")
        if products:
            options = {f"{p['sku']} — {p['name']}": p for p in products}
            del_sel = st.selectbox("Select Product to Delete", list(options.keys()), key="del_sel")
            del_prod = options[del_sel]
            if st.button(f"Delete {del_prod['sku']}", type="secondary"):
                resp = api_request("DELETE", f"/api/products/{del_prod['id']}")
                if resp.status_code == 200:
                    st.success(f"Deleted product {del_prod['sku']}.")
                    st.rerun()
                else:
                    st.error(f"HTTP {resp.status_code}: {resp.json().get('detail', 'Delete failed.')}")


# ---------------------------------------------------------------------------
# Page 3: Excel & CSV Integration
# ---------------------------------------------------------------------------
def render_excel():
    st.title("Excel & CSV Bulk Import / Export")
    st.caption("Download live UrbanCart inventory or bulk-import products with duplicate SKU validation.")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Export Live Inventory")
        csv_resp = api_request("GET", "/api/excel/download", params={"format": "csv"})
        xlsx_resp = api_request("GET", "/api/excel/download", params={"format": "xlsx"})

        d1, d2 = st.columns(2)
        if csv_resp.status_code == 200:
            d1.download_button(
                "Download CSV",
                data=csv_resp.content,
                file_name="urbancart_inventory.csv",
                mime="text/csv",
                use_container_width=True,
                type="primary",
            )
        if xlsx_resp.status_code == 200:
            d2.download_button(
                "Download Excel (.xlsx)",
                data=xlsx_resp.content,
                file_name="urbancart_inventory.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
                type="primary",
            )

    with c2:
        st.subheader("Expected Columns")
        st.code("sku, name, category, price, stock_quantity [, size, color, cost_price, reorder_level, supplier]")

    st.divider()
    st.subheader("Upload CSV or Excel (.xlsx)")
    uploaded = st.file_uploader("Choose a .csv or .xlsx inventory file", type=["csv", "xlsx"])
    if uploaded is not None:
        try:
            if uploaded.name.lower().endswith(".csv"):
                preview_df = pd.read_csv(uploaded)
            else:
                preview_df = pd.read_excel(uploaded, engine="openpyxl")
            st.write("Preview of uploaded file:")
            st.dataframe(preview_df.head(20), use_container_width=True, hide_index=True)

            if st.button("Import into SQLite Database", type="primary"):
                uploaded.seek(0)
                resp = api_request(
                    "POST",
                    "/api/excel/upload",
                    files={"file": (uploaded.name, uploaded.getvalue())},
                )
                if resp.status_code == 200:
                    rep = resp.json()
                    st.success(
                        f"Imported {rep['inserted_count']} new product(s). "
                        f"Skipped {rep['duplicate_count']} duplicate SKU(s). "
                        f"Errors: {rep['error_count']}."
                    )
                    if rep["duplicates"]:
                        st.warning("Duplicate SKUs skipped:")
                        st.dataframe(pd.DataFrame(rep["duplicates"]), use_container_width=True, hide_index=True)
                    if rep["errors"]:
                        st.error("Row validation errors:")
                        st.dataframe(pd.DataFrame(rep["errors"]), use_container_width=True, hide_index=True)
                else:
                    st.error(resp.json().get("detail", "Import failed."))
        except Exception as exc:
            st.error(f"Could not read file: {exc}")


# ---------------------------------------------------------------------------
# Page 4: AI Prompt Assistant
# ---------------------------------------------------------------------------
def render_ai_assistant():
    st.title("AI Natural-Language Inventory Assistant")
    st.caption(
        "Runs predefined Python inventory functions via Gemini (if GEMINI_API_KEY is set) "
        "or deterministic rule-based parsing. Never executes AI-generated SQL."
    )

    examples = [
        "Show all products",
        "Show low-stock products",
        "Add product UC-TEE-099 UrbanCart Studio Tee category T-Shirts price 44 stock 40",
        "Update stock UC-HDY-002 to 60",
        "Update price UC-TEE-001 to 39.99",
        "Calculate total revenue",
        "Show sales dashboard",
    ]
    st.markdown("**Quick Example Prompts:**")
    cols = st.columns(4)
    for idx, ex in enumerate(examples):
        if cols[idx % 4].button(ex, key=f"ex_{idx}", use_container_width=True):
            st.session_state["prompt_text"] = ex

    prompt_val = st.text_input(
        "Enter an inventory command or question:",
        value=st.session_state.get("prompt_text", ""),
        placeholder="e.g. Update stock UC-OUT-002 to 25",
    )

    if st.button("Run Prompt", type="primary") and prompt_val.strip():
        resp = api_request("POST", "/api/ai/prompt", json_body={"prompt": prompt_val.strip()})
        if resp.status_code == 200:
            res = resp.json()
            st.session_state["last_ai_res"] = res
        else:
            st.error(resp.json().get("detail", "Prompt execution failed."))

    if "last_ai_res" in st.session_state:
        res = st.session_state["last_ai_res"]
        st.info(f"**Engine:** `{res['engine']}` | **Intent:** `{res['intent']}`\n\n{res['message']}")
        data = res.get("data")
        chart_type = res.get("chart_type")

        if isinstance(data, list) and data:
            st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)
        elif isinstance(data, dict):
            if chart_type == "sales_channel" and data.get("by_channel"):
                fig = px.bar(pd.DataFrame(data["by_channel"]), x="channel", y="revenue", color="channel")
                st.plotly_chart(fig, use_container_width=True)
            elif chart_type == "sales_daily" and data.get("daily_revenue"):
                fig = px.line(pd.DataFrame(data["daily_revenue"]), x="date", y="revenue", markers=True)
                st.plotly_chart(fig, use_container_width=True)
            elif chart_type == "inventory_category" and data.get("categories"):
                fig = px.bar(pd.DataFrame(data["categories"]), x="category", y="units")
                st.plotly_chart(fig, use_container_width=True)
            if data.get("top_products"):
                st.subheader("Top Selling Products")
                st.dataframe(pd.DataFrame(data["top_products"]), use_container_width=True, hide_index=True)


# ---------------------------------------------------------------------------
# Page 5: Agent APIs & MCP Monitor
# ---------------------------------------------------------------------------
def render_agent_monitor():
    st.title("Agentic JSON APIs & MCP Server Monitor")
    st.caption("Test API-key authentication, RBAC permission enforcement, and inspect audit logs.")

    c1, c2 = st.columns([1.2, 1])
    with c1:
        st.subheader("Live Agent JSON Endpoint Tester")
        key_choice = st.radio(
            "Select Agent API Key",
            [
                "uc_agent_live_demo_key_2026 (agent_admin — Read + Write)",
                "uc_agent_readonly_key_2026 (agent_reader — Read Only)",
            ],
        )
        raw_key = key_choice.split(" ")[0]
        endpoint = st.selectbox(
            "Endpoint",
            [
                "GET /api/agent/products",
                "GET /api/agent/inventory",
                "GET /api/agent/low-stock",
                "GET /api/agent/sales-summary",
                "POST /api/agent/update-stock",
            ],
        )

        body = None
        if endpoint.startswith("POST"):
            sku_in = st.text_input("SKU", value="UC-HDY-002")
            qty_in = st.number_input("New Stock Quantity", min_value=0, value=25)
            body = {"sku": sku_in, "stock_quantity": int(qty_in)}

        if st.button("Call Agent Endpoint", type="primary"):
            method, path = endpoint.split(" ", 1)
            resp = api_request(
                method,
                path,
                json_body=body,
                extra_headers={"X-API-Key": raw_key},
                use_user_auth=False,
            )
            st.write(f"**HTTP Status:** `{resp.status_code}`")
            try:
                st.json(resp.json())
            except Exception:
                st.text(resp.text)

    with c2:
        st.subheader("MCP Server Tools (`mcp-server/main.py`)")
        st.markdown(
            """
            Connected directly to `stockpilot.db` via Official Python MCP SDK:
            - `get_products(category, search)`
            - `get_inventory()`
            - `get_low_stock_products()`
            - `update_inventory(sku, stock_quantity)`
            - `get_sales_summary()`
            """
        )
        st.code(".venv\\Scripts\\python.exe mcp-server\\main.py --transport stdio", language="powershell")

    st.divider()
    st.subheader("Recent Audit Activity Log (UI + AI Prompt + Agent + MCP)")
    logs_resp = api_request("GET", "/api/logs", params={"limit": 20})
    if logs_resp.status_code == 200 and logs_resp.json():
        st.dataframe(pd.DataFrame(logs_resp.json()), use_container_width=True, hide_index=True)
    else:
        st.info("No activity logs yet.")


# ---------------------------------------------------------------------------
# Main App Router
# ---------------------------------------------------------------------------
if "token" not in st.session_state or "user" not in st.session_state:
    render_login()
else:
    user = st.session_state["user"]
    with st.sidebar:
        st.markdown(
            """
            <div class="brand-header">
                <h2>StockPilot AI</h2>
                <p>UrbanCart Admin Suite</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown(f"**{user['full_name']}**")
        st.markdown(f"<span class='role-pill'>{user['role'].upper()}</span>", unsafe_allow_html=True)
        st.write("")

        page = st.radio(
            "Navigation",
            [
                "Overview & Analytics",
                "Products & Inventory (CRUD)",
                "Excel & CSV Import/Export",
                "AI Prompt Assistant",
                "Agent APIs & MCP Monitor",
            ],
        )
        st.divider()
        if st.button("Sign Out", use_container_width=True):
            st.session_state.clear()
            st.rerun()

    if page == "Overview & Analytics":
        render_overview()
    elif page == "Products & Inventory (CRUD)":
        render_crud()
    elif page == "Excel & CSV Import/Export":
        render_excel()
    elif page == "AI Prompt Assistant":
        render_ai_assistant()
    elif page == "Agent APIs & MCP Monitor":
        render_agent_monitor()
