#!/usr/bin/env python3
"""Agregador: convierte la salida cruda (salida/*.jsonl) en la base de datos final.

Produce salida/propiedades.xlsx con:
  - Una hoja por país: todos los inmuebles (venta+arriendo) de sus portales.
  - Hoja RESUMEN_INMOBILIARIAS: inmobiliarias deduplicadas por teléfono, con
    conteo de inmuebles (total, venta, arriendo) y portales donde aparecen.
  - Hoja COBERTURA: estado por portal (cuántos inmuebles, cuántos con teléfono).

También deja CSVs en salida/csv/ por si se quieren procesar aparte.
"""
import os, re, json, glob, csv
from collections import defaultdict

ROOT = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.path.join(ROOT, "salida")
CSVDIR = os.path.join(SALIDA, "csv")
os.makedirs(CSVDIR, exist_ok=True)

CAMPOS = ["pais", "portal", "operacion", "tipo", "inmobiliaria", "telefono", "email",
          "perfil_inmobiliaria", "precio", "moneda", "ubicacion", "ciudad", "zona",
          "m2_total", "m2_construidos", "habitaciones", "banos", "estacionamientos", "url"]


def norm_tel(t):
    if not t or str(t).lower() in ("none", "null"):
        return None
    d = re.sub(r"\D", "", str(t))
    return d or None


def cargar():
    regs = []
    for f in glob.glob(os.path.join(SALIDA, "*.jsonl")):
        for line in open(f, encoding="utf-8", errors="ignore"):
            line = line.strip()
            if not line:
                continue
            try:
                regs.append(json.loads(line))
            except Exception:
                pass
    return regs


def construir():
    regs = cargar()
    por_pais = defaultdict(list)
    for r in regs:
        por_pais[r.get("pais") or "?"].append(r)

    # dedup de inmobiliarias por teléfono
    inmob = {}  # tel_norm -> dict
    for r in regs:
        tel = norm_tel(r.get("telefono"))
        if not tel:
            continue
        e = inmob.setdefault(tel, {
            "telefono": "+" + tel, "nombres": set(), "emails": set(), "paises": set(),
            "portales": set(), "total": 0, "venta": 0, "arriendo": 0,
        })
        if r.get("inmobiliaria"):
            e["nombres"].add(str(r["inmobiliaria"]).strip())
        if r.get("email"):
            e["emails"].add(str(r["email"]).strip())
        if r.get("pais"):
            e["paises"].add(r["pais"])
        if r.get("portal"):
            e["portales"].add(r["portal"])
        e["total"] += 1
        op = (r.get("operacion") or "").lower()
        if "venta" in op or "venda" in op or "compra" in op:
            e["venta"] += 1
        elif "arriendo" in op or "alquiler" in op or "aluguel" in op or "renta" in op:
            e["arriendo"] += 1

    # cobertura por portal
    cob = defaultdict(lambda: {"tot": 0, "con_tel": 0, "pais": "?"})
    for r in regs:
        k = r.get("portal") or "?"
        cob[k]["tot"] += 1
        cob[k]["pais"] = r.get("pais") or cob[k]["pais"]
        if norm_tel(r.get("telefono")):
            cob[k]["con_tel"] += 1

    return por_pais, inmob, cob


def escribir_csv(por_pais, inmob):
    for pais, rows in por_pais.items():
        safe = re.sub(r"[^a-z0-9]+", "_", pais.lower())
        with open(os.path.join(CSVDIR, f"{safe}.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=CAMPOS)
            w.writeheader()
            for r in rows:
                w.writerow({k: r.get(k) for k in CAMPOS})
    with open(os.path.join(CSVDIR, "inmobiliarias_global.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["telefono", "email", "inmobiliaria", "paises", "portales", "inmuebles_total", "venta", "arriendo"])
        for tel, e in sorted(inmob.items(), key=lambda x: -x[1]["total"]):
            w.writerow([e["telefono"], " / ".join(sorted(e["emails"])[:3]),
                        " / ".join(sorted(e["nombres"])[:3]),
                        ", ".join(sorted(e["paises"])), ", ".join(sorted(e["portales"])),
                        e["total"], e["venta"], e["arriendo"]])


def escribir_excel(por_pais, inmob, cob):
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
    except ImportError:
        print("openpyxl no instalado; solo se generaron CSVs.")
        return None
    wb = Workbook()
    wb.remove(wb.active)
    head_fill = PatternFill("solid", fgColor="1F4E78")
    head_font = Font(color="FFFFFF", bold=True)

    def estilar(ws, ncols):
        for c in range(1, ncols + 1):
            cell = ws.cell(row=1, column=c)
            cell.fill = head_fill
            cell.font = head_font
            cell.alignment = Alignment(vertical="center")
        ws.freeze_panes = "A2"

    # RESUMEN inmobiliarias primero
    ws = wb.create_sheet("RESUMEN_INMOBILIARIAS")
    ws.append(["Teléfono", "Email", "Inmobiliaria(s)", "Países", "Portales", "Inmuebles", "Venta", "Arriendo"])
    for tel, e in sorted(inmob.items(), key=lambda x: -x[1]["total"]):
        ws.append(["+" + tel.lstrip("+"), " / ".join(sorted(e["emails"])[:3]),
                   " / ".join(sorted(e["nombres"])[:3]),
                   ", ".join(sorted(e["paises"])), ", ".join(sorted(e["portales"])),
                   e["total"], e["venta"], e["arriendo"]])
    estilar(ws, 8)
    for col, w in zip("ABCDEFGH", (16, 28, 36, 16, 24, 10, 8, 9)):
        ws.column_dimensions[col].width = w

    # cobertura
    ws = wb.create_sheet("COBERTURA")
    ws.append(["Portal", "País", "Inmuebles", "Con teléfono"])
    for portal, c in sorted(cob.items(), key=lambda x: (x[1]["pais"], x[0])):
        ws.append([portal, c["pais"], c["tot"], c["con_tel"]])
    estilar(ws, 4)
    for col, w in zip("ABCD", (22, 18, 11, 12)):
        ws.column_dimensions[col].width = w

    # una hoja por país
    cab = ["Portal", "Operación", "Inmobiliaria", "Teléfono", "Email", "Tipo", "Precio", "Moneda",
           "Ubicación", "Ciudad", "Zona", "m²", "Hab", "Baños", "Estac.", "URL"]
    for pais, rows in sorted(por_pais.items()):
        name = re.sub(r"[^\w áéíóúñ]", "", pais)[:31] or "pais"
        ws = wb.create_sheet(name)
        ws.append(cab)
        for r in rows:
            ws.append([r.get("portal"), r.get("operacion"), r.get("inmobiliaria"),
                       r.get("telefono"), r.get("email"), r.get("tipo"), r.get("precio"), r.get("moneda"),
                       r.get("ubicacion"), r.get("ciudad"), r.get("zona"),
                       r.get("m2_construidos") or r.get("m2_total"),
                       r.get("habitaciones"), r.get("banos"), r.get("estacionamientos"),
                       r.get("url")])
        estilar(ws, len(cab))
        for col, w in zip("ABCDEFGHIJKLMNOP", (16, 9, 26, 15, 26, 12, 12, 7, 30, 16, 16, 6, 5, 6, 6, 40)):
            ws.column_dimensions[col].width = w

    out = os.path.join(SALIDA, "propiedades.xlsx")
    wb.save(out)
    return out


def main():
    por_pais, inmob, cob = construir()
    escribir_csv(por_pais, inmob)
    xlsx = escribir_excel(por_pais, inmob, cob)
    tot = sum(len(v) for v in por_pais.values())
    print(f"Inmuebles: {tot} | Países: {len(por_pais)} | Inmobiliarias únicas (por tel): {len(inmob)}")
    if xlsx:
        print(f"Excel -> {xlsx}")
    print(f"CSVs -> {CSVDIR}")


if __name__ == "__main__":
    main()
