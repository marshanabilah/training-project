import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://app:app@localhost:5432/orders_db")
pool: Optional[ConnectionPool] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global pool
    pool = ConnectionPool(DATABASE_URL, min_size=2, max_size=10, open=True)
    yield
    pool.close()


app = FastAPI(title="Order Service", lifespan=lifespan)


# --- Pydantic Contracts ---

class OrderItemIn(BaseModel):
    sku: str = Field(..., min_length=1)
    quantity: int = Field(..., gt=0)
    unit_price_cents: int = Field(..., ge=0)


class OrderCreateIn(BaseModel):
    customer_email: str = Field(..., min_length=3)
    status: str = Field(default="pending", pattern="^(pending|paid|shipped|cancelled)$")
    items: List[OrderItemIn] = Field(..., min_length=1)


class OrderItemOut(BaseModel):
    id: int
    sku: str
    quantity: int
    unit_price_cents: int


class OrderOut(BaseModel):
    id: int
    customer_email: str
    status: str
    total_cents: int
    item_count: int
    created_at: datetime
    items: List[OrderItemOut]


class OrderSearchResponse(BaseModel):
    limit: int
    offset: int
    returned: int
    results: List[OrderOut]


# --- Endpoints ---

@app.post("/orders", response_model=OrderOut, status_code=201)
def create_order(payload: OrderCreateIn):
    total_cents = sum(item.quantity * item.unit_price_cents for item in payload.items)

    with pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                INSERT INTO orders (customer_email, status, total_cents)
                VALUES (%s, %s, %s)
                RETURNING id, customer_email, status, total_cents, created_at
                """,
                (payload.customer_email, payload.status, total_cents),
            )
            order_row = cur.fetchone()
            order_id = order_row["id"]

            created_items = []
            for item in payload.items:
                cur.execute(
                    """
                    INSERT INTO order_items (order_id, sku, quantity, unit_price_cents)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id, sku, quantity, unit_price_cents
                    """,
                    (order_id, item.sku, item.quantity, item.unit_price_cents),
                )
                created_items.append(cur.fetchone())

        conn.commit()

    return OrderOut(
        id=order_row["id"],
        customer_email=order_row["customer_email"],
        status=order_row["status"],
        total_cents=order_row["total_cents"],
        item_count=sum(i["quantity"] for i in created_items),
        created_at=order_row["created_at"],
        items=[OrderItemOut(**i) for i in created_items],
    )


@app.get("/orders", response_model=OrderSearchResponse)
def search_orders(
    status: Optional[str] = Query(default=None, pattern="^(pending|paid|shipped|cancelled)$"),
    email_contains: Optional[str] = Query(default=None, min_length=1),
    min_total_cents: Optional[int] = Query(default=None, ge=0),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    conditions = []
    params = []

    if status is not None:
        conditions.append("status = %s")
        params.append(status)

    if email_contains is not None:
        conditions.append("customer_email ILIKE %s")
        params.append(f"%{email_contains}%")

    if min_total_cents is not None:
        conditions.append("total_cents >= %s")
        params.append(min_total_cents)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    query = f"""
        SELECT id, customer_email, status, total_cents, created_at
        FROM orders
        {where_clause}
        ORDER BY created_at DESC, id DESC
        LIMIT %s OFFSET %s
    """
    params.extend([limit, offset])

    results: List[OrderOut] = []

    with pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(query, params)
            order_rows = cur.fetchall()

            for row in order_rows:
                cur.execute(
                    """
                    SELECT id, sku, quantity, unit_price_cents
                    FROM order_items
                    WHERE order_id = %s
                    ORDER BY id ASC
                    """,
                    (row["id"],),
                )
                item_rows = cur.fetchall()
                results.append(
                    OrderOut(
                        id=row["id"],
                        customer_email=row["customer_email"],
                        status=row["status"],
                        total_cents=row["total_cents"],
                        item_count=sum(i["quantity"] for i in item_rows),
                        created_at=row["created_at"],
                        items=[OrderItemOut(**i) for i in item_rows],
                    )
                )

    return OrderSearchResponse(
        limit=limit,
        offset=offset,
        returned=len(results),
        results=results,
    )

