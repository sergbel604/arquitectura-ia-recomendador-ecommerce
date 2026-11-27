"""Security helpers: Shopify HMAC-SHA256 verification, API-Key check, and sliding-window rate limiter."""
from __future__ import annotations

import base64
import hashlib
import hmac
import threading
import time
from collections import deque


def compute_shopify_hmac(body: bytes, secret: str) -> str:
    digest = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).digest()
    return base64.b64encode(digest).decode("utf-8")


def verify_shopify_hmac(body: bytes, header_signature: str | None, secret: str) -> bool:
    if not header_signature:
        return False
    expected = compute_shopify_hmac(body, secret)
    return hmac.compare_digest(expected, header_signature.strip())


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding window rate limiter (requests per 60s)."""

    def __init__(self, max_requests: int = 600, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, client_key: str) -> tuple[bool, int, int]:
        now = time.time()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._buckets.setdefault(client_key, deque())
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (now - q[0])))
                return False, 0, retry_after
            q.append(now)
            remaining = max(0, self.max_requests - len(q))
            return True, remaining, 0
