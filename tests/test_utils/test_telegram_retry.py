import asyncio
from unittest.mock import AsyncMock, patch

import pytest
from telegram import BotCommandScopeAllPrivateChats, BotCommandScopeChat
from telegram.error import NetworkError, RetryAfter, TimedOut

from src.utils.telegram import api_call_with_retry, configurar_menu_comandos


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
