import logging

import pytest

from src.services import workout_templates as templates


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
