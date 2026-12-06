"""
Populates PostgreSQL with skewed synthetic e-commerce data for QueryLens benchmarking.

Usage:
    python db/seed.py          # Full dataset (~1.05M total rows)
    python db/seed.py --quick  # Compact dataset (~210k total rows, ~2 seconds)
"""

import argparse
import asyncio
import os
import random
from datetime import datetime, timedelta
from decimal import Decimal

import asyncpg

DEFAULT_DSN = os.getenv(
    "DATABASE_URL",
    "postgresql://querylens:querylens_dev@localhost:5432/ecommerce_bench",
)


async def seed_database(dsn: str, quick: bool = False) -> None:
    scale = 0.2 if quick else 1.0
    num_customers = int(50_000 * scale)
    num_products = int(2_000 * scale)
    num_orders = int(250_000 * scale)
    num_items = int(750_000 * scale)

    print(f"Connecting to {dsn} ...")
    conn = await asyncpg.connect(dsn)

    try:
        existing_orders = await conn.fetchval("SELECT COUNT(*) FROM orders;")
        if existing_orders and existing_orders > 0:
            print(f"Database already has {existing_orders:,} orders. Truncating for clean seed...")
            await conn.execute(
                "TRUNCATE order_items, orders, products, customers RESTART IDENTITY CASCADE;"
            )

        rng = random.Random(42)
        base_time = datetime(2024, 1, 1, 0, 0, 0)

        # 1. Seed Customers
        print(f"Seeding {num_customers:,} customers...")
        tiers = ["free", "pro", "enterprise"]
        tier_weights = [0.70, 0.25, 0.05]
        countries = ["IN", "US", "DE", "GB", "SG", "JP", "CA", "AU"]

        customer_records = [
            (
                f"user_{i}@example.com",
                rng.choices(tiers, weights=tier_weights, k=1)[0],
                rng.choice(countries),
                base_time + timedelta(minutes=rng.randint(0, 1_000_000)),
            )
            for i in range(1, num_customers + 1)
        ]
        await conn.copy_records_to_table(
            "customers",
            records=customer_records,
            columns=["email", "tier", "country_code", "created_at"],
        )

        # 2. Seed Products
        print(f"Seeding {num_products:,} products...")
        categories = ["Electronics", "Books", "Home", "Fitness", "Apparel", "Hardware"]
        product_prices = []
        product_records = []
        for i in range(1, num_products + 1):
            price = Decimal(f"{rng.randint(5, 800)}.{rng.randint(0, 99):02d}")
            product_prices.append(price)
            product_records.append(
                (
                    f"SKU-{i:06d}",
                    rng.choice(categories),
                    price,
                )
            )
        await conn.copy_records_to_table(
            "products",
            records=product_records,
            columns=["sku", "category", "price"],
        )

        # 3. Seed Orders (skewed status distribution: 75% delivered, 5% cancelled)
        print(f"Seeding {num_orders:,} orders...")
        statuses = ["delivered", "shipped", "pending", "cancelled"]
        status_weights = [0.75, 0.12, 0.08, 0.05]
        batch_size = 50_000
        for start in range(0, num_orders, batch_size):
            end = min(start + batch_size, num_orders)
            order_batch = [
                (
                    rng.randint(1, num_customers),
                    rng.choices(statuses, weights=status_weights, k=1)[0],
                    Decimal(f"{rng.randint(15, 2500)}.{rng.randint(0, 99):02d}"),
                    base_time + timedelta(seconds=rng.randint(0, 63_072_000)),
                )
                for _ in range(start, end)
            ]
            await conn.copy_records_to_table(
                "orders",
                records=order_batch,
                columns=["customer_id", "status", "total_amount", "created_at"],
            )

        # 4. Seed Order Items
        print(f"Seeding {num_items:,} order_items...")
        for start in range(0, num_items, batch_size):
            end = min(start + batch_size, num_items)
            item_batch = []
            for _ in range(start, end):
                prod_id = rng.randint(1, num_products)
                item_batch.append(
                    (
                        rng.randint(1, num_orders),
                        prod_id,
                        rng.randint(1, 5),
                        product_prices[prod_id - 1],
                    )
                )
            await conn.copy_records_to_table(
                "order_items",
                records=item_batch,
                columns=["order_id", "product_id", "quantity", "unit_price"],
            )

        print("Running ANALYZE so PostgreSQL planner statistics are up to date...")
        await conn.execute("ANALYZE;")
        print("Database seed complete!")

    finally:
        await conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed QueryLens PostgreSQL database.")
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Seed a 20%% scaled dataset for fast setup.",
    )
    parser.add_argument("--dsn", default=DEFAULT_DSN, help="PostgreSQL connection DSN")
    args = parser.parse_args()
    asyncio.run(seed_database(args.dsn, quick=args.quick))
