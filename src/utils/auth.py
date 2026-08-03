import logging

from telegram import Update

from src import config
from src.utils.telegram import api_call_with_retry

logger = logging.getLogger(__name__)


def usuario_autorizado(update: Update) -> bool:
    user = update.effective_user
    if user is None:
        return False
    return user.id in config.USUARIOS_AUTORIZADOS or user.id in config.USUARIOS_ADMIN


def usuario_admin(update: Update) -> bool:
    user = update.effective_user
    if user is None:
        return False
    return user.id in config.USUARIOS_ADMIN


async def rechazar_si_no_autorizado(update: Update) -> bool:
    if not usuario_autorizado(update):
        if update.effective_message:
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
        if update.effective_message:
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
