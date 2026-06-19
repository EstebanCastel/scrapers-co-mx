#!/usr/bin/env python3
"""Orquestador de scraping para Railway.

Recorre todos los portales activos del directorio, en VENTA y ARRIENDO, con:
  - Paralelización limitada (cada scrape abre un Chromium; >3 satura la máquina).
  - Checkpoint/resume: el estado vive en estado/ y la salida en salida/*.jsonl.
    Si el proceso muere, al rearrancar NO repite lo ya hecho: salta URLs ya
    scrapeadas y portales/operaciones ya descubiertos.
  - Tope configurable por portal y operación (env MAX_POR_PORTAL).

Variables de entorno:
  MAX_POR_PORTAL   inmuebles objetivo por portal y operación (default 40)
  WORKERS          portales scrapeados en paralelo (default 3)
  OPERACIONES      "venta,arriendo" (default ambas)
  SOLO             lista de módulos separada por coma para limitar el run
  REINTENTOS       reintentos por URL fallida (default 2)

Uso:
  python orchestrator.py
  MAX_POR_PORTAL=2000 WORKERS=3 python orchestrator.py
  SOLO=mx_inmuebles24,co_metrocuadrado MAX_POR_PORTAL=5 python orchestrator.py
"""
import os, sys, json, time, importlib, traceback
from concurrent.futures import ProcessPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
ESTADO = os.path.join(ROOT, "estado")
SALIDA = os.path.join(ROOT, "salida")
os.makedirs(ESTADO, exist_ok=True)
os.makedirs(SALIDA, exist_ok=True)

MAX_POR_PORTAL = int(os.getenv("MAX_POR_PORTAL", "40"))
WORKERS = int(os.getenv("WORKERS", "3"))
OPERACIONES = [o.strip() for o in os.getenv("OPERACIONES", "venta,arriendo").split(",") if o.strip()]
SOLO = set(s.strip() for s in os.getenv("SOLO", "").split(",") if s.strip())
REINTENTOS = int(os.getenv("REINTENTOS", "2"))


def log(*a):
    print(time.strftime("[%H:%M:%S]"), *a, flush=True)


def portales_activos():
    """Lista de (modulo, pais) de portales no bloqueados con .py presente."""
    d = json.load(open(os.path.join(ROOT, "directorio_portales.json"), encoding="utf-8"))
    out = []
    for region, paises in d.items():
        if region.startswith("_"):
            continue
        for pais, ports in paises.items():
            for e in ports:
                mod = e["modulo"]
                if e.get("estado") == "bloqueado":
                    continue
                if SOLO and mod not in SOLO:
                    continue
                if os.path.exists(os.path.join(ROOT, "portales", mod + ".py")):
                    out.append((mod, pais))
    return out


def cargar_scraper(mod):
    m = importlib.import_module(f"portales.{mod}")
    return m.SCRAPER()


# ---- checkpoint helpers -------------------------------------------------
def urls_file(mod, op):
    return os.path.join(ESTADO, f"urls_{mod}_{op}.json")


def out_file(mod, op):
    return os.path.join(SALIDA, f"{mod}_{op}.jsonl")


def urls_ya_scrapeadas(mod, op):
    done = set()
    f = out_file(mod, op)
    if os.path.exists(f):
        for line in open(f, encoding="utf-8", errors="ignore"):
            try:
                done.add(json.loads(line)["url"])
            except Exception:
                pass
    return done


def descubrir_urls(sc, mod, op):
    """Devuelve la lista de URLs objetivo, con checkpoint en estado/.
    NO cachea listas vacías: si un search falló (p.ej. por saturación), se
    reintenta en la siguiente corrida en vez de quedar pegado en []."""
    cache = urls_file(mod, op)
    if os.path.exists(cache):
        try:
            cached = json.load(open(cache, encoding="utf-8"))
            if cached:  # solo confiar en el cache si tiene URLs
                return cached
        except Exception:
            pass
    try:
        urls = sc.search(operacion=op, max_n=MAX_POR_PORTAL) or []
    except Exception as e:
        log(f"  [{mod}/{op}] search error: {e}")
        urls = []
    urls = urls[:MAX_POR_PORTAL]
    if urls:  # solo cachear cuando hay resultados
        json.dump(urls, open(cache, "w", encoding="utf-8"), ensure_ascii=False)
    return urls


# Timeout duro por inmueble: evita que un scrape (p.ej. bucle del solver de
# Cloudflare desde IP de datacenter) cuelgue el worker indefinidamente.
SCRAPE_TIMEOUT = int(os.getenv("SCRAPE_TIMEOUT", "180"))
import signal


class _Timeout(Exception):
    pass


def _scrape_con_timeout(sc, url, segs):
    def _h(signum, frame):
        raise _Timeout()
    old = signal.signal(signal.SIGALRM, _h)
    signal.alarm(segs)
    try:
        return sc.scrape(url)
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


# ---- worker: procesa un portal completo (todas sus operaciones) ---------
def procesar_portal(mod, pais):
    try:
        sc = cargar_scraper(mod)
    except Exception as e:
        return {"mod": mod, "error": f"import: {e}", "ok": 0, "tot": 0}
    ok = tot = 0
    for op in OPERACIONES:
        urls = descubrir_urls(sc, mod, op)
        done = urls_ya_scrapeadas(mod, op)
        pend = [u for u in urls if u not in done]
        if not urls:
            continue
        log(f"  [{mod}/{op}] {len(urls)} urls, {len(pend)} pendientes")
        with open(out_file(mod, op), "a", encoding="utf-8") as fout:
            for u in pend:
                r = None
                for intento in range(REINTENTOS + 1):
                    try:
                        r = _scrape_con_timeout(sc, u, SCRAPE_TIMEOUT)
                        break
                    except Exception as e:
                        if intento == REINTENTOS:
                            etxt = "timeout" if isinstance(e, _Timeout) else str(e)[:200]
                            r = {"portal": getattr(sc, "portal", mod), "pais": pais,
                                 "url": u, "operacion": op, "ok": False, "error": etxt}
                if r:
                    r["operacion"] = op   # la operación la sabemos con certeza del search
                    r.setdefault("pais", pais)
                    # extracción genérica de email del HTML del último fetch (si el portal lo expone)
                    if not r.get("email"):
                        try:
                            from core.fetcher import ultimo_html
                            from core.extract import extract_email
                            em = extract_email(ultimo_html())
                            if em:
                                r["email"] = em
                        except Exception:
                            pass
                    fout.write(json.dumps(r, ensure_ascii=False) + "\n")
                    fout.flush()
                    tot += 1
                    if r.get("ok"):
                        ok += 1
    return {"mod": mod, "pais": pais, "ok": ok, "tot": tot}


def main():
    portales = portales_activos()
    log(f"=== Orquestador: {len(portales)} portales, operaciones={OPERACIONES}, "
        f"tope={MAX_POR_PORTAL}, workers={WORKERS} ===")
    resumen = []
    with ProcessPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(procesar_portal, mod, pais): mod for mod, pais in portales}
        for fut in as_completed(futs):
            mod = futs[fut]
            try:
                res = fut.result()
            except Exception as e:
                res = {"mod": mod, "error": str(e), "ok": 0, "tot": 0}
            resumen.append(res)
            log(f"DONE {res.get('mod'):24} ok={res.get('ok')}/{res.get('tot')} "
                f"{res.get('error','')}")
    json.dump(resumen, open(os.path.join(ESTADO, "resumen_run.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    tot_ok = sum(r.get("ok", 0) for r in resumen)
    tot = sum(r.get("tot", 0) for r in resumen)
    log(f"=== FIN: {tot_ok}/{tot} inmuebles con datos. Ejecuta aggregate.py ===")


if __name__ == "__main__":
    main()
