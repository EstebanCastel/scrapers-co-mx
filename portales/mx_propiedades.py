"""México — mudafy.com.mx (REEMPLAZO de propiedades.com, que esta BLOQUEADO).

propiedades.com sirve un challenge JS proof-of-work ("adaptive"/F5) que el
StealthyFetcher no resuelve (listado y detalle devuelven ~1.6KB de la pagina de
reto). Por eso este modulo `mx_propiedades` apunta a mudafy.com.mx, una proptech
mexicana (Next.js / app router) que SI expone telefono del anunciante.

mudafy.com.mx:
  - Listado venta:  /venta/departamentos          (detalle: /departamentos/<slug>-<id>)
  - Listado renta:  /renta/departamentos
  - Detalle: JSON-LD (Product/Apartment) con price, address, floorSize, bedrooms,
    baths; y el estado de la app en chunks `self.__next_f.push([1,"..."])` con el
    bloque `publication_broker_agent`: {name, phone} = inmobiliaria + telefono del
    anunciante (real, +52...). Tambien `publication_broker` (inmobiliaria padre).
"""
import re, json
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.base import PortalScraper, registro
from core.fetcher import fetch
from core.extract import jsonld_real_estate, to_e164, first

SITE = "https://mudafy.com.mx"


class Propiedades(PortalScraper):
    portal = "mudafy"
    pais = "México"
    dominio = "mudafy.com.mx"
    cc = "52"

    SEARCH = {
        "venta": SITE + "/venta/departamentos",
        "arriendo": SITE + "/renta/departamentos",
        "renta": SITE + "/renta/departamentos",
    }

    def search(self, operacion="venta", ciudad=None, max_n=5):
        url = self.SEARCH.get(operacion, self.SEARCH["venta"])
        page = fetch(url, network_idle=False, wait=4000)
        html = page.html_content or ""
        found, seen = [], set()
        # detalle: /<tipo>/<slug>-<id>  (tipo: departamentos, casas, condominios...)
        for m in re.findall(r'/(?:departamentos|casas|condominios|oficinas|comercios|lotes)/[a-z0-9\-]+-\d{4,}', html):
            pid = re.search(r'-(\d{4,})$', m).group(1)
            if pid in seen:
                continue
            seen.add(pid)
            found.append(SITE + m)
            if len(found) >= max_n:
                break
        return found

    @staticmethod
    def _blob(html):
        chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', html, re.S)
        raw = "".join(chunks)
        try:
            return json.loads('"' + raw + '"')
        except Exception:
            return raw.encode().decode("unicode_escape", "ignore")

    @staticmethod
    def _agent(blob):
        """Devuelve (nombre, telefono) del anunciante: publication_broker_agent."""
        m = re.search(r'"publication_broker_agent"\s*:\s*\{(.*?)\}', blob, re.S)
        seg = m.group(1) if m else ""
        nombre = None
        tel = None
        if seg:
            mn = re.search(r'"name"\s*:\s*"([^"]+)"', seg)
            nombre = mn.group(1) if mn else None
            mt = re.search(r'"phone"\s*:\s*"(\+?\d[\d]{6,})"', seg)
            tel = mt.group(1) if mt else None
        # fallback: publication_broker (inmobiliaria) name
        if not nombre:
            mb = re.search(r'"publication_broker"\s*:\s*\{[^}]*?"name"\s*:\s*"([^"]+)"', blob)
            nombre = mb.group(1) if mb else None
        return nombre, tel

    def scrape(self, url):
        page = fetch(url, network_idle=False, wait=4000)
        html = page.html_content or ""
        j = jsonld_real_estate(html)
        blob = self._blob(html)
        nombre, tel = self._agent(blob)

        pid = re.search(r'-(\d{4,})(?:[/?#]|$)', url)
        tipo = "departamento"
        mt = re.search(r'mudafy\.com\.mx/([a-z]+)/', url)
        if mt:
            tipo = mt.group(1).rstrip("s")

        return registro(
            portal=self.portal, pais=self.pais, url=url,
            id=pid.group(1) if pid else None,
            operacion="venta" if "-en-venta-" in url or "/venta" in url else ("arriendo" if "-en-renta-" in url or "/renta" in url else None),
            tipo=tipo,
            inmobiliaria=nombre,
            telefono=to_e164(tel, self.cc),
            precio=j.get("price"),
            moneda=j.get("currency") or ("MXN" if j.get("price") else None),
            ubicacion=j.get("address"), ciudad=j.get("locality"), zona=j.get("region"),
            m2_construidos=j.get("floor_size"),
            habitaciones=j.get("bedrooms") or j.get("rooms"),
            banos=j.get("baths"),
        )


SCRAPER = Propiedades
