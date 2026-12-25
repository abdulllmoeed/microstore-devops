"""Unit tests for order-service. product-service is replaced by a fake."""
import pytest
import requests

import app as order_app


class FakeProducts:
    """Stands in for product-service and records every call."""

    def __init__(self):
        self.status = 200
        self.down = False
        self.calls = []

    def post(self, url, json=None, **_):
        if self.down:
            raise requests.ConnectionError("product-service is down")
        self.calls.append((url.rsplit("/", 1)[1], json["quantity"]))
        response = requests.Response()
        response.status_code = self.status
        response._content = (b'{"id": 1, "name": "Keyboard", "price": 49.99, "stock": 7}'
                             if self.status == 200 else b'{"error": "refused"}')
        return response


@pytest.fixture
def products(monkeypatch):
    fake = FakeProducts()
    monkeypatch.setattr(order_app.requests, "post", fake.post)
    return fake


@pytest.fixture
def client(products):
    order_app.init_db()
    with order_app.pool().connection() as conn:
        conn.execute("TRUNCATE orders RESTART IDENTITY")
    return order_app.app.test_client()


ORDER = {"product_id": 1, "quantity": 3, "customer": "Ayesha"}


def test_order_is_stored_with_total(client, products):
    response = client.post("/orders", json=ORDER)
    assert response.status_code == 201
    assert response.get_json()["total"] == 149.97
    assert products.calls == [("reserve", 3)]
    stored = client.get("/orders").get_json()
    assert [(o["customer"], o["product_name"], o["quantity"]) for o in stored] == [
        ("Ayesha", "Keyboard", 3)]


@pytest.mark.parametrize("change", [
    {"quantity": 0}, {"quantity": -1}, {"quantity": "x"}, {"quantity": None},
    {"product_id": "1"}, {"customer": ""}, {"customer": "   "}, {"customer": "a" * 101},
    {"customer": 5}])
def test_invalid_order_is_400_and_never_reserves(client, products, change):
    assert client.post("/orders", json={**ORDER, **change}).status_code == 400
    assert products.calls == []
    assert client.get("/orders").get_json() == []


@pytest.mark.parametrize("status", [404, 409])
def test_refusal_from_product_service_is_passed_on(client, products, status):
    products.status = status
    assert client.post("/orders", json=ORDER).status_code == status
    assert client.get("/orders").get_json() == []


def test_product_service_down_is_503(client, products):
    products.down = True
    assert client.post("/orders", json=ORDER).status_code == 503
    assert client.get("/orders").get_json() == []


def test_stock_is_returned_when_saving_fails(client, products, monkeypatch):
    def fail(*_):
        raise order_app.psycopg.OperationalError("database went away")

    monkeypatch.setattr(order_app, "save_order", fail)
    assert client.post("/orders", json=ORDER).status_code == 503
    assert products.calls == [("reserve", 3), ("release", 3)]


def test_health_and_ready(client):
    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 200
