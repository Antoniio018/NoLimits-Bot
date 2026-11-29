import logging
import os

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

from src import config
from src.services.image_provider import (
    ImageAsset,
    ImageProviderError,
    listar_imagenes,
    regenerar_imagen,
)
from src.utils.auth import rechazar_si_no_admin, usuario_admin
from src.utils.telegram import responder_con_teclado

logger = logging.getLogger(__name__)

MENU_ADMIN = 1
ESPERANDO_EJERCICIO = 2
_MAX_LISTA = 30


def _teclado_admin() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 Estado", callback_data="admin::estado")],
        [InlineKeyboardButton("🖼️ Listar imágenes", callback_data="admin::listar")],
        [InlineKeyboardButton("🔄 Regenerar imagen", callback_data="admin::regenerar")],
        [InlineKeyboardButton("Cerrar", callback_data="admin::cerrar")],
    ])


def _ruta_relativa(path: str) -> str:
    return os.path.relpath(path, config.RUTA_EJERCICIOS_ASSETS).replace(os.sep, "/")


def _imagenes_en_cache() -> list[ImageAsset]:
    return listar_imagenes()


async def cmd_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if await rechazar_si_no_admin(update):
        return ConversationHandler.END
    await responder_con_teclado(
        update,
        "Panel de administración. Elige una acción:",
        reply_markup=_teclado_admin(),
    )
    return MENU_ADMIN


async def admin_estado(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not usuario_admin(update):
        await query.answer("Acceso denegado.", show_alert=True)
        return MENU_ADMIN
    await query.answer()

    imagenes = _imagenes_en_cache()
    total_kb = sum(imagen.size for imagen in imagenes) // 1024

    texto = (
        "📊 Estado del bot\n"
        f"Proveedor de imágenes: {config.IMAGE_PROVIDER_MODE or 'mock'}\n"
        f"Imágenes en caché: {len(imagenes)} ({total_kb // 1024} KB)\n"
        f"Paleta: {config.CLUB_PALETTE}\n"
        f"Logo del club: {'OK' if os.path.exists(config.RUTA_LOGO_CLUB) else 'no encontrado'}\n"
        f"Persistencia: {'OK' if os.path.exists(config.RUTA_PERSISTENCIA) else 'sin archivo'}\n"
        f"Usuarios autorizados: {len(config.USUARIOS_AUTORIZADOS)} "
        f"| administradores: {len(config.USUARIOS_ADMIN)}"
    )
    await query.edit_message_text(texto, reply_markup=_teclado_admin())
    return MENU_ADMIN


async def admin_listar(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not usuario_admin(update):
        await query.answer("Acceso denegado.", show_alert=True)
        return MENU_ADMIN
    await query.answer()

    imagenes = _imagenes_en_cache()
    if not imagenes:
        texto = "No hay imágenes en la librería local."
    else:
        visibles = imagenes[:_MAX_LISTA]
        texto = "Imágenes en caché:\n" + "\n".join(
            f"- {imagen.relative}" for imagen in visibles
        )
        if len(imagenes) > len(visibles):
            texto += f"\n... y {len(imagenes) - len(visibles)} más."
    await query.edit_message_text(texto, reply_markup=_teclado_admin())
    return MENU_ADMIN


async def pedir_regenerar(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not usuario_admin(update):
        await query.answer("Acceso denegado.", show_alert=True)
        return MENU_ADMIN
    await query.answer()

    if (config.IMAGE_PROVIDER_MODE or "mock").strip().lower() != "mock":
        await query.edit_message_text(
            "La regeneración solo está disponible con IMAGE_PROVIDER_MODE=mock.",
            reply_markup=_teclado_admin(),
        )
        return MENU_ADMIN

    await query.edit_message_text(
        "Escribe el nombre del ejercicio cuya imagen quieres regenerar.\n"
        "Usa /cancel para volver al panel."
    )
    return ESPERANDO_EJERCICIO


async def recibir_ejercicio(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if await rechazar_si_no_admin(update):
        return ConversationHandler.END
    nombre = (update.message.text or "").strip()
    if not nombre:
        await responder_con_teclado(update, "No recibí un nombre de ejercicio. Inténtalo de nuevo.")
        return ESPERANDO_EJERCICIO

    try:
        resultado = regenerar_imagen(nombre)
        texto = (
            f"✅ Imagen regenerada para {nombre}: "
            f"{_ruta_relativa(resultado.path)} (origen: {resultado.source})."
        )
    except (ImageProviderError, OSError) as exc:
        logger.exception("Error regenerando la imagen del ejercicio %s", nombre)
        texto = f"No se pudo regenerar la imagen: {exc}"

    await responder_con_teclado(update, texto, reply_markup=_teclado_admin())
    return MENU_ADMIN


async def cerrar_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not usuario_admin(update):
        await query.answer("Acceso denegado.", show_alert=True)
        return ConversationHandler.END
    await query.answer()
    await query.edit_message_text("Panel de administración cerrado.")
    return ConversationHandler.END


async def cancelar_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if await rechazar_si_no_admin(update):
        return ConversationHandler.END
    await responder_con_teclado(update, "Panel de administración cerrado.")
    return ConversationHandler.END


def construir_conversacion_admin() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[CommandHandler("admin", cmd_admin)],
        states={
            MENU_ADMIN: [
                CallbackQueryHandler(admin_estado, pattern=r"^admin::estado$"),
                CallbackQueryHandler(admin_listar, pattern=r"^admin::listar$"),
                CallbackQueryHandler(pedir_regenerar, pattern=r"^admin::regenerar$"),
                CallbackQueryHandler(cerrar_admin, pattern=r"^admin::cerrar$"),
            ],
            ESPERANDO_EJERCICIO: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, recibir_ejercicio),
            ],
        },
        fallbacks=[CommandHandler("cancel", cancelar_admin)],
        per_user=True,
        name="admin",
        conversation_timeout=300,
    )
