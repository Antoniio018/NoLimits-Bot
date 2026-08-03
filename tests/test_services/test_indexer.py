import json
import os

import pytest

from src import config
from src.services.indexer import (
    actualizar_json,
    _guardar_indice_sync,
    _cargar_indice_sync,
    parsear_nombre_pdf,
    migrar_entrada,
    etiqueta_entrenamiento,
    nombre_entrenamiento,
    asignar_tags,
    anadir_etiquetas,
    borrar_etiquetas,
)


@pytest.fixture(autouse=True)
def temp_paths(tmp_path):
    original_pdf = config.RUTA_CARPETA_PDF
    original_json = config.RUTA_JSON
    original_cache = config.RUTA_CACHE
    config.RUTA_CARPETA_PDF = str(tmp_path / "Entrenamientos_PDF")
    config.RUTA_JSON = str(tmp_path / "datos.json")
    config.RUTA_CACHE = str(tmp_path / "cache")
    yield
    config.RUTA_CARPETA_PDF = original_pdf
    config.RUTA_JSON = original_json
    config.RUTA_CACHE = original_cache


class TestActualizarJson:
    def test_crea_carpeta_y_json(self):
        total, cambiado = actualizar_json()

        assert total == 0
        assert cambiado is False
        assert os.path.isdir(config.RUTA_CARPETA_PDF)
        with open(config.RUTA_JSON, "r", encoding="utf-8") as f:
            assert json.load(f) == []

    def test_conserva_descripciones_al_reconstruir_indice(self):
        os.makedirs(config.RUTA_CARPETA_PDF, exist_ok=True)

        pdf_path = os.path.join(config.RUTA_CARPETA_PDF, "carrera_series_prueba.pdf")
        with open(pdf_path, "wb") as f:
            f.write(b"pdf")

        pdf_mtime = os.path.getmtime(pdf_path)
        _guardar_indice_sync([
            {
                "archivo": pdf_path,
                "tipo": "carrera",
                "subtipo": "series",
                "nombre": "prueba",
                "descripcion": "Descripción guardada",
                "tags": ["Descripción guardada"],
                "mtime": pdf_mtime,
            }
        ])

        total, cambiado = actualizar_json()

        assert total == 1
        assert cambiado is False

        with open(config.RUTA_JSON, "r", encoding="utf-8") as f:
            datos = json.load(f)

        assert len(datos) == 1
        assert "tags" in datos[0]
        assert "mtime" in datos[0]
        assert datos[0]["descripcion"] == "Descripción guardada"


class TestParsearNombrePdf:
    def test_parseo_correcto(self):
        resultado = parsear_nombre_pdf("carrera_series_prueba.pdf")
        assert resultado == {"tipo": "carrera", "subtipo": "series", "nombre": "prueba"}

    def test_sin_subtipo(self):
        resultado = parsear_nombre_pdf("solo.pdf")
        assert resultado is None

    def test_con_varias_palabras(self):
        resultado = parsear_nombre_pdf("hibrido_fuerza_pecho_triceps.pdf")
        assert resultado == {"tipo": "hibrido", "subtipo": "fuerza", "nombre": "pecho triceps"}


class TestMigrarEntrada:
    def test_migra_desde_descripcion_antigua(self):
        item = {"archivo": "ruta", "descripcion": "antigua"}
        migrar_entrada(item)
        assert item["nombre"] == "antigua"
        assert item["tags"] == []

    def test_agrega_campos_faltantes(self):
        item = {"archivo": "ruta"}
        migrar_entrada(item)
        assert item["nombre"] == ""
        assert item["descripcion"] == ""
        assert item["tags"] == []
        assert item["mtime"] == 0.0

    def test_conserva_tags_existentes(self):
        item = {"archivo": "ruta", "tags": ["tag1", "tag2"]}
        migrar_entrada(item)
        assert item["tags"] == ["tag1", "tag2"]


class TestEtiquetaEntrenamiento:
    def test_con_tags(self):
        ent = {"tags": ["running", "cardio"], "archivo": "x.pdf"}
        assert etiqueta_entrenamiento(ent) == "#running #cardio"

    def test_con_nombre(self):
        ent = {"tags": [], "nombre": "Prueba", "archivo": "x.pdf"}
        assert etiqueta_entrenamiento(ent) == "Prueba"

    def test_sin_tags_ni_nombre(self):
        ent = {"tags": [], "nombre": "", "archivo": "carrera_series_test.pdf"}
        assert etiqueta_entrenamiento(ent) == "carrera_series_test"


class TestAsignarTags:
    def test_asigna_tags(self):
        datos = [{"archivo": "ruta.pdf", "tags": [], "descripcion": ""}]
        resultado = asignar_tags(datos, "ruta.pdf", ["tag1", "tag2"])
        assert resultado is True
        assert datos[0]["tags"] == ["tag1", "tag2"]
        assert datos[0]["descripcion"] == "tag1 tag2"

    def test_sanea_caracteres(self):
        datos = [{"archivo": "ruta.pdf", "tags": [], "descripcion": ""}]
        asignar_tags(datos, "ruta.pdf", ["<script>", "hello*world"])
        assert datos[0]["tags"] == ["script", "helloworld"]

    def test_no_asigna_si_lista_vacia(self):
        datos = [{"archivo": "ruta.pdf", "tags": [], "descripcion": ""}]
        resultado = asignar_tags(datos, "ruta.pdf", [])
        assert resultado is False


class TestNombreEntrenamiento:
    def test_siempre_devuelve_el_nombre_aunque_haya_tags(self):
        ent = {"tags": ["running", "cardio"], "nombre": "Piramidal", "archivo": "x.pdf"}
        assert nombre_entrenamiento(ent) == "Piramidal"

    def test_usa_basename_si_no_hay_nombre(self):
        ent = {"tags": ["running"], "nombre": "", "archivo": "carrera_series_test.pdf"}
        assert nombre_entrenamiento(ent) == "carrera_series_test"

    def test_no_cambia_al_anadir_tags(self):
        ent = {"tags": [], "nombre": "Piramidal", "archivo": "x.pdf"}
        assert nombre_entrenamiento(ent) == "Piramidal"
        ent["tags"] = ["vo2max", "series"]
        assert nombre_entrenamiento(ent) == "Piramidal"


class TestAnadirEtiquetas:
    @pytest.mark.asyncio
    async def test_anade_a_las_existentes(self):
        _guardar_indice_sync([
            {"archivo": "ruta.pdf", "tags": ["a"], "descripcion": "a"}
        ])
        resultante, anadidas = await anadir_etiquetas("ruta.pdf", ["b", "c"])
        assert anadidas == ["b", "c"]
        assert resultante == ["a", "b", "c"]
        guardado = _cargar_indice_sync()
        assert guardado[0]["tags"] == ["a", "b", "c"]
        assert guardado[0]["descripcion"] == "a b c"

    @pytest.mark.asyncio
    async def test_no_duplica_existentes(self):
        _guardar_indice_sync([
            {"archivo": "ruta.pdf", "tags": ["a"], "descripcion": "a"}
        ])
        resultante, anadidas = await anadir_etiquetas("ruta.pdf", ["a", "b"])
        assert anadidas == ["b"]
        assert resultante == ["a", "b"]

    @pytest.mark.asyncio
    async def test_devuelve_none_si_no_existe(self):
        _guardar_indice_sync([])
        resultado = await anadir_etiquetas("no.pdf", ["a"])
        assert resultado is None


class TestBorrarEtiquetas:
    @pytest.mark.asyncio
    async def test_borra_una(self):
        _guardar_indice_sync([
            {"archivo": "ruta.pdf", "tags": ["a", "b", "c"], "descripcion": "a b c"}
        ])
        resultante = await borrar_etiquetas("ruta.pdf", ["b"])
        assert resultante == ["a", "c"]
        guardado = _cargar_indice_sync()
        assert guardado[0]["tags"] == ["a", "c"]
        assert guardado[0]["descripcion"] == "a c"

    @pytest.mark.asyncio
    async def test_puede_vaciar_todas(self):
        _guardar_indice_sync([
            {"archivo": "ruta.pdf", "tags": ["a"], "descripcion": "a"}
        ])
        resultante = await borrar_etiquetas("ruta.pdf", ["a"])
        assert resultante == []
        guardado = _cargar_indice_sync()
        assert guardado[0]["tags"] == []
        assert guardado[0]["descripcion"] == ""

    @pytest.mark.asyncio
    async def test_devuelve_none_si_no_existe(self):
        _guardar_indice_sync([])
        resultado = await borrar_etiquetas("no.pdf", ["a"])
        assert resultado is None
