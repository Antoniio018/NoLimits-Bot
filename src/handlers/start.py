import logging

from telegram import Update
from telegram.ext import ContextTypes

from src.utils.auth import rechazar_si_no_autorizado
from src.utils.telegram import responder_con_teclado

logger = logging.getLogger(__name__)


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await rechazar_si_no_autorizado(update):
        return
    await responder_con_teclado(
        update,
        "Bienvenido. Comandos disponibles:\n"
        "/buscar - buscar un entrenamiento por tipo y subtipo\n"
        "/buscar <palabra> - buscar por texto en nombres de PDF\n"
        "/entreno <prompt> - generar entrenamiento e imagen desde texto\n"
        "/actualizar - regenerar el índice de PDFs (solo administradores)\n"
        "/etiquetas - gestionar etiquetas de los entrenamientos",
    )
