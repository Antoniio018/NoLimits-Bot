"""Carga centralizada de fuentes para los renderizados de la aplicación."""

from __future__ import annotations

import os
from functools import lru_cache

from PIL import ImageFont

from src import config


@lru_cache(maxsize=64)
def load_font(size: int) -> ImageFont.ImageFont:
    if size <= 0:
        raise ValueError("El tamaño de fuente debe ser positivo.")

    candidates: list[str] = [
        os.path.join(config.BASE_DIR, "assets", "fonts", "DejaVuSans.ttf")
    ]

    configured = getattr(config, "RUTA_FUENTE_CLUB", "")
    if configured:
        candidates.append(configured)

    candidates.extend(["DejaVuSans.ttf", "arial.ttf", "Arial.ttf"])

    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size=size)
        except (OSError, ValueError):
            continue

    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()
