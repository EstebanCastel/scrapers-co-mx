"""México — inmuebles24.com (Navent). Portal #1 de México."""
import re
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.base import PortalScraper, registro
from core.fetcher import fetch
from core.extract import jsonld_real_estate, to_e164

SITE = "https://www.inmuebles24.com"


class Inmuebles24(PortalScraper):
    portal = "inmuebles24"
    pais = "México"
    dominio = "inmuebles24.com"
    cc = "52"

    SEARCH = {
        "venta": SITE + "/departamentos-en-venta-en-monterrey.html",
        "renta": SITE + "/departamentos-en-renta-en-monterrey.html",
    }

    def search(self, operacion="venta", ciudad=None, max_n=5):
        url = self.SEARCH.get(operacion, self.SEARCH["venta"])
        page = fetch(url)
        html = page.html_content
        found, seen = [], set()
        for u in re.findall(r'/propiedades/(?:clasificado/)?[a-z0-9\-]+-\d+\.html', html):
            if u not in seen:
                seen.add(u); found.append(SITE + u)
            if len(found) >= max_n:
                break
        return found

    def scrape(self, url):
        captured = {}

        def page_action(page):
            html = page.content()
            captured["html"] = html
            m = re.search(r'"publisherId"\s*:\s*"(\d+)"\s*,\s*"name"\s*:\s*"([^"]+)"(?:\s*,\s*"url"\s*:\s*"([^"]+)")?', html)
            if m:
                captured["pid"], captured["name"], captured["purl"] = m.group(1), m.group(2), m.group(3)
            return page

        page = fetch(url, page_action=page_action)
        html = captured.get("html") or page.html_content
        j = jsonld_real_estate(html)
        pid = re.search(r"-(\d+)\.html", url)

        return registro(
            portal=self.portal, pais=self.pais, url=url,
            id=pid.group(1) if pid else None,
            operacion="venta" if "venta" in url else ("renta" if "renta" in url else None),
            tipo=("departamento" if "departamento" in url else ("casa" if "casa" in url else None)),
            inmobiliaria=captured.get("name"),
            telefono=to_e164(j.get("telephone"), self.cc),
            perfil_inmobiliaria=(SITE + captured["purl"]) if captured.get("purl", "").startswith("/") else captured.get("purl"),
            precio=j.get("price"), moneda=j.get("currency"),
            ubicacion=j.get("address"), ciudad=j.get("locality"), zona=j.get("region"),
            m2_construidos=j.get("floor_size"),
            habitaciones=j.get("bedrooms") or j.get("rooms"),
            banos=j.get("baths"),
        )


SCRAPER = Inmuebles24
