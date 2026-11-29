FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py .
COPY src/ ./src/
COPY assets/ ./assets/
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

RUN chmod +x /usr/local/bin/docker-entrypoint.sh

RUN mkdir -p data/assets/exercises

RUN useradd -m -u 1000 botuser && chown -R botuser:botuser /app

HEALTHCHECK --interval=60s --timeout=15s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request, os; token=os.getenv('TELEGRAM_BOT_TOKEN',''); urllib.request.urlopen(f'https://api.telegram.org/bot{token}/getMe', timeout=10)"

ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
