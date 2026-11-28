from io import BytesIO

from PIL import Image

from src import config
from src.services.workout_parser import parse_workout_prompt
from src.services.workout_renderer import render_workout_image


def test_render_workout_image_smoke(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")

    workout = parse_workout_prompt("Principal: 4x8 sentadilla descanso 90s; 3x10 press banca descanso 60s")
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


def test_render_workout_image_without_logo(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    monkeypatch.setattr(config, "RUTA_LOGO_CLUB", str(tmp_path / "missing.png"))

    workout = parse_workout_prompt("Principal: 4x8 sentadilla descanso 90s")
    png = render_workout_image(workout)
    assert Image.open(BytesIO(png)).format == "PNG"
