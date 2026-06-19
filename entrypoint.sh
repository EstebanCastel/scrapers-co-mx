#!/usr/bin/env bash
set -e
# Persistencia: si hay un Railway Volume montado en /app/data, enlazar estado/ y salida/
if [ -d /app/data ]; then
  mkdir -p /app/data/estado /app/data/salida
  # Reset del checkpoint: borra una sola vez aunque el contenedor reinicie (marcador).
  if [ "$RESET" = "1" ] && [ ! -f /app/data/.reset_$RESET_ID ]; then
    rm -rf /app/data/estado/* /app/data/salida/*
    touch "/app/data/.reset_$RESET_ID"
    echo ">>> CHECKPOINT RESETEADO (RESET=$RESET, id=$RESET_ID): re-scrapeo desde cero"
  fi
  rm -rf /app/estado /app/salida
  ln -s /app/data/estado /app/estado
  ln -s /app/data/salida /app/salida
  echo ">>> Persistencia activa: /app/data (estado + salida)"
fi
# Servidor de descarga: sirve /app/salida en $PORT para bajar el Excel/CSV por URL.
# Corre en segundo plano durante todo el scraping (puedes ver el progreso y descargar
# en cuanto exista el archivo). Genera index con aggregate periódico.
PORT="${PORT:-8080}"
python -m http.server "$PORT" --directory /app/salida >/tmp/http.log 2>&1 &
echo ">>> Servidor de descarga en puerto $PORT (sirve /app/salida)"

echo ">>> Scraping (MAX_POR_PORTAL=$MAX_POR_PORTAL WORKERS=$WORKERS OPERACIONES=$OPERACIONES)"
python orchestrator.py
echo ">>> Agregando base de datos"
python aggregate.py
echo ">>> Listo. Descarga en la URL pública del servicio (propiedades.xlsx, top5_portales_5_inmuebles.csv, csv/)"
# regenerar la base cada 10 min por si quieres descargas parciales, y mantener vivo
while true; do
  sleep 600
  python aggregate.py >/dev/null 2>&1 || true
done
