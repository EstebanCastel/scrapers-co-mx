"""Helpers de extraccion: JSON-LD schema.org y utilidades de telefono/numeros.

Muchos portales inmobiliarios incrustan schema.org (RealEstateListing, Residence,
Apartment, House, Product, Offer...) con campos: telephone, address,
numberOfRooms, numberOfBathroomsTotal, floorSize, price, priceCurrency.
Estos helpers los aprovechan; cada portal agrega su logica especifica encima.
"""
import re, json

# emails de assets/tracking/placeholders que NO son contacto real del anunciante
_EMAIL_BASURA = (
    ".png", ".jpg", ".jpeg", ".svg", ".gif", ".webp", "@2x", "sentry", "wixpress",
    "example.", "@example", "ejemplo.com", "mail.com", "domain.com", "@sentry",
    "@email.com", "tu-email", "your-email", "noreply", "no-reply",
)
_EMAIL_RE = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')


def extract_email(html):
    """Extrae el email de contacto del anunciante si el portal lo expone.
    Prioriza: mailto: > JSON-LD "email" > regex en el HTML. Descarta basura.
    Devuelve None si no hay un email real."""
    if not html:
        return None

    def limpio(e):
        e = (e or "").strip().strip('"\'<>').split("?")[0]
        low = e.lower()
        if "@" not in low or "." not in low.split("@")[-1]:
            return None
        if any(b in low for b in _EMAIL_BASURA):
            return None
        return e

    # 1) mailto: (el más fiable; es un enlace de contacto directo)
    for m in re.findall(r'mailto:([^"\'>\s?]+)', html):
        e = limpio(m)
        if e:
            return e
    # 2) JSON-LD / JSON embebido "email":"..."
    for m in re.findall(r'"email"\s*:\s*"([^"]+)"', html):
        e = limpio(m)
        if e:
            return e
    # 3) cualquier email plausible en el HTML (último recurso)
    for m in _EMAIL_RE.findall(html):
        e = limpio(m)
        if e:
            return e
    return None


def iter_jsonld(html):
    """Devuelve todos los objetos JSON-LD de la pagina (aplanando @graph y listas)."""
    out = []
    for m in re.finditer(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html, re.S):
        raw = m.group(1).strip()
        try:
            data = json.loads(raw)
        except Exception:
            # intento limpiar comas finales / control chars
            try:
                data = json.loads(re.sub(r",\s*([}\]])", r"\1", raw))
            except Exception:
                continue
        items = data if isinstance(data, list) else [data]
        for it in items:
            if isinstance(it, dict) and "@graph" in it and isinstance(it["@graph"], list):
                out.extend([g for g in it["@graph"] if isinstance(g, dict)])
            elif isinstance(it, dict):
                out.append(it)
    return out


def find_in_jsonld(html, keys):
    """Busca recursivamente la primera aparicion de cualquiera de `keys`."""
    found = {}
    def rec(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in keys and k not in found and not isinstance(v, (dict, list)):
                    found[k] = v
            for v in o.values():
                rec(v)
        elif isinstance(o, list):
            for v in o:
                rec(v)
    for obj in iter_jsonld(html):
        rec(obj)
    return found


def jsonld_real_estate(html):
    """Extrae campos comunes de inmueble desde JSON-LD."""
    res = {}
    objs = iter_jsonld(html)
    def walk(o, acc):
        if isinstance(o, dict):
            t = o.get("@type", "")
            t = " ".join(t) if isinstance(t, list) else str(t)
            for k in ("telephone",):
                if o.get(k) and "telephone" not in acc:
                    acc["telephone"] = str(o[k]).strip()
            if o.get("numberOfRooms") and "rooms" not in acc:
                v = o["numberOfRooms"]
                acc["rooms"] = v.get("value") if isinstance(v, dict) else v
            for k in ("numberOfBathroomsTotal", "numberOfBathrooms"):
                if o.get(k) and "baths" not in acc:
                    acc["baths"] = o[k]
            if o.get("numberOfBedrooms") and "bedrooms" not in acc:
                acc["bedrooms"] = o["numberOfBedrooms"]
            if isinstance(o.get("floorSize"), dict) and "floor_size" not in acc:
                acc["floor_size"] = o["floorSize"].get("value")
                acc["floor_size_unit"] = o["floorSize"].get("unitCode")
            if isinstance(o.get("address"), dict) and "address" not in acc:
                a = o["address"]
                parts = [a.get("streetAddress"), a.get("addressRegion"),
                         a.get("addressLocality"), a.get("addressCountry")]
                acc["address"] = ", ".join([p for p in parts if p])
                acc["locality"] = a.get("addressLocality")
                acc["region"] = a.get("addressRegion")
            elif isinstance(o.get("address"), str) and "address" not in acc:
                acc["address"] = o["address"]
            for off_key in ("offers", "price", "priceSpecification"):
                off = o.get(off_key)
                if isinstance(off, dict):
                    if off.get("price") and "price" not in acc:
                        acc["price"] = off["price"]
                        acc["currency"] = off.get("priceCurrency")
                elif off_key == "price" and off and "price" not in acc:
                    acc["price"] = off
            if o.get("name") and "name" not in acc and t and t not in ("WebSite", "Organization", "BreadcrumbList"):
                acc["name"] = o["name"]
            for v in o.values():
                walk(v, acc)
        elif isinstance(o, list):
            for v in o:
                walk(v, acc)
    acc = {}
    for obj in objs:
        walk(obj, acc)
    return acc


def digits(s):
    return re.sub(r"\D", "", s or "")


def to_e164(raw, default_cc=None):
    if not raw:
        return None
    d = digits(raw)
    if not d:
        return None
    if raw.strip().startswith("+"):
        return "+" + d
    if default_cc and not d.startswith(default_cc):
        # heuristica: si no empieza por el codigo de pais, anteponerlo
        return "+" + default_cc + d
    return "+" + d


def first(*vals):
    for v in vals:
        if v not in (None, "", []):
            return v
    return None
