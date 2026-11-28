from unittest.mock import AsyncMock, patch

import pytest

from tests.conftest import make_fake_context, make_fake_message, make_fake_update, make_fake_user


@pytest.mark.asyncio
async def test_cmd_entreno_sin_prompt_muestra_uso():
    from src.handlers.entreno import cmd_entreno

    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.args = []

    await cmd_entreno(update, context)

    assert msg.texts
    assert "/entreno" in msg.texts[0]


@pytest.mark.asyncio
async def test_cmd_entreno_genera_texto_y_envia_imagen(tmp_path, monkeypatch):
    from src import config
    from src.handlers.entreno import cmd_entreno

    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path / "assets"))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")

    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.args = ["Principal: 4x8 sentadilla descanso 90s; 3x10 press banca descanso 60s"]

    await cmd_entreno(update, context)

    assert any("sentadilla" in t.lower() for t in msg.texts)
    context.bot.send_photo.assert_called_once()
