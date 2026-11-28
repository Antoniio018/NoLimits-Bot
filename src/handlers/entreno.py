import asyncio
import io
import logging

from telegram import Update
from telegram.ext import ContextTypes

from src.services.workout_parser import parse_workout_prompt
from src.services.workout_renderer import render_workout_image
from src.utils.auth import rechazar_si_no_autorizado
from src.utils.telegram import api_call_with_retry, responder_con_teclado

logger = logging.getLogger(__name__)


async def cmd_entreno(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await rechazar_si_no_autorizado(update):
        return

    prompt = " ".join(context.args).strip() if context.args else ""
    if not prompt and update.message:
        texto = getattr(update.message, "text", None)
        if isinstance(texto, str):
            texto = texto.strip()
            if texto.lower().startswith("/entreno"):
                prompt = texto[len("/entreno") :].strip()

    if not prompt:
        await responder_con_teclado(
            update,
            "Uso: /entreno <descripción del entrenamiento>\n"
            "Ejemplo: /entreno Calentamiento: 10 min bici; Principal: 4x8 sentadilla descanso 90s, "
            "3x10 press banca descanso 60s; Core: 3x30s plancha descanso 30s",
        )
        return

    try:
        workout = await asyncio.to_thread(parse_workout_prompt, prompt)
    except Exception:
        logger.exception("Error parseando prompt de /entreno")
        await responder_con_teclado(
            update,
            "No pude interpretar el entrenamiento. Prueba con un formato como: "
            "'4x8 sentadilla descanso 90s; 3x12 press banca descanso 60s'.",
        )
        return

    await responder_con_teclado(update, workout.to_telegram_text())

    try:
        image_bytes = await asyncio.to_thread(render_workout_image, workout)
        bio = io.BytesIO(image_bytes)
        bio.name = "entrenamiento.png"
        bio.seek(0)
        await api_call_with_retry(
            lambda: context.bot.send_photo(
                chat_id=update.effective_chat.id,
                photo=bio,
                caption=f"Ficha visual: {workout.title}",
            )
        )
    except Exception:
        logger.exception("Error generando/enviando imagen de /entreno")
        await responder_con_teclado(
            update,
            "Generé el texto del entrenamiento, pero no pude crear o enviar la imagen. "
            "Revisa los logs y la configuración de imágenes.",
        )
