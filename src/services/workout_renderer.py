"""Renderizado de entrenamientos a imagen usando Pillow y paleta del club."""

from __future__ import annotations

import io
import logging
import os
from typing import List, Mapping, Sequence

from PIL import Image, ImageDraw, ImageFont

from src import config
from src.club_palette import PALETTE, STYLE
from src.models.workout import Workout, exercise_key
from src.services.image_provider import resolve_exercise_image
from src.services.workout_images import ExerciseImageAssignment
from src.utils.fonts import load_font

logger = logging.getLogger(__name__)




def _wrap_text(
    draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int
) -> List[str]:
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


def _text_height(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.ImageFont,
    max_width: int,
    line_spacing: int = 6,
) -> int:
    lines = _wrap_text(draw, text, font, max_width)
    height = 0
    for i, line in enumerate(lines):
        bbox = draw.textbbox((0, 0), line or " ", font=font)
        height += bbox[3] - bbox[1]
        if i < len(lines) - 1:
            height += line_spacing
    return max(height, 1)


def _draw_wrapped(
    draw: ImageDraw.ImageDraw,
    text: str,
    x: int,
    y: int,
    font: ImageFont.ImageFont,
    fill,
    max_width: int,
    line_spacing: int = 6,
) -> int:
    for line in _wrap_text(draw, text, font, max_width):
        bbox = draw.textbbox((0, 0), line or " ", font=font)
        draw.text((x, y), line, fill=fill, font=font)
        y += (bbox[3] - bbox[1]) + line_spacing
    return y


def _layout_cabecera(
    draw: ImageDraw.ImageDraw,
    workout: Workout,
    title_font: ImageFont.ImageFont,
    small_font: ImageFont.ImageFont,
    content_width: int,
    padding: int,
) -> tuple[int, int | None, int]:
    fin_titulo = padding + _text_height(draw, workout.title, title_font, content_width)
    prompt_y = None
    y = fin_titulo + 12
    if getattr(config, "SHOW_PROMPT_ON_CARD", False):
        prompt_y = y
        y += _text_height(
            draw, f"Prompt: {workout.source_prompt}", small_font, content_width
        )
    return fin_titulo, prompt_y, y + STYLE.section_spacing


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


def render_assignment_preview(assignments: Sequence[ExerciseImageAssignment]) -> bytes:
    """Genera una lámina con las imágenes asignadas antes de confirmar el montaje."""
    font = load_font(STYLE.font_small_size)
    heading = load_font(STYLE.font_body_size)
    columnas = 2
    ancho_celda = 420
    alto_celda = 250
    miniatura = 170
    padding = 24
    cabecera = 96
    filas = max(1, (len(assignments) + columnas - 1) // columnas)
    ancho = columnas * ancho_celda + padding * 2
    alto = cabecera + filas * alto_celda + padding

    img = Image.new("RGB", (ancho, alto), PALETTE.background_rgb)
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, ancho, 14], fill=PALETTE.primary_rgb)
    draw.text(
        (padding, 34),
        "Previsualización de imágenes asignadas",
        fill=PALETTE.text_primary_rgb,
        font=heading,
    )

    if not assignments:
        draw.text(
            (padding, cabecera + 20),
            "Sin ejercicios para previsualizar.",
            fill=PALETTE.text_secondary_rgb,
            font=font,
        )

    for indice, asignacion in enumerate(assignments):
        columna = indice % columnas
        fila = indice // columnas
        x = padding + columna * ancho_celda
        y = cabecera + fila * alto_celda
        draw.rounded_rectangle(
            [x, y, x + ancho_celda - 16, y + alto_celda - 16],
            radius=12,
            fill=PALETTE.surface_rgb,
            outline=PALETTE.border_rgb,
            width=1,
        )

        thumb_x = x + 12
        thumb_y = y + 12
        if asignacion.path:
            try:
                with Image.open(asignacion.path) as origen:
                    miniatura_img = origen.convert("RGB")
                    miniatura_img.thumbnail((miniatura, miniatura), Image.LANCZOS)
                img.paste(miniatura_img, (thumb_x, thumb_y))
            except Exception:
                logger.warning("No se pudo previsualizar %s", asignacion.path, exc_info=True)
                draw.rectangle(
                    [thumb_x, thumb_y, thumb_x + miniatura, thumb_y + miniatura],
                    fill=PALETTE.background_rgb,
                    outline=PALETTE.border_rgb,
                )
                draw.text(
                    (thumb_x + 12, thumb_y + miniatura // 2 - 10),
                    "Sin imagen",
                    fill=PALETTE.text_secondary_rgb,
                    font=font,
                )
        else:
            draw.rectangle(
                [thumb_x, thumb_y, thumb_x + miniatura, thumb_y + miniatura],
                fill=PALETTE.background_rgb,
                outline=PALETTE.border_rgb,
            )
            draw.text(
                (thumb_x + 12, thumb_y + miniatura // 2 - 10),
                "Sin imagen",
                fill=PALETTE.text_secondary_rgb,
                font=font,
            )

        text_x = thumb_x + miniatura + 14
        text_ancho = ancho_celda - miniatura - 54
        ty = _draw_wrapped(
            draw,
            f"{indice + 1}. {asignacion.exercise_name}",
            text_x,
            thumb_y,
            font,
            PALETTE.text_primary_rgb,
            text_ancho,
        )
        ty = _draw_wrapped(
            draw,
            asignacion.label,
            text_x,
            ty + 4,
            font,
            PALETTE.text_secondary_rgb,
            text_ancho,
        )
        _draw_wrapped(
            draw,
            (
                f"coincidencia: aproximada {asignacion.confidence:.0f} %"
                if asignacion.match == "aproximada"
                else f"coincidencia: {asignacion.match or asignacion.source}"
            ),
            text_x,
            ty + 4,
            font,
            PALETTE.text_secondary_rgb,
            text_ancho,
        )

    _paste_logo(img)
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def render_workout_image(workout: Workout, image_paths: Mapping[str, str] | None = None) -> bytes:
    """Genera la ficha visual del entrenamiento usando las rutas confirmadas si se aportan."""
    width = STYLE.canvas_width
    padding = STYLE.canvas_padding
    body_font = load_font(STYLE.font_body_size)
    small_font = load_font(STYLE.font_small_size)
    heading_font = load_font(STYLE.font_heading_size)
    title_font = load_font(STYLE.font_title_size)

    # Medición en un canvas temporal
    measure_img = Image.new("RGB", (width, 200), PALETTE.background_rgb)
    md = ImageDraw.Draw(measure_img)
    logo_reserved = 0
    logo_path = getattr(config, "RUTA_LOGO_CLUB", "")
    if logo_path and os.path.exists(logo_path):
        logo_reserved = STYLE.logo_size[0] + 24
    content_width = width - padding * 2 - logo_reserved

    _, _, y = _layout_cabecera(
        md, workout, title_font, small_font, content_width, padding
    )

    thumb_w, thumb_h = STYLE.workout_exercise_thumb_size
    for block in workout.blocks:
        block_label = block.name
        block_meta = []
        if block.format:
            block_meta.append(block.format)
        if block.time_limit:
            block_meta.append(block.time_limit)
        if block.rounds:
            block_meta.append(f"{block.rounds} rondas")
        if block_meta:
            block_label += f" ({'; '.join(block_meta)})"
        y += _text_height(md, block_label, heading_font, content_width) + 14
        if block.notes:
            y += _text_height(md, f"Nota: {block.notes}", small_font, content_width - 24) + 8
        for exercise in block.exercises:
            details = "; ".join(exercise.summary_parts()) or "Sin detalles especificados"
            text_w = content_width - thumb_w - 50
            text_h = _text_height(md, exercise.display_name, body_font, text_w)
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
    _, prompt_y, y = _layout_cabecera(
        draw, workout, title_font, small_font, content_width, padding
    )
    _draw_wrapped(
        draw, workout.title, padding, padding, title_font, PALETTE.text_primary_rgb, content_width
    )
    if prompt_y is not None:
        _draw_wrapped(
            draw,
            f"Prompt: {workout.source_prompt}",
            padding,
            prompt_y,
            small_font,
            PALETTE.text_secondary_rgb,
            content_width,
        )
    for block_index, block in enumerate(workout.blocks):
        draw.rounded_rectangle(
            [padding - 12, y - 10, width - padding + 12, y + 34],
            radius=12,
            fill=PALETTE.surface_rgb,
            outline=PALETTE.border_rgb,
            width=1,
        )
        block_label = block.name
        block_meta = []
        if block.format:
            block_meta.append(block.format)
        if block.time_limit:
            block_meta.append(block.time_limit)
        if block.rounds:
            block_meta.append(f"{block.rounds} rondas")
        if block_meta:
            block_label += f" ({'; '.join(block_meta)})"
        draw.text((padding, y - 2), block_label, fill=PALETTE.primary_rgb, font=heading_font)
        y += 48
        if block.notes:
            y = _draw_wrapped(
                draw,
                f"Nota: {block.notes}",
                padding,
                y,
                small_font,
                PALETTE.warning_rgb,
                content_width,
            )
            y += 4

        for exercise_index, exercise in enumerate(block.exercises):
            details = "; ".join(exercise.summary_parts()) or "Sin detalles especificados"
            text_w = content_width - thumb_w - 50
            text_h = _text_height(draw, exercise.display_name, body_font, text_w)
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
                ruta = (
                    image_paths.get(exercise_key(block_index, exercise_index))
                    if image_paths
                    else None
                )
                if not ruta:
                    ruta = resolve_exercise_image(exercise.name).path
                with Image.open(ruta) as ex_img:
                    ex_thumb = ex_img.convert("RGB")
                    ex_thumb.thumbnail((thumb_w, thumb_h), Image.LANCZOS)
                thumb_x = img_x + (thumb_w - ex_thumb.size[0]) // 2
                thumb_y = img_y + (thumb_h - ex_thumb.size[1]) // 2
                img.paste(ex_thumb, (thumb_x, thumb_y))
            except Exception:
                draw.rounded_rectangle(
                    [img_x, img_y, img_x + thumb_w, img_y + thumb_h],
                    radius=12,
                    fill=PALETTE.background_rgb,
                    outline=PALETTE.border_rgb,
                    width=1,
                )
                draw.text(
                    (img_x + 14, img_y + thumb_h // 2 - 10),
                    "Sin imagen",
                    fill=PALETTE.text_secondary_rgb,
                    font=small_font,
                )

            tx = img_x + thumb_w + 20
            ty = y + 14
            ty = _draw_wrapped(
                draw,
                exercise.display_name,
                tx,
                ty,
                body_font,
                PALETTE.text_primary_rgb,
                text_w,
            )
            ty += 2
            _draw_wrapped(draw, details, tx, ty, small_font, PALETTE.text_secondary_rgb, text_w)

            y += row_h + 12

        y += STYLE.section_spacing - 8

    if workout.notes:
        y = _draw_wrapped(
            draw, "Notas", padding, y, heading_font, PALETTE.primary_rgb, content_width
        )
        y += 4
        for note in workout.notes:
            y = _draw_wrapped(
                draw, f"- {note}", padding, y, small_font, PALETTE.text_secondary_rgb, content_width
            )

    _paste_logo(img)
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def render_workout_pages(
    workout: Workout,
    image_paths: Mapping[str, str] | None = None,
    max_height: int = 1600,
) -> list[bytes]:
    """Renderiza una ficha completa y la divide en páginas Telegram legibles."""
    if max_height < 600:
        raise ValueError("La altura máxima de página debe ser al menos 600 px.")

    completa = render_workout_image(workout, image_paths)
    with Image.open(io.BytesIO(completa)) as imagen:
        if imagen.height <= max_height:
            return [completa]

        paginas: list[bytes] = []
        for inicio in range(0, imagen.height, max_height):
            recorte = imagen.crop(
                (0, inicio, imagen.width, min(inicio + max_height, imagen.height))
            )
            salida = io.BytesIO()
            recorte.convert("RGB").save(salida, format="PNG")
            paginas.append(salida.getvalue())
        return paginas
