"""Clase base para los scrapers de cada portal.

Cada portal hereda de PortalScraper y define:
  - meta: pais, nombre, dominio, codigo de pais telefonico
  - search(operacion, ciudad, max_n) -> lista de URLs de inmuebles
  - scrape(url) -> dict con el esquema estandar (campos abajo)

El esquema estandar de un inmueble:
  portal, pais, url, id, operacion, tipo,
  inmobiliaria, telefono, perfil_inmobiliaria,
  precio, moneda, ubicacion, ciudad, zona,
  m2_total, m2_construidos, habitaciones, banos, estacionamientos
"""
from dataclasses import dataclass, field, asdict


CAMPOS = [
    "portal", "pais", "url", "id", "operacion", "tipo",
    "inmobiliaria", "telefono", "email", "perfil_inmobiliaria",
    "precio", "moneda", "ubicacion", "ciudad", "zona",
    "m2_total", "m2_construidos", "habitaciones", "banos", "estacionamientos",
    "ok",
]


def registro(**kw):
    r = {c: None for c in CAMPOS}
    r.update({k: v for k, v in kw.items() if k in CAMPOS})
    r["ok"] = bool(r.get("telefono") or r.get("inmobiliaria") or r.get("email"))
    return r


class PortalScraper:
    portal = "?"
    pais = "?"
    dominio = "?"
    cc = None  # codigo de pais telefonico, ej "52"

    def search(self, operacion="venta", ciudad=None, max_n=5):
        """Devuelve URLs de inmuebles. Implementar por portal."""
        raise NotImplementedError

    def scrape(self, url):
        """Devuelve un registro estandar. Implementar por portal."""
        raise NotImplementedError
