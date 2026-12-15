"""Natural-language AI Prompt Assistant using Gemini (optional) or deterministic rule parser.

All database actions execute strictly through predefined Python functions in backend.services.
AI-generated SQL is never generated or executed.
"""

import json
import re
from typing import Any

from sqlalchemy.orm import Session

from backend import services
from backend.config import settings
from backend.schemas import ProductCreate, PromptResponse

SKU_PATTERN = re.compile(r"\b([A-Z]{2,5}-[A-Z0-9]{2,6}-\d{2,4})\b", re.IGNORECASE)


def _gemini_configured() -> bool:
    key = (settings.GEMINI_API_KEY or "").strip()
    return bool(key) and key != "your_gemini_api_key_here"


def _parse_with_gemini(prompt: str) -> dict[str, Any] | None:
    """Use Gemini to map natural language into a safe predefined intent + arguments."""
    if not _gemini_configured():
        return None
    try:
        from google import genai

        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        system_instruction = (
            "You are an intent parser for StockPilot AI (UrbanCart clothing inventory). "
            "Return ONLY valid JSON with keys: intent and params. "
            "Allowed intents: "
            "'show_all_products', 'show_low_stock', 'add_product', 'update_stock', "
            "'update_price', 'calculate_revenue', 'sales_dashboard', 'inventory_dashboard', 'help'. "
            "For 'add_product', params: {sku, name, category, price, stock_quantity, size, color}. "
            "For 'update_stock', params: {sku, stock_quantity (int, optional), delta (int, optional)}. "
            "For 'update_price', params: {sku, price (float)}. "
            "For 'show_all_products', optional params: {category, search}."
        )
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=f"{system_instruction}\n\nUser prompt: {prompt}",
        )
        raw_text = (response.text or "").strip()
        raw_text = re.sub(r"^```json\s*|\s*```$", "", raw_text, flags=re.IGNORECASE | re.DOTALL).strip()
        parsed = json.loads(raw_text)
        if isinstance(parsed, dict) and "intent" in parsed:
            return parsed
    except Exception:
        return None
    return None


def _parse_with_rules(prompt: str) -> dict[str, Any]:
    """Deterministic rule-based parser supporting all core inventory commands."""
    text = prompt.strip()
    lower = text.lower()
    sku_match = SKU_PATTERN.search(text)
    sku = sku_match.group(1).upper() if sku_match else None

    # 1. Show low-stock products
    if "low" in lower and ("stock" in lower or "alert" in lower or "reorder" in lower):
        return {"intent": "show_low_stock", "params": {}}

    # 2. Calculate total revenue / sales summary
    if any(k in lower for k in ["revenue", "total sales", "earnings", "sales summary", "how much did we sell"]):
        return {"intent": "calculate_revenue", "params": {}}

    # 3. Sales / Inventory dashboard on demand
    if "dashboard" in lower or "chart" in lower or "analytics" in lower:
        if "inventory" in lower or "category" in lower or "stock" in lower:
            return {"intent": "inventory_dashboard", "params": {}}
        return {"intent": "sales_dashboard", "params": {}}

    # 4. Update stock by SKU
    if ("stock" in lower or "inventory" in lower or "restock" in lower or "qty" in lower) and (
        any(v in lower for v in ["update", "set", "change", "add", "increase", "decrease", "reduce"])
    ) and sku:
        # Check delta vs absolute
        if any(v in lower for v in ["add ", "increase", "restock by"]):
            nums = re.findall(r"(?<!-)\b\d+\b", text.replace(sku, ""))
            if nums:
                return {"intent": "update_stock", "params": {"sku": sku, "delta": int(nums[-1])}}
        if any(v in lower for v in ["decrease", "reduce", "subtract", "remove "]):
            nums = re.findall(r"\b\d+\b", text.replace(sku, ""))
            if nums:
                return {"intent": "update_stock", "params": {"sku": sku, "delta": -int(nums[-1])}}

        # Default: set stock to N
        to_match = re.search(r"(?:to|=|:)\s*(\d+)\b", lower)
        if to_match:
            return {"intent": "update_stock", "params": {"sku": sku, "stock_quantity": int(to_match.group(1))}}
        nums = re.findall(r"\b\d+\b", text.replace(sku, ""))
        if nums:
            return {"intent": "update_stock", "params": {"sku": sku, "stock_quantity": int(nums[-1])}}

    # 5. Update product price by SKU
    if "price" in lower and any(v in lower for v in ["update", "set", "change"]) and sku:
        price_match = re.search(r"(?:to|=|:|\$)\s*(\d+(?:\.\d{1,2})?)", lower)
        if not price_match:
            nums = re.findall(r"\b\d+(?:\.\d{1,2})?\b", text.replace(sku, ""))
            val = float(nums[-1]) if nums else None
        else:
            val = float(price_match.group(1))
        if val is not None:
            return {"intent": "update_price", "params": {"sku": sku, "price": val}}

    # 6. Add a product
    if any(lower.startswith(p) for p in ["add product", "create product", "new product", "insert product"]) or (
        ("add" in lower or "create" in lower) and "product" in lower
    ):
        price_match = re.search(r"(?:price|@|\$)\s*[:=]?\s*(\d+(?:\.\d{1,2})?)", lower)
        stock_match = re.search(r"(?:stock|qty|quantity)\s*[:=]?\s*(\d+)", lower)
        cat_match = re.search(r"(?:category|cat)\s*[:=]?\s*([A-Za-z0-9\- ]+?)(?=\s+(?:price|stock|qty|size|color|$))", text, re.IGNORECASE)
        size_match = re.search(r"(?:size)\s*[:=]?\s*([A-Za-z0-9]+)", text, re.IGNORECASE)
        color_match = re.search(r"(?:color)\s*[:=]?\s*([A-Za-z ]+?)(?=\s+(?:price|stock|qty|size|category|$))", text, re.IGNORECASE)

        cleaned_sku = sku or f"UC-NEW-{abs(hash(text)) % 900 + 100}"
        # Extract name heuristically: words between SKU (or 'product') and first keyword
        name_candidate = text
        name_candidate = re.sub(r"^(?:please\s+)?(?:add|create|new|insert)\s+(?:a\s+)?product\s*", "", name_candidate, flags=re.IGNORECASE)
        if sku:
            name_candidate = name_candidate.replace(sku, "").replace(sku.lower(), "")
        name_candidate = re.split(r"\b(?:category|cat|price|stock|qty|quantity|size|color)\b", name_candidate, maxsplit=1, flags=re.IGNORECASE)[0]
        name_candidate = name_candidate.strip(" ,:-'\"") or f"UrbanCart Item {cleaned_sku}"

        return {
            "intent": "add_product",
            "params": {
                "sku": cleaned_sku,
                "name": name_candidate,
                "category": cat_match.group(1).strip().title() if cat_match else "T-Shirts",
                "price": float(price_match.group(1)) if price_match else 49.0,
                "stock_quantity": int(stock_match.group(1)) if stock_match else 25,
                "size": size_match.group(1).upper() if size_match else "M",
                "color": color_match.group(1).strip().title() if color_match else "Black",
            },
        }

    # 7. Show all / filter products
    if any(k in lower for k in ["show", "list", "all products", "products", "catalog", "inventory"]):
        categories = ["T-Shirts", "Hoodies", "Denim", "Outerwear", "Bottoms", "Shirts", "Accessories", "Knitwear"]
        matched_cat = next((c for c in categories if c.lower() in lower), None)
        return {"intent": "show_all_products", "params": {"category": matched_cat}}

    return {"intent": "help", "params": {}}


def execute_prompt(db: Session, prompt: str, actor_name: str = "admin") -> PromptResponse:
    """Interpret prompt and dispatch to predefined Python service functions."""
    parsed = _parse_with_gemini(prompt)
    engine = "gemini" if parsed else "rule_parser"
    if not parsed:
        parsed = _parse_with_rules(prompt)

    intent = parsed.get("intent", "help")
    params = parsed.get("params") or {}

    try:
        if intent == "show_all_products":
            category = params.get("category")
            search = params.get("search")
            products = services.list_products(db, search=search, category=category)
            data = [services.product_to_dict(p) for p in products]
            label = f" in category '{category}'" if category else ""
            return PromptResponse(
                intent=intent,
                engine=engine,
                message=f"Found {len(data)} UrbanCart products{label}.",
                data=data,
            )

        if intent == "show_low_stock":
            products = services.list_products(db, low_stock_only=True)
            data = [services.product_to_dict(p) for p in products]
            return PromptResponse(
                intent=intent,
                engine=engine,
                message=f"Found {len(data)} low-stock or out-of-stock products requiring attention.",
                data=data,
            )

        if intent == "add_product":
            payload = ProductCreate(
                sku=str(params.get("sku", "")).upper(),
                name=str(params.get("name", "UrbanCart New Product")),
                category=str(params.get("category", "T-Shirts")),
                size=str(params.get("size", "M")),
                color=str(params.get("color", "Black")),
                price=float(params.get("price", 49.0)),
                cost_price=round(float(params.get("price", 49.0)) * 0.4, 2),
                stock_quantity=int(params.get("stock_quantity", 25)),
            )
            created = services.create_product(
                db, payload, actor_type="ai_prompt", actor_name=actor_name
            )
            return PromptResponse(
                intent=intent,
                engine=engine,
                message=f"Added product [{created.sku}] {created.name} (${created.price:.2f}, stock: {created.stock_quantity}).",
                data=[services.product_to_dict(created)],
            )

        if intent == "update_stock":
            sku = str(params.get("sku", "")).strip()
            if not sku:
                return PromptResponse(
                    intent=intent,
                    engine=engine,
                    message="Please include a valid SKU (e.g. 'Update stock UC-HDY-002 to 60').",
                )
            updated = services.update_stock_by_sku(
                db,
                sku=sku,
                stock_quantity=params.get("stock_quantity"),
                delta=params.get("delta"),
                actor_type="ai_prompt",
                actor_name=actor_name,
            )
            return PromptResponse(
                intent=intent,
                engine=engine,
                message=f"Updated stock for [{updated.sku}] {updated.name} to {updated.stock_quantity} units (status: {updated.status}).",
                data=[services.product_to_dict(updated)],
            )

        if intent == "update_price":
            sku = str(params.get("sku", "")).strip()
            price = params.get("price")
            if not sku or price is None:
                return PromptResponse(
                    intent=intent,
                    engine=engine,
                    message="Please provide SKU and new price (e.g. 'Update price UC-TEE-001 to 39.99').",
                )
            updated = services.update_price_by_sku(
                db,
                sku=sku,
                new_price=float(price),
                actor_type="ai_prompt",
                actor_name=actor_name,
            )
            return PromptResponse(
                intent=intent,
                engine=engine,
                message=f"Updated price for [{updated.sku}] {updated.name} to ${updated.price:.2f}.",
                data=[services.product_to_dict(updated)],
            )

        if intent == "calculate_revenue":
            summary = services.get_sales_summary(db)
            return PromptResponse(
                intent=intent,
                engine=engine,
                message=(
                    f"UrbanCart Total Revenue: ${summary['total_revenue']:,.2f} across "
                    f"{summary['total_orders']} orders ({summary['total_units_sold']} units sold, "
                    f"avg order ${summary['avg_order_value']:,.2f})."
                ),
                data=summary,
                chart_type="sales_channel",
            )

        if intent == "sales_dashboard":
            summary = services.get_sales_summary(db)
            return PromptResponse(
                intent=intent,
                engine=engine,
                message=f"Generated live Sales Dashboard (${summary['total_revenue']:,.2f} total revenue).",
                data=summary,
                chart_type="sales_daily",
            )

        if intent == "inventory_dashboard":
            summary = services.get_inventory_summary(db)
            return PromptResponse(
                intent=intent,
                engine=engine,
                message=f"Generated live Inventory Dashboard ({summary['total_units']} units across {summary['total_products']} SKUs).",
                data=summary,
                chart_type="inventory_category",
            )

    except (ValueError, LookupError) as exc:
        return PromptResponse(
            intent=intent,
            engine=engine,
            message=f"Could not complete operation: {exc}",
        )

    return PromptResponse(
        intent="help",
        engine=engine,
        message=(
            "Supported commands: "
            "'Show all products', 'Show low-stock products', "
            "'Add product UC-TEE-099 UrbanCart Studio Tee category T-Shirts price 42 stock 50', "
            "'Update stock UC-HDY-002 to 60', 'Update price UC-TEE-001 to 39.99', "
            "'Calculate total revenue', or 'Show sales dashboard'."
        ),
    )
