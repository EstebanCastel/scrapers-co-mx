FROM python:3.12-slim

# Dependencias de sistema para Chromium (patchright/playwright)
RUN apt-get update && apt-get install -y --no-install-recommends \
    wget gnupg ca-certificates fonts-liberation libnss3 libnspr4 \
    libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 libxkbcommon0 \
    libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 libasound2 \
    libpango-1.0-0 libcairo2 libatspi2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Navegador de patchright (el que usa Scrapling StealthyFetcher)
RUN python -m patchright install chromium

COPY . .

# Persistencia: se monta un Railway Volume en /app/data; entrypoint.sh enlaza
# estado/ y salida/ ahí para sobrevivir reinicios.

ENV MAX_POR_PORTAL=40 WORKERS=3 OPERACIONES=venta,arriendo
CMD ["bash", "entrypoint.sh"]
