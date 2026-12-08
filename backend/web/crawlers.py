"""Buscadores verificados: Googlebot, Bingbot y Applebot de verdad, no cualquiera que copie su nombre.

Sirve para que el límite de fichas por conexión y hora (PIGEON_PAGES_PER_IP_PER_HOUR) no corte a Google cuando
recorre el sitemap: sin esto, a partir de la ficha 300 de una misma IP recibiría 429 y dejaría de indexarlas.

Se comprueba como recomiendan los propios buscadores: DNS inverso de la IP (debe acabar en su dominio) y DNS directo
de ese nombre (debe devolver la misma IP). Solo se consulta cuando una IP ya llegó al límite, y la respuesta se guarda
un día en la caché, así que no añade esperas a las visitas normales."""
import socket

from django.core.cache import cache

from . import throttle

# palabra en el User-Agent → dominios válidos del DNS inverso
SEARCH_CRAWLERS = {
    "googlebot": (".googlebot.com", ".google.com", ".googleusercontent.com"),
    "bingbot": (".search.msn.com",),
    "applebot": (".applebot.apple.com",),
}
CACHE_SECONDS = 24 * 3600


def _claimed(user_agent):
    agent = (user_agent or "").lower()
    return next((domains for word, domains in SEARCH_CRAWLERS.items() if word in agent), None)


def _dns_confirms(ip, domains):
    try:
        host = socket.gethostbyaddr(ip)[0].lower().rstrip(".")
        if not host.endswith(domains):
            return False
        return ip in socket.gethostbyname_ex(host)[2]
    except (OSError, UnicodeError):
        return False


def is_verified_search_crawler(request) -> bool:
    domains = _claimed(request.META.get("HTTP_USER_AGENT", ""))
    if domains is None:
        return False
    ip = throttle.client_ip(request)
    if not ip:
        return False
    key = f"loftproof:crawler-ok:{ip}"
    verified = cache.get(key)
    if verified is None:
        verified = _dns_confirms(ip, domains)
        cache.set(key, verified, CACHE_SECONDS)
    return verified
