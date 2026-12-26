"""Fixed-window limits in Redis. If Redis is down, auth requests are refused (fail closed)."""
import hashlib
import logging
from functools import lru_cache

from fastapi import Request
from redis import Redis, RedisError

from app.core.config import get_settings
from app.core.errors import AppError

log = logging.getLogger(__name__)


@lru_cache
def get_redis() -> Redis:
    return Redis.from_url(get_settings().redis_url, socket_connect_timeout=2, socket_timeout=2)


def hit(scope: str, identity: str, limit: int, window_seconds: int) -> None:
    key = f"rate:{scope}:{hashlib.sha256(identity.encode()).hexdigest()[:32]}"
    try:
        pipe = get_redis().pipeline()
        pipe.set(key, 0, ex=window_seconds, nx=True)
        pipe.incr(key)
        pipe.ttl(key)
        _, count, ttl = pipe.execute()
    except RedisError as exc:
        log.error("Rate limiter unavailable: %s", exc)
        raise AppError(503, "unavailable", "Please try again shortly.") from exc
    if count > limit:
        raise AppError(429, "rate_limited", "Too many attempts. Try again later.", {"Retry-After": str(max(ttl, 1))})


def client_ip(request: Request) -> str:
    """With N trusted proxies the client is the Nth X-Forwarded-For entry from the right.
    Entries further left come from the client and can be forged."""
    hops = get_settings().trusted_proxy_hops
    forwarded = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
    log.debug("x-forwarded-for has %d entries", len(forwarded))
    if hops and len(forwarded) >= hops:
        return forwarded[-hops]
    return request.client.host if request.client else "unknown"


def per_ip(scope: str, limit: int, window_seconds: int):
    def dependency(request: Request) -> None:
        hit(scope, client_ip(request), limit, window_seconds)

    return dependency
