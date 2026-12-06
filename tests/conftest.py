import os
from unittest.mock import AsyncMock, MagicMock

import pytest

os.environ.setdefault("PTB_TIMEDELTA", "true")

from telegram.constants import ChatType


def make_fake_user(user_id: int = 123456789) -> MagicMock:
    user = MagicMock()
    user.id = user_id
    return user


def make_fake_message() -> MagicMock:
    msg = MagicMock()
    msg.reply_text = AsyncMock()
    msg.chat_id = 1
    msg.texts = []
    msg.reply_markup = None
    msg.photo = []
    msg.document = None
    msg.caption = None

    async def reply_text_side_effect(text, reply_markup=None, **kwargs):
        msg.texts.append(text)
        msg.reply_markup = reply_markup

    msg.reply_text.side_effect = reply_text_side_effect
    return msg


def make_fake_update(
    msg: MagicMock = None, user: MagicMock = None, callback_query: MagicMock = None
) -> MagicMock:
    update = MagicMock()
    chat = MagicMock()
    chat.id = 1
    chat.type = ChatType.PRIVATE
    update.effective_chat = chat
    update.effective_message = msg
    update.message = msg
    update.effective_user = user
    update.callback_query = callback_query
    return update


def make_fake_query(data: str, msg: MagicMock = None) -> MagicMock:
    query = MagicMock()
    query.data = data
    query.message = msg
    query.answered = False
    query.answer = AsyncMock(side_effect=lambda *a, **kw: setattr(query, "answered", True))
    query.edit_message_text = AsyncMock()

    async def edit_message_text_side_effect(text, reply_markup=None, **kwargs):
        msg.texts.append(text)
        msg.reply_markup = reply_markup

    query.edit_message_text.side_effect = edit_message_text_side_effect
    return query


def make_fake_context() -> AsyncMock:
    context = AsyncMock()
    context.bot = AsyncMock()
    context.bot.send_photo = AsyncMock()
    context.bot.send_document = AsyncMock()
    context.bot.send_message = AsyncMock()
    context.user_data = {}
    context.args = []
    return context


@pytest.fixture(autouse=True)
def patch_auth(monkeypatch):
    monkeypatch.setattr("src.utils.auth.rechazar_si_no_autorizado", AsyncMock(return_value=False))
    monkeypatch.setattr("src.utils.auth.rechazar_si_no_admin", AsyncMock(return_value=False))


@pytest.fixture(autouse=True)
def patch_usuarios(monkeypatch):
    import src.config

    monkeypatch.setattr(src.config, "USUARIOS_AUTORIZADOS", [123456789])
    monkeypatch.setattr(src.config, "USUARIOS_ADMIN", [123456789])


@pytest.fixture(autouse=True)
def patch_registro_sin_imagen(tmp_path, monkeypatch):
    import src.config

    monkeypatch.setattr(
        src.config,
        "RUTA_EJERCICIOS_SIN_IMAGEN",
        str(tmp_path / "data" / "ejercicios_sin_imagen.jsonl"),
    )
