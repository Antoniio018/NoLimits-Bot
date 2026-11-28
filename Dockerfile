FROM python:3.13-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libnss3 \
    libnspr4 \
    libatk1.0-0 \
    libatk-bridge2.0-0 \
    libcups2 \
    libdrm2 \
    libdbus-1-3 \
    libxcb1 \
    libxkbcommon0 \
    libx11-6 \
    libxcomposite1 \
    libxdamage1 \
    libxext6 \
    libxfixes3 \
    libxrandr2 \
    libgbm1 \
    libpango-1.0-0 \
    libcairo2 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py .
COPY src/ ./src/
COPY assets/ ./assets/
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

RUN mkdir -p /app/Entrenamientos_PDF

RUN chmod +x /usr/local/bin/docker-entrypoint.sh

RUN mkdir -p data/cache data/assets/exercises

RUN useradd -m -u 1000 botuser && chown -R botuser:botuser /app

HEALTHCHECK --interval=60s --timeout=15s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request, os; token=os.getenv('TELEGRAM_BOT_TOKEN',''); urllib.request.urlopen(f'https://api.telegram.org/bot{token}/getMe', timeout=10)"

ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
