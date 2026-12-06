import logging

from telegram import Update
from telegram.constants import ChatType

from src import config
from src.utils.telegram import api_call_with_retry

logger = logging.getLogger(__name__)


def chat_privado(update: Update) -> bool:
    chat = update.effective_chat
    return chat is not None and chat.type == ChatType.PRIVATE


def usuario_autorizado(update: Update) -> bool:
    if not chat_privado(update):
        return False
    user = update.effective_user
    if user is None:
        return False
    return user.id in config.USUARIOS_AUTORIZADOS or user.id in config.USUARIOS_ADMIN


def usuario_admin(update: Update) -> bool:
    if not chat_privado(update):
        return False
    user = update.effective_user
    if user is None:
        return False
    return user.id in config.USUARIOS_ADMIN


async def rechazar_si_no_autorizado(update: Update) -> bool:
    if not usuario_autorizado(update):
        if getattr(config, "REPLY_ON_UNAUTHORIZED", False) and update.effective_message:
            await api_call_with_retry(
                lambda: update.effective_message.reply_text(
                    "Acceso denegado. No tienes permisos para usar este bot."
                )
            )
        logger.info(
            "Intento de acceso no autorizado de user_id=%s",
            update.effective_user.id if update.effective_user else "desconocido",
        )
        return True
    return False


async def rechazar_si_no_admin(update: Update) -> bool:
    if not usuario_admin(update):
        puede_responder = usuario_autorizado(update) or getattr(
            config, "REPLY_ON_UNAUTHORIZED", False
        )
        if puede_responder and update.effective_message:
            await api_call_with_retry(
                lambda: update.effective_message.reply_text(
                    "Acceso denegado. Solo administradores pueden usar este comando."
                )
            )
        logger.info(
            "Intento de acceso admin no autorizado de user_id=%s",
            update.effective_user.id if update.effective_user else "desconocido",
        )
        return True
    return False
