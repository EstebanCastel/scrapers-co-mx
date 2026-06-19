# scrapers-co-mx

Scrapers de portales inmobiliarios de **Colombia** y **México**. Extraen, por
inmueble, la **inmobiliaria** y su **teléfono** (formato E.164), tanto en venta
como en arriendo, evadiendo la protección anti-bot de los portales.

Es un subconjunto autocontenido del scraper multi-país: solo CO + MX, con su
orquestador, agregador y despliegue en Railway.

## Portales

**México** (`mx_*`)
- `mx_inmuebles24` — Inmuebles24 (Navent), portal #1
- `mx_propiedades` — Mudafy (reemplazo de Propiedades.com, bloqueado por F5)
- `mx_lamudi` — Lamudi
- `mx_vivanuncios` — Vivanuncios
- `mx_casasyterrenos` — Casas y Terrenos

**Colombia** (`co_*`)
- `co_metrocuadrado` — Metrocuadrado (Next.js, teléfono en chunks `__next_f`)
- `co_fincaraiz` — Fincaraíz (teléfono tras lead-gate)
- `co_ciencuadras` — Ciencuadras
- `co_properati` — Properati
- `co_mercadolibre` — Mercado Libre Inmuebles (usa mensajería interna, sin teléfono directo)

## Stack

- **Python 3.12**
- **Scrapling + Patchright** (Chromium parcheado) para pasar Cloudflare
- Extracción de teléfono desde JSON-LD, chunks de Next.js o HTML embebido
- Deduplicación de inmobiliarias por teléfono E.164

## Estructura

```
core/                 # fetcher (Scrapling), extracción, base, plataformas
portales/             # un módulo por portal; cada uno expone class SCRAPER
orchestrator.py       # recorre los portales activos (de directorio_portales.json),
                      #   venta+arriendo, con checkpoint/resume y paralelización
run_one.py            # corre UN solo portal en foreground (para probar/depurar)
aggregate.py          # consolida salida/*.jsonl -> Excel multi-hoja + CSVs
directorio_portales.json  # catálogo de portales activos (solo CO + MX)
Dockerfile, railway.json, entrypoint.sh  # despliegue en Railway
```

## Uso local

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python -m patchright install chromium

# Probar UN portal (módulo, máx inmuebles, operaciones):
python run_one.py mx_inmuebles24 5 venta,arriendo
python run_one.py co_metrocuadrado 5 venta

# Correr TODO (CO + MX) con checkpoint:
MAX_POR_PORTAL=50 WORKERS=3 python orchestrator.py

# Consolidar resultados en Excel:
python aggregate.py
# -> salida/propiedades.xlsx (hoja por país + RESUMEN_INMOBILIARIAS + COBERTURA)
```

### Variables de entorno (orchestrator)

| Var | Default | Descripción |
|-----|---------|-------------|
| `MAX_POR_PORTAL` | `40` | inmuebles objetivo por portal y operación |
| `WORKERS` | `3` | portales en paralelo (cada uno abre un Chromium) |
| `OPERACIONES` | `venta,arriendo` | operaciones a recorrer |
| `SOLO` | — | limitar a módulos (ej. `mx_inmuebles24,co_metrocuadrado`) |
| `REINTENTOS` | `2` | reintentos por URL fallida |
| `SCRAPE_TIMEOUT` | `180` | timeout duro por inmueble (s) |

## Despliegue en Railway

Build por `Dockerfile`. `entrypoint.sh` corre el orquestador + agregador, sirve
`salida/` por HTTP en `$PORT` para descargar el Excel/CSV, y regenera la base
cada 10 min. Monta un Railway Volume en `/app/data` para persistir
`estado/` y `salida/` entre reinicios.
