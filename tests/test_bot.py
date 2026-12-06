import pytest
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ConversationHandler,
    MessageHandler,
)

from src import bot as bot_module
from src import config
from src.bot import (
    eliminar_latido,
    escribir_latido,
    main,
    manejar_error,
    registrar_handlers,
    verificar_escritura_assets,
    verificar_escritura_datos,
)
from tests.conftest import (
    make_fake_context,
    make_fake_message,
    make_fake_query,
    make_fake_update,
    make_fake_user,
)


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
    callbacks_sueltos = [
        handler for handler in handlers if isinstance(handler, CallbackQueryHandler)
    ]
    assert len(callbacks_sueltos) == 1
    assert sum(isinstance(handler, MessageHandler) for handler in handlers) == 1


def test_conversaciones_declaran_per_message_false():
    from src.handlers.admin import construir_conversacion_admin
    from src.handlers.entreno import construir_conversacion_entreno

    assert construir_conversacion_admin().per_message is False
    assert construir_conversacion_entreno().per_message is False


def test_verificar_escritura_datos_falla_si_no_es_escribible(tmp_path, monkeypatch):
    archivo = tmp_path / "archivo"
    archivo.write_text("x", encoding="utf-8")
    monkeypatch.setattr(config, "RUTA_DATA", str(archivo))

    with pytest.raises(RuntimeError):
        verificar_escritura_datos()


def test_verificar_escritura_assets_falla_si_no_es_escribible(tmp_path, monkeypatch):
    archivo = tmp_path / "archivo"
    archivo.write_text("x", encoding="utf-8")
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(archivo))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "mock")

    with pytest.raises(RuntimeError, match="imágenes"):
        verificar_escritura_assets()


def test_verificar_escritura_assets_se_omite_si_no_hay_generacion(tmp_path, monkeypatch):
    archivo = tmp_path / "archivo"
    archivo.write_text("x", encoding="utf-8")
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(archivo))
    monkeypatch.setattr(config, "IMAGE_PROVIDER_MODE", "cache_only")

    verificar_escritura_assets()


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


def test_eliminar_latido_borra_archivo(tmp_path, monkeypatch):
    ruta = tmp_path / "heartbeat"
    ruta.write_text("123", encoding="utf-8")
    monkeypatch.setattr(config, "RUTA_LATIDO", str(ruta))

    eliminar_latido()

    assert not ruta.exists()


def test_eliminar_latido_ignora_archivo_ausente(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUTA_LATIDO", str(tmp_path / "no-existe"))

    eliminar_latido()


def test_main_devuelve_cero_si_arranca_correctamente(monkeypatch):
    def fake_run(coro):
        coro.close()
        return None

    monkeypatch.setattr(bot_module.asyncio, "run", fake_run)

    assert main() == 0


def test_main_devuelve_uno_si_falla_el_arranque(monkeypatch):
    async def fallar():
        raise RuntimeError("boom")

    monkeypatch.setattr(bot_module, "arrancar_app", fallar)

    assert main() == 1


def test_main_devuelve_cero_si_interrumpen(monkeypatch):
    async def interrumpir():
        raise KeyboardInterrupt

    monkeypatch.setattr(bot_module, "arrancar_app", interrumpir)

    assert main() == 0
