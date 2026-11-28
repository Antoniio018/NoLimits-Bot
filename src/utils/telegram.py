import asyncio
import logging
import os

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    Update,
    InputFile,
)
from telegram.error import NetworkError, RetryAfter, TimedOut
from telegram.ext import Application, ContextTypes

from src import config

logger = logging.getLogger(__name__)


async def api_call_with_retry(coro_factory, max_retries=3):
    for attempt in range(max_retries):
        try:
            return await coro_factory()
        except RetryAfter as e:
            if attempt == max_retries - 1:
                raise
            logger.warning(
                "Rate limited, esperando %s s (intento %d/%d)",
                e.retry_after, attempt + 1, max_retries,
            )
            await asyncio.sleep(e.retry_after)
        except (TimedOut, NetworkError):
            if attempt == max_retries - 1:
                raise
            logger.warning(
                "Timeout o error de red en llamada a Telegram (intento %d/%d)",
                attempt + 1, max_retries,
            )
            await asyncio.sleep(min(2 ** attempt, 8))


def construir_teclado_principal() -> ReplyKeyboardMarkup:
    botones = [
        [
            KeyboardButton("🔍 Buscar entrenamiento"),
            KeyboardButton("🏷️ Gestionar etiquetas"),
        ]
    ]
    return ReplyKeyboardMarkup(
        botones,
        resize_keyboard=True,
        one_time_keyboard=False,
        is_persistent=True,
    )


async def responder_con_teclado(update: Update, text: str, **kwargs) -> None:
    reply_markup = kwargs.pop("reply_markup", construir_teclado_principal())
    try:
        await api_call_with_retry(
            lambda: update.effective_message.reply_text(text, reply_markup=reply_markup, **kwargs)
        )
    except TypeError as exc:
        if "reply_markup" not in str(exc):
            raise
        await api_call_with_retry(
            lambda: update.effective_message.reply_text(text, **kwargs)
        )


async def configurar_menu_comandos(application: Application) -> None:
    from telegram import BotCommand, BotCommandScopeAllPrivateChats, BotCommandScopeChat

    comandos_base = [
        BotCommand("start", "Iniciar el bot y mostrar acciones rápidas"),
        BotCommand("buscar", "Buscar entrenamientos por texto o navegar por tipos"),
        BotCommand("entreno", "Generar un entrenamiento e imagen desde un prompt"),
        BotCommand("etiquetas", "Gestionar etiquetas de los entrenamientos"),
    ]
    comandos_admin = comandos_base + [
        BotCommand("actualizar", "Actualizar el índice desde la carpeta de PDFs"),
    ]

    try:
        await api_call_with_retry(
            lambda: application.bot.set_my_commands(
                comandos_base, scope=BotCommandScopeAllPrivateChats()
            )
        )
    except Exception:
        logger.exception("No se pudo configurar el menú de comandos global")

    for user_id in config.USUARIOS_ADMIN:
        try:
            await api_call_with_retry(
                lambda uid=user_id: application.bot.set_my_commands(
                    comandos_admin, scope=BotCommandScopeChat(chat_id=uid)
                )
            )
        except Exception:
            logger.exception("No se pudo configurar el menú de comandos para el admin %s", user_id)


def crear_teclado_paginado(
    elementos: list,
    pagina_actual: int,
    accion: str,
    elementos_por_pagina: int = 5,
) -> InlineKeyboardMarkup:
    inicio = pagina_actual * elementos_por_pagina
    fin = inicio + elementos_por_pagina
    elementos_pagina = elementos[inicio:fin]

    botones = []
    for i, elemento in enumerate(elementos_pagina):
        indice_real = inicio + i
        botones.append(
            [InlineKeyboardButton(elemento["etiqueta"], callback_data=f"{accion}::{indice_real}")]
        )

    navegacion = []
    if pagina_actual > 0:
        navegacion.append(
            InlineKeyboardButton("⬅️ Anterior", callback_data=f"pagina::{accion}::{pagina_actual - 1}")
        )
    if fin < len(elementos):
        navegacion.append(
            InlineKeyboardButton("Siguiente ➡️", callback_data=f"pagina::{accion}::{pagina_actual + 1}")
        )

    if navegacion:
        botones.append(navegacion)

    return InlineKeyboardMarkup(botones)


async def enviar_entrenamiento(context: ContextTypes.DEFAULT_TYPE, chat_id: int, entrenamiento: dict) -> None:
    ruta = entrenamiento["archivo"]
    if not os.path.exists(ruta):
        await api_call_with_retry(
            lambda: context.bot.send_message(
                chat_id=chat_id,
                text=f"Aviso: no se encontró el archivo {ruta}",
            )
        )
        return

    tags = entrenamiento.get("tags", [])
    if tags:
        caption = ", ".join(tags)
    else:
        caption = (
            entrenamiento.get("nombre", "")
            or os.path.splitext(os.path.basename(ruta))[0]
        )

    await api_call_with_retry(
        lambda: _send_pdf_with_retry(context, chat_id, ruta, caption)
    )


async def _send_pdf_with_retry(context: ContextTypes.DEFAULT_TYPE, chat_id: int, ruta: str, caption: str) -> None:
    with open(ruta, "rb") as pdf_file:
        await context.bot.send_document(
            chat_id=chat_id,
            document=pdf_file,
            caption=caption,
        )
