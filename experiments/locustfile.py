"""Shoppers: mostly browsing, sometimes ordering. About one request per second each."""
import random

from locust import HttpUser, between, task


class Shopper(HttpUser):
    wait_time = between(0.5, 1.5)

    @task(8)
    def browse(self):
        self.client.get("/", name="Browse products")

    @task(1)
    def view_orders(self):
        self.client.get("/orders", name="View orders")

    @task(1)
    def order(self):
        self.client.post("/order", name="Place order", data={
            "product_id": random.randint(1, 5), "quantity": 1, "customer": "Load test"})
