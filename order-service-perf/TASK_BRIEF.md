# Engineering Investigation: Order Search Latency

## Context
The Order Service exposes an HTTP API backed by PostgreSQL. Support engineers report that `GET /orders` has degraded significantly as historical order volume reached ~150,000 orders (~450,000 line items), while `POST /orders` remains fast.

## Objectives
1. **Investigate** why `GET /orders` is slow on the seeded dataset using database inspection tools (DataGrip / pgAdmin) and application profiling.
2. **Design and implement two distinct candidate repairs** that preserve the exact API response contract and return real-time, uncached data.
3. **Measure both candidates** using `benchmark.py` under identical conditions and compare their read vs. write tradeoffs.
4. **Recommend one repair** based on your measurements.

## Performance Targets & Constraints
- **Search (`GET /orders`) p95 latency target:** **≤ 35 ms** (provisional; calibrate on the recording machine).
- **Order Creation (`POST /orders`) p95 latency budget:** Must not exceed **15 ms** (and no more than **+35% increase** over baseline write p95).
- **Correctness:** All existing tests in `test_app.py` must pass without modifying assertions.
- **No Caching:** Results must reflect committed database state immediately on subsequent reads.

## Investigation Queries for DataGrip / pgAdmin
Run `EXPLAIN (ANALYZE, BUFFERS)` on the primary search patterns:

```sql
-- Query 1: Filtered status + email substring + deterministic pagination
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, customer_email, status, total_cents, created_at
FROM orders
WHERE status = 'shipped'
  AND customer_email ILIKE '%@example.org%'
ORDER BY created_at DESC, id DESC
LIMIT 25 OFFSET 0;

-- Query 2: Line item lookup executed per returned order
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, order_id, sku, quantity, unit_price_cents
FROM order_items
WHERE order_id = 149500;

```
