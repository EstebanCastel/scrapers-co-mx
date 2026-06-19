"""Colombia — REEMPLAZO de Fincaraíz.

Fincaraíz (fincaraiz.com.co, plataforma InfoCasas) NO expone el teléfono real:
owner.masked_phone llega como "+5731" (+57 + 2 dígitos) y owner.whatsapp_phone es
null. Los botones "Llamar"/"WhatsApp" sólo disparan píxeles de HubSpot; el único
XHR de backend es un GraphQL de banners. El número está gated tras un formulario
de lead (nombre + email). VERIFICADO EN VIVO (2026-06): imposible obtener el
teléfono sin dejar datos de contacto.

Como el teléfono es obligatorio, este módulo se reescribe para apuntar a
metrocuadrado.com (proptech de La Galería Inmobiliaria), que SÍ trae el teléfono
del anunciante embebido en el estado de la página (chunks self.__next_f), sin
lead-gate: `contactPhone` / `whatsapp`, junto con `companyName`, `area`/`areac`,
`rooms`, `bathrooms`, `garages`, `city`, `zone`, `neighborhood`, `salePrice`.

Listado de detalle: /inmueble/<slug>/<id>-M<num>  (los /proyecto/ se ignoran).
"""
import re, json
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.base import PortalScraper, registro
from core.fetcher import fetch
from core.extract import to_e164, first

SITE = "https://www.metrocuadrado.com"


class Fincaraiz(PortalScraper):
    # Identidad del REEMPLAZO: el portal real ahora es Metrocuadrado.
    portal = "metrocuadrado"
    pais = "Colombia"
    dominio = "metrocuadrado.com"
    cc = "57"

    SEARCH = {
        "venta": SITE + "/apartamento/venta/bogota/",
        "arriendo": SITE + "/apartamento/arriendo/bogota/",
    }

    def search(self, operacion="venta", ciudad=None, max_n=5):
        url = self.SEARCH.get(operacion, self.SEARCH["venta"])
        page = fetch(url, network_idle=False, wait=5000)
        html = page.html_content or ""
        found, seen = [], set()
        # detalle: /inmueble/<slug>/<companyId>-M<num>  (excluir /proyecto/)
        for u in re.findall(r'/inmueble/[a-z0-9\-]+/[0-9A-Za-z\-]+', html):
            if u in seen:
                continue
            seen.add(u)
            found.append(SITE + u)
            if len(found) >= max_n:
                break
        return found

    def _blob(self, html):
        """Reconstruye el texto de los chunks self.__next_f y decodifica escapes JSON."""
        chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', html, re.S)
        if not chunks:
            return ""
        raw = "".join(chunks)
        try:
            return json.loads('"' + raw + '"')
        except Exception:
            return raw.encode().decode("unicode_escape", "ignore")

    @staticmethod
    def _s(blob, key):
        m = re.search(r'"%s"\s*:\s*"([^"]*)"' % re.escape(key), blob)
        return m.group(1) if m else None

    @staticmethod
    def _n(blob, key):
        m = re.search(r'"%s"\s*:\s*"?(-?\d+(?:\.\d+)?)"?' % re.escape(key), blob)
        return m.group(1) if m else None

    @staticmethod
    def _nested(blob, key, sub="nombre"):
        m = re.search(r'"%s"\s*:\s*\{[^}]*?"%s"\s*:\s*"([^"]*)"' % (re.escape(key), re.escape(sub)), blob)
        return m.group(1) if m else None

    def scrape(self, url):
        page = fetch(url, network_idle=False, wait=4000)
        html = page.html_content or ""
        blob = self._blob(html)

        mid = re.search(r'/([0-9A-Za-z]+-M[0-9A-Za-z]+)(?:\?|$)', url) or re.search(r'/([^/?]+)(?:\?|$)', url)

        telefono = self._s(blob, "contactPhone") or self._s(blob, "whatsapp")
        precio = self._n(blob, "salePrice") or self._n(blob, "price")
        rentp = self._n(blob, "rentPrice")
        if (not precio or precio == "0") and rentp and rentp != "0":
            precio = rentp

        ciudad = self._nested(blob, "city") or self._nested(blob, "city", "name")
        zona = self._nested(blob, "zone") or self._nested(blob, "sector")
        if not zona:
            zona = self._s(blob, "neighborhood")

        operacion = first(self._s(blob, "businessType"),
                          "venta" if "venta" in url.lower() else ("arriendo" if "arriendo" in url.lower() else None))
        tipo = self._nested(blob, "propertyType")

        return registro(
            portal=self.portal, pais=self.pais, url=url,
            id=mid.group(1) if mid else None,
            operacion=(operacion or "").lower() or None,
            tipo=(tipo or ("apartamento" if "apartamento" in url.lower() else None)),
            inmobiliaria=self._s(blob, "companyName"),
            telefono=to_e164(telefono, self.cc),
            perfil_inmobiliaria=self._s(blob, "companyLink"),
            precio=precio, moneda="COP",
            ubicacion=first(self._s(blob, "neighborhood"), self._s(blob, "subtitle"), self._s(blob, "companyAddress")),
            ciudad=ciudad, zona=zona,
            m2_total=self._n(blob, "areac") or self._n(blob, "area"),
            m2_construidos=self._n(blob, "area"),
            habitaciones=self._n(blob, "rooms"),
            banos=self._n(blob, "bathrooms"),
            estacionamientos=self._n(blob, "garages"),
        )


SCRAPER = Fincaraiz
