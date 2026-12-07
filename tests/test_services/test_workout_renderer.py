from io import BytesIO
from unittest.mock import MagicMock

import pytest
from PIL import Image

from src import config
from src.services.workout_images import resolve_workout_images
from src.services.workout_parser import parse_workout_prompt
from src.services.workout_renderer import (
    render_assignment_preview,
    render_workout_image,
    render_workout_pages,
)


def test_render_workout_image_smoke(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")

    workout = parse_workout_prompt(
        "Principal: 4x8 sentadilla descanso 90s; 3x10 press banca descanso 60s"
    )
    png = render_workout_image(workout)

    assert isinstance(png, (bytes, bytearray))
    img = Image.open(BytesIO(png))
    assert img.format == "PNG"
    assert img.size[0] > 0 and img.size[1] > 0


def test_render_workout_image_includes_logo(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    logo = tmp_path / "logo.png"
    Image.new("RGBA", (80, 80), (255, 0, 0, 255)).save(logo)
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(logo))

    workout = parse_workout_prompt("Principal: 4x8 sentadilla descanso 90s")
    img = Image.open(BytesIO(render_workout_image(workout))).convert("RGBA")

    # esquina superior derecha debe contener rojo del logo
    corner = img.crop((img.size[0] - 80, 0, img.size[0], 80))
    assert any(p[0] > 200 and p[3] > 200 for p in corner.getdata())


def test_render_workout_image_no_muestra_prompt_por_defecto(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))
    monkeypatch.setattr(config, "SHOW_PROMPT_ON_CARD", False)

    import src.services.workout_renderer as renderer

    textos = []
    draw_original = renderer._draw_wrapped

    def capturar(draw, text, *args, **kwargs):
        textos.append(text)
        return draw_original(draw, text, *args, **kwargs)

    monkeypatch.setattr(renderer, "_draw_wrapped", capturar)
    workout = parse_workout_prompt("Título: Pierna | 4x8 sentadilla")
    renderer.render_workout_image(workout)

    assert not any(texto.startswith("Prompt:") for texto in textos)


def test_render_muestra_etiquetas_de_superserie_y_omite_etiquetas_normales(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))

    import src.services.workout_renderer as renderer

    textos = []
    draw_original = renderer._draw_wrapped

    def capturar(draw, text, *args, **kwargs):
        textos.append(text)
        return draw_original(draw, text, *args, **kwargs)

    monkeypatch.setattr(renderer, "_draw_wrapped", capturar)
    workout = parse_workout_prompt(
        "Principal: A1) 3x10 press banca; A2. 3x10 remo; 3x12 sentadilla"
    )
    renderer.render_workout_image(workout)

    assert "A1: press banca" in textos
    assert "A2: remo" in textos
    assert "sentadilla" in textos
    assert not any(texto.startswith("A") and "sentadilla" in texto for texto in textos)


def test_render_workout_image_muestra_prompt_si_se_activa(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))
    monkeypatch.setattr(config, "SHOW_PROMPT_ON_CARD", True)

    import src.services.workout_renderer as renderer

    textos = []
    draw_original = renderer._draw_wrapped

    def capturar(draw, text, *args, **kwargs):
        textos.append(text)
        return draw_original(draw, text, *args, **kwargs)

    monkeypatch.setattr(renderer, "_draw_wrapped", capturar)
    workout = parse_workout_prompt("Título: Pierna | 4x8 sentadilla")
    renderer.render_workout_image(workout)

    assert "Prompt: Título: Pierna | 4x8 sentadilla" in textos


@pytest.mark.parametrize("mostrar_prompt", [False, True])
def test_layout_cabecera_separa_titulo_y_primer_bloque(tmp_path, monkeypatch, mostrar_prompt):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))
    monkeypatch.setattr(config, "SHOW_PROMPT_ON_CARD", mostrar_prompt)

    import src.services.workout_renderer as renderer

    layouts = []
    layout_original = renderer._layout_cabecera

    def capturar_layout(*args, **kwargs):
        layout = layout_original(*args, **kwargs)
        layouts.append(layout)
        return layout

    monkeypatch.setattr(renderer, "_layout_cabecera", capturar_layout)
    workout = parse_workout_prompt("Título: Pierna | Principal: 4x8 sentadilla")
    png = renderer.render_workout_image(workout)

    assert Image.open(BytesIO(png)).format == "PNG"
    assert len(layouts) == 2
    assert layouts[0] == layouts[1]
    fin_titulo, prompt_y, primer_bloque_y = layouts[0]
    assert primer_bloque_y - 10 >= fin_titulo + 20
    assert (prompt_y is not None) is mostrar_prompt


def test_render_workout_image_without_logo(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))

    workout = parse_workout_prompt("Principal: 4x8 sentadilla descanso 90s")
    png = render_workout_image(workout)
    assert Image.open(BytesIO(png)).format == "PNG"


def test_render_assignment_preview_genera_png(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))

    workout = parse_workout_prompt("Principal: 4x8 sentadilla descanso 90s")
    asignaciones = resolve_workout_images(workout)

    img = Image.open(BytesIO(render_assignment_preview(asignaciones)))
    assert img.format == "PNG"
    assert img.size[0] > 0 and img.size[1] > 0


def test_render_workout_image_usa_rutas_confirmadas(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))
    Image.new("RGB", (20, 20), (10, 10, 10)).save(tmp_path / "confirmada.png")

    resolver = MagicMock(side_effect=AssertionError("no debe resolver de nuevo"))
    monkeypatch.setattr("src.services.workout_renderer.resolve_exercise_image", resolver)

    workout = parse_workout_prompt("Principal: 4x8 sentadilla descanso 90s")
    png = render_workout_image(workout, {"0:0": str(tmp_path / "confirmada.png")})

    assert Image.open(BytesIO(png)).format == "PNG"
    resolver.assert_not_called()


def test_render_workout_pages_divide_ficha_larga(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))

    workout = parse_workout_prompt(
        "Principal: " + "; ".join(f"{indice}x10 ejercicio {indice}" for indice in range(12))
    )
    paginas = render_workout_pages(workout, max_height=1600)

    assert len(paginas) > 1
    alturas = [Image.open(BytesIO(pagina)).height for pagina in paginas]
    assert all(altura <= 1600 for altura in alturas)


def test_paginas_reparten_ejercicios_sin_perder_ni_duplicar(tmp_path, monkeypatch):
    import src.services.workout_renderer as renderer
    from src.models.workout import exercise_key

    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))
    capturadas = []

    def falso(workout, image_paths=None):
        capturadas.append((workout, dict(image_paths or {})))
        return b"PNG"

    monkeypatch.setattr(renderer, "render_workout_image", falso)
    workout = parse_workout_prompt(
        "Calentamiento: 10 min bici; Principal: "
        + "; ".join(f"3x10 ejercicio {i}" for i in range(14))
        + "; Core: 3x30s plancha"
    )
    rutas = {
        exercise_key(b, e): f"/tmp/{b}-{e}.png"
        for b, bloque in enumerate(workout.blocks)
        for e in range(len(bloque.exercises))
    }
    ruta_por_nombre = {
        ejercicio.name: rutas[exercise_key(b, e)]
        for b, bloque in enumerate(workout.blocks)
        for e, ejercicio in enumerate(bloque.exercises)
    }

    paginas = renderer.render_workout_pages(workout, rutas, max_height=1600)

    assert len(paginas) == len(capturadas) > 1
    nombres = [e.name for ficha, _ in capturadas for b in ficha.blocks for e in b.exercises]
    esperados = [e.name for b in workout.blocks for e in b.exercises]
    assert nombres == esperados
    for ficha, rutas_ficha in capturadas:
        for bi, bloque in enumerate(ficha.blocks):
            for ei, ejercicio in enumerate(bloque.exercises):
                assert rutas_ficha[exercise_key(bi, ei)] == ruta_por_nombre[ejercicio.name]
    assert capturadas[0][0].title.endswith(f"(1/{len(capturadas)})")
    assert capturadas[1][0].blocks[0].name == "Principal (cont.)"
