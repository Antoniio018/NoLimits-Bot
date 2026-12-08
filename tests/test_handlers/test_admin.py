import io
import os
from unittest.mock import AsyncMock

import pytest
from PIL import Image
from telegram.ext import ConversationHandler

from src import config
from src.handlers import admin as admin_module
from src.services.image_provider import resolve_exercise_image
from tests.conftest import (
    make_fake_context,
    make_fake_message,
    make_fake_query,
    make_fake_update,
    make_fake_user,
)


@pytest.fixture(autouse=True)
def temp_assets(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")


@pytest.mark.asyncio
async def test_cmd_admin_muestra_menu_para_admin():
    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())

    estado = await admin_module.cmd_admin(update, make_fake_context())

    assert estado == admin_module.MENU_ADMIN
    etiquetas = [b.text for fila in msg.reply_markup.inline_keyboard for b in fila]
    assert etiquetas == [
        "📊 Estado",
        "🖼️ Listar imágenes",
        "📋 Sin imagen real",
        "🔄 Regenerar imagen",
        "⬆️ Subir imagen real",
        "Cerrar",
    ]


@pytest.mark.asyncio
async def test_cmd_admin_rechaza_no_admin(monkeypatch):
    monkeypatch.setattr(admin_module, "rechazar_si_no_admin", AsyncMock(return_value=True))
    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())

    estado = await admin_module.cmd_admin(update, make_fake_context())

    assert estado == ConversationHandler.END
    assert msg.texts == []


@pytest.mark.asyncio
async def test_admin_estado_muestra_modo_sin_secretos(monkeypatch):
    monkeypatch.setattr(config, "IMAGE_API_KEY", "clave-que-no-debe-aparecer")
    msg = make_fake_message()
    query = make_fake_query("admin::estado", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)

    estado = await admin_module.admin_estado(update, make_fake_context())

    texto = " ".join(msg.texts)
    assert estado == admin_module.MENU_ADMIN
    assert "Proveedor de imágenes: mock" in texto
    assert "Persistencia:" not in texto
    assert "clave-que-no-debe-aparecer" not in texto
    assert query.answered


@pytest.mark.asyncio
async def test_admin_estado_marca_modo_ai_integrado(monkeypatch):
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "ai")
    msg = make_fake_message()
    query = make_fake_query("admin::estado", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)

    estado = await admin_module.admin_estado(update, make_fake_context())

    texto = " ".join(msg.texts)
    assert estado == admin_module.MENU_ADMIN
    assert "ai (OpenAI-compatible)" in texto


@pytest.mark.asyncio
async def test_admin_estado_rechaza_callback_no_admin(monkeypatch):
    monkeypatch.setattr(admin_module, "usuario_admin", lambda update: False)
    msg = make_fake_message()
    query = make_fake_query("admin::estado", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)

    estado = await admin_module.admin_estado(update, make_fake_context())

    assert estado == admin_module.MENU_ADMIN
    query.answer.assert_awaited_once_with("Acceso denegado.", show_alert=True)


@pytest.mark.asyncio
async def test_admin_listar_muestra_imagenes():
    os.makedirs(config.RUTA_EJERCICIOS_ASSETS, exist_ok=True)
    with open(os.path.join(config.RUTA_EJERCICIOS_ASSETS, "sentadilla.png"), "wb") as f:
        f.write(b"png")

    msg = make_fake_message()
    query = make_fake_query("admin::listar", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)

    estado = await admin_module.admin_listar(update, make_fake_context())

    assert estado == admin_module.MENU_ADMIN
    assert "sentadilla.png" in msg.texts[0]


@pytest.mark.asyncio
async def test_admin_regenera_placeholder_existente_en_modo_mock():
    placeholder = resolve_exercise_image("Sentadilla")
    assert placeholder.source == "mock"
    assert os.path.exists(placeholder.path)

    msg = make_fake_message()
    query = make_fake_query("admin::regenerar", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)
    context = make_fake_context()

    estado = await admin_module.pedir_regenerar(update, context)
    assert estado == admin_module.ESPERANDO_EJERCICIO

    msg.text = "Sentadilla"
    estado = await admin_module.recibir_ejercicio(
        make_fake_update(msg=msg, user=make_fake_user()), context
    )

    assert estado == admin_module.MENU_ADMIN
    assert "regenerada" in " ".join(msg.texts).lower()
    assert os.path.exists(placeholder.path)


@pytest.mark.asyncio
async def test_admin_no_regenera_en_cache_only(monkeypatch):
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "cache_only")
    msg = make_fake_message()
    query = make_fake_query("admin::regenerar", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)

    estado = await admin_module.pedir_regenerar(update, make_fake_context())

    assert estado == admin_module.MENU_ADMIN
    assert "IMAGE_PROVIDER_MODE=mock" in msg.texts[0]


@pytest.mark.asyncio
async def test_admin_listar_muestra_nombres_planos():
    assets = config.RUTA_EJERCICIOS_ASSETS
    os.makedirs(assets, exist_ok=True)
    with open(os.path.join(assets, "pecho__press_banca.png"), "wb") as f:
        f.write(b"png")

    msg = make_fake_message()
    query = make_fake_query("admin::listar", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)

    estado = await admin_module.admin_listar(update, make_fake_context())

    assert estado == admin_module.MENU_ADMIN
    assert "pecho__press_banca.png" in msg.texts[0]


@pytest.mark.asyncio
async def test_admin_listar_pagina_resultados():
    assets = config.RUTA_EJERCICIOS_ASSETS
    os.makedirs(assets, exist_ok=True)
    for indice in range(35):
        with open(os.path.join(assets, f"ejercicio_{indice:02d}.png"), "wb") as f:
            f.write(b"png")

    msg = make_fake_message()
    query = make_fake_query("admin::listar", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)
    assert await admin_module.admin_listar(update, make_fake_context()) == admin_module.MENU_ADMIN

    texto = msg.texts[-1]
    assert "página 1/2" in texto
    assert "ejercicio_00.png" in texto
    assert "ejercicio_29.png" in texto
    assert "ejercicio_30.png" not in texto
    datos = [b.callback_data for fila in msg.reply_markup.inline_keyboard for b in fila]
    assert "admin::listar::1" in datos

    query_segunda = make_fake_query("admin::listar::1", msg)
    update_segunda = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query_segunda)
    assert (
        await admin_module.admin_listar(update_segunda, make_fake_context())
        == admin_module.MENU_ADMIN
    )

    texto = msg.texts[-1]
    assert "página 2/2" in texto
    assert "ejercicio_30.png" in texto
    assert "ejercicio_29.png" not in texto
    datos = [b.callback_data for fila in msg.reply_markup.inline_keyboard for b in fila]
    assert "admin::listar::0" in datos


@pytest.mark.asyncio
async def test_admin_estado_muestra_tamano_en_kb():
    msg = make_fake_message()
    query = make_fake_query("admin::estado", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)

    await admin_module.admin_estado(update, make_fake_context())

    assert "KB" in msg.texts[-1]


@pytest.mark.asyncio
async def test_timeout_admin_avisa_y_cierra():
    msg = make_fake_message()
    query = make_fake_query("admin::estado", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)

    estado = await admin_module.timeout_admin(update, make_fake_context())

    assert estado == ConversationHandler.END
    assert query.answered
    assert "caducó" in " ".join(msg.texts)


@pytest.mark.asyncio
async def test_timeout_admin_sin_callback_avisa():
    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())

    estado = await admin_module.timeout_admin(update, make_fake_context())

    assert estado == ConversationHandler.END
    assert "caducó" in " ".join(msg.texts)


def test_conversacion_admin_incluye_timeout_y_reentrada():
    conversacion = admin_module.construir_conversacion_admin()

    assert ConversationHandler.TIMEOUT in conversacion.states
    assert conversacion.allow_reentry is True


@pytest.mark.asyncio
async def test_admin_pide_confirmacion_para_reemplazar_imagen_real():
    assets = config.RUTA_EJERCICIOS_ASSETS
    os.makedirs(assets, exist_ok=True)
    original = os.path.join(assets, "pecho__press_banca.png")
    Image.new("RGB", (12, 12), "green").save(original)
    contenido = open(original, "rb").read()

    msg = make_fake_message()
    query = make_fake_query("admin::regenerar", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)
    context = make_fake_context()

    estado = await admin_module.pedir_regenerar(update, context)
    assert estado == admin_module.ESPERANDO_EJERCICIO

    msg.text = "Pecho Press Banca"
    estado = await admin_module.recibir_ejercicio(
        make_fake_update(msg=msg, user=make_fake_user()), context
    )

    assert estado == admin_module.CONFIRMAR_REGENERAR
    assert "no se sobrescribirá" in " ".join(msg.texts)
    assert open(original, "rb").read() == contenido
    datos = [b.callback_data for fila in msg.reply_markup.inline_keyboard for b in fila]
    assert "admin::regenerar_confirmar" in datos
    assert "admin::regenerar_cancelar" in datos

    query_confirmar = make_fake_query("admin::regenerar_confirmar", msg)
    update_confirmar = make_fake_update(
        msg=msg, user=make_fake_user(), callback_query=query_confirmar
    )
    estado = await admin_module.confirmar_regenerar(update_confirmar, context)

    assert estado == admin_module.MENU_ADMIN
    assert not os.path.exists(original)
    placeholders = os.listdir(os.path.join(assets, ".placeholders"))
    assert len(placeholders) == 1
    assert placeholders[0].endswith("press_banca.png")
    assert os.listdir(os.path.join(assets, ".trash"))
    assert "archivada" in " ".join(msg.texts).lower()


@pytest.mark.asyncio
async def test_admin_cancela_reemplazo_de_imagen_real():
    assets = config.RUTA_EJERCICIOS_ASSETS
    os.makedirs(assets, exist_ok=True)
    original = os.path.join(assets, "sentadilla.png")
    Image.new("RGB", (12, 12), "green").save(original)

    msg = make_fake_message()
    query = make_fake_query("admin::regenerar", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)
    context = make_fake_context()
    await admin_module.pedir_regenerar(update, context)
    msg.text = "Sentadilla"
    await admin_module.recibir_ejercicio(make_fake_update(msg=msg, user=make_fake_user()), context)

    query_cancelar = make_fake_query("admin::regenerar_cancelar", msg)
    update_cancelar = make_fake_update(
        msg=msg, user=make_fake_user(), callback_query=query_cancelar
    )
    estado = await admin_module.cancelar_regenerar(update_cancelar, context)

    assert estado == admin_module.MENU_ADMIN
    assert os.path.exists(original)
    assert "cancelada" in " ".join(msg.texts).lower()


@pytest.mark.asyncio
async def test_admin_pendientes_muestra_ausencias(tmp_path, monkeypatch):
    from src.services.image_provider import registrar_ejercicio_sin_imagen

    registro = tmp_path / "data" / "ejercicios_sin_imagen.jsonl"
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_SIN_IMAGEN", str(registro))
    registrar_ejercicio_sin_imagen(
        "sentadilla búlgara", grupo="piernas", contexto="entreno", usuario=1
    )

    msg = make_fake_message()
    query = make_fake_query("admin::pendientes", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)

    estado = await admin_module.admin_pendientes(update, make_fake_context())

    assert estado == admin_module.MENU_ADMIN
    texto = " ".join(msg.texts)
    assert "sentadilla búlgara" in texto
    assert "piernas" in texto
    assert "1" in texto


@pytest.mark.asyncio
async def test_admin_listar_recorta_nombres_largos():
    nombre = "ejercicio_" + ("a" * 120) + ".png"
    ruta = os.path.join(config.RUTA_EJERCICIOS_ASSETS, nombre)
    os.makedirs(config.RUTA_EJERCICIOS_ASSETS, exist_ok=True)
    with open(ruta, "wb") as f:
        f.write(b"png")

    msg = make_fake_message()
    query = make_fake_query("admin::listar", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)

    await admin_module.admin_listar(update, make_fake_context())

    texto = msg.texts[-1]
    assert nombre not in texto
    assert "…" in texto
    assert all(len(linea) <= 100 for linea in texto.splitlines())


@pytest.mark.asyncio
async def test_admin_rechaza_nombre_de_ejercicio_demasiado_largo():
    msg = make_fake_message()
    query = make_fake_query("admin::regenerar", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)
    context = make_fake_context()

    assert await admin_module.pedir_regenerar(update, context) == admin_module.ESPERANDO_EJERCICIO

    msg.text = "x" * (admin_module.LIMITE_NOMBRE_EJERCICIO + 1)
    estado = await admin_module.recibir_ejercicio(
        make_fake_update(msg=msg, user=make_fake_user()), context
    )

    assert estado == admin_module.ESPERANDO_EJERCICIO
    assert "demasiado largo" in msg.texts[-1]


@pytest.mark.asyncio
async def test_admin_sube_imagen_real_desde_foto():
    msg = make_fake_message()
    query = make_fake_query("admin::subir", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)
    context = make_fake_context()

    assert await admin_module.pedir_subir_imagen(update, context) == admin_module.ESPERANDO_SUBIDA

    png = io.BytesIO()
    Image.new("RGB", (20, 20), "green").save(png, format="PNG")
    photo = type("Photo", (), {"file_id": "file-photo"})()
    msg.photo = [photo]
    msg.caption = "piernas__sentadilla_bulgara"

    telegram_file = type(
        "TelegramFile",
        (),
        {"download_as_bytearray": AsyncMock(return_value=bytearray(png.getvalue()))},
    )()
    context.bot.get_file = AsyncMock(return_value=telegram_file)

    estado = await admin_module.recibir_imagen_real(
        make_fake_update(msg=msg, user=make_fake_user()),
        context,
    )

    assert estado == admin_module.MENU_ADMIN
    destino = os.path.join(
        config.RUTA_EJERCICIOS_ASSETS,
        "piernas__sentadilla_bulgara.png",
    )
    assert os.path.exists(destino)
    assert "Imagen real guardada" in msg.texts[-1]


@pytest.mark.asyncio
async def test_admin_rechaza_documento_no_imagen():
    msg = make_fake_message()
    msg.caption = "sentadilla"
    msg.document = type(
        "Document",
        (),
        {
            "mime_type": "application/pdf",
            "file_name": "manual.pdf",
            "file_id": "file-pdf",
        },
    )()

    estado = await admin_module.recibir_imagen_real(
        make_fake_update(msg=msg, user=make_fake_user()),
        make_fake_context(),
    )

    assert estado == admin_module.ESPERANDO_SUBIDA
    assert "Solo acepto" in msg.texts[-1]


@pytest.mark.asyncio
async def test_volver_menu_admin_restaura_el_menu():
    msg = make_fake_message()
    query = make_fake_query("admin::menu", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)

    estado = await admin_module.volver_menu_admin(update, make_fake_context())

    assert estado == admin_module.MENU_ADMIN
    assert "Panel de administración" in msg.texts[-1]
    assert query.answered


@pytest.mark.asyncio
async def test_cerrar_admin_cierra_la_conversacion():
    msg = make_fake_message()
    query = make_fake_query("admin::cerrar", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)

    estado = await admin_module.cerrar_admin(update, make_fake_context())

    assert estado == ConversationHandler.END
    assert "cerrado" in msg.texts[-1].lower()


@pytest.mark.asyncio
async def test_cancelar_admin_cierra_desde_texto():
    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())

    estado = await admin_module.cancelar_admin(update, make_fake_context())

    assert estado == ConversationHandler.END
    assert "cerrado" in msg.texts[-1].lower()


@pytest.mark.asyncio
async def test_flujos_admin_no_incluyen_backticks():
    assets = config.RUTA_EJERCICIOS_ASSETS
    os.makedirs(assets, exist_ok=True)
    original = os.path.join(assets, "pecho__press_banca.png")
    Image.new("RGB", (12, 12), "green").save(original)

    msg = make_fake_message()
    context = make_fake_context()

    await admin_module.cmd_admin(make_fake_update(msg=msg, user=make_fake_user()), context)

    query = make_fake_query("admin::regenerar", msg)
    await admin_module.pedir_regenerar(
        make_fake_update(msg=msg, user=make_fake_user(), callback_query=query), context
    )
    msg.text = "Pecho Press Banca"
    await admin_module.recibir_ejercicio(make_fake_update(msg=msg, user=make_fake_user()), context)

    query_confirmar = make_fake_query("admin::regenerar_confirmar", msg)
    await admin_module.confirmar_regenerar(
        make_fake_update(msg=msg, user=make_fake_user(), callback_query=query_confirmar), context
    )

    query_subir = make_fake_query("admin::subir", msg)
    await admin_module.pedir_subir_imagen(
        make_fake_update(msg=msg, user=make_fake_user(), callback_query=query_subir), context
    )

    msg.caption = "   "
    await admin_module.recibir_imagen_real(
        make_fake_update(msg=msg, user=make_fake_user()), context
    )

    png = io.BytesIO()
    Image.new("RGB", (20, 20), "green").save(png, format="PNG")
    photo = type("Photo", (), {"file_id": "file-photo"})()
    msg.photo = [photo]
    msg.caption = "piernas__sentadilla_bulgara"
    telegram_file = type(
        "TelegramFile",
        (),
        {"download_as_bytearray": AsyncMock(return_value=bytearray(png.getvalue()))},
    )()
    context.bot.get_file = AsyncMock(return_value=telegram_file)
    await admin_module.recibir_imagen_real(
        make_fake_update(msg=msg, user=make_fake_user()), context
    )

    assert all("`" not in texto for texto in msg.texts), msg.texts
