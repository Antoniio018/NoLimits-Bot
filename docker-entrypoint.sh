#!/bin/sh
set -e

if [ "$(id -u)" = "0" ]; then
    mkdir -p /app/data/cache
    mkdir -p /app/data/assets/exercises
    chown -R 1000:1000 /app/data 2>/dev/null || \
        echo "[aviso] No se pudo ajustar el propietario de /app/data. En el host: chown -R 1000:1000 data" >&2
    exec su -s /bin/sh botuser -c 'exec python main.py'
fi

exec python main.py
