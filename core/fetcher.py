"""Fetcher anti-bot compartido por todos los scrapers de portales.

Usa Scrapling StealthyFetcher (Chromium parcheado con patchright + solver de
Cloudflare). Es lo que pasa la mayoria de las protecciones (Cloudflare, etc.).
"""
import os
from scrapling.fetchers import StealthyFetcher

# En contenedores (Docker/Railway) el navegador corre como root y necesita
# --no-sandbox, además de flags que reducen el uso de /dev/shm (pequeño en Docker).
_EN_CONTENEDOR = (
    os.getenv("RAILWAY_ENVIRONMENT") is not None
    or os.getenv("DOCKER") == "1"
    or os.path.exists("/.dockerenv")
)
_EXTRA_FLAGS = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"] if _EN_CONTENEDOR else []


def fetch(url, solve_cloudflare=True, headless=True, timeout=120000,
          network_idle=True, wait_selector=None, page_action=None, wait=0):
    """Devuelve un objeto Response de Scrapling. .html_content trae el HTML."""
    kwargs = dict(
        headless=headless,
        solve_cloudflare=solve_cloudflare,
        network_idle=network_idle,
        timeout=timeout,
    )
    if _EXTRA_FLAGS:
        kwargs["extra_flags"] = _EXTRA_FLAGS
    if wait_selector:
        kwargs["wait_selector"] = wait_selector
    if page_action:
        kwargs["page_action"] = page_action
    if wait:
        kwargs["wait"] = wait
    page = StealthyFetcher.fetch(url, **kwargs)
    # guardar el HTML del último fetch (por proceso) para extracción genérica de email
    try:
        global _ULTIMO_HTML
        _ULTIMO_HTML = page.html_content
    except Exception:
        pass
    return page


_ULTIMO_HTML = ""


def ultimo_html():
    """HTML de la última página descargada en este proceso (para extraer email)."""
    return _ULTIMO_HTML


def get_html(url, **kw):
    page = fetch(url, **kw)
    return page.status, page.html_content
