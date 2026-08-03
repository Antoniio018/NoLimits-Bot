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
    cargar_indice,
    editar_etiquetas,
    etiqueta_entrenamiento,
)
from src.services.searcher import buscar_entrenamientos
from src.utils.auth import rechazar_si_no_autorizado, usuario_autorizado
from src.utils.telegram import responder_con_teclado

logger = logging.getLogger(__name__)

ESTADO_ETIQUETAS = 1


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
                tags_actuales = " ".join(f"#{t}" for t in entrenamiento.get("tags", []))
                if not tags_actuales:
                    tags_actuales = "(sin etiquetas)"
                botones.append(
                    InlineKeyboardButton(
                        f"{etiqueta_entrenamiento(entrenamiento)} - {tags_actuales}",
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
            if await editar_etiquetas(entrenamiento["archivo"], nuevas_tags):
                await responder_con_teclado(
                    update,
                    f"Etiquetas actualizadas para {os.path.basename(entrenamiento['archivo'])}:\n"
                    + " ".join(f"#{t}" for t in nuevas_tags),
                )
            else:
                await responder_con_teclado(update, "No se pudieron actualizar las etiquetas.")
            return

        context.user_data["etiqueta_pendiente"] = " ".join(nuevas_tags)
        context.user_data["etiqueta_termino"] = termino
        context.user_data["etiqueta_resultados"] = [ent["archivo"] for ent in resultados]

        botones = [
            InlineKeyboardButton(
                etiqueta_entrenamiento(entrenamiento),
                callback_data=f"etiqueta::{index}",
            )
            for index, entrenamiento in enumerate(resultados)
        ]
        filas = [botones[i : i + 1] for i in range(0, len(botones), 1)]

        await responder_con_teclado(
            update,
            f"Se encontraron {len(resultados)} entrenamientos para '{termino}'. "
            "Selecciona uno para asignarle las etiquetas:",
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
    if await editar_etiquetas(archivo_seleccionado, nuevas_tags):
        datos = await cargar_indice()
        actualizado = next(
            (d for d in datos if d["archivo"] == archivo_seleccionado), None
        )
        nombre = (
            etiqueta_entrenamiento(actualizado)
            if actualizado
            else os.path.basename(archivo_seleccionado)
        )
        await query.edit_message_text(f"Etiquetas asignadas a {nombre}")
    else:
        await query.edit_message_text("No se pudieron asignar las etiquetas.")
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
    datos = await cargar_indice()
    entrenamiento = next((d for d in datos if d["archivo"] == archivo_seleccionado), None)
    if entrenamiento is None:
        await query.edit_message_text("El entrenamiento seleccionado ya no está disponible.")
        return ConversationHandler.END

    context.user_data["etiqueta_editar_archivo"] = archivo_seleccionado
    tags_actuales = " ".join(entrenamiento.get("tags", []))
    botones = [[InlineKeyboardButton("Cancelar", callback_data="cancelar_edicion")]]
    await query.edit_message_text(
        f"Envía las nuevas etiquetas para {etiqueta_entrenamiento(entrenamiento)}.\n"
        f"Actuales: {tags_actuales or '(ninguna)'}\n"
        "Usa /cancel para cancelar.",
        reply_markup=InlineKeyboardMarkup(botones),
    )
    return ESTADO_ETIQUETAS


async def recibir_tags(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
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

    nuevas_tags = [t.strip() for t in texto.split() if t.strip()]
    if not nuevas_tags:
        await responder_con_teclado(
            update,
            "Las etiquetas no pueden estar vacías. Envía al menos una etiqueta.",
        )
        return ESTADO_ETIQUETAS

    archivo = context.user_data.get("etiqueta_editar_archivo")
    if not archivo:
        await responder_con_teclado(update, "No hay ninguna edición en curso.")
        return ConversationHandler.END

    try:
        if await editar_etiquetas(archivo, nuevas_tags):
            datos = await cargar_indice()
            actualizado = next((d for d in datos if d["archivo"] == archivo), None)
            nombre = (
                etiqueta_entrenamiento(actualizado)
                if actualizado
                else os.path.basename(archivo)
            )
            await responder_con_teclado(
                update,
                f"Etiquetas actualizadas para {nombre}:\n"
                + " ".join(f"#{t}" for t in nuevas_tags),
            )
        else:
            await responder_con_teclado(update, "No se pudieron actualizar las etiquetas.")
    except Exception:
        logger.exception("Error al editar etiquetas desde mensaje de texto")
        await responder_con_teclado(
            update,
            "Ocurrió un error al guardar las etiquetas. Por favor, intenta de nuevo.",
        )
    context.user_data.pop("etiqueta_editar_archivo", None)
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
            ESTADO_ETIQUETAS: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, recibir_tags),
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
