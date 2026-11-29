"""Healthcheck local basado en el heartbeat que escribe el bot."""

from __future__ import annotations

import os
import sys
import time

from src import config

MAX_EDAD_SEGUNDOS = 120


def latido_vigente(
    ruta: str | None = None, max_edad: float = MAX_EDAD_SEGUNDOS
) -> bool:
    ruta = ruta or config.RUTA_LATIDO
    try:
        modificado = os.path.getmtime(ruta)
    except OSError:
        return False
    return (time.time() - modificado) <= max_edad


def main() -> int:
    return 0 if latido_vigente() else 1


if __name__ == "__main__":
    sys.exit(main())
