"""Paleta visual fija del club y parámetros base de composición.

El logo del club es amarillo con detalles negros y letras blancas. Los colores
base y variantes usan amarillo/negro/blanco para mantener identidad de marca.
Ajusta CLUB_PALETTE en .env para probar variantes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

Color = Tuple[int, int, int]


def hex_to_rgb(value: str) -> Color:
    """Convierte un color HEX (#RRGGBB o RRGGBB) a RGB."""
    cleaned = value.strip().lstrip("#")
    if len(cleaned) != 6:
        raise ValueError(f"Color HEX inválido: {value!r}")
    return tuple(int(cleaned[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


@dataclass(frozen=True)
class ClubPalette:
    """Colores del club usados por el renderizado Pillow."""

    name: str = "yellow_accent"

    # Colores base RGB.
    background: str = "#000000"
    primary: str = "#D5C508"  # acento de marca / headers
    secondary: str = "#C7B306"  # acento oscuro
    text_primary: str = "#FFFFFF"
    text_secondary: str = "#E5E7EB"
    text_on_primary: str = "#111111"  # texto sobre fondos amarillos
    border: str = "#D5C508"
    surface: str = "#141414"
    warning: str = "#C7B306"

    @property
    def background_rgb(self) -> Color:
        return hex_to_rgb(self.background)

    @property
    def primary_rgb(self) -> Color:
        return hex_to_rgb(self.primary)

    @property
    def secondary_rgb(self) -> Color:
        return hex_to_rgb(self.secondary)

    @property
    def text_primary_rgb(self) -> Color:
        return hex_to_rgb(self.text_primary)

    @property
    def text_secondary_rgb(self) -> Color:
        return hex_to_rgb(self.text_secondary)

    @property
    def text_on_primary_rgb(self) -> Color:
        return hex_to_rgb(self.text_on_primary)

    @property
    def border_rgb(self) -> Color:
        return hex_to_rgb(self.border)

    @property
    def surface_rgb(self) -> Color:
        return hex_to_rgb(self.surface)

    @property
    def warning_rgb(self) -> Color:
        return hex_to_rgb(self.warning)


@dataclass(frozen=True)
class ClubStyle:
    """Parametros base de estilo para renderizado Pillow."""

    # Tipografia: se usan fuentes por defecto de Pillow; sustituir por rutas TTF del club si se desea.
    font_title_size: int = 44
    font_heading_size: int = 30
    font_body_size: int = 24
    font_small_size: int = 20

    # Layout base.
    canvas_width: int = 1200
    canvas_padding: int = 48
    section_spacing: int = 28
    card_radius: int = 20
    border_width: int = 3

    # Imagenes de ejercicios.
    exercise_image_size: Tuple[int, int] = (420, 420)
    workout_exercise_thumb_size: Tuple[int, int] = (180, 180)

    # Logo del club en fichas generadas.
    logo_size: Tuple[int, int] = (110, 110)
    logo_margin: int = 28
    logo_corner: str = "top-right"  # top-right, top-left, bottom-right, bottom-left


PALETTES: Dict[str, ClubPalette] = {
    # Amarillo como acento principal sobre negro, letras blancas.
    "yellow_accent": ClubPalette(
        name="yellow_accent",
        background="#000000",
        primary="#D5C508",
        secondary="#C7B306",
        text_primary="#FFFFFF",
        text_secondary="#E5E7EB",
        text_on_primary="#111111",
        border="#D5C508",
        surface="#141414",
        warning="#C7B306",
    ),
    # Negro dominante, amarillo solo en detalles finos/bordes.
    "black_dominant": ClubPalette(
        name="black_dominant",
        background="#050505",
        primary="#D5C508",
        secondary="#F0F0F0",
        text_primary="#FFFFFF",
        text_secondary="#D1D5DB",
        text_on_primary="#111111",
        border="#3A3A3A",
        surface="#121212",
        warning="#C7B306",
    ),
    # Cabeceras/bloques amarillos alternados con negro y texto blanco.
    "yellow_black_blocks": ClubPalette(
        name="yellow_black_blocks",
        background="#000000",
        primary="#D5C508",
        secondary="#FFFFFF",
        text_primary="#FFFFFF",
        text_secondary="#F3F4F6",
        text_on_primary="#111111",
        border="#C7B306",
        surface="#1A1A1A",
        warning="#E2D21A",
    ),
}


def get_palette(name: str | None = None) -> ClubPalette:
    from src import config

    selected = (name or getattr(config, "CLUB_PALETTE", "yellow_accent")).strip().lower()
    return PALETTES.get(selected, PALETTES["yellow_accent"])


PALETTE = get_palette()
STYLE = ClubStyle()
