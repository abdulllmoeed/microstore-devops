"""product-service: owns the catalogue and the stock."""
from flask import Flask, jsonify, request

import observability
from database import ping, pool

MAX_QUANTITY = 1000
SEED = [
    ("Mechanical Keyboard", "Hot-swappable switches, white backlight", 49.99, 5000),
    ("Wireless Mouse", "Silent clicks, 12-month battery", 19.50, 5000),
    ("USB-C Hub", "HDMI, three USB ports, card reader", 34.00, 5000),
    ("Laptop Stand", "Aluminium, folds flat", 27.25, 5000),
    ("Webcam 1080p", "Autofocus with a privacy cover", 42.00, 5000),
    ("Desk Lamp", "Last one left", 15.75, 1),
]

app = Flask(__name__)
observability.install(app, "product-service", ready=ping)


def init_db():
    with pool().connection() as conn:
        # Replicas start together; the lock lets one of them create and fill the table.
        conn.execute("SELECT pg_advisory_xact_lock(1)")
        conn.execute("""CREATE TABLE IF NOT EXISTS products (
            id SERIAL PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL,
            price NUMERIC(10, 2) NOT NULL, stock INTEGER NOT NULL CHECK (stock >= 0))""")
        if conn.execute("SELECT count(*) AS n FROM products").fetchone()["n"] == 0:
            conn.cursor().executemany(
                "INSERT INTO products (name, description, price, stock) VALUES (%s, %s, %s, %s)",
                SEED)


def as_json(row):
    return {**row, "price": float(row["price"])}


def quantity_from_request():
    body = request.get_json(silent=True)
    quantity = body.get("quantity") if isinstance(body, dict) else None
    # type() rather than isinstance(): True is an int in Python.
    return quantity if type(quantity) is int and 0 < quantity <= MAX_QUANTITY else None


@app.get("/products")
def list_products():
    with pool().connection() as conn:
        rows = conn.execute("SELECT * FROM products ORDER BY id").fetchall()
    return jsonify([as_json(row) for row in rows])


@app.get("/products/<int:product_id>")
def get_product(product_id):
    with pool().connection() as conn:
        row = conn.execute("SELECT * FROM products WHERE id = %s", (product_id,)).fetchone()
    return jsonify(as_json(row)) if row else (jsonify(error="Product not found"), 404)


@app.post("/products/<int:product_id>/reserve")
def reserve(product_id):
    quantity = quantity_from_request()
    if quantity is None:
        return jsonify(error=f"Quantity must be a whole number from 1 to {MAX_QUANTITY}"), 400
    with pool().connection() as conn:
        # Checking and reducing in one statement stops two buyers taking the last item.
        row = conn.execute(
            "UPDATE products SET stock = stock - %s WHERE id = %s AND stock >= %s RETURNING *",
            (quantity, product_id, quantity)).fetchone()
        if row:
            return jsonify(as_json(row))
        left = conn.execute("SELECT stock FROM products WHERE id = %s", (product_id,)).fetchone()
    if left is None:
        return jsonify(error="Product not found"), 404
    return jsonify(error=f"Only {left['stock']} left in stock"), 409


@app.post("/products/<int:product_id>/release")
def release(product_id):
    quantity = quantity_from_request()
    if quantity is None:
        return jsonify(error="Invalid quantity"), 400
    with pool().connection() as conn:
        row = conn.execute("UPDATE products SET stock = stock + %s WHERE id = %s RETURNING *",
                           (quantity, product_id)).fetchone()
    return jsonify(as_json(row)) if row else (jsonify(error="Product not found"), 404)
