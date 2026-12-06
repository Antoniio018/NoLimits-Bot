import asyncio
import logging
import os
import signal
import time

from telegram import Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    PersistenceInput,
    PicklePersistence,
    filters,
)

from src import config
from src.handlers.admin import construir_conversacion_admin
from src.handlers.entreno import callback_entreno_caducado, construir_conversacion_entreno
from src.handlers.start import cmd_help, cmd_start, cmd_text_message
from src.utils.telegram import configurar_menu_comandos

logger = logging.getLogger(__name__)


def registrar_handlers(app: Application) -> None:
    app.add_handler(CommandHandler("start", cmd_start, filters=filters.ChatType.PRIVATE))
    app.add_handler(CommandHandler("help", cmd_help, filters=filters.ChatType.PRIVATE))
    app.add_handler(construir_conversacion_entreno())
    app.add_handler(construir_conversacion_admin())
    app.add_handler(
        CallbackQueryHandler(
            callback_entreno_caducado,
            pattern=r"^ent::",
        )
    )
    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE,
            cmd_text_message,
        )
    )


def _verificar_directorio_escribible(ruta: str, nombre: str) -> None:
    try:
        probe = os.path.join(ruta, ".write_test")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(probe)
    except OSError as exc:
        logger.error(
            "La carpeta de %s (%s) no es escribible. En el host ejecuta: "
            "mkdir -p '%s' && chown -R 1000:1000 '%s'. (%s)",
            nombre,
            ruta,
            ruta,
            ruta,
            exc,
        )
        raise RuntimeError(f"La carpeta de {nombre} {ruta} no es escribible.") from exc


def verificar_escritura_datos() -> None:
    _verificar_directorio_escribible(config.RUTA_DATA, "datos")


def verificar_escritura_assets() -> None:
    if config.IMAGE_PROVIDER_MODE == "mock":
        _verificar_directorio_escribible(config.RUTA_EJERCICIOS_ASSETS, "imágenes")


def construir_app() -> Application:
    persistence = PicklePersistence(
        filepath=config.RUTA_PERSISTENCIA,
        store_data=PersistenceInput(
            bot_data=False,
            chat_data=False,
            user_data=True,
            callback_data=False,
        ),
        on_flush=False,
    )
    app = (
        Application.builder()
        .token(config.TOKEN)
        .concurrent_updates(4)
        .read_timeout(10)
        .write_timeout(60)
        .connect_timeout(10)
        .pool_timeout(10)
        .persistence(persistence)
        .build()
    )
    if app.job_queue is None:
        raise RuntimeError(
            "JobQueue no está disponible. Instala python-telegram-bot[job-queue] "
            "para que los timeouts de las conversaciones funcionen."
        )
    registrar_handlers(app)
    app.add_error_handler(manejar_error)
    return app


def _cuarentenar_persistencia_corrupt(exc: Exception) -> None:
    ruta = config.RUTA_PERSISTENCIA
    if not os.path.exists(ruta):
        return
    destino = f"{ruta}.corrupt-{int(time.time())}"
    try:
        os.replace(ruta, destino)
    except OSError:
        logger.exception("No se pudo mover la persistencia corrupta %s", ruta)
        return
    logger.error("Persistencia corrupta %s movida a %s", ruta, destino, exc_info=exc)


def escribir_latido() -> None:
    try:
        with open(config.RUTA_LATIDO, "w", encoding="utf-8") as archivo:
            archivo.write(str(time.time()))
    except OSError:
        logger.warning("No se pudo actualizar el heartbeat", exc_info=True)


def eliminar_latido() -> None:
    try:
        os.remove(config.RUTA_LATIDO)
    except FileNotFoundError:
        pass
    except OSError:
        logger.debug("No se pudo eliminar el heartbeat", exc_info=True)


async def actualizar_latido(context) -> None:
    escribir_latido()


async def manejar_error(update: Update | None, context) -> None:
    """Registra errores no controlados y avisa al usuario sin romper el polling."""
    error = context.error
    logger.error(
        "Error no controlado (update_id=%s, user_id=%s, chat_id=%s)",
        getattr(update, "update_id", None),
        getattr(getattr(update, "effective_user", None), "id", None),
        getattr(getattr(update, "effective_chat", None), "id", None),
        exc_info=error,
    )
    if update is None:
        return

    query = getattr(update, "callback_query", None)
    if query is not None:
        try:
            await query.answer("Error interno. Inténtalo de nuevo.", show_alert=True)
        except Exception:
            logger.debug("No se pudo responder al callback tras un error", exc_info=True)
        return

    message = getattr(update, "effective_message", None)
    if message is not None:
        try:
            await message.reply_text("Se produjo un error inesperado. Inténtalo de nuevo.")
        except Exception:
            logger.debug("No se pudo avisar al usuario tras un error", exc_info=True)


async def arrancar_app() -> None:
    config.configurar_logging()

    if config.TOKEN == "PON_AQUI_TU_TOKEN":
        raise RuntimeError(
            "Configura TELEGRAM_BOT_TOKEN como variable de entorno o edita TOKEN en el script."
        )

    config.validar_configuracion()

    os.makedirs(config.RUTA_DATA, exist_ok=True)
    os.makedirs(config.RUTA_EJERCICIOS_ASSETS, exist_ok=True)
    verificar_escritura_datos()
    verificar_escritura_assets()

    app = construir_app()
    try:
        await app.initialize()
    except (TypeError, OSError) as exc:
        logger.error(
            "No se pudo leer la persistencia; se reintentará sin el archivo corrupto",
            exc_info=exc,
        )
        _cuarentenar_persistencia_corrupt(exc)
        app = construir_app()
        await app.initialize()

    try:
        await configurar_menu_comandos(app)

        try:
            await app.bot.delete_webhook(drop_pending_updates=True)
        except Exception:
            logger.debug("No se pudo limpiar el webhook previo", exc_info=True)

        escribir_latido()
        logger.info("Bot arrancado. Escuchando actualizaciones...")
        await app.start()
        app.job_queue.run_repeating(actualizar_latido, interval=60, first=0, name="heartbeat")
        await app.updater.start_polling(drop_pending_updates=True)

        stop_event = asyncio.Event()
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, stop_event.set)
            except (NotImplementedError, RuntimeError):
                logger.debug("No se pudo registrar el manejador de señal %s", sig)

        await stop_event.wait()
    finally:
        try:
            await app.updater.stop()
        except Exception:
            logger.debug("No se pudo detener el updater limpiamente", exc_info=True)
        try:
            await app.stop()
        except Exception:
            logger.debug("No se pudo detener la aplicación limpiamente", exc_info=True)
        try:
            await app.shutdown()
        except Exception:
            logger.debug("No se pudo cerrar la aplicación limpiamente", exc_info=True)
        finally:
            eliminar_latido()


def main() -> int:
    try:
        asyncio.run(arrancar_app())
    except KeyboardInterrupt:
        logger.info("Bot detenido por el usuario.")
        return 0
    except Exception:
        logger.exception("Error inesperado al arrancar el bot.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
