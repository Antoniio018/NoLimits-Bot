import asyncio
from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from telegram import BotCommandScopeAllPrivateChats, BotCommandScopeChat
from telegram.error import BadRequest, Forbidden, NetworkError, RetryAfter, TimedOut

from src.utils.telegram import (
    api_call_with_retry,
    configurar_menu_comandos,
    dividir_texto,
    safe_answer,
    safe_edit,
)


@pytest.mark.asyncio
async def test_retry_after_espera_y_reintenta():
    llamadas = 0

    async def llamada():
        nonlocal llamadas
        llamadas += 1
        if llamadas == 1:
            raise RetryAfter(retry_after=0)
        return "ok"

    with patch("src.utils.telegram.asyncio.sleep", AsyncMock()) as mock_sleep:
        resultado = await api_call_with_retry(llamada, max_retries=3)

    assert resultado == "ok"
    assert llamadas == 2
    mock_sleep.assert_awaited_once_with(0)


@pytest.mark.asyncio
async def test_retry_after_timedelta_espera_y_reintenta():
    llamadas = 0

    async def llamada():
        nonlocal llamadas
        llamadas += 1
        if llamadas == 1:
            raise RetryAfter(retry_after=timedelta(seconds=0))
        return "ok"

    with patch("src.utils.telegram.asyncio.sleep", AsyncMock()) as mock_sleep:
        resultado = await api_call_with_retry(llamada, max_retries=3)

    assert resultado == "ok"
    assert llamadas == 2
    mock_sleep.assert_awaited_once_with(0)


@pytest.mark.asyncio
async def test_network_error_retries_con_backoff():
    llamadas = 0

    async def llamada():
        nonlocal llamadas
        llamadas += 1
        if llamadas < 3:
            raise NetworkError("boom")
        return "ok"

    with patch("src.utils.telegram.asyncio.sleep", AsyncMock()) as mock_sleep:
        resultado = await api_call_with_retry(llamada, max_retries=3)

    assert resultado == "ok"
    assert llamadas == 3
    esperas = [call.args[0] for call in mock_sleep.await_args_list]
    assert esperas == [1, 2]


@pytest.mark.asyncio
async def test_agota_reintentos_y_relanza():
    async def llamada():
        raise TimedOut()

    with pytest.raises(TimedOut):
        await api_call_with_retry(llamada, max_retries=3)


@pytest.mark.asyncio
async def test_devuelve_primera_respuesta_exitosa():
    async def llamada():
        return "primer intento"

    resultado = await api_call_with_retry(llamada, max_retries=3)
    assert resultado == "primer intento"


@pytest.mark.asyncio
async def test_bad_request_no_se_reintenta():
    llamadas = 0

    async def llamada():
        nonlocal llamadas
        llamadas += 1
        raise BadRequest("message is too long")

    with pytest.raises(BadRequest):
        await api_call_with_retry(llamada, max_retries=3)

    assert llamadas == 1


@pytest.mark.asyncio
async def test_forbidden_no_se_reintenta():
    llamadas = 0

    async def llamada():
        nonlocal llamadas
        llamadas += 1
        raise Forbidden("bot was blocked by the user")

    with pytest.raises(Forbidden):
        await api_call_with_retry(llamada, max_retries=3)

    assert llamadas == 1


@pytest.mark.asyncio
async def test_max_retries_invalido():
    async def llamada():
        return "ok"

    with pytest.raises(ValueError):
        await api_call_with_retry(llamada, max_retries=0)


def test_dividir_texto_corto_no_cambia():
    assert dividir_texto("hola", limite=10) == ["hola"]


def test_dividir_texto_largo_por_lineas():
    texto = "\n".join(f"linea {i}" for i in range(20))

    partes = dividir_texto(texto, limite=30)

    assert len(partes) > 1
    assert all(len(parte) <= 30 for parte in partes)
    assert "\n".join(partes) == texto


def test_dividir_texto_linea_unica_gigante():
    texto = "x" * 55

    partes = dividir_texto(texto, limite=20)

    assert [len(parte) for parte in partes] == [20, 20, 15]
    assert "".join(partes) == texto


@pytest.mark.asyncio
async def test_safe_answer_ignora_query_caducada():
    query = MagicMock()
    query.answer = AsyncMock(side_effect=BadRequest("query is too old"))

    await safe_answer(query, "hola")

    query.answer.assert_awaited_once()


@pytest.mark.asyncio
async def test_safe_edit_cae_a_mensaje_nuevo_si_no_puede_editar():
    query = MagicMock()
    query.edit_message_text = AsyncMock(side_effect=BadRequest("message to edit not found"))
    query.message = MagicMock()
    query.message.reply_text = AsyncMock()

    await safe_edit(query, "texto")

    query.message.reply_text.assert_awaited_once_with("texto", reply_markup=None)


@pytest.mark.asyncio
async def test_safe_edit_no_envia_mensaje_si_no_hay_cambios():
    query = MagicMock()
    query.edit_message_text = AsyncMock(side_effect=BadRequest("Message is not modified"))
    query.message = MagicMock()
    query.message.reply_text = AsyncMock()

    await safe_edit(query, "texto")

    query.message.reply_text.assert_not_awaited()


@pytest.mark.asyncio
async def test_menu_global_y_admin_solo_con_generacion_y_admin():
    import src.config as config_module

    app = AsyncMock()
    app.bot.set_my_commands = AsyncMock()

    with patch.object(config_module, "USUARIOS_ADMIN", [999]):
        await configurar_menu_comandos(app)

    llamadas = app.bot.set_my_commands.await_args_list
    assert len(llamadas) == 2

    global_scope = llamadas[0].kwargs["scope"]
    global_comandos = [c.command for c in llamadas[0].args[0]]
    assert isinstance(global_scope, BotCommandScopeAllPrivateChats)
    assert global_comandos == ["start", "help", "entreno"]

    admin_scope = llamadas[1].kwargs["scope"]
    admin_comandos = [c.command for c in llamadas[1].args[0]]
    assert isinstance(admin_scope, BotCommandScopeChat)
    assert admin_comandos == ["start", "help", "entreno", "admin"]
