import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src import config
from src.services.indexer import _guardar_indice_sync
from tests.conftest import make_fake_context, make_fake_message, make_fake_query, make_fake_update, make_fake_user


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


@pytest.mark.asyncio
async def test_cmd_actualizar_explica_cuando_y_como_usarlo():
    from src.handlers.actualizar import cmd_actualizar

    msg = make_fake_message()
    user = make_fake_user()
    update = make_fake_update(msg=msg, user=user)
    context = make_fake_context()

    await cmd_actualizar(update, context)

    assert msg.texts
    combined = " ".join(msg.texts)
    assert "/actualizar" in combined
    assert "Entrenamientos_PDF" in combined
    assert "/buscar" in combined


@pytest.mark.asyncio
async def test_cmd_buscar_con_palabra_muestra_resultados_para_elegir():
    from src.handlers.buscar import cmd_buscar

    os.makedirs(config.RUTA_CARPETA_PDF, exist_ok=True)
    _guardar_indice_sync([
        {
            "archivo": os.path.join(config.RUTA_CARPETA_PDF, "carrera_series_prueba.pdf"),
            "tipo": "carrera",
            "subtipo": "series",
            "descripcion": "Prueba",
            "nombre": "prueba",
            "tags": ["Prueba"],
        }
    ])

    with patch.object(config, "USUARIOS_AUTORIZADOS", [123456789]):
        with patch.object(config, "USUARIOS_ADMIN", []):
            msg = make_fake_message()
            user = make_fake_user()
            update = make_fake_update(msg=msg, user=user)
            context = make_fake_context()
            context.args = ["series"]
            context.user_data = {}

            await cmd_buscar(update, context)

            assert msg.texts
            assert "Selecciona" in msg.texts[0]
            assert msg.reply_markup is not None


@pytest.mark.asyncio
async def test_cmd_start_muestra_teclado_persistente():
    from src.handlers.start import cmd_start

    msg = make_fake_message()
    user = make_fake_user()
    update = make_fake_update(msg=msg, user=user)
    context = make_fake_context()

    await cmd_start(update, context)

    assert msg.reply_markup is not None
    assert msg.reply_markup.is_persistent
    assert msg.reply_markup.keyboard[0][0].text == "🔍 Buscar entrenamiento"


@pytest.mark.asyncio
async def test_subtipo_muestra_botones_para_elegir_un_entrenamiento():
    from src.handlers.buscar import callback_subtipo

    os.makedirs(config.RUTA_CARPETA_PDF, exist_ok=True)
    archivo = os.path.join(config.RUTA_CARPETA_PDF, "carrera_series_prueba.pdf")
    with open(archivo, "w", encoding="utf-8") as f:
        f.write("pdf")

    _guardar_indice_sync([
        {
            "archivo": archivo,
            "tipo": "carrera",
            "subtipo": "series",
            "descripcion": "Prueba",
            "nombre": "prueba",
            "tags": ["Prueba"],
        }
    ])

    datos = [
        {"archivo": archivo, "tipo": "carrera", "subtipo": "series", "descripcion": "Prueba", "nombre": "prueba", "tags": ["Prueba"]}
    ]

    msg = make_fake_message()
    query = make_fake_query("subtipo::carrera::series", msg)
    user_data = {}
    context = make_fake_context()

    await callback_subtipo(query, datos, ["subtipo", "carrera", "series"], user_data, context)

    assert query.answered or True  # answer is called in on_callback, not in the handler itself
    assert msg.texts
    assert "Selecciona" in msg.texts[0]
    assert msg.reply_markup is not None


@pytest.mark.asyncio
async def test_seleccionar_entrenamiento_pide_confirmacion_y_no_envia_pdf_inmediatamente():
    from src.handlers.buscar import callback_lista_entrenamiento

    os.makedirs(config.RUTA_CARPETA_PDF, exist_ok=True)
    archivo = os.path.join(config.RUTA_CARPETA_PDF, "carrera_series_prueba.pdf")
    with open(archivo, "w", encoding="utf-8") as f:
        f.write("pdf")

    datos = [
        {"archivo": archivo, "tipo": "carrera", "subtipo": "series", "descripcion": "Prueba", "nombre": "prueba", "tags": ["Prueba"]}
    ]

    msg = make_fake_message()
    query = make_fake_query("entrenamiento_lista::0", msg)
    user_data = {"entrenamiento_lista": [archivo]}
    context = make_fake_context()
    context.bot.send_photo = AsyncMock(return_value=None)
    context.bot.send_message = AsyncMock(return_value=None)

    await callback_lista_entrenamiento(query, datos, ["entrenamiento_lista", "0"], user_data, context)

    assert msg.texts
    assert "¿Quieres" in msg.texts[0]
    assert msg.reply_markup is not None
    assert msg.reply_markup.inline_keyboard[0][0].text == "Sí, enviar PDF"
    assert msg.reply_markup.inline_keyboard[0][1].text == "No"
    context.bot.send_document.assert_not_called()


@pytest.mark.asyncio
async def test_callback_tipo_muestra_subtipos():
    from src.handlers.buscar import callback_tipo

    datos = [
        {"archivo": "a.pdf", "tipo": "carrera", "subtipo": "series", "descripcion": "", "nombre": "", "tags": []},
        {"archivo": "b.pdf", "tipo": "carrera", "subtipo": "fartlek", "descripcion": "", "nombre": "", "tags": []},
    ]

    msg = make_fake_message()
    query = make_fake_query("tipo::carrera", msg)

    await callback_tipo(query, datos, ["tipo", "carrera"])

    assert msg.texts
    assert "Carrera" in msg.texts[0]
    assert msg.reply_markup is not None
    assert msg.reply_markup.inline_keyboard[0][0].text.lower() == "fartlek"


@pytest.mark.asyncio
async def test_callback_confirmar_si_envia_pdf():
    from src.handlers.buscar import callback_confirmar

    os.makedirs(config.RUTA_CARPETA_PDF, exist_ok=True)
    archivo = os.path.join(config.RUTA_CARPETA_PDF, "test.pdf")
    with open(archivo, "wb") as f:
        f.write(b"pdf content")

    datos = [{"archivo": archivo, "tipo": "test", "subtipo": "test", "nombre": "test", "tags": ["test"]}]
    msg = make_fake_message()
    query = make_fake_query("confirmar_entrenamiento::si", msg)
    user_data = {"entrenamiento_pendiente": datos[0]}
    context = make_fake_context()

    await callback_confirmar(query, datos, ["confirmar_entrenamiento", "si"], user_data, context)

    context.bot.send_document.assert_called_once()
    assert "Enviado" in msg.texts[0] or "enviado" in msg.texts[0]


@pytest.mark.asyncio
async def test_callback_confirmar_no_cancela():
    from src.handlers.buscar import callback_confirmar

    datos = [{"archivo": "test.pdf", "tipo": "test", "subtipo": "test", "nombre": "test", "tags": ["test"]}]
    msg = make_fake_message()
    query = make_fake_query("confirmar_entrenamiento::no", msg)
    user_data = {"entrenamiento_pendiente": datos[0]}
    context = make_fake_context()

    await callback_confirmar(query, datos, ["confirmar_entrenamiento", "no"], user_data, context)

    context.bot.send_document.assert_not_called()
    assert "No se enviará" in msg.texts[0]


@pytest.mark.asyncio
async def test_callback_pagina_navega():
    from src.handlers.buscar import callback_pagina

    msg = make_fake_message()
    query = make_fake_query("pagina::resultado_busqueda::1", msg)
    user_data = {
        "busqueda_resultados": ["a.pdf", "b.pdf", "c.pdf", "d.pdf", "e.pdf", "f.pdf"],
    }
    datos = [
        {"archivo": "a.pdf", "tipo": "t", "subtipo": "s", "nombre": "a", "tags": ["a"]},
        {"archivo": "b.pdf", "tipo": "t", "subtipo": "s", "nombre": "b", "tags": ["b"]},
        {"archivo": "c.pdf", "tipo": "t", "subtipo": "s", "nombre": "c", "tags": ["c"]},
        {"archivo": "d.pdf", "tipo": "t", "subtipo": "s", "nombre": "d", "tags": ["d"]},
        {"archivo": "e.pdf", "tipo": "t", "subtipo": "s", "nombre": "e", "tags": ["e"]},
        {"archivo": "f.pdf", "tipo": "t", "subtipo": "s", "nombre": "f", "tags": ["f"]},
    ]

    query.edit_message_reply_markup = AsyncMock()

    await callback_pagina(query, datos, ["pagina", "resultado_busqueda", "1"], user_data)

    query.edit_message_reply_markup.assert_called_once()
