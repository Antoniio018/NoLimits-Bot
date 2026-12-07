import pytest
from PIL import Image

from src import config
from src.services.image_provider import ImageAsset, es_placeholder, listar_imagenes
from src.services.workout_images import (
    ExerciseImageAssignment,
    aplicar_reemplazo,
    aviso_sin_imagen_real,
    buscar_alternativas,
    descripcion_coincidencia,
    formatear_resumen,
    resolve_workout_images,
    rutas_confirmadas,
)
from src.services.workout_parser import parse_workout_prompt


def _crear_assets(tmp_path, nombres):
    for nombre in nombres:
        Image.new("RGB", (12, 12), (20, 20, 20)).save(tmp_path / nombre)


@pytest.mark.parametrize(
    ("grupo", "relative", "etiqueta"),
    [
        ("pecho", "pecho__flexiones.png", "pecho__flexiones.png"),
        ("pecho", "flexiones.png", "pecho/flexiones.png"),
        ("", "flexiones.png", "flexiones.png"),
    ],
)
def test_etiqueta_asignacion_no_repite_grupo(grupo, relative, etiqueta):
    asset = ImageAsset(
        slug="pecho__flexiones",
        path=relative,
        relative=relative,
        group=grupo,
        extension=".png",
        size=0,
    )
    asignacion = ExerciseImageAssignment(
        key="0:0",
        exercise_name="flexiones",
        asset=asset,
        source="cache",
    )

    assert asignacion.label == etiqueta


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


@pytest.mark.parametrize("conector", ["y", "+"])
def test_nombre_compuesto_resuelve_una_parte_y_ofrece_la_otra(tmp_path, monkeypatch, conector):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "cache_only")
    _crear_assets(tmp_path, ["flexiones.png", "extensiones_triceps.png"])

    workout = parse_workout_prompt(f"Principal: 3x10 flexiones {conector} extensiones")
    assert len(workout.blocks[0].exercises) == 1
    asignacion = resolve_workout_images(workout)[0]
    opciones = buscar_alternativas(asignacion)

    assert asignacion.match == "aproximada"
    assert opciones
    assert all(opcion.path != asignacion.path for opcion in opciones)
    assert any(
        opcion.relative in {"flexiones.png", "extensiones_triceps.png"} for opcion in opciones
    )
    assert len(opciones) == 1


def test_nombre_compuesto_sin_imagenes_usa_placeholder(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    _crear_assets(tmp_path, ["sentadilla.png"])

    workout = parse_workout_prompt("Principal: 3x10 flexiones y extensiones")
    asignacion = resolve_workout_images(workout)[0]

    assert len(workout.blocks[0].exercises) == 1
    assert asignacion.source == "mock"
    assert asignacion.path is not None
    assert es_placeholder(asignacion.path)


def test_prompt_biceps_con_polea_y_concentrado_resuelve_cache_y_alternativas(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "cache_only")
    _crear_assets(
        tmp_path,
        [
            "biceps__curl_barra_z.png",
            "biceps__curl_cable_barra_recta_polea_baja.png",
            "biceps__curl_cable_polea_alta.png",
            "biceps__curl_cable_polea_baja.png",
            "biceps__curl_concentrado_mancuernas.png",
            "biceps__curl_cuerda_polea.png",
            "biceps__curl_inclinado_mancuernas.png",
            "biceps__curl_predicador_barra_z.png",
        ],
    )

    workout = parse_workout_prompt("Principal: 3 x 12 biceps polea y 4 x 10 concentrado biceps")
    asignaciones = resolve_workout_images(workout)
    alternativas = buscar_alternativas(asignaciones[0])

    assert [a.exercise_name for a in asignaciones] == ["biceps polea", "concentrado biceps"]
    assert asignaciones[0].asset.relative in {
        "biceps__curl_cable_barra_recta_polea_baja.png",
        "biceps__curl_cable_polea_alta.png",
        "biceps__curl_cable_polea_baja.png",
        "biceps__curl_cuerda_polea.png",
    }
    assert asignaciones[0].match == "aproximada"
    assert asignaciones[1].asset.relative == "biceps__curl_concentrado_mancuernas.png"
    assert alternativas
    assert all(opcion.path != asignaciones[0].path for opcion in alternativas)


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


def test_aviso_sin_imagen_real_lista_solo_los_marcadores(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")
    _crear_assets(tmp_path, ["pecho__press_banca.png"])

    workout = parse_workout_prompt("Principal: 3x10 press banca; 3x8 sentadilla")
    asignaciones = resolve_workout_images(workout)

    assert [a.sin_imagen_real for a in asignaciones] == [False, True]
    aviso = aviso_sin_imagen_real(asignaciones)
    assert "sentadilla" in aviso and "press banca" not in aviso
    assert "marcador" in formatear_resumen(asignaciones)
    assert aviso_sin_imagen_real(asignaciones[:1]) == ""


def test_descripcion_de_imagen_ai_no_se_confunde_con_sin_imagen():
    asset = ImageAsset(
        slug="burpees",
        path="burpees.png",
        relative="burpees.png",
        group="",
        extension=".png",
        size=0,
    )
    ai = ExerciseImageAssignment("0:0", "burpees", asset, "ai", match="sin imagen", confidence=0.0)
    sin_imagen = ExerciseImageAssignment("0:1", "plancha", None, "sin imagen")

    assert not ai.sin_imagen_real
    assert descripcion_coincidencia(ai) == "ai"
    assert descripcion_coincidencia(sin_imagen) == "sin imagen"
