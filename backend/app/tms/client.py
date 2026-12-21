"""TMS HTTP client: auth, central rate limiter, retries with backoff+jitter, pagination.

Reads are retried freely. Writes are NOT blindly retried: an ambiguous failure (timeout, dropped
connection, 5xx) raises TMSAmbiguous and the operation manager reconciles against shipment state.
"""
import asyncio
import hashlib
import logging
import random
import time
from collections import deque
from typing import Any, AsyncIterator

import httpx

log = logging.getLogger("tms")


class TMSError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(f"{status} {code}: {message}")
        self.status, self.code, self.message = status, code, message


class TMSAuthError(TMSError):
    pass


class TMSNotFound(TMSError):
    pass


class TMSAmbiguous(Exception):
    """A write may or may not have been applied (timeout / connection lost / 5xx)."""

    def __init__(self, reason: str, http_status: int | None = None):
        super().__init__(reason)
        self.reason, self.http_status = reason, http_status


class TMSUnavailable(Exception):
    """A read failed after all retries."""


class RateLimiter:
    """Sliding-window limiter shared by every request (including retries) for one API key."""

    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self._stamps: deque[float] = deque()
        self._lock = asyncio.Lock()
        self.blocked_until = 0.0
        self.waits = 0
        self.total = 0

    async def acquire(self) -> None:
        async with self._lock:  # serialises waiters => no uncontrolled concurrency burst
            while True:
                now = time.monotonic()
                while self._stamps and now - self._stamps[0] >= 60:
                    self._stamps.popleft()
                wait = max(self.blocked_until - now, 0.0)
                if len(self._stamps) >= self.per_minute:
                    wait = max(wait, 60 - (now - self._stamps[0]) + 0.05)
                if wait <= 0:
                    self._stamps.append(now)
                    self.total += 1
                    return
                self.waits += 1
                await asyncio.sleep(wait)

    def penalize(self, seconds: float) -> None:
        self.blocked_until = max(self.blocked_until, time.monotonic() + seconds)

    def snapshot(self) -> dict:
        now = time.monotonic()
        used = sum(1 for t in self._stamps if now - t < 60)
        return {"limit_per_min": self.per_minute, "used_last_60s": used, "total_requests": self.total,
                "throttled_waits": self.waits, "blocked_for_s": round(max(self.blocked_until - now, 0), 1)}


_limiters: dict[str, RateLimiter] = {}


def limiter_for(api_key: str, per_minute: int) -> RateLimiter:
    k = hashlib.sha256(api_key.encode()).hexdigest()
    if k not in _limiters:
        _limiters[k] = RateLimiter(per_minute)
    return _limiters[k]


class TMSClient:
    def __init__(self, base_url: str, api_key: str, *, per_minute: int = 26, timeout: float = 15.0,
                 max_retries: int = 4, backoff_base: float = 0.5, transport: httpx.AsyncBaseTransport | None = None,
                 limiter: RateLimiter | None = None):
        self.base_url = base_url.rstrip("/")
        self._api_key = api_key  # never logged
        self.timeout, self.max_retries, self.backoff_base = timeout, max_retries, backoff_base
        self.limiter = limiter or limiter_for(api_key, per_minute)
        self._http = httpx.AsyncClient(base_url=self.base_url, timeout=timeout, transport=transport)

    async def aclose(self) -> None:
        await self._http.aclose()

    def _headers(self, extra: dict | None = None) -> dict:
        h = {"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"}
        h.update(extra or {})
        return h

    @staticmethod
    def _parse_err(r: httpx.Response) -> tuple[str, str]:
        try:
            e = r.json().get("error", {})
            return e.get("code", "ERROR"), e.get("message", "")
        except Exception:
            return "ERROR", r.text[:100]

    def _delay(self, attempt: int, retry_after: float | None) -> float:
        if retry_after is not None:
            return min(retry_after, 30) + random.uniform(0, 0.25)
        return min(self.backoff_base * (2 ** attempt), 8) * random.uniform(0.5, 1.5)  # exp backoff + jitter

    # ---------------------------------------------------------------- reads
    async def get(self, path: str, params: dict | None = None) -> Any:
        last = "unknown"
        for attempt in range(self.max_retries + 1):
            await self.limiter.acquire()
            try:
                r = await self._http.get(path, params=params, headers=self._headers())
            except (httpx.TimeoutException, httpx.TransportError) as e:
                last = type(e).__name__
                await asyncio.sleep(self._delay(attempt, None))
                continue
            if r.status_code == 429:
                ra = float(r.headers.get("Retry-After", "2") or 2)
                self.limiter.penalize(ra)
                last = "429"
                continue
            if r.status_code >= 500:
                last = str(r.status_code)
                await asyncio.sleep(self._delay(attempt, None))
                continue
            return self._finish(r)
        raise TMSUnavailable(f"GET {path} failed after retries ({last})")

    def _finish(self, r: httpx.Response) -> Any:
        if r.status_code < 300:
            return r.json()
        code, msg = self._parse_err(r)
        if r.status_code in (401, 403):
            raise TMSAuthError(r.status_code, code, msg)
        if r.status_code == 404:
            raise TMSNotFound(r.status_code, code, msg)
        raise TMSError(r.status_code, code, msg)

    async def paginate(self, path: str, params: dict | None = None, per_page: int = 50,
                       start_page: int = 1) -> AsyncIterator[tuple[int, list[dict]]]:
        """Yield (page, items) until next_page is null. Empty pages are tolerated; page loops are guarded."""
        page, seen = start_page, set()
        while page is not None and page not in seen:
            seen.add(page)
            body = await self.get(path, {**(params or {}), "page": page, "per_page": per_page})
            yield page, body.get("data", [])
            page = body.get("next_page")

    # ---------------------------------------------------------------- writes
    async def write(self, path: str, payload: dict, idempotency_key: str) -> tuple[dict, bool]:
        """Single write attempt. Returns (body, was_replay). Raises TMSError (definitive rejection),
        TMSAmbiguous (outcome unknown). Only 429 is retried here, because 429 means 'not executed'."""
        for attempt in range(self.max_retries + 1):
            await self.limiter.acquire()
            try:
                r = await self._http.post(path, json=payload,
                                          headers=self._headers({"Idempotency-Key": idempotency_key}))
            except httpx.TimeoutException:
                raise TMSAmbiguous("timeout")
            except httpx.TransportError as e:
                raise TMSAmbiguous(type(e).__name__)
            if r.status_code == 429:
                self.limiter.penalize(float(r.headers.get("Retry-After", "2") or 2))
                continue
            if r.status_code >= 500:
                raise TMSAmbiguous(f"http_{r.status_code}", r.status_code)
            replay = r.headers.get("Idempotent-Replay", "").lower() == "true"
            return self._finish(r), replay
        raise TMSAmbiguous("rate_limited")

    # ---------------------------------------------------------------- typed helpers
    async def list_ndr(self, awb: str | None = None, status: str = "open"):
        params = {"awb": awb} if awb else {"status": status}
        body = await self.get("/v1/ndr", {**params, "page": 1, "per_page": 50})
        return body.get("data", [])

    async def get_shipment(self, awb: str) -> dict:
        return await self.get(f"/v1/shipments/{awb}")

    async def pincode(self, pin: str) -> dict:
        return await self.get(f"/v1/pincodes/{pin}")

    async def create_sandbox_ndr(self, reason_code: str, language: str | None, customer_name: str) -> dict:
        await self.limiter.acquire()
        r = await self._http.post("/v1/sandbox/ndr", headers=self._headers(),
                                  json={"reason_code": reason_code, "language": language, "customer_name": customer_name})
        return self._finish(r)

    async def register_webhook(self, url: str) -> dict:
        await self.limiter.acquire()
        r = await self._http.post("/v1/webhooks", headers=self._headers(), json={"url": url})
        return self._finish(r)
