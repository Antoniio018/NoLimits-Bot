import logging
import os

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Update,
)
from telegram.ext import (
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

from src.services.indexer import (
    anadir_etiquetas,
    borrar_etiquetas,
    cargar_indice,
    nombre_entrenamiento,
)
from src.services.searcher import buscar_entrenamientos
from src.utils.auth import rechazar_si_no_autorizado, usuario_autorizado
from src.utils.telegram import responder_con_teclado

logger = logging.getLogger(__name__)

MENU_ACCION = 1
AWAIT_ETIQUETA = 2
BORRAR = 3


# ---------------------------------------------------------------------------
# Utilidades internas
# ---------------------------------------------------------------------------

def _texto_etiquetas_actuales(tags: list) -> str:
    if tags:
        return " ".join(f"#{t}" for t in tags)
    return "(sin etiquetas)"


def _botones_menu_accion() -> InlineKeyboardMarkup:
    botones = [
        [InlineKeyboardButton("➕ Añadir etiqueta", callback_data="etiqueta_accion::anadir")],
        [InlineKeyboardButton("🗑️ Borrar etiqueta", callback_data="etiqueta_accion::borrar")],
        [InlineKeyboardButton("✅ Listo", callback_data="etiqueta_accion::listo")],
        [InlineKeyboardButton("Cancelar", callback_data="cancelar_edicion")],
    ]
    return InlineKeyboardMarkup(botones)


def _botones_menu_borrar(tags: list) -> InlineKeyboardMarkup:
    botones = [
        [InlineKeyboardButton(f"🗑️ #{t}", callback_data=f"borrar_etiqueta::{i}")]
        for i, t in enumerate(tags)
    ]
    botones.append([InlineKeyboardButton("➕ Añadir etiqueta", callback_data="etiqueta_accion::anadir")])
    botones.append([InlineKeyboardButton("✅ Listo", callback_data="etiqueta_accion::listo")])
    botones.append([InlineKeyboardButton("Cancelar", callback_data="cancelar_edicion")])
    return InlineKeyboardMarkup(botones)


async def _cargar_entrenamiento_actual(archivo: str) -> dict | None:
    datos = await cargar_indice()
    return next((d for d in datos if d["archivo"] == archivo), None)


async def cmd_etiquetas(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await rechazar_si_no_autorizado(update):
        return

    try:
        if not context.args:
            datos = await cargar_indice()
            if not datos:
                await responder_con_teclado(
                    update,
                    "El índice está vacío. Pide al administrador que ejecute /actualizar.",
                )
                return

            botones = []
            for index, entrenamiento in enumerate(datos):
                tags_actuales = _texto_etiquetas_actuales(entrenamiento.get("tags", []))
                botones.append(
                    InlineKeyboardButton(
                        f"{nombre_entrenamiento(entrenamiento)} - {tags_actuales}",
                        callback_data=f"editar_etiqueta::{index}",
                    )
                )

            filas = [botones[i : i + 1] for i in range(0, len(botones), 1)]
            context.user_data["etiqueta_resultados"] = [ent["archivo"] for ent in datos]

            await update.message.reply_text(
                "Selecciona el entrenamiento cuyas etiquetas quieras editar:",
                reply_markup=InlineKeyboardMarkup(filas),
            )
            return

        termino = context.args[0].lower().strip()
        nuevas_tags = context.args[1:]
        if not nuevas_tags:
            await responder_con_teclado(
                update,
                "Faltan las etiquetas. Ejemplo: /etiquetas series vo2max 5k",
            )
            return

        datos = await cargar_indice()
        resultados = buscar_entrenamientos(datos, termino)

        if not resultados:
            await responder_con_teclado(
                update,
                f"No se encontraron entrenamientos para '{termino}'.",
            )
            return

        if len(resultados) == 1:
            entrenamiento = resultados[0]
            resultado = await anadir_etiquetas(entrenamiento["archivo"], nuevas_tags)
            if resultado is None:
                await responder_con_teclado(update, "No se pudieron añadir las etiquetas.")
            else:
                resultante, anadidas = resultado
                nombre = nombre_entrenamiento(entrenamiento)
                if not anadidas:
                    await responder_con_teclado(
                        update,
                        f"{nombre} ya tiene esas etiquetas: {_texto_etiquetas_actuales(resultante)}",
                    )
                else:
                    await responder_con_teclado(
                        update,
                        f"Etiquetas añadidas a {nombre}: "
                        + " ".join(f"#{t}" for t in anadidas)
                        + f"\nAhora tiene: {_texto_etiquetas_actuales(resultante)}",
                    )
            return

        context.user_data["etiqueta_pendiente"] = " ".join(nuevas_tags)
        context.user_data["etiqueta_termino"] = termino
        context.user_data["etiqueta_resultados"] = [ent["archivo"] for ent in resultados]

        botones = [
            InlineKeyboardButton(
                nombre_entrenamiento(entrenamiento),
                callback_data=f"etiqueta::{index}",
            )
            for index, entrenamiento in enumerate(resultados)
        ]
        filas = [botones[i : i + 1] for i in range(0, len(botones), 1)]

        await responder_con_teclado(
            update,
            f"Se encontraron {len(resultados)} entrenamientos para '{termino}'. "
            "Selecciona uno para añadirle las etiquetas:",
            reply_markup=InlineKeyboardMarkup(filas),
        )
    except Exception:
        logger.exception("Error en comando /etiquetas")
        await responder_con_teclado(
            update,
            "Ocurrió un error inesperado. Por favor, intenta de nuevo.",
        )


# ---------------------------------------------------------------------------
# Callbacks de etiquetas
# ---------------------------------------------------------------------------

async def callback_asignar_etiqueta(query, datos, partes, user_data, context):
    if len(partes) < 2:
        await query.edit_message_text("No se pudo identificar el entrenamiento seleccionado.")
        return
    try:
        indice = int(partes[1])
    except ValueError:
        await query.edit_message_text("No se pudo identificar el entrenamiento seleccionado.")
        return
    nuevas_tags_str = user_data.get("etiqueta_pendiente", "")
    archivos = user_data.get("etiqueta_resultados", [])
    if not nuevas_tags_str or not archivos:
        await query.edit_message_text("No hay etiquetas pendientes para asignar.")
        return
    if not 0 <= indice < len(archivos):
        await query.edit_message_text("El entrenamiento seleccionado ya no está disponible.")
        return
    archivo_seleccionado = archivos[indice]
    entrenamiento = next((d for d in datos if d["archivo"] == archivo_seleccionado), None)
    if entrenamiento is None:
        await query.edit_message_text("El entrenamiento seleccionado ya no está disponible.")
        return
    nuevas_tags = [t.strip() for t in nuevas_tags_str.split() if t.strip()]
    resultado = await anadir_etiquetas(archivo_seleccionado, nuevas_tags)
    if resultado is None:
        await query.edit_message_text("No se pudieron añadir las etiquetas.")
    else:
        resultante, anadidas = resultado
        nombre = nombre_entrenamiento(entrenamiento)
        if not anadidas:
            await query.edit_message_text(
                f"{nombre} ya tiene esas etiquetas: {_texto_etiquetas_actuales(resultante)}"
            )
        else:
            await query.edit_message_text(
                f"Etiquetas añadidas a {nombre}: " + " ".join(f"#{t}" for t in anadidas)
            )
    user_data.pop("etiqueta_pendiente", None)
    user_data.pop("etiqueta_termino", None)
    user_data.pop("etiqueta_resultados", None)


async def entrada_editar_etiqueta(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not usuario_autorizado(update):
        await query.answer("Acceso denegado.", show_alert=True)
        return ConversationHandler.END
    await query.answer()

    partes = query.data.split("::")
    if len(partes) < 2:
        await query.edit_message_text("No se pudo identificar el entrenamiento seleccionado.")
        return ConversationHandler.END
    try:
        indice = int(partes[1])
    except ValueError:
        await query.edit_message_text("No se pudo identificar el entrenamiento seleccionado.")
        return ConversationHandler.END

    archivos = context.user_data.get("etiqueta_resultados", [])
    if not 0 <= indice < len(archivos):
        await query.edit_message_text("El entrenamiento seleccionado ya no está disponible.")
        return ConversationHandler.END

    archivo_seleccionado = archivos[indice]
    entrenamiento = await _cargar_entrenamiento_actual(archivo_seleccionado)
    if entrenamiento is None:
        await query.edit_message_text("El entrenamiento seleccionado ya no está disponible.")
        return ConversationHandler.END

    context.user_data["etiqueta_editar_archivo"] = archivo_seleccionado
    await query.edit_message_text(
        f"🏷️ {nombre_entrenamiento(entrenamiento)}\n"
        f"Etiquetas actuales: {_texto_etiquetas_actuales(entrenamiento.get('tags', []))}\n\n"
        "¿Qué quieres hacer?",
        reply_markup=_botones_menu_accion(),
    )
    return MENU_ACCION


async def accion_anadir(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not usuario_autorizado(update):
        await query.answer("Acceso denegado.", show_alert=True)
        return ConversationHandler.END
    await query.answer()

    if not context.user_data.get("etiqueta_editar_archivo"):
        await query.edit_message_text("No hay ninguna edición en curso.")
        return ConversationHandler.END

    await responder_con_teclado(
        update,
        "Envía la etiqueta que quieras añadir (pueden ser varias, separadas por espacios).\n"
        "Usa /cancel para cancelar.",
    )
    return AWAIT_ETIQUETA


async def recibir_etiqueta(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if await rechazar_si_no_autorizado(update):
        return ConversationHandler.END

    texto = update.message.text.strip()
    if texto == "🔍 Buscar entrenamiento":
        context.user_data.pop("etiqueta_editar_archivo", None)
        from src.handlers.buscar import cmd_buscar
        await cmd_buscar(update, context)
        return ConversationHandler.END
    if texto == "🏷️ Gestionar etiquetas":
        context.user_data.pop("etiqueta_editar_archivo", None)
        await cmd_etiquetas(update, context)
        return ConversationHandler.END

    archivo = context.user_data.get("etiqueta_editar_archivo")
    if not archivo:
        await responder_con_teclado(update, "No hay ninguna edición en curso.")
        return ConversationHandler.END

    nuevas_tags = [t.strip() for t in texto.split() if t.strip()]
    if not nuevas_tags:
        await responder_con_teclado(
            update,
            "La etiqueta no puede estar vacía. Envía la etiqueta que quieras añadir.",
        )
        return AWAIT_ETIQUETA

    try:
        resultado = await anadir_etiquetas(archivo, nuevas_tags)
        if resultado is None:
            await responder_con_teclado(
                update,
                "El entrenamiento seleccionado ya no está disponible. Vuelve a intentar con /etiquetas.",
            )
            return ConversationHandler.END

        resultante, anadidas = resultado
        entrenamiento = await _cargar_entrenamiento_actual(archivo)
        nombre = nombre_entrenamiento(entrenamiento or {"archivo": archivo})

        if not anadidas:
            await responder_con_teclado(
                update,
                f"La etiqueta {' '.join(f'#{t}' for t in nuevas_tags)} ya existía.\n"
                f"Etiquetas actuales de {nombre}: {_texto_etiquetas_actuales(resultante)}\n\n"
                "Envía otra etiqueta o usa /cancel.",
            )
            return AWAIT_ETIQUETA

        await responder_con_teclado(
            update,
            f"✅ Etiquetas añadidas a {nombre}: {' '.join(f'#{t}' for t in anadidas)}\n"
            f"Ahora tiene: {_texto_etiquetas_actuales(resultante)}\n\n"
            "¿Qué quieres hacer?",
            reply_markup=_botones_menu_accion(),
        )
        return MENU_ACCION
    except Exception:
        logger.exception("Error al añadir etiquetas desde mensaje de texto")
        await responder_con_teclado(
            update,
            "Ocurrió un error al guardar las etiquetas. Por favor, intenta de nuevo.",
        )
        return ConversationHandler.END


async def accion_borrar(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not usuario_autorizado(update):
        await query.answer("Acceso denegado.", show_alert=True)
        return ConversationHandler.END
    await query.answer()

    archivo = context.user_data.get("etiqueta_editar_archivo")
    entrenamiento = await _cargar_entrenamiento_actual(archivo) if archivo else None
    if entrenamiento is None:
        await query.edit_message_text("El entrenamiento ya no está disponible.")
        return ConversationHandler.END

    tags = entrenamiento.get("tags", [])
    if not tags:
        await query.edit_message_text(
            f"🏷️ {nombre_entrenamiento(entrenamiento)}\n"
            "No hay etiquetas que borrar. Puedes añadir nuevas etiquetas con ➕ Añadir etiqueta.",
            reply_markup=_botones_menu_accion(),
        )
        return MENU_ACCION

    await query.edit_message_text(
        f"🏷️ {nombre_entrenamiento(entrenamiento)}\n"
        f"Etiquetas actuales: {_texto_etiquetas_actuales(tags)}\n\n"
        "Toca una etiqueta para borrarla:",
        reply_markup=_botones_menu_borrar(tags),
    )
    return BORRAR


async def borrar_etiqueta_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not usuario_autorizado(update):
        await query.answer("Acceso denegado.", show_alert=True)
        return ConversationHandler.END
    await query.answer()

    partes = query.data.split("::")
    if len(partes) < 2:
        await query.edit_message_text("No se pudo identificar la etiqueta.")
        return BORRAR
    try:
        indice = int(partes[1])
    except ValueError:
        await query.edit_message_text("No se pudo identificar la etiqueta.")
        return BORRAR

    archivo = context.user_data.get("etiqueta_editar_archivo")
    if not archivo:
        await query.edit_message_text("No hay ninguna edición en curso.")
        return ConversationHandler.END

    entrenamiento = await _cargar_entrenamiento_actual(archivo)
    if entrenamiento is None:
        await query.edit_message_text("El entrenamiento ya no está disponible.")
        return ConversationHandler.END

    tags = entrenamiento.get("tags", [])
    if not 0 <= indice < len(tags):
        await query.edit_message_text("La etiqueta ya no está disponible.")
        return BORRAR

    etiqueta = tags[indice]
    try:
        resultante = await borrar_etiquetas(archivo, [etiqueta])
        if resultante is None:
            await query.edit_message_text("El entrenamiento ya no está disponible.")
            return ConversationHandler.END
        await query.edit_message_text(
            f"🗑️ Etiqueta #{etiqueta} borrada.\n"
            f"Etiquetas actuales: {_texto_etiquetas_actuales(resultante)}\n\n"
            "Toca una etiqueta para borrarla:",
            reply_markup=_botones_menu_borrar(resultante),
        )
        return BORRAR
    except Exception:
        logger.exception("Error al borrar etiqueta")
        await query.edit_message_text("Ocurrió un error al borrar la etiqueta. Inténtalo de nuevo.")
        return BORRAR


async def accion_listo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not usuario_autorizado(update):
        await query.answer("Acceso denegado.", show_alert=True)
        return ConversationHandler.END
    await query.answer()

    archivo = context.user_data.get("etiqueta_editar_archivo")
    entrenamiento = await _cargar_entrenamiento_actual(archivo) if archivo else None
    nombre = (
        nombre_entrenamiento(entrenamiento or {"archivo": archivo})
        if archivo
        else ""
    )
    context.user_data.pop("etiqueta_editar_archivo", None)
    await query.edit_message_text(f"✅ Cambios guardados en {nombre}")
    return ConversationHandler.END


async def cancelar_edicion(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if await rechazar_si_no_autorizado(update):
        return ConversationHandler.END
    context.user_data.pop("etiqueta_editar_archivo", None)
    await responder_con_teclado(update, "Edición de etiquetas cancelada.")
    return ConversationHandler.END


async def cancelar_edicion_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    if not usuario_autorizado(update):
        await query.answer("Acceso denegado.", show_alert=True)
        return ConversationHandler.END
    await query.answer()
    context.user_data.pop("etiqueta_editar_archivo", None)
    await query.edit_message_text("Edición de etiquetas cancelada.")
    return ConversationHandler.END


def construir_conversacion_etiquetas() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[
            CallbackQueryHandler(entrada_editar_etiqueta, pattern=r"^editar_etiqueta::\d+$"),
        ],
        states={
            MENU_ACCION: [
                CallbackQueryHandler(accion_anadir, pattern=r"^etiqueta_accion::anadir$"),
                CallbackQueryHandler(accion_borrar, pattern=r"^etiqueta_accion::borrar$"),
                CallbackQueryHandler(accion_listo, pattern=r"^etiqueta_accion::listo$"),
                CallbackQueryHandler(cancelar_edicion_callback, pattern=r"^cancelar_edicion$"),
            ],
            AWAIT_ETIQUETA: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, recibir_etiqueta),
            ],
            BORRAR: [
                CallbackQueryHandler(borrar_etiqueta_callback, pattern=r"^borrar_etiqueta::\d+$"),
                CallbackQueryHandler(accion_anadir, pattern=r"^etiqueta_accion::anadir$"),
                CallbackQueryHandler(accion_listo, pattern=r"^etiqueta_accion::listo$"),
                CallbackQueryHandler(cancelar_edicion_callback, pattern=r"^cancelar_edicion$"),
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cancelar_edicion),
            CallbackQueryHandler(cancelar_edicion_callback, pattern=r"^cancelar_edicion$"),
        ],
        per_user=True,
        per_chat=False,
        name="editar_etiquetas",
        conversation_timeout=300,
    )


# ---------------------------------------------------------------------------
# Manejador de mensajes de texto
# ---------------------------------------------------------------------------

async def cmd_text_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await rechazar_si_no_autorizado(update):
        return

    texto = update.message.text.strip()
    if texto == "🔍 Buscar entrenamiento":
        from src.handlers.buscar import cmd_buscar
        await cmd_buscar(update, context)
        return

    if texto == "🏷️ Gestionar etiquetas":
        await cmd_etiquetas(update, context)
        return
