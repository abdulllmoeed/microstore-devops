"""frontend: the web pages. It stores nothing and calls the two APIs."""
import os

import requests
from flask import Flask, redirect, render_template, request, url_for

import observability

PRODUCTS = os.getenv("PRODUCT_SERVICE_URL", "http://product-service:5001") + "/products"
ORDERS = os.getenv("ORDER_SERVICE_URL", "http://order-service:5002") + "/orders"
TIMEOUT = 10

app = Flask(__name__)
app.jinja_env.globals["version"] = observability.VERSION
observability.install(app, "frontend")


def call(method, url, **kwargs):
    # A new connection per call lets Kubernetes spread calls over every replica.
    return requests.request(method, url, headers={"Connection": "close"}, timeout=TIMEOUT,
                            **kwargs)


def fetch(url):
    """Return the JSON list at `url`, or None when the service cannot provide it."""
    try:
        response = call("GET", url)
        return response.json() if response.status_code == 200 else None
    except requests.RequestException:
        return None


def catalogue(error=None, status=200):
    products = fetch(PRODUCTS)
    if products is None:
        status = status if error else 503
        error = error or "The catalogue is unavailable right now. Please try again shortly."
    return render_template("index.html", products=products or [], error=error), status


@app.get("/")
def index():
    return catalogue()


@app.post("/order")
def place_order():
    try:
        order = {"product_id": int(request.form.get("product_id", "")),
                 "quantity": int(request.form.get("quantity", "")),
                 "customer": request.form.get("customer", "")}
    except ValueError:
        return catalogue("Quantity must be a whole number of at least 1", 400)
    try:
        response = call("POST", ORDERS, json=order)
        body = response.json()
    except requests.RequestException:
        return catalogue("Your order could not be placed. Please try again shortly.", 503)
    if response.status_code == 201:
        return redirect(url_for("orders", placed=body["id"]), code=303)
    return catalogue(body.get("error", "Your order could not be placed."), response.status_code)


@app.get("/orders")
def orders():
    rows = fetch(ORDERS)
    error = None if rows is not None else "Orders are unavailable right now."
    return (render_template("orders.html", orders=rows or [], error=error,
                            placed=request.args.get("placed", type=int)),
            503 if error else 200)
