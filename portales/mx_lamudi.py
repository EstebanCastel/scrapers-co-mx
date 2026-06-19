"""México — lamudi.com.mx (Lamudi / Lifull Connect). Portal #2 de México.

Listado: /distrito-federal/departamento/for-sale/  (links de detalle /detalle/<id>)
Detalle: JSON-LD @type=Apartment (address, floorSize, bedrooms, baths) + precio
("price"/"priceCurrency" embebido). La inmobiliaria y el telefono vienen en el
HTML renderizado dentro del bloque #view-phone-result-agency (aunque oculto):
  <span class="agency__name">NOMBRE</span>
  <a href="tel:+52..." class="agency__phone">+52...</a>
"""
import re, json
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.base import PortalScraper, registro
from core.fetcher import fetch
from core.extract import iter_jsonld, to_e164, first

SITE = "https://www.lamudi.com.mx"


def _addr(a):
    """address de JSON-LD; addressCountry puede ser dict."""
    if isinstance(a, str):
        return a, None, None
    if not isinstance(a, dict):
        return None, None, None
    parts = [a.get("streetAddress"), a.get("addressLocality"), a.get("addressRegion")]
    parts = [p for p in parts if isinstance(p, str) and p]
    return (", ".join(parts) or None), a.get("addressLocality"), a.get("addressRegion")


class Lamudi(PortalScraper):
    portal = "lamudi"
    pais = "México"
    dominio = "lamudi.com.mx"
    cc = "52"

    SEARCH = {
        "venta": SITE + "/distrito-federal/departamento/for-sale/",
        "renta": SITE + "/distrito-federal/departamento/for-rent/",
    }

    def search(self, operacion="venta", ciudad=None, max_n=5):
        url = self.SEARCH.get(operacion, self.SEARCH["venta"])
        page = fetch(url, network_idle=True, wait=3000)
        html = page.html_content
        found, seen = [], set()
        for m in re.findall(r'/detalle/[a-z0-9\-]+', html):
            u = SITE + m
            if u not in seen:
                seen.add(u); found.append(u)
            if len(found) >= max_n:
                break
        return found

    def scrape(self, url):
        page = fetch(url, network_idle=True, wait=3000)
        html = page.html_content

        # JSON-LD: tomar el objeto de inmueble (Apartment/House/Residence...)
        apt = {}
        for o in iter_jsonld(html):
            t = o.get("@type", "")
            t = " ".join(t) if isinstance(t, list) else str(t)
            if any(x in t for x in ("Apartment", "House", "Residence", "SingleFamily", "Product", "Place")):
                apt = o
                break

        ubic, ciudad, zona = _addr(apt.get("address"))
        fs = apt.get("floorSize")
        m2 = fs.get("value") if isinstance(fs, dict) else fs

        # precio: offers o "price"/"priceCurrency" embebidos en la pagina
        precio = moneda = None
        off = apt.get("offers")
        if isinstance(off, dict):
            precio = off.get("price"); moneda = off.get("priceCurrency")
        if not precio:
            mp = re.search(r'"price"\s*:\s*"?([\d.]+)"?', html)
            if mp:
                precio = mp.group(1)
            mc = re.search(r'"priceCurrency"\s*:\s*"?([A-Z]{3})"?', html)
            moneda = mc.group(1) if mc else moneda
        if not moneda and precio:
            moneda = "MXN"

        # inmobiliaria + telefono: bloque #view-phone-result-agency (principal)
        nombre = tel = None
        mblock = re.search(r'id="view-phone-result-agency".*?(?=<div\s+id="similar|</body|$)', html, re.S)
        block = mblock.group(0) if mblock else html
        mn = re.search(r'class="agency__name"[^>]*>([^<]+)<', block)
        if mn:
            nombre = mn.group(1).strip()
        mt = re.search(r'href="tel:(\+?\d{7,})"', block)
        if mt:
            tel = mt.group(1)
        # fallbacks globales
        if not nombre:
            mn = re.search(r'class="agency__name"[^>]*>([^<]+)<', html)
            nombre = mn.group(1).strip() if mn else None
        if not tel:
            mt = re.search(r'href="tel:(\+?\d{7,})"', html)
            tel = mt.group(1) if mt else None

        pid = re.search(r'/detalle/(.+)$', url)
        return registro(
            portal=self.portal, pais=self.pais, url=url,
            id=pid.group(1) if pid else None,
            operacion="venta" if ("for-sale" in url or "venta" in url) else ("renta" if ("for-rent" in url or "renta" in url) else "venta"),
            tipo="departamento",
            inmobiliaria=nombre,
            telefono=to_e164(tel, self.cc),
            precio=precio, moneda=moneda,
            ubicacion=ubic, ciudad=ciudad, zona=zona,
            m2_construidos=m2,
            habitaciones=apt.get("numberOfBedrooms"),
            banos=apt.get("numberOfBathroomsTotal"),
        )


SCRAPER = Lamudi
