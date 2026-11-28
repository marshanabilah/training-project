import pytest
from fastapi.testclient import TestClient
from app import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_create_and_retrieve_order_immediately(client):
    unique_email = "smoke.test.unique999@example.org"
    payload = {
        "customer_email": unique_email,
        "status": "paid",
        "items": [
            {"sku": "SKU-0001", "quantity": 2, "unit_price_cents": 1500},
            {"sku": "SKU-0002", "quantity": 1, "unit_price_cents": 500},
        ],
    }
    create_res = client.post("/orders", json=payload)
    assert create_res.status_code == 201
    created = create_res.json()
    assert created["total_cents"] == 3500
    assert created["item_count"] == 3
    assert len(created["items"]) == 2

    search_res = client.get("/orders", params={"email_contains": unique_email})
    assert search_res.status_code == 200
    body = search_res.json()
    assert body["returned"] >= 1
    assert body["results"][0]["id"] == created["id"]
    assert body["results"][0]["item_count"] == 3


def test_filters_and_stable_ordering(client):
    res = client.get(
        "/orders",
        params={
            "status": "shipped",
            "email_contains": "@example.org",
            "min_total_cents": 3000,
            "limit": 20,
            "offset": 0,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["limit"] == 20
    assert data["returned"] == len(data["results"])

    prev_key = None
    for order in data["results"]:
        assert order["status"] == "shipped"
        assert "@example.org" in order["customer_email"].lower()
        assert order["total_cents"] >= 3000
        assert order["item_count"] == sum(i["quantity"] for i in order["items"])

        sort_key = (order["created_at"], order["id"])
        if prev_key is not None:
            assert prev_key > sort_key, "Results must be strictly ordered by created_at DESC, id DESC"
        prev_key = sort_key


def test_pagination_offset_continuity(client):
    page1 = client.get("/orders", params={"status": "paid", "limit": 5, "offset": 0}).json()["results"]
    page2 = client.get("/orders", params={"status": "paid", "limit": 5, "offset": 5}).json()["results"]

    ids_1 = {o["id"] for o in page1}
    ids_2 = {o["id"] for o in page2}
    assert ids_1.isdisjoint(ids_2)
    assert (page1[-1]["created_at"], page1[-1]["id"]) > (page2[0]["created_at"], page2[0]["id"])

