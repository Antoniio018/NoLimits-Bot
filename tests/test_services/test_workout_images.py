from PIL import Image

from src import config
from src.services.image_provider import listar_imagenes
from src.services.workout_images import (
    aplicar_reemplazo,
    buscar_alternativas,
    formatear_resumen,
    resolve_workout_images,
    rutas_confirmadas,
)
from src.services.workout_parser import parse_workout_prompt


def _crear_assets(tmp_path, nombres):
    for nombre in nombres:
        Image.new("RGB", (12, 12), (20, 20, 20)).save(tmp_path / nombre)


def test_resolve_workout_images_mantiene_orden_y_origen(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    _crear_assets(tmp_path, ["pecho__press_banca.png"])

    workout = parse_workout_prompt("Principal: 3x10 press banca; 3x8 sentadilla")
    asignaciones = resolve_workout_images(workout)

    assert [a.key for a in asignaciones] == ["0:0", "0:1"]
    assert [a.exercise_name for a in asignaciones] == ["press banca", "sentadilla"]
    assert asignaciones[0].source == "cache"
    assert asignaciones[1].source == "mock"
    assert rutas_confirmadas(asignaciones)["0:0"].endswith("pecho__press_banca.png")
    assert "press banca" in formatear_resumen(asignaciones)


def test_resolve_workout_images_marca_sin_imagen_en_cache_only(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "cache_only")

    workout = parse_workout_prompt("Principal: 3x8 sentadilla")
    asignaciones = resolve_workout_images(workout)

    assert len(asignaciones) == 1
    assert asignaciones[0].path is None
    assert asignaciones[0].source == "sin imagen"
    assert asignaciones[0].label == "sin imagen"
    assert rutas_confirmadas(asignaciones) == {}


def test_buscar_alternativas_usa_grupo_y_excluye_actual(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "cache_only")
    _crear_assets(tmp_path, ["pecho__press_banca.png", "pecho__press_inclinado.png"])

    workout = parse_workout_prompt("Principal: 3x10 press banca")
    asignacion = resolve_workout_images(workout)[0]
    opciones = buscar_alternativas(asignacion)

    rutas = [op.relative for op in opciones]
    assert "pecho__press_inclinado.png" in rutas
    assert asignacion.asset.relative not in rutas


def test_buscar_alternativas_con_texto_libre(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "cache_only")
    _crear_assets(tmp_path, ["pecho__press_banca.png", "abdominales__plancha.png"])

    workout = parse_workout_prompt("Principal: 3x10 press banca")
    asignacion = resolve_workout_images(workout)[0]
    opciones = buscar_alternativas(asignacion, "plancha abdominales")

    assert [op.relative for op in opciones] == ["abdominales__plancha.png"]


def test_aplicar_reemplazo_solo_cambia_la_asignacion_elegida(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    _crear_assets(tmp_path, ["pecho__press_banca.png", "pecho__press_inclinado.png"])

    workout = parse_workout_prompt("Principal: 3x10 press banca; 3x8 sentadilla")
    originales = resolve_workout_images(workout)
    alternativa = next(
        imagen for imagen in listar_imagenes() if imagen.relative == "pecho__press_inclinado.png"
    )

    actualizadas = aplicar_reemplazo(originales, "0:1", alternativa)

    assert actualizadas[0] is originales[0]
    assert actualizadas[1].key == "0:1"
    assert actualizadas[1].asset.relative == "pecho__press_inclinado.png"
    assert actualizadas[1].source == "cache"
    assert originales[1].asset.relative != "pecho__press_inclinado.png"
