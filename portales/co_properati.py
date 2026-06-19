"""Colombia — properati.com.co (grupo Lifull Connect / Proppit).

Es una app Angular Universal renderizada en servidor (SSR): el detalle NO trae
JSON-LD ni __NEXT_DATA__, pero SÍ trae el dato del anunciante y el telefono en
HTML plano:
  - <div class="agency-name">...</div>  (inmobiliaria / anunciante)
  - <div class="phone-number"><span>+57...</span></div> y el link de WhatsApp
  - atributos data-test: bedrooms-value, full-bathrooms-value, half-bathrooms-value,
    area-value, floor-area-value, property-type-value, operation-type-value,
    stratum-value, construction-year-value, floor-value
  - data-test="listing-price" para el precio
  - pageData.mapData.adLocationData (locality/district/province/address)

El telefono del anunciante viene EN CLARO: no hace falta XHR de "ver telefono".

Listado de detalle: /detalle/<hash>
"""
import re, json
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.base import PortalScraper, registro
from core.fetcher import fetch
from core.extract import to_e164, first

SITE = "https://www.properati.com.co"


class Properati(PortalScraper):
    portal = "properati"
    pais = "Colombia"
    dominio = "properati.com.co"
    cc = "57"

    SEARCH = {
        "venta": SITE + "/s/bogota-d-c-colombia/apartamento/venta",
        "arriendo": SITE + "/s/bogota-d-c-colombia/apartamento/arriendo",
    }

    def search(self, operacion="venta", ciudad=None, max_n=5):
        url = self.SEARCH.get(operacion, self.SEARCH["venta"])
        page = fetch(url, network_idle=False, wait=5000)
        html = page.html_content or ""
        found, seen = [], set()
        for u in re.findall(r'(?:https://www\.properati\.com\.co)?/detalle/[a-z0-9\-]+', html):
            u = u if u.startswith("http") else SITE + u
            if u in seen:
                continue
            seen.add(u)
            found.append(u)
            if len(found) >= max_n:
                break
        return found

    @staticmethod
    def _dt(html, name):
        """Valor de un atributo data-test="<name>-value"."""
        m = re.search(r'data-test="%s-value"[^>]*>([^<]+)<' % re.escape(name), html)
        if not m:
            # a veces el valor esta en un <span> hermano (p.ej. area)
            m = re.search(r'data-test="%s-value"[^>]*>\s*</[^>]+>\s*<span>([^<]+)</span>' % re.escape(name), html)
        return m.group(1).strip() if m else None

    @staticmethod
    def _num(s):
        if not s:
            return None
        m = re.search(r'\d[\d.,]*', s)
        return m.group(0).replace(".", "").replace(",", "") if m else None

    def _pagedata(self, html):
        m = re.search(r'let pageData = (\{.*?\});', html, re.S)
        if not m:
            return {}
        txt = m.group(1)
        # normaliza claves sin comillas a JSON
        txt = re.sub(r'([{,]\s*)([A-Za-z_][A-Za-z0-9_]*)\s*:', r'\1"\2":', txt)
        txt = re.sub(r',\s*([}\]])', r'\1', txt)
        try:
            return json.loads(txt)
        except Exception:
            return {}

    def scrape(self, url):
        page = fetch(url, network_idle=False, wait=4000)
        html = page.html_content or ""

        pd = self._pagedata(html)
        loc = (pd.get("mapData") or {}).get("adLocationData") or {}

        # telefono: span de phone-number o link de whatsapp
        tel = None
        m = re.search(r'class="phone-number"[^>]*>\s*<span>([^<]+)</span>', html)
        if m:
            tel = m.group(1)
        if not tel:
            m = re.search(r'api\.whatsapp\.com/send\?phone=(\+?\d{8,})', html)
            if m:
                tel = m.group(1)

        agency = None
        m = re.search(r'class="agency-name"[^>]*>([^<]+)<', html)
        if m:
            agency = m.group(1).strip()

        # precio
        precio = None
        m = re.search(r'data-test="listing-price"[^>]*>\s*\$?\s*([\d.,]+)', html)
        if m:
            precio = m.group(1).replace(".", "").replace(",", "")

        area = self._num(self._dt(html, "area"))
        floor_area = self._num(self._dt(html, "floor-area"))
        half_baths = self._num(self._dt(html, "half-bathrooms"))
        full_baths = self._num(self._dt(html, "full-bathrooms"))
        banos = full_baths
        if banos and half_baths and half_baths != "0":
            banos = f"{banos}+{half_baths}"

        # garajes/parqueaderos: a veces solo en la descripcion
        gar = None
        mg = re.search(r'(\d+)\s*(?:parqueadero|garaje|estacionamiento)', html, re.I)
        if mg:
            gar = mg.group(1)

        pid = re.search(r'/detalle/([a-z0-9\-]+)', url)

        return registro(
            portal=self.portal, pais=self.pais, url=url,
            id=pid.group(1) if pid else None,
            operacion=first((self._dt(html, "operation-type") or "").lower() or None,
                            "venta" if "venta" in url else None),
            tipo=first(self._dt(html, "property-type"), "apartamento" if "apartamento" in url else None),
            inmobiliaria=agency,
            telefono=to_e164(tel, self.cc),
            precio=precio, moneda="COP",
            ubicacion=loc.get("address"),
            ciudad=first(loc.get("locality"), loc.get("district")),
            zona=first(loc.get("district"), loc.get("province")),
            m2_total=first(floor_area, area),
            m2_construidos=first(area, floor_area),
            habitaciones=self._num(self._dt(html, "bedrooms")),
            banos=banos,
            estacionamientos=gar,
        )


SCRAPER = Properati
