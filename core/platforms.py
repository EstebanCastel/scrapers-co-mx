"""Plataformas multi-país reutilizables.

Varios portales son LA MISMA plataforma operando en distintos países
(Properati y Mercado Libre Inmuebles en casi toda LATAM). En vez de reescribir,
cada módulo de portal hereda de estas bases y solo fija SITE/cc/ciudad.

La lógica de extracción aquí está copiada de los módulos ya VALIDADOS
(ar_properati, ar_mercadolibre).
"""
import re
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.base import PortalScraper, registro
from core.fetcher import fetch
from core.extract import jsonld_real_estate, iter_jsonld, to_e164, first


# --------------------------------------------------------------------------
# Properati (Lifull Connect) — properati.com.<tld>
# Detalle renderizado con atributos data-test y modal "Ver teléfono".
# --------------------------------------------------------------------------
class ProperatiBase(PortalScraper):
    portal = "properati"
    moneda_local = None          # ej "COP", "ARS"
    ciudad_slug = "bogota"       # slug de la ciudad para el listado

    @property
    def SITE(self):
        return f"https://www.{self.dominio}"

    def search(self, operacion="venta", ciudad=None, max_n=5):
        op = "venta" if operacion in ("venta", "comprar") else "arriendo"
        slug = ciudad or self.ciudad_slug
        host = re.escape(self.dominio)
        # el slug del tipo varía por país: departamento (la mayoría) vs apartamento (CO)
        for tipo in ("departamento", "apartamento"):
            url = f"{self.SITE}/s/{slug}/{tipo}/{op}"
            page = fetch(url)
            html = page.html_content
            found, seen = [], set()
            for u in re.findall(r'href="(https://www\.' + host + r'/detalle/[a-z0-9\-]+)"', html):
                if u not in seen:
                    seen.add(u); found.append(u)
                if len(found) >= max_n:
                    break
            if found:
                return found
        return []

    def _dt(self, body, name):
        m = re.search(r'data-test="' + name + r'"[^>]*>([\s\S]*?)</', body)
        if m:
            txt = re.sub(r"<[^>]+>|\s+", " ", m.group(1)).strip()
            if txt:
                return txt
            tail = body[m.end():m.end() + 120]
            m2 = re.search(r'<span[^>]*>\s*([^<]+?)\s*</span>', tail)
            if m2:
                return m2.group(1).strip()
        return None

    def _num(self, s):
        if not s:
            return None
        m = re.search(r"(\d+)", s)
        return m.group(1) if m else None

    def scrape(self, url):
        page = fetch(url)
        html = page.html_content
        b = html.find("<body")
        body = html[b:] if b > 0 else html

        precio = moneda = None
        m = re.search(r'data-test="listing-price"[^>]*>\s*([A-Z$]{1,4})?\s*([\d.\,]+)', body)
        if m:
            cur = (m.group(1) or "").upper()
            moneda = "USD" if ("USD" in cur or "U$" in cur) else (self.moneda_local if ("$" in cur or not cur) else cur)
            precio = re.sub(r"\D", "", m.group(2))

        tel = None
        m = re.search(r'class="phone-number"[^>]*>\s*<span>\s*(\+?[\d\s\-]{8,})\s*</span>', body)
        if m:
            tel = m.group(1)
        agency = self._dt(body, "agency-name")

        purl = None
        m = re.search(r'href="(/inmobiliaria/[a-z0-9\-]+)"', body)
        if m:
            purl = self.SITE + m.group(1)

        ciudad = zona = None
        bc = re.search(r'data-test="breadcrumb"[^>]*>([\s\S]*?)</nav>', body)
        if bc:
            parts = [re.sub(r"\s+", " ", x).strip() for x in re.findall(r">([^<>]{2,40})<", bc.group(1))]
            parts = [p for p in parts if p]
            if len(parts) >= 4:
                ciudad, zona = parts[-2], parts[-1]
            elif parts:
                zona = parts[-1]
        ubic = ", ".join([p for p in (zona, ciudad) if p]) or None
        pid = re.search(r"/detalle/([a-z0-9\-]+)", url)

        def txt_num(pat):
            mm = re.search(pat, body, re.I)
            return mm.group(1) if mm else None

        m2_cub = self._num(self._dt(body, "floor-area-value"))
        m2_tot = self._num(self._dt(body, "plot-area-value"))
        hab = self._num(self._dt(body, "bedrooms-value")) or txt_num(r"(\d+)\s*(?:habitacion|alcoba|dormitorio|recamara)")
        ban = self._num(self._dt(body, "full-bathrooms-value")) or txt_num(r"(\d+)\s*baño")

        return registro(
            portal=self.portal, pais=self.pais, url=url,
            id=pid.group(1) if pid else None,
            operacion=first((self._dt(body, "operation-type-value") or "").lower() or None,
                            "venta" if "venta" in url else None),
            tipo=(self._dt(body, "property-type-value") or "").lower() or None,
            inmobiliaria=agency, telefono=to_e164(tel, self.cc), perfil_inmobiliaria=purl,
            precio=precio, moneda=moneda,
            ubicacion=ubic, ciudad=ciudad, zona=zona,
            m2_total=first(m2_tot, m2_cub), m2_construidos=m2_cub,
            habitaciones=hab, banos=ban,
        )


# --------------------------------------------------------------------------
# Mercado Libre Inmuebles — inmuebles.mercadolibre.com.<tld>
# NO expone teléfono (contacto por mensajería interna). Extrae todo lo demás.
# --------------------------------------------------------------------------
class MercadoLibreBase(PortalScraper):
    portal = "mercadolibre"
    id_prefix = "MLA"             # MLA(ar) MCO(co) MLC(cl) MLU(uy) MLV(ve) MLM(mx) MLB(br)
    ciudad_path = "capital-federal"

    @property
    def LISTADO(self):
        return f"https://{self.dominio}"

    def search(self, operacion="venta", ciudad=None, max_n=5):
        op = "venta" if operacion in ("venta", "comprar") else "alquiler"
        url = f"{self.LISTADO}/departamentos/{op}/{ciudad or self.ciudad_path}/"
        page = fetch(url, network_idle=False, wait=5000,
                     wait_selector="a.ui-search-link, a.poly-component__title")
        html = page.html_content
        found, seen = [], set()
        pref = self.id_prefix
        for u in re.findall(r'href="(https?://[a-z0-9.\-]*mercadolibre\.[a-z.]+/' + pref + r'-?\d+[^"\']*)"', html):
            u = u.split("#")[0]
            key = re.search(pref + r"-?\d+", u)
            key = key.group(0) if key else u
            if "/noindex/" in u:
                continue
            if key not in seen:
                seen.add(key); found.append(u)
            if len(found) >= max_n:
                break
        return found

    def _spec(self, body, label):
        m = re.search(r'andes-table__header__container">' + re.escape(label) +
                      r'</div></th>\s*<td[^>]*>\s*(?:<span[^>]*>)?\s*([^<]+)', body)
        return m.group(1).strip() if m else None

    def _num(self, s):
        if not s:
            return None
        m = re.search(r"\d+(?:\s*a\s*\d+)?", str(s))
        return m.group(0) if m else None

    def _breadcrumb(self, html):
        for obj in iter_jsonld(html):
            if obj.get("@type") == "BreadcrumbList":
                names = []
                for e in obj.get("itemListElement", []):
                    it = e.get("item")
                    n = it.get("name") if isinstance(it, dict) else e.get("name")
                    if n:
                        names.append(n)
                return names
        return []

    def scrape(self, url):
        page = fetch(url, network_idle=False, wait=5000,
                     wait_selector=".andes-table, .ui-pdp-price__second-line, h1.ui-pdp-title")
        html = page.html_content
        b = html.find("<body")
        body = html[b:] if b > 0 else html
        j = jsonld_real_estate(html)
        bc = self._breadcrumb(html)
        loc_parts = [p for p in bc if p not in ("Inmuebles", "Departamentos", "Casas",
                                                "Venta", "Alquiler", "Emprendimientos", "PH")]
        ciudad = loc_parts[-2] if len(loc_parts) >= 2 else (loc_parts[0] if loc_parts else None)
        zona = loc_parts[-1] if loc_parts else None
        ubic = ", ".join(dict.fromkeys([p for p in (zona, ciudad) if p])) or None
        mid = re.search(self.id_prefix + r"-?\d+", url)

        return registro(
            portal=self.portal, pais=self.pais, url=url,
            id=mid.group(0) if mid else None,
            operacion="venta" if "venta" in url.lower() else ("alquiler" if "alquiler" in url.lower() else None),
            tipo="departamento" if "departamento" in url else None,
            inmobiliaria=None, telefono=None,   # ML: contacto por mensajería interna
            precio=j.get("price"), moneda=j.get("currency"),
            ubicacion=ubic, ciudad=ciudad, zona=zona,
            m2_total=self._num(self._spec(body, "Superficie total")),
            m2_construidos=self._num(self._spec(body, "Superficie cubierta")) or j.get("floor_size"),
            habitaciones=self._num(self._spec(body, "Dormitorios") or self._spec(body, "Ambientes")),
            banos=self._num(self._spec(body, "Baños")),
            estacionamientos=self._num(self._spec(body, "Cocheras")),
        )
