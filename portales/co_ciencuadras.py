"""Colombia — ciencuadras.com (Habi / grupo). Portal con Angular Universal.

El detalle inyecta el estado en <script id="detail-state" type="application/json">
con codificacion Angular TransferState (`&q;`->`"`). Dentro, la clave
`detail-property-<path>` trae TODO en texto plano:
  - dataStrip.realStateName (inmobiliaria) + dataStrip.redirectUrl (perfil)
  - generalData.whatsAppContact / advisorWhatsapp (telefono, formato "57-3151565366")
  - generalData.price, builtArea/totalArea, bedRoomNum, bathRoomNum, parkingNum,
    stratum, businessType, propertyType, cityName, neighborhoodName, localityName.

No requiere XHR de "ver telefono": el numero del asesor viene embebido.

Listado de detalle: /inmueble/<slug>-bogota-<id>
"""
import re, json
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.base import PortalScraper, registro
from core.fetcher import fetch
from core.extract import to_e164, first

SITE = "https://www.ciencuadras.com"


class Ciencuadras(PortalScraper):
    portal = "ciencuadras"
    pais = "Colombia"
    dominio = "ciencuadras.com"
    cc = "57"

    SEARCH = {
        "venta": SITE + "/venta/bogota/apartamento",
        "arriendo": SITE + "/arriendo/bogota/apartamento",
    }

    def search(self, operacion="venta", ciudad=None, max_n=5):
        url = self.SEARCH.get(operacion, self.SEARCH["venta"])
        page = fetch(url, network_idle=False, wait=5000)
        html = page.html_content or ""
        found, seen = [], set()
        for u in re.findall(r'/inmueble/[a-z0-9\-]+-\d{5,}', html):
            if u in seen:
                continue
            seen.add(u)
            found.append(SITE + u)
            if len(found) >= max_n:
                break
        return found

    def _state(self, html):
        m = re.search(r'<script id="detail-state"[^>]*>(.*?)</script>', html, re.S)
        if not m:
            return {}
        raw = m.group(1)
        dec = (raw.replace("&q;", '"').replace("&a;", "&")
                  .replace("&l;", "<").replace("&g;", ">").replace("&s;", "'"))
        dec = re.sub(r'&#(\d+);', lambda mm: chr(int(mm.group(1))), dec)
        try:
            data = json.loads(dec)
        except Exception:
            return {}
        # nodo con la propiedad
        for k, v in data.items():
            if k.startswith("detail-property-") and isinstance(v, dict) and v.get("generalData"):
                return v
        return {}

    def scrape(self, url):
        page = fetch(url, network_idle=False, wait=4000)
        html = page.html_content or ""
        node = self._state(html)
        gd = node.get("generalData", {}) or {}
        strip = node.get("dataStrip", {}) or {}

        pid = re.search(r'-(\d{5,})(?:\?|$)', url)
        telefono = first(gd.get("advisorWhatsapp"), gd.get("whatsAppContact"),
                         gd.get("advisoryPhone"),
                         (gd.get("phoneList") or [{}])[0].get("phone"))

        zona = first(gd.get("localityName"), gd.get("neighborhoodName"), gd.get("neighborhoodIntegrator"))

        return registro(
            portal=self.portal, pais=self.pais, url=url,
            id=str(gd.get("propertyId") or (pid.group(1) if pid else "")) or None,
            operacion=(gd.get("businessType") or ("venta" if "venta" in url else None) or "").lower() or None,
            tipo=(gd.get("propertyType") or ("apartamento" if "apartamento" in url else None)),
            inmobiliaria=first(strip.get("realStateName"), gd.get("advisoryName")),
            telefono=to_e164(telefono, self.cc),
            perfil_inmobiliaria=(SITE + strip["redirectUrl"]) if strip.get("redirectUrl") else None,
            precio=gd.get("price"), moneda="COP",
            ubicacion=gd.get("address"),
            ciudad=gd.get("cityName"),
            zona=zona,
            m2_total=first(gd.get("totalArea"), gd.get("builtArea")),
            m2_construidos=gd.get("builtArea"),
            habitaciones=gd.get("bedRoomNum"),
            banos=gd.get("bathRoomNum"),
            estacionamientos=gd.get("parkingNum"),
        )


SCRAPER = Ciencuadras
