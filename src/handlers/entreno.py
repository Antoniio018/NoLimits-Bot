"""Generación de entrenamientos con confirmación y corrección de imágenes."""

import asyncio
import io
import logging
from typing import Any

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

from src.models.workout import Workout
from src.services.workout_images import (
    ExerciseImageAssignment,
    aplicar_reemplazo,
    buscar_alternativas,
    formatear_resumen,
    resolve_workout_images,
    rutas_confirmadas,
)
from src.services.workout_parser import parse_workout_prompt
from src.services.workout_renderer import render_assignment_preview, render_workout_image
from src.utils.auth import rechazar_si_no_autorizado, usuario_autorizado
from src.utils.telegram import api_call_with_retry, responder_con_teclado

logger = logging.getLogger(__name__)

CONFIRMAR = 1
ELEGIR_EJERCICIO = 2
BUSCAR_ALTERNATIVAS = 3

_SESIONES = "entreno_sesiones"


def _chat_id(update: Update) -> int:
    if update.effective_chat:
        return update.effective_chat.id
    return update.effective_user.id if update.effective_user else 0


def _obtener_sesiones(context: ContextTypes.DEFAULT_TYPE) -> dict[int, dict[str, Any]]:
    return context.user_data.setdefault(_SESIONES, {})


def _obtener_sesion(update: Update, context: ContextTypes.DEFAULT_TYPE) -> dict[str, Any] | None:
    return _obtener_sesiones(context).get(_chat_id(update))


def _limpiar_sesion(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    sesiones = context.user_data.get(_SESIONES)
    if not isinstance(sesiones, dict):
        return
    sesiones.pop(_chat_id(update), None)
    if not sesiones:
        context.user_data.pop(_SESIONES, None)


def _indice_de(data: str, prefijo: str) -> int | None:
    if not data.startswith(prefijo):
        return None
    try:
        return int(data[len(prefijo):])
    except ValueError:
        return None


async def _rechazar_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    if usuario_autorizado(update):
        return False
    query = update.callback_query
    if query:
        await query.answer("Acceso denegado.", show_alert=True)
    _limpiar_sesion(update, context)
    return True


async def _editar_o_responder(
    update: Update,
    texto: str,
    reply_markup: InlineKeyboardMarkup | None = None,
    query=None,
) -> None:
    if query is not None:
        await api_call_with_retry(
            lambda: query.edit_message_text(texto, reply_markup=reply_markup)
        )
        return
    await api_call_with_retry(
        lambda: update.effective_message.reply_text(texto, reply_markup=reply_markup)
    )


def _teclado_confirmacion(sesion: dict[str, Any]) -> InlineKeyboardMarkup:
    if sesion.get("envio_fallido"):
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("Reintentar envío", callback_data="ent::reintentar")],
            [InlineKeyboardButton("Cancelar", callback_data="ent::cancelar")],
        ])
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("Confirmar y montar", callback_data="ent::confirmar"),
            InlineKeyboardButton("Corregir imagen", callback_data="ent::corregir"),
        ],
        [InlineKeyboardButton("Cancelar", callback_data="ent::cancelar")],
    ])


def _teclado_ejercicios(assignments: list[ExerciseImageAssignment]) -> InlineKeyboardMarkup:
    botones = [
        [InlineKeyboardButton(f"{indice}. {a.exercise_name}", callback_data=f"ent::ej::{indice}")]
        for indice, a in enumerate(assignments)
    ]
    botones.append([InlineKeyboardButton("Volver", callback_data="ent::volver")])
    return InlineKeyboardMarkup(botones)


def _teclado_opciones(opciones) -> InlineKeyboardMarkup:
    botones = [
        [InlineKeyboardButton(f"{indice}. {op.relative}", callback_data=f"ent::alt::{indice}")]
        for indice, op in enumerate(opciones)
    ]
    botones.append([InlineKeyboardButton("Buscar otra", callback_data="ent::buscar")])
    botones.append([InlineKeyboardButton("Volver", callback_data="ent::volver")])
    return InlineKeyboardMarkup(botones)


def _texto_ejercicios(assignments: list[ExerciseImageAssignment]) -> str:
    lineas = ["Elige el ejercicio cuya imagen quieres corregir:"]
    for indice, asignacion in enumerate(assignments):
        lineas.append(f"{indice}. {asignacion.exercise_name} → {asignacion.label}")
    return "\n".join(lineas)


def _texto_opciones(asignacion: ExerciseImageAssignment, opciones) -> str:
    lineas = [
        f"Corregir imagen de: {asignacion.exercise_name}",
        f"Imagen actual: {asignacion.label}",
        "",
    ]
    if opciones:
        lineas.append("Opciones en caché:")
        for indice, opcion in enumerate(opciones):
            etiqueta = f"{opcion.group}/{opcion.relative}" if opcion.group else opcion.relative
            lineas.append(f"{indice}. {etiqueta}")
    else:
        lineas.append("No encontré alternativas con esa búsqueda.")
    lineas.extend([
        "",
        "Escribe un nombre, grupo o palabra clave para buscar, o elige una opción.",
    ])
    return "\n".join(lineas)


def _asignacion_objetivo(sesion: dict[str, Any]) -> ExerciseImageAssignment | None:
    clave = sesion.get("objetivo")
    for asignacion in sesion.get("assignments", []):
        if asignacion.key == clave:
            return asignacion
    return None


async def _enviar_preview(
    context: ContextTypes.DEFAULT_TYPE,
    chat_id: int,
    assignments: list[ExerciseImageAssignment],
) -> None:
    png = await asyncio.to_thread(render_assignment_preview, assignments)
    await api_call_with_retry(
        lambda: context.bot.send_photo(
            chat_id=chat_id,
            photo=io.BytesIO(png),
            caption="Previsualización de imágenes asignadas",
        )
    )


async def cmd_entreno(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Inicia el flujo: resolver, previsualizar, corregir, confirmar y renderizar."""
    if await rechazar_si_no_autorizado(update):
        return ConversationHandler.END

    prompt = " ".join(context.args).strip() if context.args else ""
    if not prompt and update.message:
        texto = getattr(update.message, "text", None)
        if isinstance(texto, str):
            texto = texto.strip()
            if texto.lower().startswith("/entreno"):
                prompt = texto[len("/entreno"):].strip()

    if not prompt:
        await responder_con_teclado(
            update,
            "Uso: /entreno <descripción del entrenamiento>\n"
            "Ejemplo: /entreno Calentamiento: 10 min bici; Principal: 4x8 sentadilla descanso 90s, "
            "3x10 press banca descanso 60s; Core: 3x30s plancha descanso 30s",
        )
        return ConversationHandler.END

    _limpiar_sesion(update, context)
    chat_id = _chat_id(update)
    try:
        workout = await asyncio.to_thread(parse_workout_prompt, prompt)
        assignments = await asyncio.to_thread(resolve_workout_images, workout)
    except Exception:
        logger.exception("Error preparando el entrenamiento de /entreno")
        await responder_con_teclado(
            update,
            "No pude interpretar el entrenamiento. Prueba con un formato como: "
            "'4x8 sentadilla descanso 90s; 3x12 press banca descanso 60s'.",
        )
        return ConversationHandler.END

    sesion: dict[str, Any] = {
        "workout": workout,
        "assignments": assignments,
        "opciones": [],
        "objetivo": None,
        "envio_fallido": False,
    }
    _obtener_sesiones(context)[chat_id] = sesion

    await responder_con_teclado(update, workout.to_telegram_text())

    preview_ok = True
    try:
        await _enviar_preview(context, chat_id, assignments)
    except Exception:
        preview_ok = False
        logger.exception("No se pudo enviar la previsualización de /entreno")

    resumen = formatear_resumen(assignments)
    if not preview_ok:
        resumen += "\n\n(No pude generar la lámina, pero puedes revisar el resumen y las opciones.)"
    await responder_con_teclado(
        update,
        f"{resumen}\n\n¿Todo correcto?",
        reply_markup=_teclado_confirmacion(sesion),
    )
    return CONFIRMAR


async def _montar_y_enviar(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    sesion: dict[str, Any],
    query=None,
) -> int:
    workout: Workout = sesion["workout"]
    assignments: list[ExerciseImageAssignment] = sesion["assignments"]
    try:
        image_bytes = await asyncio.to_thread(
            render_workout_image, workout, rutas_confirmadas(assignments)
        )
        await api_call_with_retry(
            lambda: context.bot.send_photo(
                chat_id=_chat_id(update),
                photo=io.BytesIO(image_bytes),
                caption=f"Ficha visual: {workout.title}",
            )
        )
    except Exception:
        logger.exception("Error generando/enviando la ficha final de /entreno")
        sesion["envio_fallido"] = True
        await _editar_o_responder(
            update,
            "No pude crear o enviar la ficha tras varios intentos. Puedes reintentar o cancelar.\n\n"
            + formatear_resumen(assignments),
            _teclado_confirmacion(sesion),
            query,
        )
        return CONFIRMAR

    _limpiar_sesion(update, context)
    await _editar_o_responder(
        update,
        f"Ficha enviada: {workout.title}\n\n{formatear_resumen(assignments)}",
        None,
        query,
    )
    return ConversationHandler.END


async def confirmar_entreno(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Monta y envía la ficha con las imágenes confirmadas."""
    if await _rechazar_callback(update, context):
        return ConversationHandler.END
    sesion = _obtener_sesion(update, context)
    query = update.callback_query
    if sesion is None:
        if query:
            await query.answer("La sesión ya no está activa. Usa /entreno de nuevo.", show_alert=True)
        return ConversationHandler.END
    if query:
        await query.answer()
    return await _montar_y_enviar(update, context, sesion, query)


async def reintentar_envio(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Reintenta el envío final conservando las correcciones del usuario."""
    if await _rechazar_callback(update, context):
        return ConversationHandler.END
    sesion = _obtener_sesion(update, context)
    query = update.callback_query
    if sesion is None:
        if query:
            await query.answer("La sesión ya no está activa. Usa /entreno de nuevo.", show_alert=True)
        return ConversationHandler.END
    sesion["envio_fallido"] = False
    if query:
        await query.answer()
    return await _montar_y_enviar(update, context, sesion, query)


async def pedir_corregir(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Muestra los ejercicios del entrenamiento para elegir cuál corregir."""
    if await _rechazar_callback(update, context):
        return ConversationHandler.END
    sesion = _obtener_sesion(update, context)
    query = update.callback_query
    if sesion is None:
        if query:
            await query.answer("La sesión ya no está activa. Usa /entreno de nuevo.", show_alert=True)
        return ConversationHandler.END
    await query.answer()
    await _editar_o_responder(
        update,
        _texto_ejercicios(sesion["assignments"]),
        _teclado_ejercicios(sesion["assignments"]),
        query,
    )
    return ELEGIR_EJERCICIO


async def elegir_ejercicio(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Guarda el ejercicio elegido y muestra alternativas existentes en caché."""
    if await _rechazar_callback(update, context):
        return ConversationHandler.END
    sesion = _obtener_sesion(update, context)
    query = update.callback_query
    if sesion is None:
        if query:
            await query.answer("La sesión ya no está activa. Usa /entreno de nuevo.", show_alert=True)
        return ConversationHandler.END

    indice = _indice_de(query.data or "", "ent::ej::")
    if indice is None or indice >= len(sesion["assignments"]):
        await query.answer("Esa opción ya no está disponible.", show_alert=True)
        return ELEGIR_EJERCICIO

    asignacion = sesion["assignments"][indice]
    sesion["objetivo"] = asignacion.key
    try:
        opciones = await asyncio.to_thread(buscar_alternativas, asignacion)
    except Exception:
        logger.exception("Error buscando alternativas en caché")
        opciones = []
    sesion["opciones"] = opciones

    await query.answer()
    await _editar_o_responder(
        update,
        _texto_opciones(asignacion, opciones),
        _teclado_opciones(opciones),
        query,
    )
    return BUSCAR_ALTERNATIVAS


async def solicitar_busqueda(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Pide al usuario el texto libre con el que buscar alternativas."""
    if await _rechazar_callback(update, context):
        return ConversationHandler.END
    if _obtener_sesion(update, context) is None:
        await update.callback_query.answer(
            "La sesión ya no está activa. Usa /entreno de nuevo.", show_alert=True
        )
        return ConversationHandler.END
    await update.callback_query.answer("Escribe el texto a buscar en la caché.")
    return BUSCAR_ALTERNATIVAS


async def recibir_busqueda(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Aplica una búsqueda por nombre, grupo, palabra clave o similitud."""
    if await rechazar_si_no_autorizado(update):
        return ConversationHandler.END
    sesion = _obtener_sesion(update, context)
    if sesion is None:
        await responder_con_teclado(update, "La sesión ya no está activa. Usa /entreno de nuevo.")
        return ConversationHandler.END

    texto = (update.message.text or "").strip()
    if not texto:
        await responder_con_teclado(update, "No recibí texto de búsqueda. Inténtalo de nuevo.")
        return BUSCAR_ALTERNATIVAS

    asignacion = _asignacion_objetivo(sesion)
    if asignacion is None:
        await responder_con_teclado(
            update,
            _texto_ejercicios(sesion["assignments"]),
            reply_markup=_teclado_ejercicios(sesion["assignments"]),
        )
        return ELEGIR_EJERCICIO

    try:
        opciones = await asyncio.to_thread(buscar_alternativas, asignacion, texto)
    except Exception:
        logger.exception("Error buscando alternativas en caché")
        opciones = []
    sesion["opciones"] = opciones
    await responder_con_teclado(
        update,
        _texto_opciones(asignacion, opciones),
        reply_markup=_teclado_opciones(opciones),
    )
    return BUSCAR_ALTERNATIVAS


async def elegir_alternativa(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Sustituye la imagen del ejercicio elegido y vuelve a la confirmación."""
    if await _rechazar_callback(update, context):
        return ConversationHandler.END
    sesion = _obtener_sesion(update, context)
    query = update.callback_query
    if sesion is None:
        if query:
            await query.answer("La sesión ya no está activa. Usa /entreno de nuevo.", show_alert=True)
        return ConversationHandler.END

    indice = _indice_de(query.data or "", "ent::alt::")
    opciones = sesion.get("opciones") or []
    objetivo = sesion.get("objetivo")
    if indice is None or indice >= len(opciones) or not objetivo:
        await query.answer("Esa opción ya no está disponible.", show_alert=True)
        return BUSCAR_ALTERNATIVAS

    try:
        asignaciones = aplicar_reemplazo(sesion["assignments"], objetivo, opciones[indice])
    except ValueError:
        await query.answer("Esa opción ya no está disponible.", show_alert=True)
        return BUSCAR_ALTERNATIVAS

    sesion["assignments"] = asignaciones
    sesion["opciones"] = []
    sesion["objetivo"] = None
    sesion["envio_fallido"] = False
    await query.answer()

    try:
        await _enviar_preview(context, _chat_id(update), asignaciones)
    except Exception:
        logger.exception("No se pudo actualizar la previsualización de /entreno")

    await _editar_o_responder(
        update,
        f"Imagen actualizada.\n\n{formatear_resumen(asignaciones)}\n\n¿Todo correcto?",
        _teclado_confirmacion(sesion),
        query,
    )
    return CONFIRMAR


async def volver(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Retrocede al paso anterior sin perder las correcciones ya aplicadas."""
    if await _rechazar_callback(update, context):
        return ConversationHandler.END
    sesion = _obtener_sesion(update, context)
    query = update.callback_query
    if sesion is None:
        if query:
            await query.answer("La sesión ya no está activa. Usa /entreno de nuevo.", show_alert=True)
        return ConversationHandler.END

    await query.answer()
    if sesion.get("objetivo"):
        sesion["objetivo"] = None
        sesion["opciones"] = []
        await _editar_o_responder(
            update,
            _texto_ejercicios(sesion["assignments"]),
            _teclado_ejercicios(sesion["assignments"]),
            query,
        )
        return ELEGIR_EJERCICIO

    await _editar_o_responder(
        update,
        f"{formatear_resumen(sesion['assignments'])}\n\n¿Todo correcto?",
        _teclado_confirmacion(sesion),
        query,
    )
    return CONFIRMAR


async def cancelar_entreno(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Cancela el flujo y elimina el estado temporal del chat."""
    query = update.callback_query
    if query:
        if not usuario_autorizado(update):
            await query.answer("Acceso denegado.", show_alert=True)
            return ConversationHandler.END
    elif await rechazar_si_no_autorizado(update):
        return ConversationHandler.END

    _limpiar_sesion(update, context)
    if query:
        await query.answer()
        await _editar_o_responder(update, "Descartado.", None, query)
    else:
        await responder_con_teclado(update, "Descartado.")
    return ConversationHandler.END


async def timeout_entreno(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Limpia una sesión expirada y avisa al usuario."""
    _limpiar_sesion(update, context)
    texto = "La sesión de /entreno caducó. Vuelve a generar el entrenamiento si quieres continuar."
    query = update.callback_query
    if query:
        await query.answer("Sesión caducada.", show_alert=True)
        await _editar_o_responder(update, texto, None, query)
    elif update.effective_message:
        await api_call_with_retry(lambda: update.effective_message.reply_text(texto))
    return ConversationHandler.END


def construir_conversacion_entreno() -> ConversationHandler:
    """Conversación de confirmación/corrección de imágenes para /entreno."""
    return ConversationHandler(
        entry_points=[CommandHandler("entreno", cmd_entreno)],
        states={
            CONFIRMAR: [
                CallbackQueryHandler(confirmar_entreno, pattern=r"^ent::confirmar$"),
                CallbackQueryHandler(reintentar_envio, pattern=r"^ent::reintentar$"),
                CallbackQueryHandler(pedir_corregir, pattern=r"^ent::corregir$"),
                CallbackQueryHandler(cancelar_entreno, pattern=r"^ent::cancelar$"),
                CallbackQueryHandler(volver, pattern=r"^ent::volver$"),
            ],
            ELEGIR_EJERCICIO: [
                CallbackQueryHandler(elegir_ejercicio, pattern=r"^ent::ej::\d+$"),
                CallbackQueryHandler(volver, pattern=r"^ent::volver$"),
                CallbackQueryHandler(cancelar_entreno, pattern=r"^ent::cancelar$"),
            ],
            BUSCAR_ALTERNATIVAS: [
                CallbackQueryHandler(elegir_alternativa, pattern=r"^ent::alt::\d+$"),
                CallbackQueryHandler(solicitar_busqueda, pattern=r"^ent::buscar$"),
                CallbackQueryHandler(volver, pattern=r"^ent::volver$"),
                CallbackQueryHandler(cancelar_entreno, pattern=r"^ent::cancelar$"),
                MessageHandler(filters.TEXT & ~filters.COMMAND, recibir_busqueda),
            ],
            ConversationHandler.TIMEOUT: [TypeHandler(Update, timeout_entreno)],
        },
        fallbacks=[CommandHandler("cancel", cancelar_entreno)],
        per_user=True,
        per_chat=True,
        allow_reentry=True,
        name="entreno",
        conversation_timeout=300,
    )
