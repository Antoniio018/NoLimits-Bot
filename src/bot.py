import asyncio
import logging
import os
import signal

from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    PicklePersistence,
    filters,
)
from telegram.ext._basepersistence import PersistenceInput

from src import config
from src.handlers.admin import construir_conversacion_admin
from src.handlers.entreno import construir_conversacion_entreno
from src.handlers.start import cmd_help, cmd_start, cmd_text_message
from src.utils.telegram import configurar_menu_comandos

logger = logging.getLogger(__name__)


def registrar_handlers(app: Application) -> None:
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(construir_conversacion_entreno())
    app.add_handler(construir_conversacion_admin())
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, cmd_text_message))


def verificar_escritura_datos() -> None:
    try:
        probe = os.path.join(config.RUTA_DATA, ".write_test")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(probe)
    except OSError as exc:
        logger.error(
            "La carpeta de datos (%s) no es escribible. En el host ejecuta: "
            "mkdir -p data && chown -R 1000:1000 data. (%s)",
            config.RUTA_DATA,
            exc,
        )


async def arrancar_app() -> None:
    config.configurar_logging()

    if config.TOKEN == "PON_AQUI_TU_TOKEN":
        raise RuntimeError(
            "Configura TELEGRAM_BOT_TOKEN como variable de entorno o edita TOKEN en el script."
        )

    os.makedirs(config.RUTA_DATA, exist_ok=True)
    os.makedirs(config.RUTA_EJERCICIOS_ASSETS, exist_ok=True)
    verificar_escritura_datos()

    persistence = PicklePersistence(
        filepath=config.RUTA_PERSISTENCIA,
        store_data=PersistenceInput(
            bot_data=False,
            chat_data=False,
            user_data=True,
            callback_data=False,
        ),
        on_flush=lambda _: logger.debug(
            "Datos de usuario persistidos en %s", config.RUTA_PERSISTENCIA
        ),
    )
    app = (
        Application.builder()
        .token(config.TOKEN)
        .concurrent_updates(1)
        .persistence(persistence)
        .build()
    )
    registrar_handlers(app)

    await app.initialize()
    await configurar_menu_comandos(app)

    try:
        await app.bot.delete_webhook(drop_pending_updates=True)
    except Exception:
        logger.debug("No se pudo limpiar el webhook previo", exc_info=True)

    logger.info("Bot arrancado. Escuchando actualizaciones...")
    await app.start()
    await app.updater.start_polling(drop_pending_updates=True)

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except (NotImplementedError, RuntimeError):
            logger.debug("No se pudo registrar el manejador de señal %s", sig)

    try:
        await stop_event.wait()
    finally:
        try:
            await app.updater.stop()
        except Exception:
            logger.debug("No se pudo detener el updater limpiamente", exc_info=True)
        await app.stop()
        await app.shutdown()


def main() -> None:
    try:
        asyncio.run(arrancar_app())
    except KeyboardInterrupt:
        logger.info("Bot detenido por el usuario.")
    except Exception:
        logger.exception("Error inesperado al arrancar el bot.")


if __name__ == "__main__":
    main()
