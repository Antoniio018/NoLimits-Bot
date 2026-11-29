import pytest
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ConversationHandler, MessageHandler

from src import config
from src.bot import (
    escribir_latido,
    manejar_error,
    registrar_handlers,
    verificar_escritura_datos,
)
from tests.conftest import make_fake_context, make_fake_message, make_fake_query, make_fake_update, make_fake_user


def test_bot_registra_solo_comandos_de_generacion_y_admin():
    app = Application.builder().token("123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi").build()

    registrar_handlers(app)

    handlers = app.handlers[0]
    comandos = set()
    for handler in handlers:
        if isinstance(handler, CommandHandler):
            comandos.update(handler.commands)
        elif isinstance(handler, ConversationHandler):
            for entrada in handler.entry_points:
                if isinstance(entrada, CommandHandler):
                    comandos.update(entrada.commands)

    assert comandos == {"start", "help", "entreno", "admin"}
    nombres = {h.name for h in handlers if isinstance(h, ConversationHandler)}
    assert {"admin", "entreno"} <= nombres
    assert not any(isinstance(handler, CallbackQueryHandler) for handler in handlers)
    assert sum(isinstance(handler, MessageHandler) for handler in handlers) == 1


def test_verificar_escritura_datos_falla_si_no_es_escribible(tmp_path, monkeypatch):
    archivo = tmp_path / "archivo"
    archivo.write_text("x", encoding="utf-8")
    monkeypatch.setattr(config, "RUTA_DATA", str(archivo))

    with pytest.raises(RuntimeError):
        verificar_escritura_datos()


def test_escribir_latido_crea_archivo(tmp_path, monkeypatch):
    ruta = tmp_path / "heartbeat"
    monkeypatch.setattr(config, "RUTA_LATIDO", str(ruta))

    escribir_latido()

    assert ruta.exists()
    assert ruta.read_text(encoding="utf-8")


@pytest.mark.asyncio
async def test_manejar_error_avisa_al_usuario():
    msg = make_fake_message()
    update = make_fake_update(msg=msg, user=make_fake_user())
    context = make_fake_context()
    context.error = RuntimeError("fallo de prueba")

    await manejar_error(update, context)

    assert msg.texts
    assert "error" in msg.texts[0].lower()


@pytest.mark.asyncio
async def test_manejar_error_responde_al_callback():
    msg = make_fake_message()
    query = make_fake_query("ent::confirmar", msg)
    update = make_fake_update(msg=msg, user=make_fake_user(), callback_query=query)
    context = make_fake_context()
    context.error = RuntimeError("fallo de prueba")

    await manejar_error(update, context)

    assert query.answered
