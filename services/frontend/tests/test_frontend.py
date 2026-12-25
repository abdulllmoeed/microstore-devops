"""Unit tests for the frontend. Both APIs are replaced by a fake."""
import json

import pytest
import requests

import app as frontend_app

PRODUCT = {"id": 1, "name": "Keyboard", "description": "Mechanical", "price": 49.99, "stock": 2}


@pytest.fixture
def api(monkeypatch):
    answers = {("GET", "/products"): (200, [PRODUCT]), ("GET", "/orders"): (200, [])}

    def fake(method, url, **_):
        answer = answers.get((method, "/" + url.rsplit("/", 1)[1]))
        if answer is None:
            raise requests.ConnectionError("down")
        response = requests.Response()
        response.status_code = answer[0]
        response._content = json.dumps(answer[1]).encode()
        return response

    monkeypatch.setattr(frontend_app.requests, "request", fake)
    return answers


@pytest.fixture
def client(api):
    return frontend_app.app.test_client()


FORM = {"product_id": "1", "quantity": "1", "customer": "Ayesha"}


def test_catalogue_shows_products(client):
    page = client.get("/").get_data(as_text=True)
    assert "Keyboard" in page and "49.99" in page


def test_catalogue_when_product_service_is_down(client, api):
    del api[("GET", "/products")]
    response = client.get("/")
    assert response.status_code == 503
    assert "catalogue is unavailable" in response.get_data(as_text=True)


def test_order_redirects_to_order_list(client, api):
    api[("POST", "/orders")] = (201, {"id": 7})
    response = client.post("/order", data=FORM)
    assert response.status_code == 303
    assert response.headers["Location"] == "/orders?placed=7"


@pytest.mark.parametrize("status", [400, 409, 503])
def test_refused_order_shows_the_reason(client, api, status):
    api[("POST", "/orders")] = (status, {"error": "Only 2 left in stock"})
    response = client.post("/order", data=FORM)
    assert response.status_code == status
    assert "Only 2 left in stock" in response.get_data(as_text=True)


def test_order_when_order_service_is_down(client):
    response = client.post("/order", data=FORM)
    assert response.status_code == 503
    assert "could not be placed" in response.get_data(as_text=True)


def test_text_quantity_is_refused(client):
    assert client.post("/order", data={**FORM, "quantity": "two"}).status_code == 400


def test_customer_name_is_escaped(client, api):
    api[("GET", "/orders")] = (200, [{
        "id": 1, "customer": "<script>alert(1)</script>", "product_name": "Keyboard",
        "quantity": 1, "total": 49.99, "created_at": "2026-12-25T10:00:00"}])
    page = client.get("/orders").get_data(as_text=True)
    assert "<script>alert(1)" not in page
    assert "&lt;script&gt;" in page


def test_health(client):
    assert client.get("/health").get_json()["service"] == "frontend"


@pytest.mark.parametrize("stock, shown", [(0, False), (1, True), (5, True), (6, False)])
def test_low_stock_label(client, api, stock, shown):
    api[("GET", "/products")] = (200, [{**PRODUCT, "stock": stock}])
    assert ("Almost gone" in client.get("/").get_data(as_text=True)) is shown
