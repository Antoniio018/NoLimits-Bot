import os
from unittest.mock import AsyncMock

import pytest
from telegram.ext import ConversationHandler

from src import config
from src.handlers import admin as admin_module
from src.services.image_provider import resolve_exercise_image
from tests.conftest import make_fake_context, make_fake_message, make_fake_query, make_fake_update, make_fake_user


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
    assert etiquetas == ["📊 Estado", "🖼️ Listar imágenes", "🔄 Regenerar imagen", "Cerrar"]


@pytest.mark.asyncio
async def test_cmd_admin_rechaza_no_admin(monkeypatch):
    monkeypatch.setattr(
        admin_module, "rechazar_si_no_admin", AsyncMock(return_value=True)
    )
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
    assert "clave-que-no-debe-aparecer" not in texto
    assert query.answered


@pytest.mark.asyncio
async def test_admin_estado_marca_modo_ai_como_no_integrado(monkeypatch):
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "ai")
    msg = make_fake_message()
    query = make_fake_query("admin::estado", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)

    estado = await admin_module.admin_estado(update, make_fake_context())

    texto = " ".join(msg.texts)
    assert estado == admin_module.MENU_ADMIN
    assert "ai (sin integrar; solo caché)" in texto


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
async def test_admin_regenera_imagen_existente_en_modo_mock():
    resolve_exercise_image("Sentadilla")
    ruta = os.path.join(config.RUTA_EJERCICIOS_ASSETS, "sentadilla.png")
    assert os.path.exists(ruta)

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
    assert os.path.exists(ruta)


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
    update_segunda = make_fake_update(
        msg=msg, user=make_fake_user(), callback_query=query_segunda
    )
    assert await admin_module.admin_listar(update_segunda, make_fake_context()) == admin_module.MENU_ADMIN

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
async def test_admin_regenera_imagen_plana():
    assets = config.RUTA_EJERCICIOS_ASSETS
    os.makedirs(assets, exist_ok=True)
    original = os.path.join(assets, "pecho__press_banca.png")
    with open(original, "wb") as f:
        f.write(b"png")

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

    assert estado == admin_module.MENU_ADMIN
    assert "pecho__press_banca.png" in " ".join(msg.texts)
    assert os.path.exists(original)
    with open(original, "rb") as f:
        assert f.read() != b"png"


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
