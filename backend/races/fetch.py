"""Descargar una página de resultados respetando a la web de origen.

- Solo http/https y solo del mismo dominio que la fuente.
- Nunca a direcciones privadas o internas (protege el servidor de que lo usen para entrar a su propia red).
- Respeta robots.txt con el nombre de nuestro robot (LoftProofBot).
- Tiempo máximo y tamaño máximo de descarga (config/security.py, SCRAPER_*).
"""
from __future__ import annotations

import ipaddress
import socket
import urllib.request
import urllib.robotparser
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit

from django.conf import settings


class FetchError(Exception):
    pass


class Blocked(FetchError):
    """La web no permite que la leamos (robots.txt) o la dirección no es válida."""


def _host(url):
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise Blocked("Solo se admiten direcciones http o https.")
    return parts.hostname.lower()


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


def _get(url, base_url, limit_bytes):
    check_public(_host(url))
    opener = urllib.request.build_opener(_NoRedirectElsewhere(base_url))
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


def robots_allows(url: str, base_url: str) -> bool:
    parts = urlsplit(url)
    robots_url = f"{parts.scheme}://{parts.netloc}/robots.txt"
    parser = urllib.robotparser.RobotFileParser()
    try:
        text = _get(robots_url, base_url, 512 * 1024)
    except FetchError as exc:
        if "404" in str(exc) or "410" in str(exc):
            return True  # sin robots.txt: no hay restricciones publicadas
        raise
    parser.parse(text.splitlines())
    return parser.can_fetch(settings.SCRAPER_USER_AGENT.split("/")[0], url)


def fetch(url: str, base_url: str) -> str:
    if not same_site(url, base_url):
        raise Blocked("La página no es del dominio de la fuente.")
    if not robots_allows(url, base_url):
        raise Blocked("El robots.txt de la web no permite leer esta página.")
    return _get(url, base_url, settings.SCRAPER_MAX_MB * 1024 * 1024)
