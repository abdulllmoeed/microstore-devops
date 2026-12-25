"""Unit tests for product-service. They need a PostgreSQL in DATABASE_URL."""
from concurrent.futures import ThreadPoolExecutor

import pytest

import app as product_app


@pytest.fixture
def client():
    product_app.init_db()
    with product_app.pool().connection() as conn:
        conn.execute("TRUNCATE products RESTART IDENTITY")
        conn.execute(
            "INSERT INTO products (name, description, price, stock) VALUES "
            "('Keyboard', 'Mechanical', 49.99, 10), ('Mouse', 'Wireless', 19.50, 1)"
        )
    return product_app.app.test_client()


def stock(client, product_id):
    return client.get(f"/products/{product_id}").get_json()["stock"]


def test_lists_all_products(client):
    body = client.get("/products").get_json()
    assert [p["name"] for p in body] == ["Keyboard", "Mouse"]
    assert body[0]["price"] == 49.99


def test_unknown_product_is_404(client):
    assert client.get("/products/999").status_code == 404


def test_reserve_reduces_stock(client):
    response = client.post("/products/1/reserve", json={"quantity": 3})
    assert response.status_code == 200
    assert response.get_json()["stock"] == 7
    assert stock(client, 1) == 7


def test_release_returns_stock(client):
    client.post("/products/1/reserve", json={"quantity": 3})
    assert client.post("/products/1/release", json={"quantity": 3}).status_code == 200
    assert stock(client, 1) == 10


def test_reserve_more_than_stock_is_409(client):
    assert client.post("/products/2/reserve", json={"quantity": 2}).status_code == 409
    assert stock(client, 2) == 1


def test_reserve_unknown_product_is_404(client):
    assert client.post("/products/999/reserve", json={"quantity": 1}).status_code == 404


@pytest.mark.parametrize("body", [{"quantity": 0}, {"quantity": -5}, {"quantity": "two"},
                                  {"quantity": True}, {"quantity": 10**12}, {}, []])
def test_bad_quantity_is_400_and_changes_nothing(client, body):
    assert client.post("/products/1/reserve", json=body).status_code == 400
    assert stock(client, 1) == 10


def test_last_item_is_sold_once(client):
    def buy(_):
        return product_app.app.test_client().post(
            "/products/2/reserve", json={"quantity": 1}).status_code

    with ThreadPoolExecutor(8) as executor:
        codes = list(executor.map(buy, range(8)))
    assert codes.count(200) == 1
    assert codes.count(409) == 7
    assert stock(client, 2) == 0


def test_health_ready_and_metrics(client):
    assert client.get("/health").get_json()["status"] == "ok"
    assert client.get("/ready").status_code == 200
    client.get("/products")
    metrics = client.get("/metrics").get_data(as_text=True)
    assert 'http_requests_total{endpoint="/products"' in metrics
    assert "http_request_duration_seconds_bucket" in metrics
