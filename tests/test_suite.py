"""Automated test suite (14 unit, integration, security, interoperability, and resilience tests)."""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ["DISABLE_EXTERNAL_BACKENDS"] = "true"
os.environ["INFERENCE_BACKEND"] = "local_onnx"
os.environ["REQUIRE_AUTH"] = "true"
os.environ["RATE_LIMIT_PER_MINUTE"] = "500"

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from services.recommendation_api.main import app, runtime
from services.recommendation_api.security import SlidingWindowRateLimiter, compute_shopify_hmac, verify_shopify_hmac

client = TestClient(app)
SECRET = runtime.shopify_secret
API_KEY = runtime.api_key


def _signed_headers(payload: dict) -> tuple[bytes, dict[str, str]]:
    body = json.dumps(payload).encode("utf-8")
    sig = compute_shopify_hmac(body, SECRET)
    return body, {"Content-Type": "application/json", "X-Shopify-Hmac-Sha256": sig}


def test_01_healthz_endpoint():
    resp = client.get("/healthz")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["catalog_items"] >= 1000


def test_02_openapi_swagger_documentation_exposed():
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    schema = resp.json()
    assert "/v1/recommendations" in schema["paths"]
    assert "/v1/events" in schema["paths"]
    assert "/v1/webhooks/shopify" in schema["paths"]


def test_03_hmac_signature_helper_valid_and_invalid():
    body = b'{"user_idx":1,"top_k":5}'
    sig = compute_shopify_hmac(body, SECRET)
    assert verify_shopify_hmac(body, sig, SECRET) is True
    assert verify_shopify_hmac(body, "invalid-sig", SECRET) is False
    assert verify_shopify_hmac(body, None, SECRET) is False


def test_04_recommendations_rejects_unauthenticated_request():
    resp = client.post("/v1/recommendations", json={"user_idx": 1, "top_k": 5})
    assert resp.status_code == 401


def test_05_recommendations_with_valid_hmac_and_interpretability():
    body, hdrs = _signed_headers({"user_idx": 10, "top_k": 5})
    resp = client.post("/v1/recommendations", content=body, headers=hdrs)
    assert resp.status_code == 200
    data = resp.json()
    assert data["auth_mode"] == "shopify_hmac"
    assert len(data["recommendations"]) == 5
    first = data["recommendations"][0]
    assert first["stock"] > 0
    assert "interpretability" in first
    assert abs(sum(first["interpretability"]["contributions_pct"].values()) - 100.0) <= 1.0


def test_06_recommendations_with_api_key_and_price_filter():
    resp = client.post(
        "/v1/recommendations",
        json={"user_idx": 25, "top_k": 5, "max_price": 120.0},
        headers={"X-API-Key": API_KEY},
    )
    assert resp.status_code == 200
    for rec in resp.json()["recommendations"]:
        assert rec["price"] <= 120.0
        assert rec["stock"] > 0


def test_07_business_rule_excludes_items():
    resp1 = client.post(
        "/v1/recommendations",
        json={"user_idx": 30, "top_k": 5},
        headers={"X-API-Key": API_KEY},
    )
    first_item = resp1.json()["recommendations"][0]["item_idx"]
    resp2 = client.post(
        "/v1/recommendations",
        json={"user_idx": 30, "top_k": 5, "excluded_items": [first_item]},
        headers={"X-API-Key": API_KEY},
    )
    returned_ids = [r["item_idx"] for r in resp2.json()["recommendations"]]
    assert first_item not in returned_ids


def test_08_clickstream_event_ingestion_and_session_update():
    ev_payload = {
        "event_id": "evt-interoperability-001",
        "user_idx": 77,
        "item_idx": 12,
        "category": "Gaming",
        "event_type": "add_to_cart",
    }
    body, hdrs = _signed_headers(ev_payload)
    resp = client.post("/v1/events", content=body, headers=hdrs)
    assert resp.status_code == 202
    assert resp.json()["event_id"] == "evt-interoperability-001"
    time.sleep(0.15)
    session = runtime.store.get_session(77)
    assert "Gaming" in session["recent_categories"]
    assert 12 in session["cart_items"]


def test_09_event_consumer_deduplicates_repeated_event_id():
    ev = {
        "event_id": "evt-dup-check-999",
        "user_idx": 88,
        "item_idx": 5,
        "category": "Hogar",
        "event_type": "view",
    }
    first = runtime.broker.process_event(ev)
    second = runtime.broker.process_event(ev)
    assert first is True
    assert second is False


def test_10_shopify_webhook_updates_stock_and_rejects_bad_hmac():
    sku = runtime.catalog[0]["sku"]
    orig_stock = runtime.catalog[0]["stock"]
    bad = client.post("/v1/webhooks/shopify", json={"sku": sku, "stock": 0})
    assert bad.status_code == 401

    body, hdrs = _signed_headers({"sku": sku, "stock": 42})
    ok = client.post("/v1/webhooks/shopify", content=body, headers=hdrs)
    assert ok.status_code == 200
    assert ok.json()["stock"] == 42

    # Restore original stock
    body2, hdrs2 = _signed_headers({"sku": sku, "stock": orig_stock})
    client.post("/v1/webhooks/shopify", content=body2, headers=hdrs2)


def test_11_circuit_breaker_opens_and_uses_popular_fallback():
    original_backend = runtime.inference_backend
    original_url = runtime.model_serving_url
    try:
        runtime.inference_backend = "model_serving"
        runtime.model_serving_url = "http://127.0.0.1:59999"  # Unreachable port
        runtime.breaker.failures = 0
        runtime.breaker.state = "CLOSED"

        resp = client.post(
            "/v1/recommendations",
            json={"user_idx": 404, "top_k": 3},
            headers={"X-API-Key": API_KEY},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["fallback_used"] is True
        assert len(data["recommendations"]) == 3
    finally:
        runtime.inference_backend = original_backend
        runtime.model_serving_url = original_url
        runtime.breaker.record_success()


def test_12_rate_limiter_enforces_429_when_exceeded():
    limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60)
    assert limiter.check("client-a")[0] is True
    assert limiter.check("client-a")[0] is True
    allowed, remaining, retry_after = limiter.check("client-a")
    assert allowed is False
    assert remaining == 0
    assert retry_after >= 1


def test_13_model_metrics_accuracy_and_f1_meet_threshold():
    resp = client.get("/v1/model/info")
    assert resp.status_code == 200
    cls_m = resp.json()["classification_metrics"]
    assert cls_m["accuracy"] >= 0.70
    assert cls_m["precision"] >= 0.70
    assert cls_m["recall"] >= 0.70
    assert cls_m["f1_score"] >= 0.70


def test_14_runtime_metrics_and_security_headers():
    resp = client.get("/v1/metrics")
    assert resp.status_code == 200
    assert "X-Correlation-ID" in resp.headers
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    data = resp.json()
    assert "p50" in data["latency_ms"]
    assert "p95" in data["latency_ms"]
    assert "p99" in data["latency_ms"]
