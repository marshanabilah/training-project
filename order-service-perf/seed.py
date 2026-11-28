import os
import random
from datetime import datetime, timedelta, timezone
import psycopg

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://app:app@localhost:5432/orders_db")
NUM_ORDERS = int(os.getenv("SEED_ORDERS", "150000"))

STATUSES = ["pending", "paid", "shipped", "cancelled"]
STATUS_WEIGHTS = [0.10, 0.25, 0.55, 0.10]
DOMAINS = ["example.com", "example.org", "acme.io", "globex.net", "retail.co"]
SKUS = [f"SKU-{i:04d}" for i in range(1, 201)]


def seed() -> None:
    rng = random.Random(42)
    base_time = datetime(2026, 1, 1, tzinfo=timezone.utc)

    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE TABLE order_items, orders RESTART IDENTITY CASCADE;")

            print(f"Seeding {NUM_ORDERS:,} orders...")
            orders_meta = []
            with cur.copy(
                "COPY orders (id, customer_email, status, total_cents, created_at) FROM STDIN"
            ) as copy:
                for order_id in range(1, NUM_ORDERS + 1):
                    user_num = rng.randint(1, 45000)
                    domain = rng.choice(DOMAINS)
                    email = f"customer{user_num}@{domain}"
                    status = rng.choices(STATUSES, weights=STATUS_WEIGHTS, k=1)[0]
                    created_at = base_time + timedelta(seconds=order_id * 18)
                    # Placeholder total updated after items are generated
                    item_count = rng.randint(1, 5)
                    total_cents = item_count * 1500
                    orders_meta.append((order_id, item_count))
                    copy.write_row((order_id, email, status, total_cents, created_at))

            print("Seeding order_items...")
            item_id = 1
            with cur.copy(
                "COPY order_items (id, order_id, sku, quantity, unit_price_cents) FROM STDIN"
            ) as copy:
                for order_id, item_count in orders_meta:
                    for _ in range(item_count):
                        sku = rng.choice(SKUS)
                        qty = rng.randint(1, 4)
                        price = rng.choice([999, 1499, 2499, 4999, 7500])
                        copy.write_row((item_id, order_id, sku, qty, price))
                        item_id += 1

            # Sync sequences after explicit ID COPY
            cur.execute("SELECT setval('orders_id_seq', (SELECT MAX(id) FROM orders));")
            cur.execute("SELECT setval('order_items_id_seq', (SELECT MAX(id) FROM order_items));")
            cur.execute("ANALYZE orders;")
            cur.execute("ANALYZE order_items;")
        conn.commit()
    print("Seeding complete.")


if __name__ == "__main__":
    seed()

