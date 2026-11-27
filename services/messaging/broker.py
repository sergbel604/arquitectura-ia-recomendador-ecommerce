"""Distributed messaging (RabbitMQ + local fallback) and session store (Redis + local fallback)."""
from __future__ import annotations

import json
import os
import queue
import threading
import time
import uuid
from typing import Any

import pika
import redis


class SessionStateStore:
    """Stores real-time user session features in Redis with automatic in-memory fallback."""

    def __init__(self, redis_url: str | None = None, ttl_seconds: int = 3600) -> None:
        self.redis_url = redis_url or os.getenv("REDIS_URL", "redis://localhost:6379/0")
        self.ttl_seconds = ttl_seconds
        self._client: redis.Redis | None = None
        self._local_store: dict[str, tuple[float, dict[str, Any]]] = {}
        self._seen_events: dict[str, float] = {}
        self._lock = threading.Lock()
        self.backend_name = "memory"
        self._connect()

    def _connect(self) -> None:
        if os.getenv("DISABLE_EXTERNAL_BACKENDS", "false").lower() == "true":
            return
        try:
            client = redis.Redis.from_url(self.redis_url, socket_connect_timeout=1.0, socket_timeout=1.0, decode_responses=True)
            client.ping()
            self._client = client
            self.backend_name = "redis"
        except Exception:
            self._client = None
            self.backend_name = "memory"

    def is_duplicate_event(self, event_id: str) -> bool:
        key = f"dedup:{event_id}"
        if self._client is not None:
            try:
                was_set = self._client.set(key, "1", nx=True, ex=86400)
                return not bool(was_set)
            except Exception:
                pass
        with self._lock:
            now = time.time()
            # Clean up old entries occasionally
            if len(self._seen_events) > 10_000:
                cutoff = now - 86400
                self._seen_events = {k: v for k, v in self._seen_events.items() if v > cutoff}
            if event_id in self._seen_events:
                return True
            self._seen_events[event_id] = now
            return False

    def get_session(self, user_idx: int) -> dict[str, Any]:
        key = f"session:{user_idx}"
        if self._client is not None:
            try:
                raw = self._client.get(key)
                if raw:
                    return json.loads(raw)
            except Exception:
                pass
        with self._lock:
            entry = self._local_store.get(key)
            if entry and entry[0] > time.time():
                return dict(entry[1])
        return {"recent_categories": [], "recent_items": [], "cart_items": [], "event_count": 0}

    def update_session_from_event(self, event: dict[str, Any]) -> dict[str, Any]:
        user_idx = int(event["user_idx"])
        session = self.get_session(user_idx)

        cat = event.get("category")
        if cat:
            cats = [c for c in session.get("recent_categories", []) if c != cat]
            cats.insert(0, cat)
            session["recent_categories"] = cats[:5]

        item_idx = event.get("item_idx")
        if item_idx is not None:
            items = [i for i in session.get("recent_items", []) if i != int(item_idx)]
            items.insert(0, int(item_idx))
            session["recent_items"] = items[:10]
            if event.get("event_type") == "add_to_cart":
                cart = session.get("cart_items", [])
                if int(item_idx) not in cart:
                    cart.append(int(item_idx))
                session["cart_items"] = cart[-10:]

        session["event_count"] = int(session.get("event_count", 0)) + 1
        session["last_event_at"] = event.get("timestamp", time.time())

        key = f"session:{user_idx}"
        if self._client is not None:
            try:
                self._client.set(key, json.dumps(session), ex=self.ttl_seconds)
                return session
            except Exception:
                pass
        with self._lock:
            self._local_store[key] = (time.time() + self.ttl_seconds, session)
        return session

    def get_cache(self, cache_key: str) -> dict[str, Any] | None:
        if self._client is not None:
            try:
                raw = self._client.get(cache_key)
                return json.loads(raw) if raw else None
            except Exception:
                pass
        with self._lock:
            entry = self._local_store.get(cache_key)
            if entry and entry[0] > time.time():
                return entry[1]
        return None

    def set_cache(self, cache_key: str, value: dict[str, Any], ttl: int = 20) -> None:
        if self._client is not None:
            try:
                self._client.set(cache_key, json.dumps(value), ex=ttl)
                return
            except Exception:
                pass
        with self._lock:
            self._local_store[cache_key] = (time.time() + ttl, value)


class EventBroker:
    """Publishes and consumes clickstream events over RabbitMQ with local in-process queue fallback."""

    def __init__(self, store: SessionStateStore) -> None:
        self.store = store
        self.rabbitmq_url = os.getenv("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/")
        self.queue_name = os.getenv("RABBITMQ_QUEUE", "clickstream_events")
        self.backend_name = "inprocess"
        self._local_queue: queue.Queue[dict[str, Any]] = queue.Queue()
        self.published_count = 0
        self.consumed_count = 0
        self.deduplicated_count = 0
        self._lock = threading.Lock()
        self._worker_started = False

        if self._can_connect_rabbitmq():
            self.backend_name = "rabbitmq"
        else:
            self._start_local_worker()

    def _can_connect_rabbitmq(self) -> bool:
        if os.getenv("DISABLE_EXTERNAL_BACKENDS", "false").lower() == "true":
            return False
        if os.getenv("MESSAGING_BACKEND", "rabbitmq").lower() != "rabbitmq":
            return False
        try:
            params = pika.URLParameters(self.rabbitmq_url)
            params.socket_timeout = 1.0
            params.blocked_connection_timeout = 1.0
            conn = pika.BlockingConnection(params)
            ch = conn.channel()
            ch.queue_declare(queue=self.queue_name, durable=True)
            conn.close()
            return True
        except Exception:
            return False

    def _start_local_worker(self) -> None:
        if self._worker_started:
            return
        self._worker_started = True

        def _loop() -> None:
            while True:
                event = self._local_queue.get()
                try:
                    self.process_event(event)
                finally:
                    self._local_queue.task_done()

        t = threading.Thread(target=_loop, daemon=True, name="local-stream-consumer")
        t.start()

    def process_event(self, event: dict[str, Any]) -> bool:
        event_id = str(event.get("event_id") or uuid.uuid4())
        if self.store.is_duplicate_event(event_id):
            with self._lock:
                self.deduplicated_count += 1
            return False
        self.store.update_session_from_event(event)
        with self._lock:
            self.consumed_count += 1
        return True

    def publish(self, event: dict[str, Any]) -> str:
        event = dict(event)
        event.setdefault("event_id", str(uuid.uuid4()))
        event.setdefault("timestamp", time.time())

        if self.backend_name == "rabbitmq":
            try:
                params = pika.URLParameters(self.rabbitmq_url)
                params.socket_timeout = 1.5
                conn = pika.BlockingConnection(params)
                ch = conn.channel()
                ch.queue_declare(queue=self.queue_name, durable=True)
                ch.basic_publish(
                    exchange="",
                    routing_key=self.queue_name,
                    body=json.dumps(event).encode("utf-8"),
                    properties=pika.BasicProperties(delivery_mode=2, content_type="application/json"),
                )
                conn.close()
                with self._lock:
                    self.published_count += 1
                return str(event["event_id"])
            except Exception:
                # Graceful degradation to local worker if RabbitMQ drops temporarily
                self._start_local_worker()

        self._local_queue.put(event)
        with self._lock:
            self.published_count += 1
        return str(event["event_id"])

    def stats(self) -> dict[str, Any]:
        return {
            "messaging_backend": self.backend_name,
            "session_store_backend": self.store.backend_name,
            "queue_name": self.queue_name,
            "published_count": self.published_count,
            "consumed_count": self.consumed_count,
            "deduplicated_count": self.deduplicated_count,
        }
