"""Database initialization and sample data seeder for UrbanCart (StockPilot AI)."""

from datetime import datetime, timedelta, timezone
import hashlib

import bcrypt
from sqlalchemy import inspect

from backend.config import settings
from backend.database import Base, SessionLocal, engine
from backend.models import (
    ActivityLog,
    AgentAPIKey,
    Product,
    Sale,
    User,
    compute_product_status,
)


def hash_password(plain_password: str) -> str:
    """Hash a human user password using bcrypt."""
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode(
        "utf-8"
    )


def hash_api_key(raw_key: str) -> str:
    """Hash an agent API key using SHA-256 for fast indexed lookup."""
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


SAMPLE_PRODUCTS = [
    {
        "sku": "UC-TEE-001",
        "name": "UrbanCart Essential Oversized Tee",
        "category": "T-Shirts",
        "size": "L",
        "color": "Midnight Navy",
        "price": 34.00,
        "cost_price": 12.50,
        "stock_quantity": 120,
        "reorder_level": 25,
        "supplier": "LoomCraft Apparel",
    },
    {
        "sku": "UC-TEE-002",
        "name": "UrbanCart Heavyweight Boxy Tee",
        "category": "T-Shirts",
        "size": "M",
        "color": "Chalk White",
        "price": 38.00,
        "cost_price": 14.00,
        "stock_quantity": 85,
        "reorder_level": 20,
        "supplier": "LoomCraft Apparel",
    },
    {
        "sku": "UC-HDY-001",
        "name": "UrbanCart Fleece Pullover Hoodie",
        "category": "Hoodies",
        "size": "L",
        "color": "Slate Purple",
        "price": 78.00,
        "cost_price": 31.00,
        "stock_quantity": 48,
        "reorder_level": 15,
        "supplier": "NorthStitch Textiles",
    },
    {
        "sku": "UC-HDY-002",
        "name": "UrbanCart Zip-Up Tech Hoodie",
        "category": "Hoodies",
        "size": "M",
        "color": "Charcoal",
        "price": 86.00,
        "cost_price": 35.00,
        "stock_quantity": 12,
        "reorder_level": 15,
        "supplier": "NorthStitch Textiles",
    },
    {
        "sku": "UC-DNM-001",
        "name": "UrbanCart Slim Tapered Selvedge Jeans",
        "category": "Denim",
        "size": "32",
        "color": "Indigo Rinse",
        "price": 115.00,
        "cost_price": 46.00,
        "stock_quantity": 54,
        "reorder_level": 15,
        "supplier": "DenimWorks Mill",
    },
    {
        "sku": "UC-DNM-002",
        "name": "UrbanCart Relaxed Straight Carpenter Denim",
        "category": "Denim",
        "size": "34",
        "color": "Washed Black",
        "price": 120.00,
        "cost_price": 48.00,
        "stock_quantity": 9,
        "reorder_level": 12,
        "supplier": "DenimWorks Mill",
    },
    {
        "sku": "UC-OUT-001",
        "name": "UrbanCart Cropped Corduroy Trucker Jacket",
        "category": "Outerwear",
        "size": "L",
        "color": "Espresso",
        "price": 145.00,
        "cost_price": 58.00,
        "stock_quantity": 32,
        "reorder_level": 10,
        "supplier": "Apex Outerwear Co.",
    },
    {
        "sku": "UC-OUT-002",
        "name": "UrbanCart Weatherproof Shell Parka",
        "category": "Outerwear",
        "size": "XL",
        "color": "Cobalt Blue",
        "price": 175.00,
        "cost_price": 72.00,
        "stock_quantity": 0,
        "reorder_level": 10,
        "supplier": "Apex Outerwear Co.",
    },
    {
        "sku": "UC-BTM-001",
        "name": "UrbanCart Pleated Chino Trousers",
        "category": "Bottoms",
        "size": "32",
        "color": "Sandstone",
        "price": 82.00,
        "cost_price": 30.00,
        "stock_quantity": 64,
        "reorder_level": 15,
        "supplier": "LoomCraft Apparel",
    },
    {
        "sku": "UC-BTM-002",
        "name": "UrbanCart Nylon Cargo Joggers",
        "category": "Bottoms",
        "size": "M",
        "color": "Olive",
        "price": 76.00,
        "cost_price": 28.00,
        "stock_quantity": 14,
        "reorder_level": 15,
        "supplier": "NorthStitch Textiles",
    },
    {
        "sku": "UC-SHR-001",
        "name": "UrbanCart Oxford Button-Down Shirt",
        "category": "Shirts",
        "size": "M",
        "color": "Sky Blue",
        "price": 68.00,
        "cost_price": 24.00,
        "stock_quantity": 70,
        "reorder_level": 18,
        "supplier": "LoomCraft Apparel",
    },
    {
        "sku": "UC-ACC-001",
        "name": "UrbanCart Ribbed Merino Beanie",
        "category": "Accessories",
        "size": "One Size",
        "color": "Royal Purple",
        "price": 28.00,
        "cost_price": 9.00,
        "stock_quantity": 140,
        "reorder_level": 30,
        "supplier": "MetroKnit Studio",
    },
    {
        "sku": "UC-ACC-002",
        "name": "UrbanCart Canvas Crossbody Tote",
        "category": "Accessories",
        "size": "One Size",
        "color": "Natural Ecru",
        "price": 46.00,
        "cost_price": 16.00,
        "stock_quantity": 6,
        "reorder_level": 15,
        "supplier": "MetroKnit Studio",
    },
    {
        "sku": "UC-KNT-001",
        "name": "UrbanCart Waffle Knit Crewneck Sweater",
        "category": "Knitwear",
        "size": "L",
        "color": "Navy",
        "price": 92.00,
        "cost_price": 36.00,
        "stock_quantity": 41,
        "reorder_level": 12,
        "supplier": "MetroKnit Studio",
    },
    {
        "sku": "UC-SHR-002",
        "name": "UrbanCart Linen Resort Camp Shirt",
        "category": "Shirts",
        "size": "L",
        "color": "Ivory",
        "price": 72.00,
        "cost_price": 26.00,
        "stock_quantity": 36,
        "reorder_level": 14,
        "supplier": "LoomCraft Apparel",
    },
]


SAMPLE_SALES_SPEC = [
    ("ORD-1001", "UC-TEE-001", 6, "Direct Web", 28),
    ("ORD-1002", "UC-HDY-001", 3, "Mobile App", 26),
    ("ORD-1003", "UC-DNM-001", 2, "Direct Web", 24),
    ("ORD-1004", "UC-ACC-001", 8, "Retail Store", 22),
    ("ORD-1005", "UC-OUT-001", 2, "Direct Web", 20),
    ("ORD-1006", "UC-TEE-002", 5, "Marketplace", 18),
    ("ORD-1007", "UC-BTM-001", 4, "Direct Web", 16),
    ("ORD-1008", "UC-SHR-001", 3, "Mobile App", 14),
    ("ORD-1009", "UC-HDY-002", 4, "Direct Web", 12),
    ("ORD-1010", "UC-KNT-001", 3, "Retail Store", 10),
    ("ORD-1011", "UC-TEE-001", 9, "Mobile App", 8),
    ("ORD-1012", "UC-DNM-002", 3, "Direct Web", 6),
    ("ORD-1013", "UC-BTM-002", 5, "Marketplace", 4),
    ("ORD-1014", "UC-HDY-001", 4, "Direct Web", 2),
    ("ORD-1015", "UC-ACC-002", 6, "Mobile App", 1),
    ("ORD-1016", "UC-SHR-002", 5, "Direct Web", 1),
    ("ORD-1017", "UC-TEE-002", 7, "Retail Store", 3),
    ("ORD-1018", "UC-DNM-001", 3, "Marketplace", 5),
    ("ORD-1019", "UC-OUT-001", 2, "Mobile App", 7),
    ("ORD-1020", "UC-BTM-001", 6, "Direct Web", 9),
]


def init_db() -> dict[str, int]:
    """Create database tables and seed initial UrbanCart data if missing."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    counts = {"products_added": 0, "sales_added": 0, "users_added": 0, "keys_added": 0}

    try:
        # 1. Seed Products
        existing_skus = {row[0] for row in db.query(Product.sku).all()}
        for item in SAMPLE_PRODUCTS:
            if item["sku"] not in existing_skus:
                status = compute_product_status(
                    item["stock_quantity"], item["reorder_level"]
                )
                db.add(Product(**item, status=status))
                counts["products_added"] += 1
        db.commit()

        # 2. Seed Sales
        products_by_sku = {p.sku: p for p in db.query(Product).all()}
        existing_orders = {row[0] for row in db.query(Sale.order_id).all()}
        now = datetime.now(timezone.utc)

        for order_id, sku, qty, channel, days_ago in SAMPLE_SALES_SPEC:
            if order_id not in existing_orders and sku in products_by_sku:
                product = products_by_sku[sku]
                db.add(
                    Sale(
                        order_id=order_id,
                        product_id=product.id,
                        sku=sku,
                        quantity=qty,
                        unit_price=product.price,
                        total_amount=round(product.price * qty, 2),
                        channel=channel,
                        sale_date=now - timedelta(days=days_ago),
                    )
                )
                counts["sales_added"] += 1
        db.commit()

        # 3. Seed Human Users (Admin & Manager)
        demo_users = [
            {
                "username": "admin",
                "email": "admin@urbancart.io",
                "full_name": "Alex Morgan (Admin)",
                "password": settings.SEED_ADMIN_PASSWORD,
                "role": "admin",
            },
            {
                "username": "manager",
                "email": "manager@urbancart.io",
                "full_name": "Jordan Lee (Inventory Manager)",
                "password": settings.SEED_MANAGER_PASSWORD,
                "role": "manager",
            },
        ]
        existing_usernames = {row[0] for row in db.query(User.username).all()}
        for u in demo_users:
            if u["username"] not in existing_usernames:
                db.add(
                    User(
                        username=u["username"],
                        email=u["email"],
                        full_name=u["full_name"],
                        hashed_password=hash_password(u["password"]),
                        role=u["role"],
                        is_active=True,
                    )
                )
                counts["users_added"] += 1
        db.commit()

        # 4. Seed Agent API Keys
        demo_keys = [
            {
                "agent_name": "StockPilot Primary Agent",
                "raw_key": settings.SEED_AGENT_API_KEY,
                "role": "agent_admin",
                "permissions": "read:products,write:products,delete:products,read:sales,read:analytics",
            },
            {
                "agent_name": "UrbanCart Readonly Analyst Agent",
                "raw_key": settings.SEED_AGENT_READER_KEY,
                "role": "agent_reader",
                "permissions": "read:products,read:sales,read:analytics",
            },
        ]
        existing_hashes = {row[0] for row in db.query(AgentAPIKey.key_hash).all()}
        for k in demo_keys:
            k_hash = hash_api_key(k["raw_key"])
            if k_hash not in existing_hashes:
                db.add(
                    AgentAPIKey(
                        agent_name=k["agent_name"],
                        key_prefix=k["raw_key"][:12] + "...",
                        key_hash=k_hash,
                        role=k["role"],
                        permissions=k["permissions"],
                        is_active=True,
                    )
                )
                counts["keys_added"] += 1
        db.commit()

        # 5. Initial Activity Log entry
        if db.query(ActivityLog).count() == 0:
            db.add(
                ActivityLog(
                    actor_type="human",
                    actor_name="system_seed",
                    action="database_initialized",
                    target="UrbanCart Catalog",
                    details=f"Seeded {len(SAMPLE_PRODUCTS)} products and {len(SAMPLE_SALES_SPEC)} sales orders.",
                )
            )
            db.commit()

    finally:
        db.close()

    return counts


def verify_db() -> None:
    """Print database table list and row counts for verification."""
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    print(f"Database URL: {settings.DATABASE_URL}")
    print(f"Tables found ({len(tables)}): {', '.join(tables)}")

    db = SessionLocal()
    try:
        product_count = db.query(Product).count()
        sale_count = db.query(Sale).count()
        user_count = db.query(User).count()
        key_count = db.query(AgentAPIKey).count()
        print(f"Products: {product_count} | Sales: {sale_count} | Users: {user_count} | AgentKeys: {key_count}")
        print("\nSample Products:")
        for p in db.query(Product).order_by(Product.id).limit(5).all():
            print(
                f"  [{p.sku}] {p.name} ({p.category}) | ${p.price:.2f} | Stock: {p.stock_quantity} | Status: {p.status}"
            )
    finally:
        db.close()


if __name__ == "__main__":
    result = init_db()
    print("Database initialization complete:", result)
    verify_db()
