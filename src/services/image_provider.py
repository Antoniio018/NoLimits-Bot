"""Proveedor desacoplado de imágenes de ejercicios con caché local prioritaria.

Flujo:
1. Normaliza el nombre del ejercicio y busca en la librería local del NAS.
2. Si no existe, delega en el proveedor configurado y guarda el resultado en caché.
3. Usa filelock por ejercicio para evitar carreras y escrituras parciales.
"""

from __future__ import annotations

import logging
import os
import re
import unicodedata
from dataclasses import dataclass
from typing import Optional, Protocol

from filelock import FileLock
from PIL import Image, ImageDraw, ImageFont

from src import config
from src.club_palette import PALETTE, STYLE

logger = logging.getLogger(__name__)


class ImageProviderError(RuntimeError):
    pass


@dataclass(frozen=True)
class ImageResult:
    path: str
    source: str  # cache | mock | ai
    exercise_name: str


class ExerciseImageProvider(Protocol):
    mode: str

    def get_image(self, exercise_name: str) -> ImageResult:
        ...


def normalize_exercise_name(name: str) -> str:
    value = unicodedata.normalize("NFKD", name or "")
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = value.lower()
    value = re.sub(r"[^a-z0-9]+", "_", value)
    value = re.sub(r"_+", "_", value).strip("_")
    return value or "ejercicio"


def exercise_filename(exercise_name: str) -> str:
    return f"{normalize_exercise_name(exercise_name)}.png"


def _ensure_dirs() -> str:
    assets_dir = config.RUTA_EJERCICIOS_ASSETS
    os.makedirs(assets_dir, exist_ok=True)
    os.makedirs(os.path.join(assets_dir, ".locks"), exist_ok=True)
    return assets_dir


def _lock_for(asset_path: str) -> FileLock:
    assets_dir = _ensure_dirs()
    lock_name = f"{normalize_exercise_name(os.path.splitext(os.path.basename(asset_path))[0])}.lock"
    return FileLock(os.path.join(assets_dir, ".locks", lock_name), timeout=30)


def _atomic_save(image: Image.Image, path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp_path = f"{path}.{os.getpid()}.tmp"
    image.save(tmp_path, format="PNG")
    os.replace(tmp_path, path)


def _load_font(size: int) -> ImageFont.ImageFont:
    for candidate in ("DejaVuSans.ttf", "arial.ttf", "Arial.ttf"):
        try:
            return ImageFont.truetype(candidate, size=size)
        except Exception:
            continue
    return ImageFont.load_default()


def generate_mock_exercise_image(exercise_name: str) -> Image.Image:
    width, height = STYLE.exercise_image_size
    img = Image.new("RGB", (width, height), PALETTE.background_rgb)
    draw = ImageDraw.Draw(img)

    margin = 24
    draw.rounded_rectangle(
        [margin, margin, width - margin, height - margin],
        radius=STYLE.card_radius,
        outline=PALETTE.border_rgb,
        width=STYLE.border_width,
        fill=PALETTE.surface_rgb,
    )
    draw.rectangle([margin, margin, width - margin, margin + 90], fill=PALETTE.primary_rgb)
    draw.text((margin + 24, margin + 24), "EJERCICIO", fill=PALETTE.text_on_primary_rgb, font=_load_font(28))

    display_name = (exercise_name or "Ejercicio").strip()
    body_font = _load_font(STYLE.font_heading_size)
    max_width = width - (margin * 2) - 48
    words = display_name.split() or [display_name]
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        bbox = draw.textbbox((0, 0), candidate, font=body_font)
        if bbox[2] - bbox[0] <= max_width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)

    y = margin + 150
    for line in lines[:6]:
        bbox = draw.textbbox((0, 0), line, font=body_font)
        x = (width - (bbox[2] - bbox[0])) // 2
        draw.text((x, y), line, fill=PALETTE.text_primary_rgb, font=body_font)
        y += (bbox[3] - bbox[1]) + 12

    footer = "Mock local / caché NAS"
    footer_font = _load_font(STYLE.font_small_size)
    bbox = draw.textbbox((0, 0), footer, font=footer_font)
    draw.text(
        ((width - (bbox[2] - bbox[0])) // 2, height - margin - 48),
        footer,
        fill=PALETTE.text_secondary_rgb,
        font=footer_font,
    )
    return img


class LocalMockImageProvider:
    mode = "mock"

    def get_image(self, exercise_name: str) -> ImageResult:
        assets_dir = _ensure_dirs()
        path = os.path.join(assets_dir, exercise_filename(exercise_name))
        lock = _lock_for(path)
        with lock:
            if os.path.exists(path):
                return ImageResult(path=path, source="cache", exercise_name=exercise_name)
            image = generate_mock_exercise_image(exercise_name)
            _atomic_save(image, path)
            logger.info("Imagen mock generada en caché: %s", path)
            return ImageResult(path=path, source="mock", exercise_name=exercise_name)


class CacheOnlyImageProvider:
    mode = "cache_only"

    def get_image(self, exercise_name: str) -> ImageResult:
        assets_dir = _ensure_dirs()
        path = os.path.join(assets_dir, exercise_filename(exercise_name))
        lock = _lock_for(path)
        with lock:
            if os.path.exists(path):
                return ImageResult(path=path, source="cache", exercise_name=exercise_name)
        raise ImageProviderError(
            f"No hay imagen en caché para '{exercise_name}' y IMAGE_PROVIDER_MODE=cache_only."
        )


class ConfiguredAIImageProvider:
    """Punto de extensión para una API de IA generativa real.

    No se integra con ningún proveedor de pago por defecto. Para activarlo en el
    futuro, implementar la llamada HTTP usando IMAGE_API_URL/KEY/MODEL y devolver
    bytes PNG, guardándolos en la caché local.
    """

    mode = "ai"

    def get_image(self, exercise_name: str) -> ImageResult:
        assets_dir = _ensure_dirs()
        path = os.path.join(assets_dir, exercise_filename(exercise_name))
        lock = _lock_for(path)
        with lock:
            if os.path.exists(path):
                return ImageResult(path=path, source="cache", exercise_name=exercise_name)

            if not config.IMAGE_API_URL:
                raise ImageProviderError(
                    "IMAGE_PROVIDER_MODE=ai pero IMAGE_API_URL no está configurado. "
                    "Añade la integración del proveedor o usa IMAGE_PROVIDER_MODE=mock/cache_only."
                )

            # Punto de conexión futuro: llamar a la API, obtener bytes de imagen y guardarlos.
            # Se deja explícito para evitar asumir un proveedor de pago concreto.
            raise ImageProviderError(
                "Proveedor IA no implementado. Configura la integración en "
                "src/services/image_provider.py o usa IMAGE_PROVIDER_MODE=mock."
            )


def get_image_provider(mode: Optional[str] = None) -> ExerciseImageProvider:
    selected = (mode or config.IMAGE_PROVIDER_MODE or "mock").strip().lower()
    if selected == "cache_only":
        return CacheOnlyImageProvider()
    if selected == "ai":
        return ConfiguredAIImageProvider()
    if selected != "mock":
        logger.warning("IMAGE_PROVIDER_MODE desconocido '%s', usando mock", selected)
    return LocalMockImageProvider()


def resolve_exercise_image(exercise_name: str, mode: Optional[str] = None) -> ImageResult:
    if not exercise_name or not exercise_name.strip():
        raise ImageProviderError("El nombre del ejercicio está vacío.")
    provider = get_image_provider(mode)
    return provider.get_image(exercise_name.strip())
