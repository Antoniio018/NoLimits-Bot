import pytest
from telegram.ext import CallbackQueryHandler, CommandHandler, ConversationHandler, MessageHandler

from src.handlers.etiquetas import (
    ESTADO_ETIQUETAS,
    cancelar_edicion,
    construir_conversacion_etiquetas,
    entrada_editar_etiqueta,
    recibir_tags,
)
from src.services.indexer import _guardar_indice_sync
from tests.conftest import make_fake_context, make_fake_message, make_fake_query, make_fake_update, make_fake_user
from unittest.mock import AsyncMock, patch


@pytest.fixture(autouse=True)
def patch_usuario_autorizado(monkeypatch):
    monkeypatch.setattr("src.handlers.etiquetas.usuario_autorizado", lambda update: True)


def test_conversacion_etiquetas_nombre_y_estructura():
    conversacion = construir_conversacion_etiquetas()
    assert isinstance(conversacion, ConversationHandler)
    assert conversacion.name == "editar_etiquetas"
    assert len(conversacion.entry_points) == 1
    assert isinstance(conversacion.entry_points[0], CallbackQueryHandler)
    assert conversacion.entry_points[0].pattern.pattern == "^editar_etiqueta::\\d+$"
    assert ESTADO_ETIQUETAS in conversacion.states
    assert isinstance(conversacion.states[ESTADO_ETIQUETAS][0], MessageHandler)
    fallback_tipos = {type(h).__name__ for h in conversacion.fallbacks}
    assert "CommandHandler" in fallback_tipos and "CallbackQueryHandler" in fallback_tipos


@pytest.mark.asyncio
async def test_entrada_editar_etiqueta_devuelve_estado_y_guarda_archivo(tmp_path):
    import os
    from src import config

    original_json = config.RUTA_JSON
    config.RUTA_JSON = str(tmp_path / "datos.json")
    try:
        archivo = "carrera_series_prueba.pdf"
        _guardar_indice_sync([{"archivo": archivo, "tipo": "carrera", "subtipo": "series",
                               "nombre": "prueba", "descripcion": "", "tags": ["antiguo"]}])

        msg = make_fake_message()
        query = make_fake_query("editar_etiqueta::0", msg)
        update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)
        context = make_fake_context()
        context.user_data = {"etiqueta_resultados": [archivo]}

        estado = await entrada_editar_etiqueta(update, context)

        assert estado == ESTADO_ETIQUETAS
        assert context.user_data["etiqueta_editar_archivo"] == archivo
        assert "Envía las nuevas etiquetas" in msg.texts[0]
        assert msg.reply_markup is not None
        assert msg.reply_markup.inline_keyboard[0][0].text == "Cancelar"
    finally:
        config.RUTA_JSON = original_json


@pytest.mark.asyncio
async def test_recibir_tags_guarda_y_termina(tmp_path):
    import os
    from src import config

    original_json = config.RUTA_JSON
    config.RUTA_JSON = str(tmp_path / "datos.json")
    try:
        archivo = "carrera_series_prueba.pdf"
        _guardar_indice_sync([{"archivo": archivo, "tipo": "carrera", "subtipo": "series",
                               "nombre": "prueba", "descripcion": "", "tags": []}])

        msg = make_fake_message()
        msg.text = "nuevo tag"
        update = make_fake_update(msg=msg, user=make_fake_user())
        context = make_fake_context()
        context.user_data = {"etiqueta_editar_archivo": archivo}

        estado = await recibir_tags(update, context)

        assert estado == ConversationHandler.END
        assert context.user_data.get("etiqueta_editar_archivo") is None
        assert "Etiquetas actualizadas" in msg.texts[0]

        datos = _guardar_indice_sync
        from src.services.indexer import _cargar_indice_sync
        guardado = _cargar_indice_sync()
        assert guardado[0]["tags"] == ["nuevo", "tag"]
    finally:
        config.RUTA_JSON = original_json


@pytest.mark.asyncio
async def test_recibir_tags_vacias_pide_de_nuevo(tmp_path):
    import os
    from src import config

    original_json = config.RUTA_JSON
    config.RUTA_JSON = str(tmp_path / "datos.json")
    try:
        msg = make_fake_message()
        msg.text = "   "
        update = make_fake_update(msg=msg, user=make_fake_user())
        context = make_fake_context()
        context.user_data = {"etiqueta_editar_archivo": "x.pdf"}

        estado = await recibir_tags(update, context)

        assert estado == ESTADO_ETIQUETAS
        assert "no pueden estar vacías" in msg.texts[0]
    finally:
        config.RUTA_JSON = original_json


@pytest.mark.asyncio
async def test_cancelar_edicion_termina():
    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.user_data = {"etiqueta_editar_archivo": "x.pdf"}

    estado = await cancelar_edicion(update, context)

    assert estado == ConversationHandler.END
    assert "cancelada" in msg.texts[0]
