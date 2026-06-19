"""México — casasyterrenos.com. Portal #4 de México.

Next.js (SSR). El detalle trae todo en <script id="__NEXT_DATA__">:
  props.pageProps.property -> {contactCard{business_name, name, phones{mobile}},
    seller{phone_number,...}, sellingPrice, currency, street, neighborhood,
    municipality, construction, typeOfProperty, ...}
JSON-LD (Apartment/Product) complementa precio, address, m2, recamaras, banos.
Listado: /<estado>/<municipio>/departamentos/venta -> /propiedad/<slug>-<id>
"""
import re, json
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.base import PortalScraper, registro
from core.fetcher import fetch
from core.extract import jsonld_real_estate, to_e164, first

SITE = "https://www.casasyterrenos.com"


def _next_data(html):
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        return {}
    try:
        return json.loads(m.group(1))
    except Exception:
        return {}


class CasasyTerrenos(PortalScraper):
    portal = "casasyterrenos"
    pais = "México"
    dominio = "casasyterrenos.com"
    cc = "52"

    SEARCH = {
        "venta": SITE + "/jalisco/guadalajara/departamentos/venta",
        "renta": SITE + "/jalisco/guadalajara/departamentos/renta",
    }

    def search(self, operacion="venta", ciudad=None, max_n=5):
        url = self.SEARCH.get(operacion, self.SEARCH["venta"])
        page = fetch(url, network_idle=True, wait=4000)
        html = page.html_content
        found, seen = [], set()
        for m in re.findall(r'/propiedad/[a-z0-9\-]+-\d+', html):
            u = SITE + m
            if u not in seen:
                seen.add(u); found.append(u)
            if len(found) >= max_n:
                break
        return found

    def scrape(self, url):
        page = fetch(url, network_idle=True, wait=4000)
        html = page.html_content
        j = jsonld_real_estate(html)

        nd = _next_data(html)
        prop = (nd.get("props", {}).get("pageProps", {}) or {}).get("property", {}) or {}
        cc = prop.get("contactCard", {}) or {}
        seller = prop.get("seller", {}) or {}
        phones = cc.get("phones", {}) or {}

        nombre = first(cc.get("business_name"), prop.get("businessName"), cc.get("name"),
                       (f"{seller.get('first_name','')} {seller.get('last_name','')}".strip() or None))
        tel = first(phones.get("mobile"), phones.get("whatsapp"),
                    seller.get("phone_number"), seller.get("cel"), seller.get("whatsapp"))

        precio = first(prop.get("sellingPrice"), j.get("price"))
        moneda = first((prop.get("currency") or "").upper() or None, j.get("currency"))

        ubic = first(prop.get("street"), j.get("address"))
        if prop.get("externalNumber") and prop.get("street"):
            ubic = f"{prop.get('street')} {prop.get('externalNumber')}"

        return registro(
            portal=self.portal, pais=self.pais, url=url,
            id=str(prop.get("id")) if prop.get("id") else (re.search(r'-(\d+)$', url).group(1) if re.search(r'-(\d+)$', url) else None),
            operacion="venta" if "/venta" in url else ("renta" if "/renta" in url else "venta"),
            tipo=first(prop.get("typeOfProperty"), "departamento"),
            inmobiliaria=nombre,
            telefono=to_e164(tel, self.cc),
            perfil_inmobiliaria=(SITE + "/inmobiliaria/" + cc["permalink"]) if cc.get("permalink") else None,
            precio=precio, moneda=moneda,
            ubicacion=ubic,
            ciudad=first(prop.get("municipality"), j.get("locality")),
            zona=first(prop.get("neighborhood"), j.get("region")),
            m2_construidos=first(prop.get("construction"), j.get("floor_size")),
            m2_total=prop.get("land"),
            habitaciones=first(prop.get("rooms"), j.get("bedrooms") or j.get("rooms")),
            banos=first(prop.get("bathrooms"), j.get("baths")),
            estacionamientos=prop.get("parkingLots"),
        )


SCRAPER = CasasyTerrenos
