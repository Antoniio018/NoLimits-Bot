from telegram import Update
from telegram.ext import ContextTypes

from src.services.workout_templates import cargar_plantillas
from src.utils.auth import rechazar_si_no_autorizado, usuario_admin
from src.utils.telegram import responder_con_teclado


def _texto_acciones(update: Update | None = None) -> str:
    texto = (
        "Acciones disponibles:\n"
        "/start - Mostrar este mensaje\n"
        "/help - Ver las acciones disponibles\n"
        "/entreno <prompt> - Generar un entrenamiento y su ficha visual desde "
        "un ejercicio o una indicación\n"
        "Plantillas: /entreno Plantilla: <nombre o alias> | <entrenamiento>\n"
    )
    plantillas = cargar_plantillas()
    if plantillas:
        disponibles = ", ".join(
            f"{plantilla.nombre} ({', '.join(plantilla.alias)})"
            if plantilla.alias
            else plantilla.nombre
            for plantilla in plantillas
        )
        texto += f"Plantillas disponibles: {disponibles}\n"
    else:
        texto += "Plantillas disponibles: ninguna en este momento.\n"
    if update is not None and usuario_admin(update):
        texto += "/admin - Abrir el panel de administración (solo administradores)\n"
    return texto


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await rechazar_si_no_autorizado(update):
        return
    await responder_con_teclado(
        update,
        "Bienvenido al bot de entrenamientos.\n\n" + _texto_acciones(update),
    )


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await rechazar_si_no_autorizado(update):
        return
    await responder_con_teclado(update, _texto_acciones(update))


async def cmd_text_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await rechazar_si_no_autorizado(update):
        return
    texto = (update.message.text or "").strip()
    if texto == "🤖 Generar entrenamiento":
        from src.handlers.entreno import cmd_entreno

        await cmd_entreno(update, context)
    elif texto == "❓ Ayuda":
        await cmd_help(update, context)
    else:
        await responder_con_teclado(
            update,
            "No reconocí ese texto. Usa /help para ver las acciones disponibles "
            "o /entreno <descripción> para generar un entrenamiento.",
        )
