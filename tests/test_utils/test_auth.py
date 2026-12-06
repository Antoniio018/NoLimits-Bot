import pytest
from telegram.constants import ChatType

from src import config
from src.utils.auth import (
    chat_privado,
    rechazar_si_no_autorizado,
    usuario_admin,
    usuario_autorizado,
)
from tests.conftest import make_fake_message, make_fake_update, make_fake_user


def test_chat_privado_solo_acepta_privados():
    update = make_fake_update(msg=None, user=make_fake_user())
    assert chat_privado(update)

    update.effective_chat.type = ChatType.GROUP
    assert not chat_privado(update)


def test_usuario_autorizado_requiere_chat_privado(monkeypatch):
    monkeypatch.setattr(config, "USUARIOS_AUTORIZADOS", [123456789])
    monkeypatch.setattr(config, "USUARIOS_ADMIN", [])
    update = make_fake_update(msg=None, user=make_fake_user())

    assert usuario_autorizado(update)

    update.effective_chat.type = ChatType.SUPERGROUP
    assert not usuario_autorizado(update)


@pytest.mark.asyncio
@pytest.mark.parametrize("permitir_respuesta", [False, True])
async def test_desconocido_no_responde_por_defecto_pero_es_configurable(
    monkeypatch,
    permitir_respuesta,
):
    monkeypatch.setattr(config, "USUARIOS_AUTORIZADOS", [])
    monkeypatch.setattr(config, "USUARIOS_ADMIN", [])
    monkeypatch.setattr(config, "REPLY_ON_UNAUTHORIZED", permitir_respuesta)
    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())

    rechazada = await rechazar_si_no_autorizado(update)

    assert rechazada is True
    if permitir_respuesta:
        assert msg.texts
    else:
        assert not msg.texts


def test_usuario_admin_requiere_privado_y_lista_admin(monkeypatch):
    monkeypatch.setattr(config, "USUARIOS_AUTORIZADOS", [123456789])
    monkeypatch.setattr(config, "USUARIOS_ADMIN", [123456789])
    update = make_fake_update(msg=None, user=make_fake_user())

    assert usuario_admin(update)

    update.effective_chat.type = ChatType.GROUP
    assert not usuario_admin(update)
