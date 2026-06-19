"""Driver foreground de UN portal (sin ProcessPool). Replica el comportamiento
del orchestrator: search por operacion, scrape secuencial, escribe .jsonl.

Uso: python run_one.py <modulo> <max_n> <op1,op2>
"""
import sys, os, json, importlib

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(ROOT))
SALIDA = os.path.join(ROOT, "salida")
ESTADO = os.path.join(ROOT, "estado")
os.makedirs(SALIDA, exist_ok=True)
os.makedirs(ESTADO, exist_ok=True)

mod = sys.argv[1]
max_n = int(sys.argv[2]) if len(sys.argv) > 2 else 3
ops = (sys.argv[3] if len(sys.argv) > 3 else "venta,arriendo").split(",")

m = importlib.import_module(f"portales.{mod}")
sc = m.SCRAPER()

for op in ops:
    op = op.strip()
    print(f">>> [{mod}/{op}] search...", flush=True)
    try:
        urls = sc.search(operacion=op, max_n=max_n) or []
    except Exception as e:
        print(f"    search ERROR: {e!r}", flush=True)
        urls = []
    urls = urls[:max_n]
    print(f"    {len(urls)} urls", flush=True)
    outf = os.path.join(SALIDA, f"{mod}_{op}.jsonl")
    with open(outf, "w", encoding="utf-8") as fout:
        for i, u in enumerate(urls, 1):
            try:
                r = sc.scrape(u)
            except Exception as e:
                r = {"portal": getattr(sc, "portal", mod), "url": u, "operacion": op,
                     "ok": False, "error": str(e)[:200]}
            r["operacion"] = op if r.get("operacion") in (None, "") else r.get("operacion")
            fout.write(json.dumps(r, ensure_ascii=False) + "\n")
            fout.flush()
            print(f"    [{i}/{len(urls)}] ok={r.get('ok')} tel={r.get('telefono')} "
                  f"inmo={r.get('inmobiliaria')} op={r.get('operacion')} precio={r.get('precio')}", flush=True)
    print(f"<<< [{mod}/{op}] -> {outf}", flush=True)
