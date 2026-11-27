"""Locust load test script measuring p50, p95, p99, throughput (RPS), and error rate."""
from __future__ import annotations

import json
import os
import random
import uuid

from locust import HttpUser, between, task

from services.recommendation_api.security import compute_shopify_hmac

SHOPIFY_SECRET = os.getenv("SHOPIFY_HMAC_SECRET", "super-secret-shopify-hmac-key-2026")
CATEGORIES = ["Electronica", "Hogar", "Moda", "Deportes", "Belleza", "Accesorios", "Gaming", "Oficina"]


class ShopifyStoreUser(HttpUser):
    wait_time = between(0.05, 0.25)

    @task(5)
    def request_recommendations(self) -> None:
        payload = {
            "user_idx": random.randint(0, 9999),
            "top_k": 5,
        }
        body = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "X-Shopify-Hmac-Sha256": compute_shopify_hmac(body, SHOPIFY_SECRET),
        }
        with self.client.post("/v1/recommendations", data=body, headers=headers, name="/v1/recommendations", catch_response=True) as resp:
            if resp.status_code == 200:
                resp.success()
            else:
                resp.failure(f"HTTP {resp.status_code}")

    @task(2)
    def send_clickstream_event(self) -> None:
        payload = {
            "event_id": str(uuid.uuid4()),
            "user_idx": random.randint(0, 9999),
            "item_idx": random.randint(0, 1999),
            "category": random.choice(CATEGORIES),
            "event_type": random.choice(["view", "click", "add_to_cart"]),
        }
        body = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "X-Shopify-Hmac-Sha256": compute_shopify_hmac(body, SHOPIFY_SECRET),
        }
        self.client.post("/v1/events", data=body, headers=headers, name="/v1/events")

    @task(1)
    def check_health(self) -> None:
        self.client.get("/healthz", name="/healthz")
