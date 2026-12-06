import logging

import pytest

from src import config
from src.services import workout_templates as templates
from src.services.workout_images import resolve_workout_images
from src.services.workout_parser import parse_workout_prompt


def _escribir(tmp_path, contenido):
    ruta = tmp_path / "templates.toml"
    ruta.write_text(contenido, encoding="utf-8")
    return ruta


def test_cargar_plantillas_validas_crea_modelos_inmutables(tmp_path):
    ruta = _escribir(
        tmp_path,
        """
[[plantillas]]
id = "fuerza"
nombre = "Fuerza"
alias = ["fuerza base"]

[[plantillas.bloques]]
nombre = "Principal"
formato = "EMOM"
descripcion = "Trabajo de fuerza"
""",
    )

    cargadas = templates.cargar_plantillas(ruta)

    assert len(cargadas) == 1
    assert cargadas[0].alias == ("fuerza base",)
    assert cargadas[0].bloques[0].formato == "EMOM"
    with pytest.raises(AttributeError):
        cargadas[0].nombre = "Otra"


def test_rechaza_ids_duplicados(tmp_path, caplog):
    contenido = """
[[plantillas]]
id = "igual"
nombre = "Una"
alias = []
[[plantillas.bloques]]
nombre = "Principal"

[[plantillas]]
id = "igual"
nombre = "Dos"
alias = []
[[plantillas.bloques]]
nombre = "Principal"
"""
    ruta = _escribir(tmp_path, contenido)

    with caplog.at_level(logging.ERROR):
        assert templates.cargar_plantillas(ruta) == ()

    assert "duplicado" in caplog.text


def test_rechaza_alias_duplicados_entre_plantillas(tmp_path, caplog):
    contenido = """
[[plantillas]]
id = "una"
nombre = "Una"
alias = ["fuerza"]
[[plantillas.bloques]]
nombre = "Principal"

[[plantillas]]
id = "dos"
nombre = "Dos"
alias = ["Fuerza"]
[[plantillas.bloques]]
nombre = "Principal"
"""
    ruta = _escribir(tmp_path, contenido)

    with caplog.at_level(logging.ERROR):
        assert templates.cargar_plantillas(ruta) == ()

    assert "Alias duplicado" in caplog.text


def test_archivo_ausente_desactiva_plantillas_sin_lanzar_error(tmp_path, caplog):
    with caplog.at_level(logging.ERROR):
        assert templates.cargar_plantillas(tmp_path / "no-existe.toml") == ()

    assert "Plantillas desactivadas" in caplog.text


def test_toml_corrupto_desactiva_plantillas_sin_lanzar_error(tmp_path, caplog):
    ruta = _escribir(tmp_path, "[[plantillas]\nid =")

    with caplog.at_level(logging.ERROR):
        assert templates.cargar_plantillas(ruta) == ()

    assert "Plantillas desactivadas" in caplog.text


def test_excede_limite_de_bloques_desactiva_plantilla(tmp_path, caplog):
    encabezado = '[[plantillas]]\nid = "larga"\nnombre = "Larga"\nalias = []\n'
    bloques = "".join(
        f'[[plantillas.bloques]]\nnombre = "Bloque {indice}"\n'
        for indice in range(1, templates.LIMITE_BLOQUES + 2)
    )
    ruta = _escribir(tmp_path, encabezado + bloques)

    with caplog.at_level(logging.ERROR):
        assert templates.cargar_plantillas(ruta) == ()

    assert "excede el máximo" in caplog.text


def test_archivo_inicial_contiene_siete_plantillas_y_alias_en_espanol():
    plantillas = templates.cargar_plantillas()

    assert [plantilla.id for plantilla in plantillas] == [
        "musculo_principal_secundario",
        "principales_core",
        "fuerza_finisher",
        "calentamiento_fuerza_accesorios",
        "full_body_circuito",
        "superseries",
        "hibrida",
    ]
    assert templates.buscar_plantilla("espalda y tríceps", plantillas) == plantillas[0]
    assert all(plantilla.bloques for plantilla in plantillas)


def test_prefijos_pueden_separarse_con_saltos_de_linea():
    nombre, titulo, cuerpo = templates.extraer_prefijos_prompt(
        "Plantilla: p+c\nTítulo: Martes\n3x10 sentadilla"
    )

    assert (nombre, titulo, cuerpo) == ("p+c", "Martes", "3x10 sentadilla")


def test_cache_se_invalida_al_cambiar_mtime(tmp_path):
    ruta = _escribir(
        tmp_path,
        """
[[plantillas]]
id = "fuerza"
nombre = "Fuerza"
alias = []
[[plantillas.bloques]]
nombre = "Principal"
""",
    )
    original = templates.cargar_plantillas(ruta)
    ruta.write_text(
        """
[[plantillas]]
id = "resistencia"
nombre = "Resistencia"
alias = []
[[plantillas.bloques]]
nombre = "Metcon"
""",
        encoding="utf-8",
    )
    ruta.touch()

    assert templates.cargar_plantillas(ruta)[0].id == "resistencia"
    assert original[0].id == "fuerza"


def test_aplicar_plantilla_conserva_y_distribuye_en_orden_ejercicios_por_y():
    workout = parse_workout_prompt(
        "3x10 sentadilla y 4x8 zancadas y 5x6 peso muerto y 3x12 prensa"
    )
    plantilla = templates.Plantilla(
        id="pierna",
        nombre="Pierna",
        alias=(),
        bloques=(
            templates.BloquePlantilla("Principal"),
            templates.BloquePlantilla("Accesorio"),
            templates.BloquePlantilla("Core"),
        ),
    )

    resultado = templates.aplicar_plantilla(workout, plantilla)

    assert [ejercicio.name for bloque in resultado.blocks for ejercicio in bloque.exercises] == [
        "sentadilla",
        "zancadas",
        "peso muerto",
        "prensa",
    ]
    assert [len(bloque.exercises) for bloque in resultado.blocks] == [2, 1, 1]
    assert len(resultado.blocks) <= config.LIMITE_BLOQUES


def test_aplicar_plantilla_respeta_cabecera_y_metadatos_existentes():
    workout = parse_workout_prompt(
        "3x10 press banca; Core: EMOM 8 min: 3x30s plancha"
    )
    plantilla = templates.Plantilla(
        id="principales_core",
        nombre="Principales y core",
        alias=(),
        bloques=(
            templates.BloquePlantilla("Principal"),
            templates.BloquePlantilla("Core", descripcion="Estabilidad"),
            templates.BloquePlantilla("Accesorio"),
        ),
    )

    resultado = templates.aplicar_plantilla(workout, plantilla)

    assert [bloque.name for bloque in resultado.blocks] == ["Principal", "Core"]
    assert resultado.blocks[0].exercises[0].name == "press banca"
    assert resultado.blocks[1].exercises[0].name == "plancha"
    assert resultado.blocks[1].format == "EMOM"
    assert resultado.blocks[1].time_limit == "8 min"


def test_aplicar_plantilla_elimina_bloques_vacios_y_recalcula_claves(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "cache_only")
    workout = parse_workout_prompt("Principal: 3x10 sentadilla; Core: 4x8 plancha")
    plantilla = templates.Plantilla(
        id="fuerza",
        nombre="Fuerza",
        alias=(),
        bloques=(
            templates.BloquePlantilla("Principal"),
            templates.BloquePlantilla("Accesorio"),
            templates.BloquePlantilla("Core"),
        ),
    )

    resultado = templates.aplicar_plantilla(workout, plantilla)
    asignaciones = resolve_workout_images(resultado)

    assert [bloque.name for bloque in resultado.blocks] == ["Principal", "Core"]
    assert [asignacion.key for asignacion in asignaciones] == ["0:0", "1:0"]
    assert [asignacion.exercise_name for asignacion in asignaciones] == [
        ejercicio.name for bloque in resultado.blocks for ejercicio in bloque.exercises
    ]
