import asyncio
import logging
import os
import signal

from telegram import Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    PicklePersistence,
    filters,
)
from telegram.ext._basepersistence import PersistenceInput

from src import config
from src.handlers.actualizar import cmd_actualizar
from src.handlers.buscar import (
    callback_back,
    callback_confirmar,
    callback_lista_entrenamiento,
    callback_pagina,
    callback_resultado_busqueda,
    callback_subtipo,
    callback_tipo,
    cmd_buscar,
)
from src.handlers.entreno import cmd_entreno
from src.handlers.etiquetas import (
    callback_asignar_etiqueta,
    cmd_etiquetas,
    cmd_text_message,
    construir_conversacion_etiquetas,
)
from src.handlers.start import cmd_start
from src.utils.auth import usuario_autorizado
from src.utils.telegram import configurar_menu_comandos

logger = logging.getLogger(__name__)

_CALLBACK_DISPATCH = {
    "_back": callback_back,
    "tipo": callback_tipo,
    "subtipo": callback_subtipo,
    "entrenamiento_lista": callback_lista_entrenamiento,
    "resultado_busqueda": callback_resultado_busqueda,
    "confirmar_entrenamiento": callback_confirmar,
    "pagina": callback_pagina,
    "etiqueta": callback_asignar_etiqueta,
}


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


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if not usuario_autorizado(update):
        await query.answer("Acceso denegado.", show_alert=True)
        return

    await query.answer()

    data = query.data
    partes = data.split("::")
    accion = partes[0]

    try:
        from src.services.indexer import cargar_indice
        datos = await cargar_indice()
        user_data = context.user_data

        handler = _CALLBACK_DISPATCH.get(accion)
        if handler is None:
            await query.edit_message_text("Acción no reconocida.")
            return

        await handler(query, datos, partes, user_data, context)
    except Exception:
        logger.exception("Error en callback %s", data)
        try:
            await query.edit_message_text("Ocurrió un error inesperado. Por favor, intenta de nuevo.")
        except Exception:
            pass


def on_persistence_flush(_: PicklePersistence) -> None:
    logger.debug("Datos de usuario persistidos en %s", config.RUTA_PERSISTENCIA)


async def arrancar_app() -> None:
    config.configurar_logging()

    if config.TOKEN == "PON_AQUI_TU_TOKEN":
        raise RuntimeError(
            "Configura TELEGRAM_BOT_TOKEN como variable de entorno o edita TOKEN en el script."
        )

    os.makedirs(config.RUTA_DATA, exist_ok=True)
    os.makedirs(config.RUTA_CACHE, exist_ok=True)
    os.makedirs(config.RUTA_EJERCICIOS_ASSETS, exist_ok=True)
    verificar_escritura_datos()

    if os.path.exists(config.RUTA_JSON_LEGACY) and not os.path.exists(config.RUTA_JSON):
        os.replace(config.RUTA_JSON_LEGACY, config.RUTA_JSON)
        logger.info("Índice migrado de %s a %s", config.RUTA_JSON_LEGACY, config.RUTA_JSON)

    persistence = PicklePersistence(
        filepath=config.RUTA_PERSISTENCIA,
        store_data=PersistenceInput(
            bot_data=False,
            chat_data=False,
            user_data=True,
            callback_data=False,
        ),
        on_flush=on_persistence_flush,
    )
    app = (
        Application.builder()
        .token(config.TOKEN)
        .concurrent_updates(8)
        .persistence(persistence)
        .build()
    )
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("buscar", cmd_buscar))
    app.add_handler(CommandHandler("entreno", cmd_entreno))
    app.add_handler(CommandHandler("actualizar", cmd_actualizar))
    app.add_handler(CommandHandler("etiquetas", cmd_etiquetas))
    app.add_handler(CommandHandler("descripcion", cmd_etiquetas))
    app.add_handler(construir_conversacion_etiquetas())
    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, cmd_text_message))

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
