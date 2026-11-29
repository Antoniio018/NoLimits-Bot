import asyncio
import logging
import os

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    TypeHandler,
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
from src.utils.telegram import (
    api_call_with_retry,
    responder_con_teclado,
    safe_answer,
    safe_edit,
)

logger = logging.getLogger(__name__)

MENU_ADMIN = 1
ESPERANDO_EJERCICIO = 2
TAMANO_PAGINA = 30
LIMITE_NOMBRE_LISTA = 80
LIMITE_NOMBRE_EJERCICIO = 120


def _teclado_admin() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 Estado", callback_data="admin::estado")],
        [InlineKeyboardButton("🖼️ Listar imágenes", callback_data="admin::listar")],
        [InlineKeyboardButton("🔄 Regenerar imagen", callback_data="admin::regenerar")],
        [InlineKeyboardButton("Cerrar", callback_data="admin::cerrar")],
    ])


def _ruta_relativa(path: str) -> str:
    return os.path.relpath(path, config.RUTA_EJERCICIOS_ASSETS).replace(os.sep, "/")


def _nombre_para_lista(relative: str) -> str:
    if len(relative) <= LIMITE_NOMBRE_LISTA:
        return relative
    return relative[: LIMITE_NOMBRE_LISTA - 1] + "…"


def _pagina_de(data: str, prefijo: str) -> int | None:
    if data == prefijo:
        return 0
    if not data.startswith(f"{prefijo}::"):
        return None
    try:
        return int(data[len(prefijo) + 2:])
    except ValueError:
        return None


def _teclado_lista(page: int, total_paginas: int) -> InlineKeyboardMarkup:
    navegacion = []
    if page > 0:
        navegacion.append(
            InlineKeyboardButton("◀ Anterior", callback_data=f"admin::listar::{page - 1}")
        )
    if page + 1 < total_paginas:
        navegacion.append(
            InlineKeyboardButton("Siguiente ▶", callback_data=f"admin::listar::{page + 1}")
        )
    botones = [navegacion] if navegacion else []
    botones.append([InlineKeyboardButton("Volver al panel", callback_data="admin::menu")])
    return InlineKeyboardMarkup(botones)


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
        await safe_answer(query, "Acceso denegado.", show_alert=True)
        return MENU_ADMIN
    await safe_answer(query)

    imagenes = await asyncio.to_thread(_imagenes_en_cache)
    total_kb = sum(imagen.size for imagen in imagenes) // 1024
    logo_existe, persistencia_existe = await asyncio.gather(
        asyncio.to_thread(os.path.exists, config.RUTA_LOGO_CLUB),
        asyncio.to_thread(os.path.exists, config.RUTA_PERSISTENCIA),
    )
    modo = (config.IMAGE_PROVIDER_MODE or "mock").strip().lower()
    if modo == "ai":
        modo = "ai (sin integrar; solo caché)"

    texto = (
        "📊 Estado del bot\n"
        f"Proveedor de imágenes: {modo}\n"
        f"Imágenes en caché: {len(imagenes)} ({total_kb} KB)\n"
        f"Paleta: {config.CLUB_PALETTE}\n"
        f"Logo del club: {'OK' if logo_existe else 'no encontrado'}\n"
        f"Persistencia: {'OK' if persistencia_existe else 'sin archivo'}\n"
        f"Usuarios autorizados: {len(config.USUARIOS_AUTORIZADOS)} "
        f"| administradores: {len(config.USUARIOS_ADMIN)}"
    )
    await safe_edit(query, texto, _teclado_admin())
    return MENU_ADMIN


async def admin_listar(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not usuario_admin(update):
        await safe_answer(query, "Acceso denegado.", show_alert=True)
        return MENU_ADMIN
    await safe_answer(query)

    imagenes = await asyncio.to_thread(_imagenes_en_cache)
    total_paginas = max(1, (len(imagenes) + TAMANO_PAGINA - 1) // TAMANO_PAGINA)
    page = _pagina_de(query.data or "", "admin::listar") or 0
    page = max(0, min(page, total_paginas - 1))

    if not imagenes:
        texto = "No hay imágenes en la librería local."
        reply_markup = _teclado_admin()
    else:
        inicio = page * TAMANO_PAGINA
        visibles = imagenes[inicio:inicio + TAMANO_PAGINA]
        texto = (
            f"Imágenes en caché (página {page + 1}/{total_paginas}, "
            f"{len(imagenes)} en total):\n"
            + "\n".join(f"- {_nombre_para_lista(imagen.relative)}" for imagen in visibles)
        )
        reply_markup = _teclado_lista(page, total_paginas)
    await safe_edit(query, texto, reply_markup)
    return MENU_ADMIN


async def volver_menu_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not usuario_admin(update):
        await safe_answer(query, "Acceso denegado.", show_alert=True)
        return MENU_ADMIN
    await safe_answer(query)
    await safe_edit(query, "Panel de administración. Elige una acción:", _teclado_admin())
    return MENU_ADMIN


async def pedir_regenerar(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not usuario_admin(update):
        await safe_answer(query, "Acceso denegado.", show_alert=True)
        return MENU_ADMIN
    await safe_answer(query)

    if (config.IMAGE_PROVIDER_MODE or "mock").strip().lower() != "mock":
        await safe_edit(
            query,
            "La regeneración solo está disponible con IMAGE_PROVIDER_MODE=mock.",
            _teclado_admin(),
        )
        return MENU_ADMIN

    await safe_edit(
        query,
        "Escribe el nombre del ejercicio cuya imagen quieres regenerar.\n"
        "Usa /cancel para volver al panel.",
    )
    return ESPERANDO_EJERCICIO


async def recibir_ejercicio(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if await rechazar_si_no_admin(update):
        return ConversationHandler.END
    nombre = (update.message.text or "").strip()
    if not nombre:
        await responder_con_teclado(update, "No recibí un nombre de ejercicio. Inténtalo de nuevo.")
        return ESPERANDO_EJERCICIO
    if len(nombre) > LIMITE_NOMBRE_EJERCICIO:
        await responder_con_teclado(
            update,
            f"El nombre es demasiado largo (máximo {LIMITE_NOMBRE_EJERCICIO} caracteres).",
        )
        return ESPERANDO_EJERCICIO

    try:
        resultado = await asyncio.to_thread(regenerar_imagen, nombre)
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
        await safe_answer(query, "Acceso denegado.", show_alert=True)
        return ConversationHandler.END
    await safe_answer(query)
    await safe_edit(query, "Panel de administración cerrado.")
    return ConversationHandler.END


async def cancelar_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if await rechazar_si_no_admin(update):
        return ConversationHandler.END
    await responder_con_teclado(update, "Panel de administración cerrado.")
    return ConversationHandler.END


async def timeout_admin(update: Update | None, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Avisa de que el panel caducó y cierra la conversación."""
    texto = "La sesión de /admin caducó. Usa /admin de nuevo si quieres continuar."
    query = getattr(update, "callback_query", None) if update else None

    if query is not None:
        await safe_answer(query, "Sesión caducada.", show_alert=True)
        await safe_edit(query, texto)
    else:
        message = getattr(update, "effective_message", None) if update else None
        if message is not None:
            try:
                await api_call_with_retry(lambda: message.reply_text(texto))
            except Exception:
                logger.debug("No se pudo avisar del timeout de admin", exc_info=True)

    return ConversationHandler.END


def construir_conversacion_admin() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[
            CommandHandler("admin", cmd_admin, filters=filters.ChatType.PRIVATE)
        ],
        states={
            MENU_ADMIN: [
                CallbackQueryHandler(admin_estado, pattern=r"^admin::estado$"),
                CallbackQueryHandler(
                    admin_listar, pattern=r"^admin::listar(?:::\d+)?$"
                ),
                CallbackQueryHandler(pedir_regenerar, pattern=r"^admin::regenerar$"),
                CallbackQueryHandler(volver_menu_admin, pattern=r"^admin::menu$"),
                CallbackQueryHandler(cerrar_admin, pattern=r"^admin::cerrar$"),
            ],
            ESPERANDO_EJERCICIO: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE,
                    recibir_ejercicio,
                ),
            ],
            ConversationHandler.TIMEOUT: [TypeHandler(Update, timeout_admin)],
        },
        fallbacks=[CommandHandler("cancel", cancelar_admin)],
        per_user=True,
        per_message=False,
        allow_reentry=True,
        name="admin",
        conversation_timeout=300,
    )
