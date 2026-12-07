"""Descargar una página de resultados respetando a la web de origen.

- Solo http/https y solo del mismo dominio que la fuente.
- Nunca a direcciones privadas o internas (protege el servidor de que lo usen para entrar a su propia red).
- Respeta robots.txt con el nombre de nuestro robot (LoftProofBot), incluidos Crawl-delay y Request-rate.
- Pausa entre dos visitas a la misma web, también entre el temporizador y un comando lanzado a mano.
- Varias páginas seguidas pueden compartir cookies (como una pestaña del navegador) cuando la web guarda
  ahí la temporada elegida. Las cookies viven solo en memoria, nunca se usan para iniciar sesión.
- Tiempo máximo y tamaño máximo de descarga (config/security.py, SCRAPER_*).
"""
from __future__ import annotations

import http.cookiejar
import ipaddress
import socket
import time
import urllib.request
import urllib.robotparser
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit

from django.conf import settings
from django.core.cache import cache


class FetchError(Exception):
    pass


class Blocked(FetchError):
    """La web no permite que la leamos (robots.txt) o la dirección no es válida."""


def _host(url):
    try:
        parts = urlsplit(url)
    except ValueError:
        raise Blocked("La dirección está mal escrita.")
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise Blocked("Solo se admiten direcciones http o https.")
    return parts.hostname.lower()


def _agent():
    return settings.SCRAPER_USER_AGENT.split("/")[0]


def same_site(url: str, base_url: str) -> bool:
    host, base = _host(url), _host(base_url)
    return host == base or host.endswith("." + base) or base.endswith("." + host)


def check_public(host: str):
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        raise FetchError(f"No se encuentra el dominio {host}.")
    for info in infos:
        address = ipaddress.ip_address(info[4][0])
        if not address.is_global:
            raise Blocked("La dirección apunta a una red privada o interna.")


class _NoRedirectElsewhere(urllib.request.HTTPRedirectHandler):
    def __init__(self, base_url):
        self.base_url = base_url

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not same_site(newurl, self.base_url):
            raise Blocked("La página redirige a otra web.")
        check_public(_host(newurl))
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def new_session():
    """Cookies para leer varias páginas seguidas de una misma web. Se pasa como `jar` a fetch()."""
    return http.cookiejar.CookieJar()


def _download(url, base_url, limit_bytes, jar=None):
    check_public(_host(url))
    handlers = [_NoRedirectElsewhere(base_url)]
    if jar is not None:
        handlers.append(urllib.request.HTTPCookieProcessor(jar))
    opener = urllib.request.build_opener(*handlers)
    request = urllib.request.Request(url, headers={"User-Agent": settings.SCRAPER_USER_AGENT,
                                                   "Accept": "text/html,text/csv,text/plain;q=0.9,*/*;q=0.5"})
    try:
        with opener.open(request, timeout=settings.SCRAPER_TIMEOUT_SECONDS) as response:
            body = response.read(limit_bytes + 1)
            charset = response.headers.get_content_charset() or "utf-8"
    except HTTPError as exc:
        raise FetchError(f"La web respondió {exc.code}.")
    except (URLError, TimeoutError, OSError) as exc:
        raise FetchError(f"No se pudo descargar: {exc}")
    if len(body) > limit_bytes:
        raise FetchError(f"La página pesa más de {settings.SCRAPER_MAX_MB} MB.")
    return body.decode(charset, errors="replace")


def _wait_turn(host):
    """Espera lo que falte desde la última visita a esta web. La hora se guarda en la caché compartida."""
    asked = cache.get(f"scraper:delay:{host}") or 0
    delay = min(max(asked, settings.SCRAPER_DELAY_SECONDS), settings.SCRAPER_MAX_DELAY_SECONDS)
    last = cache.get(f"scraper:last:{host}")
    if last is not None:
        wait = last + delay - time.time()
        if wait > 0:
            time.sleep(wait)
    cache.set(f"scraper:last:{host}", time.time(), settings.SCRAPER_MAX_DELAY_SECONDS + 60)


def _get(url, base_url, limit_bytes, jar=None):
    _wait_turn(_host(url))
    return _download(url, base_url, limit_bytes, jar)


def _robots(url, base_url, fresh=False):
    """El robots.txt de la web, ya interpretado. Se guarda un rato para no pedirlo antes de cada página."""
    parts = urlsplit(url)
    host = _host(url)
    ttl = settings.SCRAPER_ROBOTS_CACHE_MINUTES * 60
    text = None if fresh else cache.get(f"scraper:robots:{host}")
    if text is None:
        try:
            text = _get(f"{parts.scheme}://{parts.netloc}/robots.txt", base_url, 512 * 1024)
        except FetchError as exc:
            if "404" not in str(exc) and "410" not in str(exc):
                raise
            text = ""  # sin robots.txt: no hay restricciones publicadas
        cache.set(f"scraper:robots:{host}", text, ttl)
    parser = urllib.robotparser.RobotFileParser()
    parser.parse(text.splitlines())
    cache.set(f"scraper:delay:{host}", asked_delay(parser), ttl)
    return parser


def asked_delay(parser) -> float:
    """Segundos entre visitas que pide el robots.txt (Crawl-delay o Request-rate); 0 si no pide nada."""
    delay = float(parser.crawl_delay(_agent()) or 0)
    rate = parser.request_rate(_agent())
    if rate and rate.requests:
        delay = max(delay, rate.seconds / rate.requests)
    return delay


def robots_allows(url: str, base_url: str) -> bool:
    """Consulta el robots.txt ahora mismo (sin usar la copia guardada)."""
    return _robots(url, base_url, fresh=True).can_fetch(_agent(), url)


def fetch(url: str, base_url: str, jar=None) -> str:
    if not same_site(url, base_url):
        raise Blocked("La página no es del dominio de la fuente.")
    parser = _robots(url, base_url)
    if not parser.can_fetch(_agent(), url):
        raise Blocked("El robots.txt de la web no permite leer esta página.")
    asked = asked_delay(parser)
    if asked > settings.SCRAPER_MAX_DELAY_SECONDS:
        raise Blocked(f"El robots.txt pide esperar {asked:g} s entre visitas; nuestro máximo es "
                      f"{settings.SCRAPER_MAX_DELAY_SECONDS} s (SCRAPER_MAX_DELAY_SECONDS).")
    return _get(url, base_url, settings.SCRAPER_MAX_MB * 1024 * 1024, jar)
