"""México — vivanuncios.com.mx (Navent, clasificados). Portal #3 de México.

Mismo motor que inmuebles24 (Navent). Detalle: JSON-LD @type=Apartment con
`telephone`, `address`, `floorSize`, `numberOfBedrooms/Bathrooms`. La inmobiliaria
viene en un bloque JS:
  const publisher = {"publisherId":"...","name":"...","url":"/u-anuncios-del-vendedor/..."}
El telefono aparece tras pulsar "Ver teléfono" (queda en JSON-LD telephone).
Precio: visible como $NNNN (MXN).
Listado: /s-departamentos-en-venta/v1c1294p1  -> anuncios /a-...-/<id>
"""
import re
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.base import PortalScraper, registro
from core.fetcher import fetch
from core.extract import jsonld_real_estate, to_e164, first

SITE = "https://www.vivanuncios.com.mx"


class Vivanuncios(PortalScraper):
    portal = "vivanuncios"
    pais = "México"
    dominio = "vivanuncios.com.mx"
    cc = "52"

    SEARCH = {
        "venta": SITE + "/s-departamentos-en-venta/v1c1294p1",
        "arriendo": SITE + "/s-departamentos-en-renta/v1c1300p1",
        "renta": SITE + "/s-departamentos-en-renta/v1c1300p1",
    }

    def search(self, operacion="venta", ciudad=None, max_n=5):
        url = self.SEARCH.get(operacion, self.SEARCH["venta"])
        page = fetch(url, network_idle=False, wait=5000)
        html = page.html_content or ""
        found, seen = [], set()
        # anuncios: /a-(venta|renta)-departamento/<zona>/<slug>/<id>  (evitar /d-desarrollo)
        for path in re.findall(r'/a-(?:venta|renta)-[a-z]+(?:/[a-z0-9\-]+)*/\d+', html):
            pid = re.search(r'/(\d+)$', path).group(1)
            if pid in seen:
                continue
            seen.add(pid)
            found.append(SITE + path)
            if len(found) >= max_n:
                break
        return found

    def scrape(self, url):
        captured = {}

        def page_action(page):
            # revelar telefono
            for sel in ('button:has-text("Ver teléfono")', 'text=Ver teléfono',
                        'text=Ver número', '[data-qa*="phone"]'):
                try:
                    page.click(sel, timeout=2500)
                    page.wait_for_timeout(1500)
                    break
                except Exception:
                    continue
            captured["html"] = page.content()
            return page

        page = fetch(url, page_action=page_action, network_idle=False, wait=4000)
        html = captured.get("html") or page.html_content
        j = jsonld_real_estate(html)

        nombre = purl = None
        m = re.search(r'"publisherId"\s*:\s*"(\d+)"\s*,\s*"name"\s*:\s*"([^"]+)"(?:\s*,\s*"url"\s*:\s*"([^"]+)")?', html)
        if m:
            nombre, purl = m.group(2), m.group(3)

        # precio
        precio = j.get("price")
        if not precio:
            mp = re.search(r'"price"\s*:\s*"?([\d.]+)"?', html)
            if mp:
                precio = mp.group(1)
        if not precio:
            mp = re.search(r'\$\s?([\d,]{5,})', html)
            if mp:
                precio = mp.group(1).replace(",", "")
        moneda = j.get("currency") or ("MXN" if precio else None)

        pid = re.search(r'/(\d+)(?:[/?#]|$)', url)
        return registro(
            portal=self.portal, pais=self.pais, url=url,
            id=pid.group(1) if pid else None,
            operacion="venta" if "venta" in url else ("renta" if "renta" in url else "venta"),
            tipo="departamento",
            inmobiliaria=nombre,
            telefono=to_e164(j.get("telephone"), self.cc),
            perfil_inmobiliaria=(SITE + purl) if purl and purl.startswith("/") else purl,
            precio=precio, moneda=moneda,
            ubicacion=j.get("address"), ciudad=j.get("locality"), zona=j.get("region"),
            m2_construidos=j.get("floor_size"),
            habitaciones=j.get("bedrooms") or j.get("rooms"),
            banos=j.get("baths"),
        )


SCRAPER = Vivanuncios
