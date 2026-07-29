import asyncio
import logging

from telegram import Update
from telegram.ext import ContextTypes

from src.services.indexer import actualizar_json
from src.utils.auth import rechazar_si_no_admin
from src.utils.telegram import responder_con_teclado

logger = logging.getLogger(__name__)


async def cmd_actualizar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await rechazar_si_no_admin(update):
        return

    try:
        total, cambiado = await asyncio.to_thread(actualizar_json)
    except Exception:
        logger.exception("Error al actualizar el índice")
        await responder_con_teclado(
            update,
            "Error al actualizar el índice. Revisa los logs del servidor.",
        )
        return

    if total == 0:
        await responder_con_teclado(
            update,
            "⚠️ No se detectó ningún archivo PDF válido en la carpeta Entrenamientos_PDF.\n"
            "Sube los entrenamientos con el formato adecuado, vuelve a ejecutar /actualizar y luego usa /buscar.",
        )
        return

    if not cambiado:
        await responder_con_teclado(
            update,
            "⚠️ No se detectaron cambios en los archivos.\n"
            "Si has cambiado nombres, subido nuevos archivos o eliminado PDFs, verifica que estén en la carpeta Entrenamientos_PDF "
            "y vuelve a ejecutar /actualizar.",
        )
        return

    await responder_con_teclado(
        update,
        f"✅ Índice actualizado correctamente. {total} entrenamiento(s) indexado(s).",
    )
