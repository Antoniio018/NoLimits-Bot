from unittest.mock import AsyncMock, patch

import pytest

import src.bot as bot_module
from src.bot import on_callback
from tests.conftest import make_fake_context, make_fake_message, make_fake_query, make_fake_update, make_fake_user


@pytest.mark.asyncio
async def test_on_callback_accion_no_reconocida():
    msg = make_fake_message()
    query = make_fake_query("no_existe::x", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)
    context = make_fake_context()
    context.user_data = {}

    with patch.object(bot_module, "usuario_autorizado", lambda update: True):
        with patch("src.services.indexer.cargar_indice", AsyncMock(return_value=[])):
            await on_callback(update, context)

    assert "Acción no reconocida" in msg.texts[0]


@pytest.mark.asyncio
async def test_on_callback_despacha_al_handler_correcto():
    msg = make_fake_message()
    query = make_fake_query("tipo::carrera", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)
    context = make_fake_context()
    context.user_data = {}

    mock_handler = AsyncMock()
    with patch.object(bot_module, "usuario_autorizado", lambda update: True):
        with patch.object(bot_module, "_CALLBACK_DISPATCH", {"tipo": mock_handler}):
            with patch("src.services.indexer.cargar_indice", AsyncMock(return_value=[])):
                await on_callback(update, context)

    mock_handler.assert_awaited_once()
    assert mock_handler.await_args.args[1:] == ([], ["tipo", "carrera"], {}, context)


@pytest.mark.asyncio
async def test_on_callback_no_autorizado_responde_alerta():
    msg = make_fake_message()
    query = make_fake_query("tipo::carrera", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)
    context = make_fake_context()
    context.user_data = {}

    with patch.object(bot_module, "usuario_autorizado", lambda update: False):
        await on_callback(update, context)

    query.answer.assert_awaited_once()
    assert query.answer.await_args.args == ("Acceso denegado.",)
    assert query.answer.await_args.kwargs.get("show_alert") is True
