"""Renderizado de entrenamientos a imagen usando Pillow y paleta del club."""

from __future__ import annotations

import io
import logging
import os
from typing import List

from PIL import Image, ImageDraw, ImageFont

from src import config
from src.club_palette import PALETTE, STYLE
from src.models.workout import Workout
from src.services.image_provider import resolve_exercise_image

logger = logging.getLogger(__name__)


def _load_font(size: int) -> ImageFont.ImageFont:
    for candidate in ("DejaVuSans.ttf", "arial.ttf", "Arial.ttf"):
        try:
            return ImageFont.truetype(candidate, size=size)
        except Exception:
            continue
    return ImageFont.load_default()


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> List[str]:
    words = text.split()
    if not words:
        return [""]
    lines: List[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        bbox = draw.textbbox((0, 0), candidate, font=font)
        if bbox[2] - bbox[0] <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def _text_height(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int, line_spacing: int = 6) -> int:
    lines = _wrap_text(draw, text, font, max_width)
    height = 0
    for i, line in enumerate(lines):
        bbox = draw.textbbox((0, 0), line or " ", font=font)
        height += (bbox[3] - bbox[1])
        if i < len(lines) - 1:
            height += line_spacing
    return max(height, 1)


def _draw_wrapped(draw: ImageDraw.ImageDraw, text: str, x: int, y: int, font: ImageFont.ImageFont, fill, max_width: int, line_spacing: int = 6) -> int:
    for line in _wrap_text(draw, text, font, max_width):
        bbox = draw.textbbox((0, 0), line or " ", font=font)
        draw.text((x, y), line, fill=fill, font=font)
        y += (bbox[3] - bbox[1]) + line_spacing
    return y


def _logo_position(canvas_w: int, canvas_h: int, logo_w: int, logo_h: int) -> tuple[int, int]:
    margin = STYLE.logo_margin
    corner = (STYLE.logo_corner or "top-right").lower()
    if corner == "top-left":
        return margin, margin
    if corner == "bottom-left":
        return margin, canvas_h - logo_h - margin
    if corner == "bottom-right":
        return canvas_w - logo_w - margin, canvas_h - logo_h - margin
    return canvas_w - logo_w - margin, margin


def _paste_logo(img: Image.Image) -> None:
    logo_path = getattr(config, "RUTA_LOGO_CLUB", "")
    if not logo_path or not os.path.exists(logo_path):
        if logo_path:
            logger.warning("Logo del club no encontrado: %s", logo_path)
        return
    try:
        with Image.open(logo_path) as logo:
            logo = logo.convert("RGBA")
            logo.thumbnail(STYLE.logo_size, Image.LANCZOS)
            x, y = _logo_position(img.size[0], img.size[1], logo.size[0], logo.size[1])
            if img.mode != "RGBA":
                overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
                overlay.paste(logo, (x, y), logo)
                composited = Image.alpha_composite(img.convert("RGBA"), overlay)
                img.paste(composited.convert("RGB"))
            else:
                img.paste(logo, (x, y), logo)
    except Exception:
        logger.exception("No se pudo insertar el logo del club")


def render_workout_image(workout: Workout) -> bytes:
    """Genera una ficha visual del entrenamiento como PNG en memoria."""
    width = STYLE.canvas_width
    padding = STYLE.canvas_padding
    body_font = _load_font(STYLE.font_body_size)
    small_font = _load_font(STYLE.font_small_size)
    heading_font = _load_font(STYLE.font_heading_size)
    title_font = _load_font(STYLE.font_title_size)

    # Medición en un canvas temporal
    measure_img = Image.new("RGB", (width, 200), PALETTE.background_rgb)
    md = ImageDraw.Draw(measure_img)
    logo_reserved = 0
    logo_path = getattr(config, "RUTA_LOGO_CLUB", "")
    if logo_path and os.path.exists(logo_path):
        logo_reserved = STYLE.logo_size[0] + 24
    content_width = width - padding * 2 - logo_reserved

    y = padding
    y += _text_height(md, workout.title, title_font, content_width) + 12
    y += _text_height(md, f"Prompt: {workout.source_prompt}", small_font, content_width) + STYLE.section_spacing

    thumb_w, thumb_h = STYLE.workout_exercise_thumb_size
    for block in workout.blocks:
        y += _text_height(md, block.name, heading_font, content_width) + 14
        if block.notes:
            y += _text_height(md, f"Nota: {block.notes}", small_font, content_width - 24) + 8
        for exercise in block.exercises:
            details = "; ".join(exercise.summary_parts()) or "Sin detalles especificados"
            text_w = content_width - thumb_w - 50
            text_h = _text_height(md, exercise.name, body_font, text_w)
            text_h += 8 + _text_height(md, details, small_font, text_w)
            row_h = max(thumb_h, text_h) + 24
            y += row_h + 12
        y += STYLE.section_spacing

    if workout.notes:
        y += _text_height(md, "Notas", heading_font, content_width) + 10
        for note in workout.notes:
            y += _text_height(md, f"- {note}", small_font, content_width - 20) + 6
        y += STYLE.section_spacing

    height = max(y + padding, 600)
    img = Image.new("RGB", (width, height), PALETTE.background_rgb)
    draw = ImageDraw.Draw(img)

    # Header
    draw.rectangle([0, 0, width, 14], fill=PALETTE.primary_rgb)
    y = padding
    y = _draw_wrapped(draw, workout.title, padding, y, title_font, PALETTE.text_primary_rgb, content_width)
    y += 4
    y = _draw_wrapped(draw, f"Prompt: {workout.source_prompt}", padding, y, small_font, PALETTE.text_secondary_rgb, content_width)
    y += STYLE.section_spacing

    for block in workout.blocks:
        draw.rounded_rectangle(
            [padding - 12, y - 10, width - padding + 12, y + 34],
            radius=12,
            fill=PALETTE.surface_rgb,
            outline=PALETTE.border_rgb,
            width=1,
        )
        draw.text((padding, y - 2), block.name, fill=PALETTE.primary_rgb, font=heading_font)
        y += 48
        if block.notes:
            y = _draw_wrapped(draw, f"Nota: {block.notes}", padding, y, small_font, PALETTE.warning_rgb, content_width)
            y += 4

        for exercise in block.exercises:
            details = "; ".join(exercise.summary_parts()) or "Sin detalles especificados"
            text_w = content_width - thumb_w - 50
            text_h = _text_height(draw, exercise.name, body_font, text_w)
            text_h += 8 + _text_height(draw, details, small_font, text_w)
            row_h = max(thumb_h, text_h) + 24

            draw.rounded_rectangle(
                [padding, y, width - padding, y + row_h],
                radius=16,
                fill=PALETTE.surface_rgb,
                outline=PALETTE.border_rgb,
                width=1,
            )

            img_x = padding + 12
            img_y = y + (row_h - thumb_h) // 2
            try:
                result = resolve_exercise_image(exercise.name)
                with Image.open(result.path) as ex_img:
                    ex_thumb = ex_img.convert("RGB").resize((thumb_w, thumb_h))
                img.paste(ex_thumb, (img_x, img_y))
            except Exception:
                draw.rounded_rectangle(
                    [img_x, img_y, img_x + thumb_w, img_y + thumb_h],
                    radius=12,
                    fill=PALETTE.background_rgb,
                    outline=PALETTE.border_rgb,
                    width=1,
                )
                draw.text((img_x + 14, img_y + thumb_h // 2 - 10), "Sin imagen", fill=PALETTE.text_secondary_rgb, font=small_font)

            tx = img_x + thumb_w + 20
            ty = y + 14
            ty = _draw_wrapped(draw, exercise.name, tx, ty, body_font, PALETTE.text_primary_rgb, text_w)
            ty += 2
            _draw_wrapped(draw, details, tx, ty, small_font, PALETTE.text_secondary_rgb, text_w)

            y += row_h + 12

        y += STYLE.section_spacing - 8

    if workout.notes:
        y = _draw_wrapped(draw, "Notas", padding, y, heading_font, PALETTE.primary_rgb, content_width)
        y += 4
        for note in workout.notes:
            y = _draw_wrapped(draw, f"- {note}", padding, y, small_font, PALETTE.text_secondary_rgb, content_width)

    _paste_logo(img)
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()
