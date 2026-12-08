import asyncio
import io
import logging
import os

from PIL import Image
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
    archivar_imagen,
    asset_filename,
    invalidar_cache_imagen,
    invalidar_indice_listado,
    listar_imagenes,
    normalizar_nombre_asset,
    regenerar_imagen,
    resumen_ejercicios_sin_imagen,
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
CONFIRMAR_REGENERAR = 3
ESPERANDO_SUBIDA = 4
TAMANO_PAGINA = 30
LIMITE_NOMBRE_LISTA = 80
LIMITE_NOMBRE_EJERCICIO = 120
_CLAVE_PENDIENTE_REGENERAR = "admin_regenerar_pendiente"
_CLAVE_NOMBRE_SUBIDA = "admin_nombre_subida"


def _teclado_admin() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("📊 Estado", callback_data="admin::estado")],
            [InlineKeyboardButton("🖼️ Listar imágenes", callback_data="admin::listar")],
            [InlineKeyboardButton("📋 Sin imagen real", callback_data="admin::pendientes")],
            [InlineKeyboardButton("🔄 Regenerar imagen", callback_data="admin::regenerar")],
            [InlineKeyboardButton("⬆️ Subir imagen real", callback_data="admin::subir")],
            [InlineKeyboardButton("Cerrar", callback_data="admin::cerrar")],
        ]
    )


def _teclado_confirmar_regenerar() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    "Archivar y regenerar", callback_data="admin::regenerar_confirmar"
                )
            ],
            [InlineKeyboardButton("Cancelar", callback_data="admin::regenerar_cancelar")],
        ]
    )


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
        return int(data[len(prefijo) + 2 :])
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


async def callback_admin_caducado(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Responde callbacks del panel que quedaron huérfanos tras reiniciar el bot."""
    query = update.callback_query
    if query is not None:
        await safe_answer(
            query,
            "El panel caducó al reiniciar el bot. Usa /admin de nuevo.",
            show_alert=True,
        )


async def admin_estado(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not usuario_admin(update):
        await safe_answer(query, "Acceso denegado.", show_alert=True)
        return MENU_ADMIN
    await safe_answer(query)

    imagenes = await asyncio.to_thread(_imagenes_en_cache)
    total_sin_imagen, _ = await asyncio.to_thread(resumen_ejercicios_sin_imagen, 0)
    total_kb = sum(imagen.size for imagen in imagenes) // 1024
    logo_existe = await asyncio.to_thread(os.path.exists, config.RUTA_LOGO_CLUB)
    modo = (config.IMAGE_PROVIDER_MODE or "mock").strip().lower()
    if modo == "ai":
        modo = "ai (OpenAI-compatible)"

    texto = (
        "📊 Estado del bot\n"
        f"Proveedor de imágenes: {modo}\n"
        f"Imágenes en caché: {len(imagenes)} ({total_kb} KB)\n"
        f"Ejercicios sin imagen real: {total_sin_imagen}\n"
        f"Paleta: {config.CLUB_PALETTE}\n"
        f"Logo del club: {'OK' if logo_existe else 'no encontrado'}\n"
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
        visibles = imagenes[inicio : inicio + TAMANO_PAGINA]
        texto = (
            f"Imágenes en caché (página {page + 1}/{total_paginas}, "
            f"{len(imagenes)} en total):\n"
            + "\n".join(f"- {_nombre_para_lista(imagen.relative)}" for imagen in visibles)
        )
        reply_markup = _teclado_lista(page, total_paginas)
    await safe_edit(query, texto, reply_markup)
    return MENU_ADMIN


async def admin_pendientes(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not usuario_admin(update):
        await safe_answer(query, "Acceso denegado.", show_alert=True)
        return MENU_ADMIN
    await safe_answer(query)

    total, items = await asyncio.to_thread(resumen_ejercicios_sin_imagen, TAMANO_PAGINA)
    if total == 0:
        texto = "No hay ejercicios pendientes de imagen real."
    else:
        lineas = [f"Ejercicios sin imagen real ({total} únicos):"]
        for item in items:
            sufijo = f" [{item['grupo']}]" if item.get("grupo") else ""
            lineas.append(
                f"- {_nombre_para_lista(str(item['ejercicio']) + sufijo)} "
                f"({item.get('veces', 1)} avisos)"
            )
        if total > len(items):
            lineas.append(f"… y {total - len(items)} más.")
        texto = "\n".join(lineas)
    await safe_edit(query, texto, _teclado_admin())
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
    context.user_data.pop(_CLAVE_PENDIENTE_REGENERAR, None)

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
    except ImageProviderError as exc:
        if "no es un placeholder" not in str(exc).lower():
            logger.exception("Error regenerando la imagen del ejercicio %s", nombre)
            texto = f"No se pudo regenerar la imagen: {exc}"
        else:
            context.user_data[_CLAVE_PENDIENTE_REGENERAR] = nombre
            await responder_con_teclado(
                update,
                f"La imagen de «{nombre}» es real y no se sobrescribirá.\n\n"
                "Si continúas, se archivará en «.trash» y se generará un placeholder. "
                "¿Quieres reemplazarla?",
                reply_markup=_teclado_confirmar_regenerar(),
            )
            return CONFIRMAR_REGENERAR
    except OSError as exc:
        logger.exception("Error regenerando la imagen del ejercicio %s", nombre)
        texto = f"No se pudo regenerar la imagen: {exc}"

    await responder_con_teclado(update, texto, reply_markup=_teclado_admin())
    return MENU_ADMIN


async def confirmar_regenerar(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not usuario_admin(update):
        await safe_answer(query, "Acceso denegado.", show_alert=True)
        return MENU_ADMIN

    nombre = context.user_data.pop(_CLAVE_PENDIENTE_REGENERAR, None)
    if not nombre:
        await safe_answer(query, "No hay una regeneración pendiente.", show_alert=True)
        return MENU_ADMIN
    await safe_answer(query)

    try:
        archivada = await asyncio.to_thread(invalidar_cache_imagen, nombre)
        resultado = await asyncio.to_thread(regenerar_imagen, nombre)
        prefijo = "Imagen real archivada en «.trash»" if archivada else "Imagen archivada"
        texto = (
            f"✅ {prefijo}. Placeholder generado para {nombre}: "
            f"{_ruta_relativa(resultado.path)} (origen: {resultado.source})."
        )
    except (ImageProviderError, OSError) as exc:
        logger.exception("Error archivando/regenerando la imagen de %s", nombre)
        texto = f"No se pudo reemplazar la imagen: {exc}"

    await safe_edit(query, texto, _teclado_admin())
    return MENU_ADMIN


async def cancelar_regenerar(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not usuario_admin(update):
        await safe_answer(query, "Acceso denegado.", show_alert=True)
        return MENU_ADMIN
    context.user_data.pop(_CLAVE_PENDIENTE_REGENERAR, None)
    await safe_answer(query)
    await safe_edit(query, "Regeneración cancelada.", _teclado_admin())
    return MENU_ADMIN


async def pedir_subir_imagen(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not usuario_admin(update):
        await safe_answer(query, "Acceso denegado.", show_alert=True)
        return MENU_ADMIN
    await safe_answer(query)
    context.user_data.pop(_CLAVE_NOMBRE_SUBIDA, None)
    await safe_edit(
        query,
        "Envía una foto o un documento PNG/JPEG.\n"
        "Pon en el pie: «ejercicio» o «grupo__ejercicio».\n"
        "Ejemplo: «piernas__sentadilla_bulgara».\n"
        "Usa /cancel para volver al panel.",
    )
    return ESPERANDO_SUBIDA


def _nombre_archivo_desde_subida(caption: str) -> str:
    partes = (caption or "").strip().split("__", 1)
    if len(partes) == 2:
        grupo = partes[0].strip()
        ejercicio = partes[1].strip()
        if not grupo or not ejercicio:
            raise ValueError("El pie debe tener el formato grupo__ejercicio.")
        return normalizar_nombre_asset(ejercicio, grupo) + ".png"
    ejercicio = partes[0].strip()
    if not ejercicio:
        raise ValueError("Indica el nombre del ejercicio en el pie.")
    return asset_filename(ejercicio)


async def recibir_imagen_real(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if await rechazar_si_no_admin(update):
        return ConversationHandler.END

    message = update.effective_message
    if message is None:
        await responder_con_teclado(update, "No pude leer la imagen recibida.")
        return ESPERANDO_SUBIDA

    caption = (getattr(message, "caption", None) or "").strip()
    try:
        filename = _nombre_archivo_desde_subida(caption)
        if len(filename) > LIMITE_NOMBRE_EJERCICIO + 4:
            raise ValueError("El nombre del ejercicio es demasiado largo.")
    except ValueError as exc:
        await responder_con_teclado(
            update,
            f"{exc}\nEnvía el pie como «ejercicio» o «grupo__ejercicio».",
        )
        return ESPERANDO_SUBIDA

    file_id = None
    if getattr(message, "photo", None):
        file_id = message.photo[-1].file_id
    elif getattr(message, "document", None):
        document = message.document
        mime = (getattr(document, "mime_type", "") or "").lower()
        name = (getattr(document, "file_name", "") or "").lower()
        if mime not in ("image/png", "image/jpeg") and not name.endswith((".png", ".jpg", ".jpeg")):
            await responder_con_teclado(update, "Solo acepto imágenes PNG o JPEG.")
            return ESPERANDO_SUBIDA
        file_id = document.file_id

    if file_id is None:
        await responder_con_teclado(update, "Envía una foto o un documento PNG/JPEG.")
        return ESPERANDO_SUBIDA

    try:
        telegram_file = await api_call_with_retry(lambda: context.bot.get_file(file_id))
        bytes_imagen = await api_call_with_retry(lambda: telegram_file.download_as_bytearray())
        with Image.open(io.BytesIO(bytes(bytes_imagen))) as imagen:
            imagen.verify()
        with Image.open(io.BytesIO(bytes(bytes_imagen))) as imagen:
            convertida = imagen.convert("RGB")

        os.makedirs(config.RUTA_EJERCICIOS_ASSETS, exist_ok=True)
        destino = os.path.join(config.RUTA_EJERCICIOS_ASSETS, filename)
        if os.path.exists(destino):
            archivar_imagen(destino)

        tmp_path = f"{destino}.{os.getpid()}.tmp"
        try:
            convertida.save(tmp_path, format="PNG")
            os.replace(tmp_path, destino)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        invalidar_indice_listado()
    except (OSError, ValueError) as exc:
        logger.exception("No se pudo guardar la imagen subida")
        await responder_con_teclado(update, f"No pude procesar la imagen: {exc}")
        return ESPERANDO_SUBIDA
    except Exception as exc:
        logger.exception("No se pudo descargar la imagen subida")
        await responder_con_teclado(update, f"No pude descargar la imagen: {exc}")
        return ESPERANDO_SUBIDA

    await responder_con_teclado(
        update,
        f"✅ Imagen real guardada como «{filename}».",
        reply_markup=_teclado_admin(),
    )
    return MENU_ADMIN


async def cerrar_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not usuario_admin(update):
        await safe_answer(query, "Acceso denegado.", show_alert=True)
        return ConversationHandler.END
    context.user_data.pop(_CLAVE_PENDIENTE_REGENERAR, None)
    context.user_data.pop(_CLAVE_NOMBRE_SUBIDA, None)
    await safe_answer(query)
    await safe_edit(query, "Panel de administración cerrado.")
    return ConversationHandler.END


async def cancelar_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if await rechazar_si_no_admin(update):
        return ConversationHandler.END
    context.user_data.pop(_CLAVE_PENDIENTE_REGENERAR, None)
    context.user_data.pop(_CLAVE_NOMBRE_SUBIDA, None)
    await responder_con_teclado(update, "Panel de administración cerrado.")
    return ConversationHandler.END


async def timeout_admin(update: Update | None, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Avisa de que el panel caducó y cierra la conversación."""
    context.user_data.pop(_CLAVE_PENDIENTE_REGENERAR, None)
    context.user_data.pop(_CLAVE_NOMBRE_SUBIDA, None)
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
        entry_points=[CommandHandler("admin", cmd_admin, filters=filters.ChatType.PRIVATE)],
        states={
            MENU_ADMIN: [
                CallbackQueryHandler(admin_estado, pattern=r"^admin::estado$"),
                CallbackQueryHandler(admin_listar, pattern=r"^admin::listar(?:::\d+)?$"),
                CallbackQueryHandler(admin_pendientes, pattern=r"^admin::pendientes$"),
                CallbackQueryHandler(pedir_regenerar, pattern=r"^admin::regenerar$"),
                CallbackQueryHandler(pedir_subir_imagen, pattern=r"^admin::subir$"),
                CallbackQueryHandler(volver_menu_admin, pattern=r"^admin::menu$"),
                CallbackQueryHandler(cerrar_admin, pattern=r"^admin::cerrar$"),
            ],
            ESPERANDO_SUBIDA: [
                MessageHandler(
                    filters.PHOTO & filters.ChatType.PRIVATE,
                    recibir_imagen_real,
                ),
                MessageHandler(
                    filters.Document.ALL & filters.ChatType.PRIVATE,
                    recibir_imagen_real,
                ),
            ],
            ESPERANDO_EJERCICIO: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE,
                    recibir_ejercicio,
                ),
            ],
            CONFIRMAR_REGENERAR: [
                CallbackQueryHandler(confirmar_regenerar, pattern=r"^admin::regenerar_confirmar$"),
                CallbackQueryHandler(cancelar_regenerar, pattern=r"^admin::regenerar_cancelar$"),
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
