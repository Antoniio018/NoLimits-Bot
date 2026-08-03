from unittest.mock import AsyncMock, patch

import pytest
from telegram.ext import CallbackQueryHandler, CommandHandler, ConversationHandler, MessageHandler

from src import config
from src.handlers.etiquetas import (
    MENU_ACCION,
    AWAIT_ETIQUETA,
    BORRAR,
    accion_borrar,
    accion_listo,
    borrar_etiqueta_callback,
    cancelar_edicion,
    construir_conversacion_etiquetas,
    entrada_editar_etiqueta,
    recibir_etiqueta,
)
from src.services.indexer import _cargar_indice_sync, _guardar_indice_sync
from tests.conftest import make_fake_context, make_fake_message, make_fake_query, make_fake_update, make_fake_user


@pytest.fixture(autouse=True)
def patch_usuario_autorizado(monkeypatch):
    monkeypatch.setattr("src.handlers.etiquetas.usuario_autorizado", lambda update: True)


@pytest.fixture(autouse=True)
def temp_paths(tmp_path):
    original_json = config.RUTA_JSON
    config.RUTA_JSON = str(tmp_path / "datos.json")
    yield
    config.RUTA_JSON = original_json


ARCHIVO = "carrera_series_prueba.pdf"


def _guardar_con_tags(tags):
    _guardar_indice_sync([
        {"archivo": ARCHIVO, "tipo": "carrera", "subtipo": "series",
         "nombre": "prueba", "descripcion": " ".join(tags), "tags": tags}
    ])


def _contexto_edicion(archivo=ARCHIVO):
    context = make_fake_context()
    context.user_data = {"etiqueta_editar_archivo": archivo}
    return context


def test_conversacion_etiquetas_nombre_y_estructura():
    conversacion = construir_conversacion_etiquetas()
    assert isinstance(conversacion, ConversationHandler)
    assert conversacion.name == "editar_etiquetas"
    assert len(conversacion.entry_points) == 1
    assert isinstance(conversacion.entry_points[0], CallbackQueryHandler)
    assert conversacion.entry_points[0].pattern.pattern == "^editar_etiqueta::\\d+$"
    assert MENU_ACCION in conversacion.states
    assert AWAIT_ETIQUETA in conversacion.states
    assert BORRAR in conversacion.states
    assert isinstance(conversacion.states[AWAIT_ETIQUETA][0], MessageHandler)
    fallback_tipos = {type(h).__name__ for h in conversacion.fallbacks}
    assert "CommandHandler" in fallback_tipos and "CallbackQueryHandler" in fallback_tipos


@pytest.mark.asyncio
async def test_entrada_muestra_menu_con_nombre_y_botones():
    _guardar_con_tags(["a"])
    msg = make_fake_message()
    query = make_fake_query("editar_etiqueta::0", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)
    context = make_fake_context()
    context.user_data = {"etiqueta_resultados": [ARCHIVO]}

    estado = await entrada_editar_etiqueta(update, context)

    assert estado == MENU_ACCION
    assert "prueba" in msg.texts[0]
    assert "#a" in msg.texts[0]
    assert msg.reply_markup is not None
    etiquetas_botones = [b.text for fila in msg.reply_markup.inline_keyboard for b in fila]
    assert any("Añadir" in t for t in etiquetas_botones)
    assert any("Borrar" in t for t in etiquetas_botones)
    assert any("Listo" in t for t in etiquetas_botones)
    assert any("Cancelar" in t for t in etiquetas_botones)


@pytest.mark.asyncio
async def test_recibir_etiqueta_anade_a_existentes_y_devuelve_menu():
    _guardar_con_tags(["a"])
    msg = make_fake_message()
    msg.text = "b c"
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = _contexto_edicion()

    estado = await recibir_etiqueta(update, context)

    assert estado == MENU_ACCION
    assert "Añadir otra" in msg.texts[0] or "#a #b #c" in msg.texts[0]
    assert msg.reply_markup is not None
    guardado = _cargar_indice_sync()
    assert guardado[0]["tags"] == ["a", "b", "c"]


@pytest.mark.asyncio
async def test_recibir_etiqueta_duplicada_se_queda_esperando():
    _guardar_con_tags(["a"])
    msg = make_fake_message()
    msg.text = "a"
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = _contexto_edicion()

    estado = await recibir_etiqueta(update, context)

    assert estado == AWAIT_ETIQUETA
    assert "ya existía" in msg.texts[0]
    guardado = _cargar_indice_sync()
    assert guardado[0]["tags"] == ["a"]


@pytest.mark.asyncio
async def test_accion_borrar_muestra_lista_de_etiquetas():
    _guardar_con_tags(["a", "b"])
    msg = make_fake_message()
    query = make_fake_query("etiqueta_accion::borrar", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)
    context = _contexto_edicion()

    estado = await accion_borrar(update, context)

    assert estado == BORRAR
    assert "prueba" in msg.texts[0]
    etiquetas_botones = [b.text for fila in msg.reply_markup.inline_keyboard for b in fila]
    assert "🗑️ #a" in etiquetas_botones
    assert "🗑️ #b" in etiquetas_botones


@pytest.mark.asyncio
async def test_borrar_etiqueta_quita_una_y_sigue_en_borrar():
    _guardar_con_tags(["a", "b"])
    msg = make_fake_message()
    query = make_fake_query("borrar_etiqueta::0", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)
    context = _contexto_edicion()

    estado = await borrar_etiqueta_callback(update, context)

    assert estado == BORRAR
    assert "borrada" in msg.texts[0]
    guardado = _cargar_indice_sync()
    assert guardado[0]["tags"] == ["b"]


@pytest.mark.asyncio
async def test_borrar_ultima_etiqueta_vacia_lista():
    _guardar_con_tags(["a"])
    msg = make_fake_message()
    query = make_fake_query("borrar_etiqueta::0", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)
    context = _contexto_edicion()

    estado = await borrar_etiqueta_callback(update, context)

    assert estado == BORRAR
    assert "(sin etiquetas)" in msg.texts[0]
    guardado = _cargar_indice_sync()
    assert guardado[0]["tags"] == []
    assert guardado[0]["descripcion"] == ""


@pytest.mark.asyncio
async def test_accion_listo_termina_y_guarda():
    _guardar_con_tags(["a"])
    msg = make_fake_message()
    query = make_fake_query("etiqueta_accion::listo", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)
    context = _contexto_edicion()

    estado = await accion_listo(update, context)

    assert estado == ConversationHandler.END
    assert "Cambios guardados" in msg.texts[0]
    assert context.user_data.get("etiqueta_editar_archivo") is None


@pytest.mark.asyncio
async def test_cancelar_edicion_termina():
    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = _contexto_edicion()

    estado = await cancelar_edicion(update, context)

    assert estado == ConversationHandler.END
    assert "cancelada" in msg.texts[0]
    assert context.user_data.get("etiqueta_editar_archivo") is None
