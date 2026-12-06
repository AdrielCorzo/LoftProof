"""Límites de intentos con la caché (Redis en el servidor)."""
import hashlib

from django.core.cache import cache


def client_ip(request) -> str:
    # Nginx pone la IP real al final de X-Forwarded-For; REMOTE_ADDR es el socket local.
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.META.get("REMOTE_ADDR", "")


def _key(scope: str, ident: str) -> str:
    return "throttle:%s:%s" % (scope, hashlib.sha256(ident.encode("utf-8")).hexdigest()[:32])


def is_blocked(scope: str, ident: str, limit: int) -> bool:
    return (cache.get(_key(scope, ident)) or 0) >= limit


def hit(scope: str, ident: str, window_seconds: int) -> int:
    key = _key(scope, ident)
    if cache.add(key, 1, window_seconds):
        return 1
    try:
        return cache.incr(key)
    except ValueError:
        cache.set(key, 1, window_seconds)
        return 1


def reset(scope: str, ident: str) -> None:
    cache.delete(_key(scope, ident))
