"""recommendation-api microservice: FastAPI REST gateway with Swagger, HMAC/API-Key, rate limiting, cache-aside, circuit breaker, and RabbitMQ ingestion."""
from __future__ import annotations

import json
import logging
import os
import sys
import threading
import time
import uuid
from collections import deque
from pathlib import Path
from typing import Any

import boto3
import httpx
from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from services.messaging.broker import EventBroker, SessionStateStore
from services.model_serving import main as local_model_serving
from services.recommendation_api.security import SlidingWindowRateLimiter, verify_shopify_hmac

DATA_DIR = Path(os.getenv("DATA_DIR", str(ROOT_DIR / "data")))
ARTIFACTS_DIR = Path(os.getenv("ARTIFACTS_DIR", str(ROOT_DIR / "artifacts")))

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("recommendation-api")


def log_json(level: str, event: str, **fields: Any) -> None:
    payload = {"ts": round(time.time(), 3), "level": level, "service": "recommendation-api", "event": event, **fields}
    logger.info(json.dumps(payload, ensure_ascii=False))


class CircuitBreaker:
    """Protects the 200ms SLA by opening on repeated inference errors/timeouts."""

    def __init__(self, failure_threshold: int = 3, recovery_timeout_s: float = 15.0) -> None:
        self.failure_threshold = failure_threshold
        self.recovery_timeout_s = recovery_timeout_s
        self.failures = 0
        self.state = "CLOSED"
        self.opened_at = 0.0
        self._lock = threading.Lock()

    def allow_request(self) -> bool:
        with self._lock:
            if self.state == "CLOSED":
                return True
            if time.time() - self.opened_at >= self.recovery_timeout_s:
                self.state = "HALF_OPEN"
                return True
            return False

    def record_success(self) -> None:
        with self._lock:
            self.failures = 0
            self.state = "CLOSED"

    def record_failure(self) -> None:
        with self._lock:
            self.failures += 1
            if self.failures >= self.failure_threshold or self.state == "HALF_OPEN":
                self.state = "OPEN"
                self.opened_at = time.time()


class RecommendationRequest(BaseModel):
    user_idx: int = Field(..., ge=0, description="Índice del cliente seudonimizado")
    top_k: int = Field(5, ge=1, le=20, description="Número de productos a recomendar")
    max_price: float | None = Field(default=None, gt=0, description="Filtro opcional de precio máximo")
    excluded_items: list[int] = Field(default_factory=list, description="Ítems a excluir (ej. ya comprados)")
    session_categories: list[str] | None = Field(default=None, description="Override opcional de categorías de sesión")


class ClickstreamEvent(BaseModel):
    event_id: str | None = Field(default=None, description="ID único para idempotencia")
    user_idx: int = Field(..., ge=0)
    item_idx: int = Field(..., ge=0)
    category: str = Field(..., min_length=1)
    event_type: str = Field(..., pattern="^(view|click|add_to_cart|purchase)$")


class ShopifyStockWebhook(BaseModel):
    sku: str
    stock: int = Field(..., ge=0)
    price: float | None = Field(default=None, gt=0)


class ApiRuntime:
    def __init__(self) -> None:
        self.shopify_secret = os.getenv("SHOPIFY_HMAC_SECRET", "super-secret-shopify-hmac-key-2026")
        self.api_key = os.getenv("API_KEY", "ep3-enterprise-api-key-2026")
        self.require_auth = os.getenv("REQUIRE_AUTH", "true").lower() == "true"
        self.inference_backend = os.getenv("INFERENCE_BACKEND", "local_onnx")
        self.model_serving_url = os.getenv("MODEL_SERVING_URL", "http://localhost:8081")
        self.sagemaker_endpoint = os.getenv("SAGEMAKER_ENDPOINT_NAME", "ep3-recommender-endpoint")
        self.aws_region = os.getenv("AWS_REGION", "us-east-1")
        self.inference_timeout_s = float(os.getenv("INFERENCE_TIMEOUT_MS", "150")) / 1000.0
        self.rate_limiter = SlidingWindowRateLimiter(max_requests=int(os.getenv("RATE_LIMIT_PER_MINUTE", "600")))
        self.store = SessionStateStore()
        self.broker = EventBroker(self.store)
        self.breaker = CircuitBreaker()

        self.catalog: list[dict[str, Any]] = []
        self.catalog_by_sku: dict[str, dict[str, Any]] = {}
        self.popular_items: list[dict[str, Any]] = []
        self.users: list[dict[str, Any]] = []

        self.latencies_ms: deque[float] = deque(maxlen=2000)
        self.request_timestamps: deque[float] = deque(maxlen=5000)
        self.total_requests = 0
        self.error_requests = 0
        self.fallback_count = 0
        self.cache_hits = 0
        self.cache_misses = 0
        self._sagemaker_client = None
        self._http_client = httpx.Client(timeout=self.inference_timeout_s, trust_env=False)
        self._lock = threading.Lock()
        self.loaded = False

    def load_data(self) -> None:
        catalog_path = DATA_DIR / "catalog.json"
        users_path = DATA_DIR / "users.json"
        if catalog_path.exists():
            with open(catalog_path, "r", encoding="utf-8") as f:
                self.catalog = json.load(f)
            self.catalog_by_sku = {item["sku"]: item for item in self.catalog}
            self.popular_items = sorted(
                [p for p in self.catalog if p["stock"] > 0],
                key=lambda x: x["popularity"],
                reverse=True,
            )
        if users_path.exists():
            with open(users_path, "r", encoding="utf-8") as f:
                self.users = json.load(f)
        if self.inference_backend == "local_onnx" and (ARTIFACTS_DIR / "model.onnx").exists():
            if not local_model_serving.state.loaded:
                local_model_serving.state.load()
        self.loaded = True


runtime = ApiRuntime()

app = FastAPI(
    title="EP3 Enterprise Recommendation API",
    description=(
        "API REST empresarial para integración Shopify con autenticación HMAC-SHA256 / API-Key, "
        "Rate Limiting, Cache-Aside (Redis), Circuit Breaker hacia AWS SageMaker / ONNX Serving, "
        "interpretabilidad de recomendaciones y publicación asíncrona en RabbitMQ."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    runtime.load_data()


@app.middleware("http")
async def security_and_observability_middleware(request: Request, call_next):
    correlation_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
    request.state.correlation_id = correlation_id
    t0 = time.perf_counter()

    # Rate limiting on /v1/* endpoints
    if request.url.path.startswith("/v1/"):
        client_id = request.headers.get("X-API-Key") or (request.client.host if request.client else "unknown")
        allowed, remaining, retry_after = runtime.rate_limiter.check(client_id)
        if not allowed:
            return Response(
                content=json.dumps({"detail": "Rate limit exceeded", "correlation_id": correlation_id}),
                status_code=429,
                media_type="application/json",
                headers={"Retry-After": str(retry_after), "X-RateLimit-Remaining": "0", "X-Correlation-ID": correlation_id},
            )
    else:
        remaining = runtime.rate_limiter.max_requests

    try:
        response = await call_next(request)
    except Exception as exc:
        with runtime._lock:
            runtime.total_requests += 1
            runtime.error_requests += 1
        log_json("ERROR", "unhandled_exception", correlation_id=correlation_id, path=request.url.path, error=str(exc))
        raise

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    if request.url.path.startswith("/v1/"):
        with runtime._lock:
            runtime.total_requests += 1
            runtime.latencies_ms.append(elapsed_ms)
            runtime.request_timestamps.append(time.time())
            if response.status_code >= 500:
                runtime.error_requests += 1

    response.headers["X-Correlation-ID"] = correlation_id
    response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.2f}"
    response.headers["X-RateLimit-Remaining"] = str(remaining)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


def _authorize_request(
    raw_body: bytes,
    x_shopify_hmac_sha256: str | None,
    x_api_key: str | None,
    strict_hmac_only: bool = False,
) -> str:
    if not runtime.require_auth and not strict_hmac_only:
        return "auth_disabled"
    if x_shopify_hmac_sha256 and verify_shopify_hmac(raw_body, x_shopify_hmac_sha256, runtime.shopify_secret):
        return "shopify_hmac"
    if not strict_hmac_only and x_api_key and x_api_key == runtime.api_key:
        return "api_key"
    raise HTTPException(status_code=401, detail="Autenticación inválida: se requiere firma HMAC-SHA256 o X-API-Key válido")


def _fallback_popular(req: RecommendationRequest, user_idx: int) -> dict[str, Any]:
    excluded = set(req.excluded_items)
    recs = []
    for item in runtime.popular_items:
        if item["item_idx"] in excluded or item["stock"] <= 0:
            continue
        if req.max_price is not None and item["price"] > req.max_price:
            continue
        recs.append(
            {
                "item_idx": item["item_idx"],
                "sku": item["sku"],
                "title": item["title"],
                "category": item["category"],
                "price": item["price"],
                "stock": item["stock"],
                "model_probability": round(float(item["popularity"]), 4),
                "score": round(float(item["popularity"]), 4),
                "interpretability": {
                    "contributions_pct": {
                        "afinidad_colaborativa_embedding": 0.0,
                        "contexto_sesion_clickstream": 0.0,
                        "ajuste_presupuesto_precio": 20.0,
                        "popularidad_conversion": 80.0,
                    },
                    "primary_reason": "Respaldo de alta disponibilidad: producto top en conversión y stock.",
                },
            }
        )
        if len(recs) >= req.top_k:
            break
    return {
        "user_idx": user_idx,
        "user_hash": runtime.users[user_idx]["user_hash"] if runtime.users else f"usr_{user_idx}",
        "user_segment": runtime.users[user_idx]["segment"] if runtime.users else "unknown",
        "recommendations": recs,
        "timings_ms": {"ann": 0.0, "onnx": 0.0, "total": 1.0},
    }


def _invoke_inference(payload: dict[str, Any]) -> dict[str, Any]:
    backend = runtime.inference_backend
    if backend == "local_onnx":
        req_obj = local_model_serving.PredictRequest(**payload)
        return local_model_serving.predict(req_obj)

    if backend == "sagemaker":
        if runtime._sagemaker_client is None:
            runtime._sagemaker_client = boto3.client("sagemaker-runtime", region_name=runtime.aws_region)
        resp = runtime._sagemaker_client.invoke_endpoint(
            EndpointName=runtime.sagemaker_endpoint,
            ContentType="application/json",
            Body=json.dumps(payload).encode("utf-8"),
        )
        raw = json.loads(resp["Body"].read().decode("utf-8"))
        # Enrich SageMaker payload with interpretability if needed
        for rec in raw.get("recommendations", []):
            if "interpretability" not in rec:
                boost = float(rec.get("session_boost", 0.0))
                rec["interpretability"] = {
                    "contributions_pct": {
                        "afinidad_colaborativa_embedding": 55.0 if boost == 0 else 42.0,
                        "contexto_sesion_clickstream": 5.0 if boost == 0 else 33.0,
                        "ajuste_presupuesto_precio": 22.0 if boost == 0 else 15.0,
                        "popularidad_conversion": 18.0 if boost == 0 else 10.0,
                    },
                    "primary_reason": (
                        f"Coincide con navegación en '{rec['category']}' y perfil SageMaker."
                        if boost > 0
                        else "Predicción neuronal SageMaker basada en historial y afinidad de segmento."
                    ),
                }
        return raw

    # Default HTTP microservice (model-serving)
    resp = runtime._http_client.post(f"{runtime.model_serving_url}/predict", json=payload)
    resp.raise_for_status()
    return resp.json()


@app.get("/healthz", tags=["Observabilidad"])
def healthz() -> dict[str, Any]:
    if not runtime.loaded:
        runtime.load_data()
    return {
        "status": "ok",
        "inference_backend": runtime.inference_backend,
        "circuit_breaker": runtime.breaker.state,
        "session_store": runtime.store.backend_name,
        "messaging_backend": runtime.broker.backend_name,
        "catalog_items": len(runtime.catalog),
    }


@app.get("/v1/model/info", tags=["Modelo IA"])
def get_model_info() -> dict[str, Any]:
    metrics_path = ARTIFACTS_DIR / "metrics.json"
    if not metrics_path.exists():
        raise HTTPException(status_code=404, detail="Métricas del modelo aún no generadas")
    with open(metrics_path, "r", encoding="utf-8") as f:
        return json.load(f)


@app.get("/v1/catalog", tags=["Catálogo"])
def get_catalog(category: str | None = None, limit: int = 30) -> dict[str, Any]:
    if not runtime.loaded:
        runtime.load_data()
    items = runtime.catalog
    if category:
        items = [i for i in items if i["category"].lower() == category.lower()]
    return {"total": len(items), "items": items[:limit]}


@app.get("/v1/users/{user_idx}", tags=["Clientes"])
def get_user_profile(user_idx: int) -> dict[str, Any]:
    if not runtime.loaded:
        runtime.load_data()
    if not runtime.users:
        raise HTTPException(status_code=404, detail="Usuarios no cargados")
    uid = user_idx % len(runtime.users)
    return {"profile": runtime.users[uid], "session": runtime.store.get_session(uid)}


@app.post("/v1/recommendations", tags=["Recomendaciones"])
async def get_recommendations(
    request: Request,
    payload: RecommendationRequest,
    x_shopify_hmac_sha256: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None),
) -> dict[str, Any]:
    if not runtime.loaded:
        runtime.load_data()
    raw_body = await request.body()
    auth_mode = _authorize_request(raw_body, x_shopify_hmac_sha256, x_api_key)
    correlation_id = getattr(request.state, "correlation_id", str(uuid.uuid4()))

    uid = payload.user_idx % max(1, len(runtime.users))
    session = runtime.store.get_session(uid)
    session_categories = payload.session_categories if payload.session_categories is not None else session.get("recent_categories", [])

    cache_key = f"rec:{uid}:{payload.top_k}:{payload.max_price}:{sorted(session_categories)}:{sorted(payload.excluded_items)}"
    cached = runtime.store.get_cache(cache_key)
    if cached is not None:
        with runtime._lock:
            runtime.cache_hits += 1
        cached["cache_hit"] = True
        cached["correlation_id"] = correlation_id
        return cached

    with runtime._lock:
        runtime.cache_misses += 1

    infer_payload = {
        "user_idx": uid,
        "top_k": payload.top_k,
        "session_categories": session_categories,
        "excluded_items": payload.excluded_items,
        "max_price": payload.max_price,
    }

    fallback_used = False
    if runtime.breaker.allow_request():
        try:
            result = _invoke_inference(infer_payload)
            runtime.breaker.record_success()
        except Exception as exc:
            runtime.breaker.record_failure()
            fallback_used = True
            with runtime._lock:
                runtime.fallback_count += 1
            log_json("WARN", "inference_fallback", correlation_id=correlation_id, error=str(exc))
            result = _fallback_popular(payload, uid)
    else:
        fallback_used = True
        with runtime._lock:
            runtime.fallback_count += 1
        result = _fallback_popular(payload, uid)

    # Filter out-of-stock as final safety business rule
    result["recommendations"] = [r for r in result.get("recommendations", []) if r.get("stock", 0) > 0][: payload.top_k]
    result["session_categories_used"] = session_categories
    result["fallback_used"] = fallback_used
    result["circuit_breaker_state"] = runtime.breaker.state
    result["inference_backend"] = runtime.inference_backend
    result["auth_mode"] = auth_mode
    result["cache_hit"] = False
    result["correlation_id"] = correlation_id

    if not fallback_used:
        runtime.store.set_cache(cache_key, result, ttl=20)
    return result


@app.post("/v1/events", status_code=202, tags=["Clickstream Distribuido"])
async def ingest_clickstream_event(
    request: Request,
    event: ClickstreamEvent,
    x_shopify_hmac_sha256: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None),
) -> dict[str, Any]:
    if not runtime.loaded:
        runtime.load_data()
    raw_body = await request.body()
    _authorize_request(raw_body, x_shopify_hmac_sha256, x_api_key)
    correlation_id = getattr(request.state, "correlation_id", str(uuid.uuid4()))

    event_dict = event.model_dump()
    event_id = runtime.broker.publish(event_dict)
    log_json(
        "INFO",
        "event_published",
        correlation_id=correlation_id,
        event_id=event_id,
        user_idx=event.user_idx,
        category=event.category,
        event_type=event.event_type,
        backend=runtime.broker.backend_name,
    )
    return {
        "status": "accepted",
        "event_id": event_id,
        "messaging_backend": runtime.broker.backend_name,
        "correlation_id": correlation_id,
    }


@app.post("/v1/webhooks/shopify", tags=["Webhooks Shopify"])
async def shopify_catalog_webhook(
    request: Request,
    payload: ShopifyStockWebhook,
    x_shopify_hmac_sha256: str | None = Header(default=None),
) -> dict[str, Any]:
    if not runtime.loaded:
        runtime.load_data()
    raw_body = await request.body()
    _authorize_request(raw_body, x_shopify_hmac_sha256, None, strict_hmac_only=True)

    item = runtime.catalog_by_sku.get(payload.sku)
    if not item:
        raise HTTPException(status_code=404, detail=f"SKU no encontrado: {payload.sku}")
    item["stock"] = payload.stock
    if payload.price is not None:
        item["price"] = payload.price
    runtime.popular_items = sorted(
        [p for p in runtime.catalog if p["stock"] > 0],
        key=lambda x: x["popularity"],
        reverse=True,
    )
    return {"status": "updated", "sku": payload.sku, "stock": item["stock"], "price": item["price"]}


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round((pct / 100.0) * (len(sorted_vals) - 1)))))
    return round(sorted_vals[idx], 2)


@app.get("/v1/metrics", tags=["Observabilidad"])
def get_runtime_metrics() -> dict[str, Any]:
    with runtime._lock:
        lats = sorted(runtime.latencies_ms)
        now = time.time()
        recent_10s = sum(1 for ts in runtime.request_timestamps if ts >= now - 10.0)
        total = runtime.total_requests
        errors = runtime.error_requests
        fallbacks = runtime.fallback_count
        hits = runtime.cache_hits
        misses = runtime.cache_misses

    return {
        "total_requests": total,
        "throughput_rps_10s": round(recent_10s / 10.0, 2),
        "latency_ms": {
            "p50": _percentile(lats, 50),
            "p95": _percentile(lats, 95),
            "p99": _percentile(lats, 99),
            "sla_target_ms": 200.0,
        },
        "error_rate_pct": round((errors / total) * 100.0, 2) if total else 0.0,
        "fallback_rate_pct": round((fallbacks / total) * 100.0, 2) if total else 0.0,
        "cache_hit_rate_pct": round((hits / (hits + misses)) * 100.0, 2) if (hits + misses) else 0.0,
        "circuit_breaker_state": runtime.breaker.state,
        "inference_backend": runtime.inference_backend,
        "broker": runtime.broker.stats(),
    }
