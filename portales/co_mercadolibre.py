"""Colombia — lahaus.com (REEMPLAZO de Mercado Libre CO).

Mercado Libre CO (inmuebles.mercadolibre.com.co) NO publica el telefono del
vendedor: el contacto es por mensajeria interna, asi que `telefono` salia siempre
en None. Por la regla del encargo (si no hay telefono, reemplazar por otro portal
colombiano con telefono) este modulo `co_mercadolibre` apunta a lahaus.com, una
proptech colombiana cuyo detalle SI expone telefono de contacto (linea de la
inmobiliaria/lahaus) ademas de precio, area, habitaciones y banos.

lahaus.com:
  - Listado: /venta/apartamentos/<ciudad>-colombia  -> detalle /pd/<ciudad>/<slug>
  - Detalle: JSON-LD RealEstateListing (price, floorSize, baths, name) +
    tel:/wa.me con el telefono de contacto.
NOTA: lahaus comercializa sobre todo proyectos de obra nueva (venta); no maneja
arriendo, por lo que la operacion practica es venta (la entrada "arriendo" del
SEARCH apunta a otra ciudad para variar la muestra).
"""
import re
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.base import PortalScraper, registro
from core.fetcher import fetch
from core.extract import jsonld_real_estate, to_e164, first

SITE = "https://www.lahaus.com"


class MercadoLibreCO(PortalScraper):
    portal = "lahaus"
    pais = "Colombia"
    dominio = "lahaus.com"
    cc = "57"

    SEARCH = {
        "venta": SITE + "/venta/apartamentos/bogota-colombia",
        "arriendo": SITE + "/venta/apartamentos/medellin-colombia",
        "renta": SITE + "/venta/apartamentos/medellin-colombia",
    }

    def search(self, operacion="venta", ciudad=None, max_n=5):
        url = self.SEARCH.get(operacion, self.SEARCH["venta"])
        page = fetch(url, network_idle=False, wait=5000)
        html = page.html_content or ""
        found, seen = [], set()
        for m in re.findall(r'/pd/[a-z\-]+/[a-z0-9\-]{4,}', html):
            if m in seen:
                continue
            seen.add(m)
            found.append(SITE + m)
            if len(found) >= max_n:
                break
        return found

    def scrape(self, url):
        page = fetch(url, network_idle=False, wait=4000)
        html = page.html_content or ""
        j = jsonld_real_estate(html)

        tel = j.get("telephone")
        if not tel:
            mt = re.search(r'href="tel:(\+?\d[\d\s\-]{6,})"', html)
            tel = mt.group(1) if mt else None
        if not tel:
            mt = re.search(r'(?:wa\.me/|api\.whatsapp\.com/send\?phone=)(\+?\d{8,})', html)
            tel = mt.group(1) if mt else None

        md = re.search(r'"developer[^"]*"\s*:\s*"([^"]+)"', html)
        nombre = first(md.group(1) if md else None, j.get("name"), "Lahaus")

        precio = j.get("price")
        if not precio:
            mp = re.search(r'"price"\s*:\s*"?([\d.]+)"?', html)
            precio = mp.group(1) if mp else None

        slug = re.search(r'/pd/[a-z\-]+/([a-z0-9\-]+)', url)
        ciudad = re.search(r'/pd/([a-z\-]+)/', url)
        return registro(
            portal=self.portal, pais=self.pais, url=url,
            id=slug.group(1) if slug else None,
            operacion="venta",
            tipo="apartamento",
            inmobiliaria=nombre,
            telefono=to_e164(tel, self.cc),
            precio=precio, moneda=first(j.get("currency"), "COP"),
            ubicacion=j.get("address"),
            ciudad=(ciudad.group(1).replace("-", " ").title() if ciudad else None),
            zona=j.get("region"),
            m2_construidos=j.get("floor_size"),
            habitaciones=j.get("bedrooms") or j.get("rooms"),
            banos=j.get("baths"),
        )


SCRAPER = MercadoLibreCO
