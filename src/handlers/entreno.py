"""Generación de entrenamientos con confirmación y corrección de imágenes."""

import asyncio
import io
import logging
import re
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

from src.config import LIMITE_BLOQUES
from src.models.workout import Workout
from src.services.workout_images import (
    ExerciseImageAssignment,
    aplicar_reemplazo,
    aviso_sin_imagen_real,
    buscar_alternativas,
    formatear_resumen,
    resolve_workout_images,
    rutas_confirmadas,
)
from src.services.workout_parser import parse_workout_prompt
from src.services.workout_renderer import (
    render_assignment_preview,
    render_workout_pages,
)
from src.services.workout_templates import (
    aplicar_plantilla,
    buscar_plantilla,
    cargar_plantillas,
    extraer_prefijos_prompt,
)
from src.utils.auth import rechazar_si_no_autorizado, usuario_autorizado
from src.utils.telegram import (
    api_call_with_retry,
    dividir_texto,
    responder_con_teclado,
    safe_answer,
    safe_edit,
)

logger = logging.getLogger(__name__)

CONFIRMAR = 1
ELEGIR_EJERCICIO = 2
BUSCAR_ALTERNATIVAS = 3

_SESIONES = "entreno_sesiones"
VERSION_SESION = 1
TAMANO_PAGINA_EJERCICIOS = 8
LIMITE_ETIQUETA_BOTON = 60
LIMITE_PROMPT = 1200
_COMANDO_ENTRENO_RE = re.compile(r"^\s*/entreno(?:@\w+)?(?:\s+|$)", re.IGNORECASE)
LIMITE_EJERCICIOS = 20
LIMITE_BUSQUEDA = 120
MAXIMO_LOCKS_ENVIO = 128
_LOCKS_ENVIO: dict[int, asyncio.Lock] = {}


def _lock_envio(chat_id: int) -> asyncio.Lock:
    lock = _LOCKS_ENVIO.get(chat_id)
    if lock is None:
        if len(_LOCKS_ENVIO) >= MAXIMO_LOCKS_ENVIO:
            libres = [clave for clave, valor in _LOCKS_ENVIO.items() if not valor.locked()]
            for clave in libres[:32]:
                _LOCKS_ENVIO.pop(clave, None)
        lock = asyncio.Lock()
        _LOCKS_ENVIO[chat_id] = lock
    return lock


def _chat_id(update: Update) -> int:
    if update.effective_chat:
        return update.effective_chat.id
    return update.effective_user.id if update.effective_user else 0


def _extraer_prompt(update: Update, context: ContextTypes.DEFAULT_TYPE) -> str:
    """Prefiere el texto del mensaje: context.args pierde los saltos de línea."""
    texto = getattr(update.message, "text", None)
    if isinstance(texto, str) and _COMANDO_ENTRENO_RE.match(texto):
        return _COMANDO_ENTRENO_RE.sub("", texto, count=1).strip()
    return " ".join(context.args).strip() if context.args else ""


def _sesion_valida(sesion: Any) -> bool:
    if not isinstance(sesion, dict) or sesion.get("_version") != VERSION_SESION:
        return False
    if not isinstance(sesion.get("workout"), Workout):
        return False
    assignments = sesion.get("assignments")
    if not isinstance(assignments, list) or not all(
        isinstance(item, ExerciseImageAssignment) for item in assignments
    ):
        return False
    if not isinstance(sesion.get("opciones"), list):
        return False
    objetivo = sesion.get("objetivo")
    if objetivo is not None and not isinstance(objetivo, str):
        return False
    if not isinstance(sesion.get("envio_fallido"), bool):
        return False
    pagina = sesion.get("pagina_ejercicios")
    return isinstance(pagina, int) and pagina >= 0


def _obtener_sesiones(context: ContextTypes.DEFAULT_TYPE) -> dict[int, dict[str, Any]]:
    sesiones = context.user_data.get(_SESIONES)
    if not isinstance(sesiones, dict):
        if sesiones is not None:
            logger.warning("Descartando entreno_sesiones con tipo inesperado")
        sesiones = {}
        context.user_data[_SESIONES] = sesiones
    return sesiones


def _obtener_sesion(update: Update, context: ContextTypes.DEFAULT_TYPE) -> dict[str, Any] | None:
    chat_id = _chat_id(update)
    sesion = _obtener_sesiones(context).get(chat_id)
    if sesion is None:
        return None
    if not _sesion_valida(sesion):
        logger.warning(
            "Sesión de /entreno descartada por esquema incompatible (chat_id=%s)", chat_id
        )
        _limpiar_sesion(update, context)
        return None
    return sesion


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
        return int(data[len(prefijo) :])
    except ValueError:
        return None


def _etiqueta_boton(texto: str) -> str:
    texto = " ".join((texto or "").split())
    if len(texto) <= LIMITE_ETIQUETA_BOTON:
        return texto
    return texto[: LIMITE_ETIQUETA_BOTON - 1] + "…"


async def _rechazar_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    if usuario_autorizado(update):
        return False
    query = update.callback_query
    if query:
        await safe_answer(query, "Acceso denegado.", show_alert=True)
    _limpiar_sesion(update, context)
    return True


async def callback_entreno_caducado(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Responde callbacks huérfanos que quedan tras reiniciar el proceso."""
    query = update.callback_query
    if query is not None:
        await safe_answer(
            query,
            "La sesión caducó al reiniciar el bot. Usa /entreno de nuevo.",
            show_alert=True,
        )


async def _editar_o_responder(
    update: Update,
    texto: str,
    reply_markup: InlineKeyboardMarkup | None = None,
    query=None,
) -> None:
    if query is not None:
        partes = dividir_texto(texto)
        await safe_edit(
            query,
            partes[0],
            reply_markup if len(partes) == 1 else None,
        )
        if len(partes) > 1:
            message = getattr(query, "message", None) or update.effective_message
            if message is None:
                logger.warning("No hay mensaje para enviar los bloques restantes")
                return
            for indice, parte in enumerate(partes[1:], start=2):
                markup = reply_markup if indice == len(partes) else None
                await api_call_with_retry(
                    lambda p=parte, m=markup: message.reply_text(p, reply_markup=m)
                )
        return
    await responder_con_teclado(update, texto, reply_markup=reply_markup)


def _teclado_confirmacion(sesion: dict[str, Any]) -> InlineKeyboardMarkup:
    if sesion.get("envio_fallido"):
        return InlineKeyboardMarkup(
            [
                [InlineKeyboardButton("Reintentar envío", callback_data="ent::reintentar")],
                [InlineKeyboardButton("Cancelar", callback_data="ent::cancelar")],
            ]
        )
    asignaciones = sesion.get("assignments", [])
    hay_aproximadas = any(getattr(a, "match", "") == "aproximada" for a in asignaciones)
    hay_marcadores = any(getattr(a, "sin_imagen_real", False) for a in asignaciones)
    if hay_aproximadas and hay_marcadores:
        confirmar_texto = "Confirmar aproximadas y sin imagen"
    elif hay_marcadores:
        confirmar_texto = "Confirmar sin imagen real"
    elif hay_aproximadas:
        confirmar_texto = "Confirmar coincidencias aproximadas"
    else:
        confirmar_texto = "Confirmar y montar"
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(confirmar_texto, callback_data="ent::confirmar"),
                InlineKeyboardButton("Corregir imagen", callback_data="ent::corregir"),
            ],
            [InlineKeyboardButton("Cancelar", callback_data="ent::cancelar")],
        ]
    )


def _total_paginas(total: int, tamano: int = TAMANO_PAGINA_EJERCICIOS) -> int:
    return max(1, (total + tamano - 1) // tamano)


def _teclado_ejercicios(
    assignments: list[ExerciseImageAssignment], page: int = 0
) -> InlineKeyboardMarkup:
    total_paginas = _total_paginas(len(assignments))
    page = max(0, min(page, total_paginas - 1))
    inicio = page * TAMANO_PAGINA_EJERCICIOS
    fin = min(inicio + TAMANO_PAGINA_EJERCICIOS, len(assignments))
    botones = [
        [
            InlineKeyboardButton(
                _etiqueta_boton(f"{indice}. {assignments[indice].exercise_name}"),
                callback_data=f"ent::ej::{indice}",
            )
        ]
        for indice in range(inicio, fin)
    ]
    navegacion = []
    if page > 0:
        navegacion.append(InlineKeyboardButton("◀ Anterior", callback_data=f"ent::pag::{page - 1}"))
    if page + 1 < total_paginas:
        navegacion.append(
            InlineKeyboardButton("Siguiente ▶", callback_data=f"ent::pag::{page + 1}")
        )
    if navegacion:
        botones.append(navegacion)
    botones.append([InlineKeyboardButton("Volver", callback_data="ent::volver")])
    return InlineKeyboardMarkup(botones)


def _teclado_opciones(opciones) -> InlineKeyboardMarkup:
    botones = [
        [
            InlineKeyboardButton(
                _etiqueta_boton(f"{indice}. {op.relative}"),
                callback_data=f"ent::alt::{indice}",
            )
        ]
        for indice, op in enumerate(opciones)
    ]
    botones.append([InlineKeyboardButton("Buscar otra", callback_data="ent::buscar")])
    botones.append([InlineKeyboardButton("Volver", callback_data="ent::volver")])
    return InlineKeyboardMarkup(botones)


def _texto_ejercicios(assignments: list[ExerciseImageAssignment], page: int = 0) -> str:
    total_paginas = _total_paginas(len(assignments))
    page = max(0, min(page, total_paginas - 1))
    inicio = page * TAMANO_PAGINA_EJERCICIOS
    fin = min(inicio + TAMANO_PAGINA_EJERCICIOS, len(assignments))
    lineas = [
        f"Elige el ejercicio cuya imagen quieres corregir (página {page + 1}/{total_paginas}):"
    ]
    for indice in range(inicio, fin):
        asignacion = assignments[indice]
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
            etiqueta = opcion.relative
            if opcion.group and not etiqueta.casefold().startswith(f"{opcion.group}__".casefold()):
                etiqueta = f"{opcion.group}/{etiqueta}"
            lineas.append(f"{indice}. {etiqueta}")
    else:
        lineas.append("No encontré alternativas con esa búsqueda.")
    lineas.extend(
        [
            "",
            "Escribe un nombre, grupo o palabra clave para buscar, o elige una opción.",
        ]
    )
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

    prompt = _extraer_prompt(update, context)

    if not prompt:
        await responder_con_teclado(
            update,
            "Uso: /entreno <descripción del entrenamiento>\n"
            "Ejemplo: /entreno Calentamiento: 10 min bici; Principal: 4x8 sentadilla descanso 90s, "
            "3x10 press banca descanso 60s; Core: 3x30s plancha descanso 30s",
        )
        return ConversationHandler.END

    if len(prompt) > LIMITE_PROMPT:
        await responder_con_teclado(
            update,
            f"El entrenamiento es demasiado largo (máximo {LIMITE_PROMPT} caracteres). "
            "Resúmelo en menos bloques o divide la sesión en varias fichas.",
        )
        return ConversationHandler.END

    _limpiar_sesion(update, context)
    chat_id = _chat_id(update)
    nombre_plantilla, titulo, prompt_cuerpo = extraer_prefijos_prompt(prompt)
    plantilla = None
    prompt_parseo = prompt
    if nombre_plantilla is not None:
        plantillas = cargar_plantillas()
        plantilla = buscar_plantilla(nombre_plantilla, plantillas)
        if plantilla is None:
            disponibles = ", ".join(
                f"{item.nombre} ({', '.join(item.alias)})" if item.alias else item.nombre
                for item in plantillas
            )
            texto = (
                f"No encontré la plantilla «{nombre_plantilla}»."
                f"\nPlantillas disponibles: {disponibles}."
                if disponibles
                else "No hay plantillas disponibles en este momento."
            )
            await responder_con_teclado(update, texto)
            return ConversationHandler.END
        prompt_parseo = prompt_cuerpo

    try:
        if plantilla is None:
            workout = await asyncio.to_thread(parse_workout_prompt, prompt_parseo)
        else:
            workout = await asyncio.to_thread(parse_workout_prompt, prompt_parseo, title=titulo)
            workout.source_prompt = prompt
            workout = aplicar_plantilla(workout, plantilla)
    except Exception:
        logger.exception("Error preparando el entrenamiento de /entreno")
        await responder_con_teclado(
            update,
            "No pude interpretar el entrenamiento. Prueba con un formato como: "
            "'4x8 sentadilla descanso 90s; 3x12 press banca descanso 60s'.",
        )
        return ConversationHandler.END

    total_ejercicios = sum(len(bloque.exercises) for bloque in workout.blocks)
    if len(workout.blocks) > LIMITE_BLOQUES or total_ejercicios > LIMITE_EJERCICIOS:
        await responder_con_teclado(
            update,
            f"El entrenamiento tiene demasiados bloques o ejercicios "
            f"(máximo {LIMITE_BLOQUES} bloques y {LIMITE_EJERCICIOS} ejercicios). "
            "Agrupa los ejercicios o divide la sesión en varias fichas.",
        )
        return ConversationHandler.END

    usuario = update.effective_user.id if update.effective_user else None
    try:
        assignments = await asyncio.to_thread(
            resolve_workout_images, workout, usuario=usuario, contexto="entreno"
        )
    except Exception:
        logger.exception("Error resolviendo imágenes del entrenamiento de /entreno")
        await responder_con_teclado(
            update,
            "No pude preparar las imágenes del entrenamiento. Inténtalo de nuevo.",
        )
        return ConversationHandler.END

    sesion: dict[str, Any] = {
        "_version": VERSION_SESION,
        "workout": workout,
        "assignments": assignments,
        "opciones": [],
        "objetivo": None,
        "envio_fallido": False,
        "pagina_ejercicios": 0,
        "enviado": [],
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
        f"{resumen}{aviso_sin_imagen_real(assignments)}\n\n¿Todo correcto?",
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
    enviado: list[str] = sesion.get("enviado", [])
    if not isinstance(enviado, list):
        enviado = []
    sesion["enviado"] = enviado
    paginas: list[bytes] = []
    try:
        paginas = await asyncio.to_thread(
            render_workout_pages,
            workout,
            rutas_confirmadas(assignments),
        )
        chat_id = _chat_id(update)
        # Un TimedOut puede significar que Telegram sí entregó el mensaje aunque no
        # llegara la respuesta; ese envío concreto aún podría duplicarse al reintentar.
        for indice, image_bytes in enumerate(paginas, start=1):
            sufijo = f" (página {indice}/{len(paginas)})" if len(paginas) > 1 else ""
            marca_foto = f"{indice}:foto"
            if marca_foto not in enviado:
                await api_call_with_retry(
                    lambda image=image_bytes, texto=sufijo: context.bot.send_photo(
                        chat_id=chat_id,
                        photo=io.BytesIO(image),
                        caption=f"Ficha visual: {workout.title}{texto}",
                    )
                )
                enviado.append(marca_foto)
            marca_doc = f"{indice}:doc"
            if marca_doc not in enviado:
                await api_call_with_retry(
                    lambda image=image_bytes, texto=sufijo: context.bot.send_document(
                        chat_id=chat_id,
                        document=io.BytesIO(image),
                        filename="ficha.png",
                        caption=f"Ficha sin compresión: {workout.title}{texto}",
                    )
                )
                enviado.append(marca_doc)
    except Exception:
        logger.exception("Error generando/enviando la ficha final de /entreno")
        sesion["envio_fallido"] = True
        total = len(paginas)
        completas = sum(
            1
            for numero in range(1, total + 1)
            if f"{numero}:foto" in enviado and f"{numero}:doc" in enviado
        )
        if completas:
            detalle = f"Enviadas {completas} de {total} páginas. Al reintentar se enviará el resto."
        else:
            detalle = "Puedes reintentar o cancelar."
        await _editar_o_responder(
            update,
            "No pude crear o enviar la ficha tras varios intentos. "
            f"{detalle}\n\n" + formatear_resumen(assignments),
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
            await safe_answer(
                query, "La sesión ya no está activa. Usa /entreno de nuevo.", show_alert=True
            )
        return ConversationHandler.END
    if query:
        await safe_answer(query)
    chat_id = _chat_id(update)
    async with _lock_envio(chat_id):
        sesion = _obtener_sesion(update, context)
        if sesion is None:
            return ConversationHandler.END
        return await _montar_y_enviar(update, context, sesion, query)


async def reintentar_envio(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Reintenta el envío final conservando las correcciones del usuario."""
    if await _rechazar_callback(update, context):
        return ConversationHandler.END
    sesion = _obtener_sesion(update, context)
    query = update.callback_query
    if sesion is None:
        if query:
            await safe_answer(
                query, "La sesión ya no está activa. Usa /entreno de nuevo.", show_alert=True
            )
        return ConversationHandler.END
    sesion["envio_fallido"] = False
    if query:
        await safe_answer(query)
    chat_id = _chat_id(update)
    async with _lock_envio(chat_id):
        sesion = _obtener_sesion(update, context)
        if sesion is None:
            return ConversationHandler.END
        return await _montar_y_enviar(update, context, sesion, query)


async def pedir_corregir(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Muestra los ejercicios del entrenamiento para elegir cuál corregir."""
    if await _rechazar_callback(update, context):
        return ConversationHandler.END
    sesion = _obtener_sesion(update, context)
    query = update.callback_query
    if sesion is None:
        if query:
            await safe_answer(
                query, "La sesión ya no está activa. Usa /entreno de nuevo.", show_alert=True
            )
        return ConversationHandler.END
    await safe_answer(query)
    sesion["pagina_ejercicios"] = 0
    await _editar_o_responder(
        update,
        _texto_ejercicios(sesion["assignments"], 0),
        _teclado_ejercicios(sesion["assignments"], 0),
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
            await safe_answer(
                query, "La sesión ya no está activa. Usa /entreno de nuevo.", show_alert=True
            )
        return ConversationHandler.END

    indice = _indice_de(query.data or "", "ent::ej::")
    if indice is None or not 0 <= indice < len(sesion["assignments"]):
        await safe_answer(query, "Esa opción ya no está disponible.", show_alert=True)
        return ELEGIR_EJERCICIO

    sesion["pagina_ejercicios"] = indice // TAMANO_PAGINA_EJERCICIOS
    asignacion = sesion["assignments"][indice]
    sesion["objetivo"] = asignacion.key
    try:
        opciones = await asyncio.to_thread(buscar_alternativas, asignacion)
    except Exception:
        logger.exception("Error buscando alternativas en caché")
        opciones = []
    sesion["opciones"] = opciones

    await safe_answer(query)
    await _editar_o_responder(
        update,
        _texto_opciones(asignacion, opciones),
        _teclado_opciones(opciones),
        query,
    )
    return BUSCAR_ALTERNATIVAS


async def cambiar_pagina_ejercicios(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Cambia la página del listado de ejercicios sin perder la sesión."""
    if await _rechazar_callback(update, context):
        return ConversationHandler.END
    sesion = _obtener_sesion(update, context)
    query = update.callback_query
    if sesion is None:
        if query:
            await safe_answer(
                query,
                "La sesión ya no está activa. Usa /entreno de nuevo.",
                show_alert=True,
            )
        return ConversationHandler.END

    page = _indice_de(query.data or "", "ent::pag::")
    if page is None:
        await safe_answer(query, "Esa página ya no está disponible.", show_alert=True)
        return ELEGIR_EJERCICIO

    total_paginas = _total_paginas(len(sesion["assignments"]))
    page = max(0, min(page, total_paginas - 1))
    sesion["pagina_ejercicios"] = page
    await safe_answer(query)
    await _editar_o_responder(
        update,
        _texto_ejercicios(sesion["assignments"], page),
        _teclado_ejercicios(sesion["assignments"], page),
        query,
    )
    return ELEGIR_EJERCICIO


async def solicitar_busqueda(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Pide al usuario el texto libre con el que buscar alternativas."""
    if await _rechazar_callback(update, context):
        return ConversationHandler.END
    if _obtener_sesion(update, context) is None:
        await safe_answer(
            update.callback_query,
            "La sesión ya no está activa. Usa /entreno de nuevo.",
            show_alert=True,
        )
        return ConversationHandler.END
    await safe_answer(
        update.callback_query,
        f"Escribe el texto a buscar en la caché (máximo {LIMITE_BUSQUEDA} caracteres).",
    )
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
    if texto == "🤖 Generar entrenamiento":
        await responder_con_teclado(
            update,
            "Uso: /entreno <descripción del entrenamiento>\n"
            "Ejemplo: /entreno Calentamiento: 10 min bici; Principal: 4x8 sentadilla",
        )
        return BUSCAR_ALTERNATIVAS
    if texto == "❓ Ayuda":
        from src.handlers.start import cmd_help

        await cmd_help(update, context)
        return BUSCAR_ALTERNATIVAS
    if not texto:
        await responder_con_teclado(update, "No recibí texto de búsqueda. Inténtalo de nuevo.")
        return BUSCAR_ALTERNATIVAS
    if len(texto) > LIMITE_BUSQUEDA:
        await responder_con_teclado(
            update,
            f"La búsqueda es demasiado larga (máximo {LIMITE_BUSQUEDA} caracteres). "
            "Escribe solo el nombre o el grupo del ejercicio.",
        )
        return BUSCAR_ALTERNATIVAS

    asignacion = _asignacion_objetivo(sesion)
    if asignacion is None:
        page = sesion.get("pagina_ejercicios", 0)
        await responder_con_teclado(
            update,
            _texto_ejercicios(sesion["assignments"], page),
            reply_markup=_teclado_ejercicios(sesion["assignments"], page),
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
            await safe_answer(
                query, "La sesión ya no está activa. Usa /entreno de nuevo.", show_alert=True
            )
        return ConversationHandler.END

    indice = _indice_de(query.data or "", "ent::alt::")
    opciones = sesion.get("opciones") or []
    objetivo = sesion.get("objetivo")
    if indice is None or indice >= len(opciones) or not objetivo:
        await safe_answer(query, "Esa opción ya no está disponible.", show_alert=True)
        return BUSCAR_ALTERNATIVAS

    try:
        asignaciones = aplicar_reemplazo(sesion["assignments"], objetivo, opciones[indice])
    except ValueError:
        await safe_answer(query, "Esa opción ya no está disponible.", show_alert=True)
        return BUSCAR_ALTERNATIVAS

    sesion["assignments"] = asignaciones
    sesion["opciones"] = []
    sesion["objetivo"] = None
    sesion["envio_fallido"] = False
    sesion["enviado"] = []
    await safe_answer(query)

    try:
        await _enviar_preview(context, _chat_id(update), asignaciones)
    except Exception:
        logger.exception("No se pudo actualizar la previsualización de /entreno")

    await _editar_o_responder(
        update,
        f"Imagen actualizada.\n\n{formatear_resumen(asignaciones)}"
        f"{aviso_sin_imagen_real(asignaciones)}\n\n¿Todo correcto?",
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
            await safe_answer(
                query, "La sesión ya no está activa. Usa /entreno de nuevo.", show_alert=True
            )
        return ConversationHandler.END

    await safe_answer(query)
    if sesion.get("objetivo"):
        sesion["objetivo"] = None
        sesion["opciones"] = []
        page = sesion.get("pagina_ejercicios", 0)
        await _editar_o_responder(
            update,
            _texto_ejercicios(sesion["assignments"], page),
            _teclado_ejercicios(sesion["assignments"], page),
            query,
        )
        return ELEGIR_EJERCICIO

    await _editar_o_responder(
        update,
        f"{formatear_resumen(sesion['assignments'])}"
        f"{aviso_sin_imagen_real(sesion['assignments'])}\n\n¿Todo correcto?",
        _teclado_confirmacion(sesion),
        query,
    )
    return CONFIRMAR


async def cancelar_entreno(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Cancela el flujo y elimina el estado temporal del chat."""
    query = update.callback_query
    if query:
        if not usuario_autorizado(update):
            await safe_answer(query, "Acceso denegado.", show_alert=True)
            return ConversationHandler.END
    elif await rechazar_si_no_autorizado(update):
        return ConversationHandler.END

    _limpiar_sesion(update, context)
    if query:
        await safe_answer(query)
        await _editar_o_responder(update, "Descartado.", None, query)
    else:
        await responder_con_teclado(update, "Descartado.")
    return ConversationHandler.END


async def timeout_entreno(update: Update | None, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Limpia una sesión expirada y avisa al usuario."""
    if update is not None:
        _limpiar_sesion(update, context)
    else:
        context.user_data.pop(_SESIONES, None)

    texto = "La sesión de /entreno caducó. Vuelve a generar el entrenamiento si quieres continuar."
    query = getattr(update, "callback_query", None) if update else None
    if query is not None:
        try:
            await safe_answer(query, "Sesión caducada.", show_alert=True)
        except Exception:
            logger.debug("No se pudo responder al callback de timeout", exc_info=True)
        try:
            await _editar_o_responder(update, texto, None, query)
        except Exception:
            logger.debug("No se pudo editar el mensaje de timeout", exc_info=True)
    else:
        message = getattr(update, "effective_message", None) if update else None
        if message is not None:
            try:
                await api_call_with_retry(lambda: message.reply_text(texto))
            except Exception:
                logger.debug("No se pudo avisar del timeout", exc_info=True)
    return ConversationHandler.END


def construir_conversacion_entreno() -> ConversationHandler:
    """Conversación de confirmación/corrección de imágenes para /entreno."""
    return ConversationHandler(
        entry_points=[CommandHandler("entreno", cmd_entreno, filters=filters.ChatType.PRIVATE)],
        states={
            CONFIRMAR: [
                CallbackQueryHandler(confirmar_entreno, pattern=r"^ent::confirmar$"),
                CallbackQueryHandler(reintentar_envio, pattern=r"^ent::reintentar$"),
                CallbackQueryHandler(pedir_corregir, pattern=r"^ent::corregir$"),
                CallbackQueryHandler(cancelar_entreno, pattern=r"^ent::cancelar$"),
                CallbackQueryHandler(volver, pattern=r"^ent::volver$"),
            ],
            ELEGIR_EJERCICIO: [
                CallbackQueryHandler(cambiar_pagina_ejercicios, pattern=r"^ent::pag::\d+$"),
                CallbackQueryHandler(elegir_ejercicio, pattern=r"^ent::ej::\d+$"),
                CallbackQueryHandler(volver, pattern=r"^ent::volver$"),
                CallbackQueryHandler(cancelar_entreno, pattern=r"^ent::cancelar$"),
            ],
            BUSCAR_ALTERNATIVAS: [
                CallbackQueryHandler(elegir_alternativa, pattern=r"^ent::alt::\d+$"),
                CallbackQueryHandler(solicitar_busqueda, pattern=r"^ent::buscar$"),
                CallbackQueryHandler(volver, pattern=r"^ent::volver$"),
                CallbackQueryHandler(cancelar_entreno, pattern=r"^ent::cancelar$"),
                MessageHandler(
                    filters.TEXT
                    & ~filters.COMMAND
                    & ~filters.Text(["🤖 Generar entrenamiento", "❓ Ayuda"])
                    & filters.ChatType.PRIVATE,
                    recibir_busqueda,
                ),
            ],
            ConversationHandler.TIMEOUT: [TypeHandler(Update, timeout_entreno)],
        },
        fallbacks=[CommandHandler("cancel", cancelar_entreno)],
        per_user=True,
        per_chat=True,
        per_message=False,
        allow_reentry=True,
        name="entreno",
        conversation_timeout=300,
    )
