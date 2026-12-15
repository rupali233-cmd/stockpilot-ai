"""Shared database services for Admin UI, REST APIs, AI Assistant, and MCP Server."""

from typing import Any

import pandas as pd
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from backend.models import ActivityLog, Product, Sale, compute_product_status
from backend.schemas import ProductCreate, ProductUpdate


def log_activity(
    db: Session,
    actor_type: str,
    actor_name: str,
    action: str,
    target: str | None = None,
    details: str | None = None,
) -> None:
    """Record an audit log entry."""
    db.add(
        ActivityLog(
            actor_type=actor_type,
            actor_name=actor_name,
            action=action,
            target=target,
            details=details,
        )
    )
    db.commit()


def product_to_dict(product: Product) -> dict[str, Any]:
    """Serialize a Product ORM object into a clean JSON-safe dictionary."""
    return {
        "id": product.id,
        "sku": product.sku,
        "name": product.name,
        "category": product.category,
        "size": product.size,
        "color": product.color,
        "price": round(float(product.price), 2),
        "cost_price": round(float(product.cost_price), 2),
        "stock_quantity": int(product.stock_quantity),
        "reorder_level": int(product.reorder_level),
        "supplier": product.supplier,
        "status": product.status,
        "inventory_value": round(float(product.price) * int(product.stock_quantity), 2),
        "updated_at": product.updated_at.isoformat() if product.updated_at else None,
    }


def list_products(
    db: Session,
    search: str | None = None,
    category: str | None = None,
    status_filter: str | None = None,
    low_stock_only: bool = False,
) -> list[Product]:
    """Query products with optional search, category, status, and low-stock filters."""
    query = db.query(Product)

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Product.sku.ilike(term),
                Product.name.ilike(term),
                Product.category.ilike(term),
                Product.color.ilike(term),
                Product.supplier.ilike(term),
            )
        )

    if category and category.strip() and category != "All":
        query = query.filter(Product.category == category.strip())

    if status_filter and status_filter.strip() and status_filter != "All":
        query = query.filter(Product.status == status_filter.strip())

    if low_stock_only:
        query = query.filter(Product.stock_quantity <= Product.reorder_level)

    return query.order_by(Product.id.asc()).all()


def get_product_by_sku(db: Session, sku: str) -> Product | None:
    """Find a product by case-insensitive SKU."""
    return db.query(Product).filter(func.upper(Product.sku) == sku.strip().upper()).first()


def create_product(
    db: Session,
    payload: ProductCreate,
    actor_type: str = "human",
    actor_name: str = "admin",
) -> Product:
    """Create a new product after enforcing unique SKU validation."""
    normalized_sku = payload.sku.strip().upper()
    existing = get_product_by_sku(db, normalized_sku)
    if existing:
        raise ValueError(f"Duplicate SKU '{normalized_sku}' already exists.")

    status = compute_product_status(payload.stock_quantity, payload.reorder_level)
    product = Product(
        sku=normalized_sku,
        name=payload.name.strip(),
        category=payload.category.strip(),
        size=payload.size.strip(),
        color=payload.color.strip(),
        price=round(payload.price, 2),
        cost_price=round(payload.cost_price, 2),
        stock_quantity=payload.stock_quantity,
        reorder_level=payload.reorder_level,
        supplier=payload.supplier.strip(),
        status=status,
    )
    db.add(product)
    db.commit()
    db.refresh(product)

    log_activity(
        db,
        actor_type=actor_type,
        actor_name=actor_name,
        action="create_product",
        target=product.sku,
        details=f"Added {product.name} (${product.price:.2f}, stock={product.stock_quantity})",
    )
    return product


def update_product(
    db: Session,
    product_id: int,
    payload: ProductUpdate,
    actor_type: str = "human",
    actor_name: str = "admin",
) -> Product:
    """Update product fields and recompute inventory status."""
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise LookupError(f"Product id={product_id} not found.")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(product, field, value)

    product.status = compute_product_status(
        product.stock_quantity, product.reorder_level
    )
    db.commit()
    db.refresh(product)

    log_activity(
        db,
        actor_type=actor_type,
        actor_name=actor_name,
        action="update_product",
        target=product.sku,
        details=f"Updated fields: {', '.join(updates.keys())}",
    )
    return product


def update_stock_by_sku(
    db: Session,
    sku: str,
    stock_quantity: int | None = None,
    delta: int | None = None,
    actor_type: str = "human",
    actor_name: str = "admin",
) -> Product:
    """Set absolute stock quantity or apply a delta by SKU."""
    product = get_product_by_sku(db, sku)
    if not product:
        raise LookupError(f"SKU '{sku}' not found.")

    old_stock = product.stock_quantity
    if stock_quantity is not None:
        new_stock = int(stock_quantity)
    elif delta is not None:
        new_stock = old_stock + int(delta)
    else:
        raise ValueError("Provide either stock_quantity or delta.")

    if new_stock < 0:
        raise ValueError(
            f"Stock cannot be negative (current={old_stock}, requested={new_stock})."
        )

    product.stock_quantity = new_stock
    product.status = compute_product_status(
        product.stock_quantity, product.reorder_level
    )
    db.commit()
    db.refresh(product)

    log_activity(
        db,
        actor_type=actor_type,
        actor_name=actor_name,
        action="update_stock",
        target=product.sku,
        details=f"Stock changed {old_stock} -> {new_stock} ({product.status})",
    )
    return product


def update_price_by_sku(
    db: Session,
    sku: str,
    new_price: float,
    actor_type: str = "ai_prompt",
    actor_name: str = "assistant",
) -> Product:
    """Update a product's unit price by SKU."""
    if new_price <= 0:
        raise ValueError("Price must be greater than 0.")
    product = get_product_by_sku(db, sku)
    if not product:
        raise LookupError(f"SKU '{sku}' not found.")

    old_price = product.price
    product.price = round(float(new_price), 2)
    db.commit()
    db.refresh(product)

    log_activity(
        db,
        actor_type=actor_type,
        actor_name=actor_name,
        action="update_price",
        target=product.sku,
        details=f"Price changed ${old_price:.2f} -> ${product.price:.2f}",
    )
    return product


def delete_product(
    db: Session,
    product_id: int,
    actor_type: str = "human",
    actor_name: str = "admin",
) -> str:
    """Delete a product by id and log the action."""
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise LookupError(f"Product id={product_id} not found.")

    sku = product.sku
    name = product.name
    db.delete(product)
    db.commit()

    log_activity(
        db,
        actor_type=actor_type,
        actor_name=actor_name,
        action="delete_product",
        target=sku,
        details=f"Deleted product '{name}'",
    )
    return sku


def get_inventory_summary(db: Session) -> dict[str, Any]:
    """Return aggregate inventory health metrics and category breakdown."""
    products = db.query(Product).all()
    total_products = len(products)
    total_units = sum(p.stock_quantity for p in products)
    total_retail_value = round(sum(p.price * p.stock_quantity for p in products), 2)
    total_cost_value = round(sum(p.cost_price * p.stock_quantity for p in products), 2)
    low_stock_items = [p for p in products if 0 < p.stock_quantity <= p.reorder_level]
    out_of_stock_items = [p for p in products if p.stock_quantity <= 0]

    by_category: dict[str, dict[str, Any]] = {}
    for p in products:
        bucket = by_category.setdefault(
            p.category, {"category": p.category, "products": 0, "units": 0, "value": 0.0}
        )
        bucket["products"] += 1
        bucket["units"] += p.stock_quantity
        bucket["value"] = round(bucket["value"] + (p.price * p.stock_quantity), 2)

    return {
        "brand": "UrbanCart",
        "total_products": total_products,
        "total_units": total_units,
        "total_retail_value": total_retail_value,
        "total_cost_value": total_cost_value,
        "low_stock_count": len(low_stock_items),
        "out_of_stock_count": len(out_of_stock_items),
        "alert_count": len(low_stock_items) + len(out_of_stock_items),
        "categories": list(by_category.values()),
    }


def get_sales_summary(db: Session) -> dict[str, Any]:
    """Return revenue, units sold, channel breakdown, daily trend, and top products."""
    sales = db.query(Sale).order_by(Sale.sale_date.asc()).all()
    products_by_id = {p.id: p for p in db.query(Product).all()}

    total_revenue = round(sum(s.total_amount for s in sales), 2)
    total_orders = len(sales)
    total_units_sold = sum(s.quantity for s in sales)
    avg_order_value = round(total_revenue / total_orders, 2) if total_orders else 0.0

    by_channel: dict[str, dict[str, Any]] = {}
    by_day: dict[str, dict[str, Any]] = {}
    by_sku: dict[str, dict[str, Any]] = {}

    for s in sales:
        ch = by_channel.setdefault(
            s.channel, {"channel": s.channel, "orders": 0, "units": 0, "revenue": 0.0}
        )
        ch["orders"] += 1
        ch["units"] += s.quantity
        ch["revenue"] = round(ch["revenue"] + s.total_amount, 2)

        day_key = s.sale_date.strftime("%Y-%m-%d")
        dy = by_day.setdefault(day_key, {"date": day_key, "revenue": 0.0, "units": 0})
        dy["revenue"] = round(dy["revenue"] + s.total_amount, 2)
        dy["units"] += s.quantity

        prod = products_by_id.get(s.product_id)
        sk = by_sku.setdefault(
            s.sku,
            {
                "sku": s.sku,
                "name": prod.name if prod else s.sku,
                "category": prod.category if prod else "Unknown",
                "units_sold": 0,
                "revenue": 0.0,
            },
        )
        sk["units_sold"] += s.quantity
        sk["revenue"] = round(sk["revenue"] + s.total_amount, 2)

    top_products = sorted(by_sku.values(), key=lambda x: x["revenue"], reverse=True)[:10]

    return {
        "brand": "UrbanCart",
        "total_revenue": total_revenue,
        "total_orders": total_orders,
        "total_units_sold": total_units_sold,
        "avg_order_value": avg_order_value,
        "by_channel": list(by_channel.values()),
        "daily_revenue": list(by_day.values()),
        "top_products": top_products,
    }


REQUIRED_IMPORT_COLUMNS = {"sku", "name", "category", "price", "stock_quantity"}


def import_products_dataframe(
    db: Session, df: pd.DataFrame, actor_name: str = "admin"
) -> dict[str, Any]:
    """Validate and import products from a DataFrame with duplicate SKU checking."""
    df = df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]

    missing_cols = REQUIRED_IMPORT_COLUMNS - set(df.columns)
    if missing_cols:
        raise ValueError(
            f"Missing required column(s): {', '.join(sorted(missing_cols))}. "
            f"Required: {', '.join(sorted(REQUIRED_IMPORT_COLUMNS))}"
        )

    existing_skus = {row[0].upper() for row in db.query(Product.sku).all()}
    seen_in_file: set[str] = set()

    inserted: list[str] = []
    skipped_duplicates: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []

    for idx, row in df.iterrows():
        row_num = int(idx) + 2  # 1-based + header row
        raw_sku = str(row.get("sku", "")).strip().upper()
        if not raw_sku or raw_sku == "NAN":
            errors.append({"row": row_num, "reason": "Empty SKU"})
            continue

        if raw_sku in seen_in_file:
            skipped_duplicates.append(
                {"row": row_num, "sku": raw_sku, "reason": "Duplicate SKU within uploaded file"}
            )
            continue

        if raw_sku in existing_skus:
            skipped_duplicates.append(
                {"row": row_num, "sku": raw_sku, "reason": "SKU already exists in database"}
            )
            continue

        try:
            price = float(row["price"])
            stock_quantity = int(float(row["stock_quantity"]))
            cost_price = float(row["cost_price"]) if "cost_price" in df.columns and pd.notna(row.get("cost_price")) else round(price * 0.4, 2)
            reorder_level = int(float(row["reorder_level"])) if "reorder_level" in df.columns and pd.notna(row.get("reorder_level")) else 15

            if price <= 0 or stock_quantity < 0:
                raise ValueError("Price must be > 0 and stock_quantity >= 0")

            name = str(row["name"]).strip()
            category = str(row["category"]).strip()
            size = str(row.get("size", "M")).strip() if pd.notna(row.get("size")) else "M"
            color = str(row.get("color", "Black")).strip() if pd.notna(row.get("color")) else "Black"
            supplier = str(row.get("supplier", "UrbanCart Studio")).strip() if pd.notna(row.get("supplier")) else "UrbanCart Studio"

            product = Product(
                sku=raw_sku,
                name=name,
                category=category,
                size=size or "M",
                color=color or "Black",
                price=round(price, 2),
                cost_price=round(cost_price, 2),
                stock_quantity=stock_quantity,
                reorder_level=reorder_level,
                supplier=supplier or "UrbanCart Studio",
                status=compute_product_status(stock_quantity, reorder_level),
            )
            db.add(product)
            seen_in_file.add(raw_sku)
            existing_skus.add(raw_sku)
            inserted.append(raw_sku)
        except Exception as exc:
            errors.append({"row": row_num, "sku": raw_sku, "reason": str(exc)})

    db.commit()

    log_activity(
        db,
        actor_type="human",
        actor_name=actor_name,
        action="excel_import",
        target="products",
        details=f"Imported {len(inserted)} products; skipped {len(skipped_duplicates)} duplicates; {len(errors)} errors.",
    )

    return {
        "inserted_count": len(inserted),
        "inserted_skus": inserted,
        "duplicate_count": len(skipped_duplicates),
        "duplicates": skipped_duplicates,
        "error_count": len(errors),
        "errors": errors,
    }


def export_products_dataframe(db: Session) -> pd.DataFrame:
    """Export all products into a clean Pandas DataFrame for CSV/XLSX download."""
    products = list_products(db)
    rows = [
        {
            "sku": p.sku,
            "name": p.name,
            "category": p.category,
            "size": p.size,
            "color": p.color,
            "price": p.price,
            "cost_price": p.cost_price,
            "stock_quantity": p.stock_quantity,
            "reorder_level": p.reorder_level,
            "supplier": p.supplier,
            "status": p.status,
        }
        for p in products
    ]
    return pd.DataFrame(rows)
