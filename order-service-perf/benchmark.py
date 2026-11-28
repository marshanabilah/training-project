import statistics
import time
import httpx

BASE_URL = "http://127.0.0.1:8000"

SEARCH_WORKLOAD = [
    {"status": "shipped", "email_contains": "@example.org", "limit": 25, "offset": 0},
    {"status": "paid", "min_total_cents": 4500, "limit": 25, "offset": 0},
    {"email_contains": "customer104", "limit": 25, "offset": 0},
    {"status": "shipped", "email_contains": "acme.io", "min_total_cents": 3000, "limit": 25, "offset": 50},
    {"status": "cancelled", "limit": 25, "offset": 0},
]

WRITE_PAYLOAD = {
    "customer_email": "bench.buyer@example.com",
    "status": "pending",
    "items": [
        {"sku": "SKU-0010", "quantity": 2, "unit_price_cents": 1999},
        {"sku": "SKU-0042", "quantity": 1, "unit_price_cents": 4999},
    ],
}


def percentile(samples: list[float], pct: float) -> float:
    ordered = sorted(samples)
    idx = min(len(ordered) - 1, int(round((pct / 100.0) * len(ordered) - 0.5)))
    return ordered[idx]


def run_benchmark(read_requests: int = 80, write_requests: int = 80) -> None:
    print("=== Order Service Benchmark ===")
    print(f"Workload: {read_requests} mixed GET /orders requests + {write_requests} POST /orders requests")
    print("Warming up connection pool (10 reads, 10 writes)...")

    with httpx.Client(base_url=BASE_URL, timeout=15.0) as client:
        for i in range(10):
            r = client.get("/orders", params=SEARCH_WORKLOAD[i % len(SEARCH_WORKLOAD)])
            r.raise_for_status()
            w = client.post("/orders", json=WRITE_PAYLOAD)
            w.raise_for_status()

        read_latencies_ms = []
        for i in range(read_requests):
            params = SEARCH_WORKLOAD[i % len(SEARCH_WORKLOAD)]
            t0 = time.perf_counter()
            resp = client.get("/orders", params=params)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            resp.raise_for_status()
            read_latencies_ms.append(elapsed_ms)

        write_latencies_ms = []
        for _ in range(write_requests):
            t0 = time.perf_counter()
            resp = client.post("/orders", json=WRITE_PAYLOAD)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            resp.raise_for_status()
            write_latencies_ms.append(elapsed_ms)

    print("\n--- Results ---")
    print(
        f"GET  /orders (n={read_requests}): "
        f"p50={statistics.median(read_latencies_ms):6.2f} ms | "
        f"p95={percentile(read_latencies_ms, 95):6.2f} ms | "
        f"p99={percentile(read_latencies_ms, 99):6.2f} ms"
    )
    print(
        f"POST /orders (n={write_requests}): "
        f"p50={statistics.median(write_latencies_ms):6.2f} ms | "
        f"p95={percentile(write_latencies_ms, 95):6.2f} ms | "
        f"p99={percentile(write_latencies_ms, 99):6.2f} ms"
    )


if __name__ == "__main__":
    run_benchmark()

