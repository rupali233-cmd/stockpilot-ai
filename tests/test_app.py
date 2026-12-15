"""Automated verification tests for StockPilot AI MVP."""

import io
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import settings
from backend.main import app
from backend.seed import init_db

init_db()
client = TestClient(app)


def _get_human_token(username: str, password: str) -> str:
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_health_and_seeded_data():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["brand"] == "UrbanCart"

    admin_token = _get_human_token("admin", settings.SEED_ADMIN_PASSWORD)
    prods = client.get("/api/products", headers={"Authorization": f"Bearer {admin_token}"})
    assert prods.status_code == 200
    assert len(prods.json()) >= 15


def test_human_rbac_and_crud():
    admin_token = _get_human_token("admin", settings.SEED_ADMIN_PASSWORD)
    manager_token = _get_human_token("manager", settings.SEED_MANAGER_PASSWORD)

    # Create product as manager (allowed)
    sku = "UC-TST-901"
    create_resp = client.post(
        "/api/products",
        headers={"Authorization": f"Bearer {manager_token}"},
        json={
            "sku": sku,
            "name": "UrbanCart Test Jacket",
            "category": "Outerwear",
            "price": 99.0,
            "stock_quantity": 20,
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    product_id = create_resp.json()["id"]

    # Delete as manager (must be blocked 403)
    del_mgr = client.delete(
        f"/api/products/{product_id}",
        headers={"Authorization": f"Bearer {manager_token}"},
    )
    assert del_mgr.status_code == 403

    # Delete as admin (allowed)
    del_adm = client.delete(
        f"/api/products/{product_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert del_adm.status_code == 200


def test_excel_csv_download_and_duplicate_validation():
    admin_token = _get_human_token("admin", settings.SEED_ADMIN_PASSWORD)
    headers = {"Authorization": f"Bearer {admin_token}"}

    # Download CSV and XLSX
    csv_dl = client.get("/api/excel/download?format=csv", headers=headers)
    assert csv_dl.status_code == 200
    xlsx_dl = client.get("/api/excel/download?format=xlsx", headers=headers)
    assert xlsx_dl.status_code == 200

    # Upload CSV containing one duplicate existing SKU and one duplicate-in-file SKU
    df = pd.DataFrame(
        [
            {"sku": "UC-TEE-001", "name": "Dup Existing", "category": "T-Shirts", "price": 30, "stock_quantity": 10},
            {"sku": "UC-CSV-888", "name": "CSV Unique Item", "category": "T-Shirts", "price": 35, "stock_quantity": 12},
            {"sku": "UC-CSV-888", "name": "CSV Dup In File", "category": "T-Shirts", "price": 35, "stock_quantity": 12},
        ]
    )
    buf = io.BytesIO()
    df.to_csv(buf, index=False)
    buf.seek(0)

    up_resp = client.post(
        "/api/excel/upload",
        headers=headers,
        files={"file": ("test.csv", buf.getvalue(), "text/csv")},
    )
    assert up_resp.status_code == 200, up_resp.text
    rep = up_resp.json()
    assert rep["inserted_count"] == 1
    assert rep["duplicate_count"] == 2

    # Cleanup inserted item
    prods = client.get("/api/products?search=UC-CSV-888", headers=headers).json()
    for p in prods:
        if p["sku"] == "UC-CSV-888":
            client.delete(f"/api/products/{p['id']}", headers=headers)


def test_ai_prompt_assistant():
    admin_token = _get_human_token("admin", settings.SEED_ADMIN_PASSWORD)
    headers = {"Authorization": f"Bearer {admin_token}"}

    for prompt, expected_intent in [
        ("Show all products", "show_all_products"),
        ("Show low-stock products", "show_low_stock"),
        ("Calculate total revenue", "calculate_revenue"),
    ]:
        resp = client.post("/api/ai/prompt", headers=headers, json={"prompt": prompt})
        assert resp.status_code == 200
        assert resp.json()["intent"] == expected_intent


def test_agent_apis_and_rbac():
    full_key = {"X-API-Key": settings.SEED_AGENT_API_KEY}
    read_key = {"X-API-Key": settings.SEED_AGENT_READER_KEY}

    # Unauthenticated blocked
    assert client.get("/api/agent/products").status_code == 401

    # Read endpoints succeed for both keys
    for path in [
        "/api/agent/products",
        "/api/agent/inventory",
        "/api/agent/low-stock",
        "/api/agent/sales-summary",
    ]:
        assert client.get(path, headers=full_key).status_code == 200
        assert client.get(path, headers=read_key).status_code == 200

    # Write endpoint blocked for read-only agent (403) and allowed for admin agent (200)
    assert (
        client.post(
            "/api/agent/update-stock",
            headers=read_key,
            json={"sku": "UC-HDY-002", "stock_quantity": 12},
        ).status_code
        == 403
    )
    ok_write = client.post(
        "/api/agent/update-stock",
        headers=full_key,
        json={"sku": "UC-HDY-002", "stock_quantity": 12},
    )
    assert ok_write.status_code == 200
    assert ok_write.json()["updated"] is True
