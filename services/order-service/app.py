"""order-service: takes orders and reserves the stock in product-service."""
import os

import psycopg
import requests
from flask import Flask, jsonify, request

import observability
from database import ping, pool

PRODUCT_SERVICE_URL = os.getenv("PRODUCT_SERVICE_URL", "http://product-service:5001")
TIMEOUT = 5

app = Flask(__name__)
observability.install(app, "order-service", ready=ping)


def init_db():
    with pool().connection() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(2)")
        conn.execute("""CREATE TABLE IF NOT EXISTS orders (
            id SERIAL PRIMARY KEY, product_id INTEGER NOT NULL, product_name TEXT NOT NULL,
            quantity INTEGER NOT NULL, total NUMERIC(12, 2) NOT NULL, customer TEXT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now())""")


def as_json(row):
    return {**row, "total": float(row["total"]), "created_at": row["created_at"].isoformat()}


def change_stock(action, product_id, quantity):
    # A new connection per call lets Kubernetes spread calls over every replica.
    return requests.post(f"{PRODUCT_SERVICE_URL}/products/{product_id}/{action}",
                         json={"quantity": quantity}, headers={"Connection": "close"},
                         timeout=TIMEOUT)


def save_order(product, quantity, customer):
    total = round(product["price"] * quantity, 2)
    with pool().connection() as conn:
        return conn.execute(
            "INSERT INTO orders (product_id, product_name, quantity, total, customer) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING *",
            (product["id"], product["name"], quantity, total, customer)).fetchone()


def problem_with(order):
    if not isinstance(order, dict):
        return "Expected a JSON object"
    if type(order.get("product_id")) is not int:
        return "Choose a product"
    if type(order.get("quantity")) is not int or order["quantity"] < 1:
        return "Quantity must be a whole number of at least 1"
    customer = order.get("customer")
    if not isinstance(customer, str) or not 1 <= len(customer.strip()) <= 100:
        return "Enter a name of up to 100 characters"
    return None


@app.get("/orders")
def list_orders():
    with pool().connection() as conn:
        rows = conn.execute("SELECT * FROM orders ORDER BY id DESC LIMIT 20").fetchall()
    return jsonify([as_json(row) for row in rows])


@app.post("/orders")
def create_order():
    order = request.get_json(silent=True)
    problem = problem_with(order)
    if problem:
        return jsonify(error=problem), 400
    product_id, quantity = order["product_id"], order["quantity"]

    try:
        reserved = change_stock("reserve", product_id, quantity)
    except requests.RequestException:
        return jsonify(error="Products are unavailable, please try again"), 503
    if reserved.status_code in (400, 404, 409):
        return jsonify(reserved.json()), reserved.status_code
    if reserved.status_code != 200:
        return jsonify(error="Products are unavailable, please try again"), 503

    try:
        row = save_order(reserved.json(), quantity, order["customer"].strip())
    except psycopg.Error:
        app.logger.exception("order not saved, returning the stock")
        try:
            change_stock("release", product_id, quantity).raise_for_status()
        except requests.RequestException:
            app.logger.exception("stock not returned: product %s, %s", product_id, quantity)
        return jsonify(error="The order could not be saved, please try again"), 503
    return jsonify(as_json(row)), 201
