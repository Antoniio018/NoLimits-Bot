import asyncio
import logging

from telegram import KeyboardButton, ReplyKeyboardMarkup, Update
from telegram.error import NetworkError, RetryAfter, TimedOut
from telegram.ext import Application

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
            KeyboardButton("🤖 Generar entrenamiento"),
            KeyboardButton("❓ Ayuda"),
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
        BotCommand("help", "Ver las acciones disponibles"),
        BotCommand("entreno", "Generar un entrenamiento desde un nombre o prompt"),
    ]
    comandos_admin = comandos_base + [
        BotCommand("admin", "Abrir el panel de administración"),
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
