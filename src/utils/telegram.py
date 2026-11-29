import asyncio
import logging
from datetime import timedelta

from telegram import KeyboardButton, ReplyKeyboardMarkup, Update
from telegram.error import BadRequest, Forbidden, NetworkError, RetryAfter, TimedOut
from telegram.ext import Application

from src import config

logger = logging.getLogger(__name__)

LIMITE_TEXTO = 4000


def dividir_texto(texto: str, limite: int = LIMITE_TEXTO) -> list[str]:
    """Divide un texto en bloques seguros para el límite de Telegram."""
    texto = texto or ""
    if len(texto) <= limite:
        return [texto]

    partes: list[str] = []
    resto = texto
    while len(resto) > limite:
        corte = resto.rfind("\n", 0, limite + 1)
        if corte <= 0:
            corte = resto.rfind(" ", 0, limite + 1)
        if corte <= 0:
            corte = limite
        parte = resto[:corte].rstrip()
        if parte:
            partes.append(parte)
        resto = resto[corte:].lstrip("\n")
    if resto:
        partes.append(resto)
    return partes or [""]


async def api_call_with_retry(coro_factory, max_retries: int = 3):
    if max_retries < 1:
        raise ValueError("max_retries debe ser mayor o igual que 1")

    for attempt in range(max_retries):
        try:
            return await coro_factory()
        except RetryAfter as e:
            if attempt == max_retries - 1:
                raise
            retry_after = e.retry_after
            seconds = (
                retry_after.total_seconds()
                if isinstance(retry_after, timedelta)
                else float(retry_after)
            )
            if seconds > 60:
                logger.warning("Rate limit demasiado alto (%s s); no se reintenta", seconds)
                raise
            logger.warning(
                "Rate limited, esperando %s s (intento %d/%d)",
                seconds, attempt + 1, max_retries,
            )
            await asyncio.sleep(seconds)
        except (BadRequest, Forbidden) as e:
            logger.warning("Telegram rechazó la llamada: %s", e)
            raise
        except (TimedOut, NetworkError):
            if attempt == max_retries - 1:
                raise
            logger.warning(
                "Timeout o error de red en llamada a Telegram (intento %d/%d)",
                attempt + 1, max_retries,
            )
            await asyncio.sleep(min(2 ** attempt, 8))

    raise RuntimeError("api_call_with_retry terminó sin resultado")


async def safe_answer(query, texto: str | None = None, show_alert: bool = False) -> None:
    """Responde a un callback tolerando queries ya contestadas o caducadas."""
    if query is None:
        return
    try:
        if texto is None:
            await api_call_with_retry(lambda: query.answer(show_alert=show_alert))
        else:
            await api_call_with_retry(
                lambda: query.answer(texto, show_alert=show_alert)
            )
    except BadRequest as exc:
        logger.debug("No se pudo responder al callback: %s", exc)
    except Exception:
        logger.warning("Error inesperado respondiendo al callback", exc_info=True)


async def safe_edit(query, texto: str, reply_markup=None) -> None:
    """Edita el mensaje del callback con fallback a un mensaje nuevo."""
    if query is None:
        return
    try:
        await api_call_with_retry(
            lambda: query.edit_message_text(texto, reply_markup=reply_markup)
        )
        return
    except BadRequest as exc:
        if "not modified" in str(exc).lower():
            return
        logger.debug("No se pudo editar el mensaje del callback: %s", exc)
    except Exception:
        logger.warning("Error inesperado editando el mensaje del callback", exc_info=True)
        return

    message = getattr(query, "message", None)
    if message is None:
        return
    try:
        await api_call_with_retry(
            lambda: message.reply_text(texto, reply_markup=reply_markup)
        )
    except Exception:
        logger.warning("No se pudo enviar el mensaje de reemplazo", exc_info=True)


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
    message = update.effective_message
    if message is None:
        logger.warning("No hay mensaje efectivo para responder")
        return

    partes = dividir_texto(text)
    for indice, parte in enumerate(partes):
        markup = reply_markup if indice == len(partes) - 1 else None
        try:
            await api_call_with_retry(
                lambda p=parte, m=markup: message.reply_text(
                    p, reply_markup=m, **kwargs
                )
            )
        except TypeError as exc:
            if "reply_markup" not in str(exc):
                raise
            await api_call_with_retry(
                lambda p=parte: message.reply_text(p, **kwargs)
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
