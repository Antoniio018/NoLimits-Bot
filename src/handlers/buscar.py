import logging
import os

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Update,
)
from telegram.ext import ContextTypes

from src.services.indexer import cargar_indice, etiqueta_entrenamiento
from src.services.preview import previsualizar_pdf
from src.services.searcher import buscar_entrenamientos
from src.utils.auth import rechazar_si_no_autorizado
from src.utils.telegram import (
    api_call_with_retry,
    crear_teclado_paginado,
    enviar_entrenamiento,
    responder_con_teclado,
)

logger = logging.getLogger(__name__)


async def _preguntar_confirmacion_envio(
    context: ContextTypes.DEFAULT_TYPE,
    query,
    entrenamiento: dict,
) -> None:
    ruta = entrenamiento["archivo"]
    if not os.path.exists(ruta):
        await query.edit_message_text(
            f"No se encontró el archivo para {etiqueta_entrenamiento(entrenamiento)}."
        )
        return

    tags = entrenamiento.get("tags", [])
    if tags:
        caption = ", ".join(tags)
    else:
        caption = (
            entrenamiento.get("nombre", "")
            or os.path.splitext(os.path.basename(ruta))[0]
        )

    await query.edit_message_text("⏳ Generando vista previa...")
    preview_ok = await previsualizar_pdf(context, query.message.chat_id, ruta, caption)

    context.user_data["entrenamiento_pendiente"] = dict(entrenamiento)

    botones = [
        [
            InlineKeyboardButton("Sí, enviar PDF", callback_data="confirmar_entrenamiento::si"),
            InlineKeyboardButton("No", callback_data="confirmar_entrenamiento::no"),
        ],
        [InlineKeyboardButton("⬅️ Atrás", callback_data="_back::lista")],
    ]
    texto = (
        f"¿Quieres descargar el PDF de este entrenamiento?\n{etiqueta_entrenamiento(entrenamiento)}"
        + ("" if preview_ok else "\n\n⚠️ No se pudo generar la vista previa, pero puedes descargar el PDF igualmente.")
    )
    await query.edit_message_text(
        texto,
        reply_markup=InlineKeyboardMarkup(botones),
    )


async def cmd_buscar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await rechazar_si_no_autorizado(update):
        return

    try:
        datos = await cargar_indice()
        if not datos:
            await responder_con_teclado(
                update,
                "El índice está vacío. Pide al administrador que ejecute /actualizar.",
            )
            return

        if context.args:
            termino = " ".join(context.args).lower().replace("_", " ").strip()
            resultados = buscar_entrenamientos(datos, termino)

            if not resultados:
                await responder_con_teclado(
                    update,
                    f"No se encontraron entrenamientos para '{termino}'.\n"
                    "Prueba con otra palabra clave o usa /buscar sin argumentos para navegar por tipos.",
                )
                return

            context.user_data["busqueda_resultados"] = [ent["archivo"] for ent in resultados]
            context.user_data["busqueda_termino"] = termino

            elementos = [
                {"etiqueta": etiqueta_entrenamiento(ent), "archivo": ent["archivo"]}
                for ent in resultados
            ]
            context.user_data["elementos_busqueda_resultados"] = elementos
            teclado = crear_teclado_paginado(elementos, 0, "resultado_busqueda")

            await responder_con_teclado(
                update,
                f"Se encontraron {len(resultados)} entrenamiento(s) para '{termino}'.\n"
                "Selecciona el que quieras enviar:",
                reply_markup=teclado,
            )
            return

        tipos = sorted({d["tipo"] for d in datos})
        botones = [
            InlineKeyboardButton(t.capitalize(), callback_data=f"tipo::{t}")
            for t in tipos
        ]
        filas = [botones[i : i + 2] for i in range(0, len(botones), 2)]

        await responder_con_teclado(
            update,
            "¿Qué tipo de entrenamiento buscas?\n"
            "También puedes usar /buscar <palabra> para buscar por texto.",
            reply_markup=InlineKeyboardMarkup(filas),
        )
    except Exception:
        logger.exception("Error en comando /buscar")
        await responder_con_teclado(
            update,
            "Ocurrió un error inesperado. Por favor, intenta de nuevo.",
        )


# ---------------------------------------------------------------------------
# Callbacks de navegación
# ---------------------------------------------------------------------------

async def callback_tipo(query, datos, partes, user_data, context):
    tipo = partes[1]
    subtipos = sorted({d["subtipo"] for d in datos if d["tipo"] == tipo})
    if not subtipos:
        await query.edit_message_text(f"No hay entrenamientos disponibles para '{tipo}'.")
        return
    user_data["nav_tipo"] = tipo
    user_data["subtipos_pendientes"] = subtipos
    botones = [
        InlineKeyboardButton(s.capitalize(), callback_data=f"subtipo::{i}")
        for i, s in enumerate(subtipos)
    ]
    filas = [botones[i : i + 2] for i in range(0, len(botones), 2)]
    filas.append([InlineKeyboardButton("⬅️ Atrás", callback_data="_back::tipo")])
    await query.edit_message_text(
        f"Tipo: {tipo.capitalize()}\n¿Qué subtipo buscas?",
        reply_markup=InlineKeyboardMarkup(filas),
    )


async def callback_subtipo(query, datos, partes, user_data, context):
    if len(partes) < 2:
        await query.edit_message_text("No se pudo identificar el subtipo seleccionado.")
        return
    try:
        indice = int(partes[1])
    except ValueError:
        await query.edit_message_text("No se pudo identificar el subtipo seleccionado.")
        return
    tipo = user_data.get("nav_tipo", "")
    subtipos = user_data.get("subtipos_pendientes", [])
    if not tipo or not 0 <= indice < len(subtipos):
        await query.edit_message_text(
            "La selección ya no está disponible. Vuelve a usar /buscar."
        )
        return
    subtipo = subtipos[indice]
    coincidencias = [d for d in datos if d["tipo"] == tipo and d["subtipo"] == subtipo]
    if not coincidencias:
        await query.edit_message_text("No se encontraron archivos.")
        return
    user_data["entrenamiento_lista"] = [ent["archivo"] for ent in coincidencias]
    user_data["nav_tipo"] = tipo
    user_data["nav_subtipo"] = subtipo
    elementos = [
        {"etiqueta": etiqueta_entrenamiento(ent), "archivo": ent["archivo"]}
        for ent in coincidencias
    ]
    user_data["elementos_entrenamiento_lista"] = elementos
    teclado = crear_teclado_paginado(elementos, 0, "entrenamiento_lista")
    filas = list(teclado.inline_keyboard)
    filas.append([InlineKeyboardButton("⬅️ Atrás", callback_data="_back::subtipo")])
    teclado = InlineKeyboardMarkup(filas)
    mensaje = (
        f"Se encontraron {len(coincidencias)} entrenamiento(s) para "
        f"{tipo.capitalize()} / {subtipo.capitalize()}.\n"
        "Selecciona el que quieras enviar:"
    )
    await query.edit_message_text(mensaje, reply_markup=teclado)


async def callback_lista_entrenamiento(query, datos, partes, user_data, context):
    if len(partes) < 2:
        await query.edit_message_text("No se pudo identificar el entrenamiento seleccionado.")
        return
    try:
        indice = int(partes[1])
    except ValueError:
        await query.edit_message_text("No se pudo identificar el entrenamiento seleccionado.")
        return
    archivos = user_data.get("entrenamiento_lista", [])
    if not 0 <= indice < len(archivos):
        await query.edit_message_text("El entrenamiento seleccionado ya no está disponible.")
        return
    entrenamiento = next((d for d in datos if d["archivo"] == archivos[indice]), None)
    if entrenamiento is None:
        await query.edit_message_text("El entrenamiento seleccionado ya no está disponible.")
        return
    user_data["nav_sub_accion"] = "entrenamiento_lista"
    await _preguntar_confirmacion_envio(context, query, entrenamiento)


async def callback_resultado_busqueda(query, datos, partes, user_data, context):
    if len(partes) < 2:
        await query.edit_message_text("No se pudo identificar el entrenamiento seleccionado.")
        return
    try:
        indice = int(partes[1])
    except ValueError:
        await query.edit_message_text("No se pudo identificar el entrenamiento seleccionado.")
        return
    archivos = user_data.get("busqueda_resultados", [])
    if not 0 <= indice < len(archivos):
        await query.edit_message_text("El entrenamiento seleccionado ya no está disponible.")
        return
    entrenamiento = next((d for d in datos if d["archivo"] == archivos[indice]), None)
    if entrenamiento is None:
        await query.edit_message_text("El entrenamiento seleccionado ya no está disponible.")
        return
    user_data["nav_sub_accion"] = "resultado_busqueda"
    await _preguntar_confirmacion_envio(context, query, entrenamiento)


async def callback_confirmar(query, datos, partes, user_data, context):
    if len(partes) < 2:
        await query.edit_message_text("No se pudo confirmar la selección.")
        return
    entrenamiento = user_data.get("entrenamiento_pendiente")
    if not isinstance(entrenamiento, dict):
        await query.edit_message_text("No hay ningún entrenamiento pendiente de envío.")
        return
    if partes[1].lower() == "si":
        await enviar_entrenamiento(context, query.message.chat_id, entrenamiento)
        await query.edit_message_text(
            f"Entrenamiento enviado: {etiqueta_entrenamiento(entrenamiento)}"
        )
    else:
        await query.edit_message_text(
            f"No se enviará el entrenamiento: {etiqueta_entrenamiento(entrenamiento)}"
        )
    user_data.pop("entrenamiento_pendiente", None)


async def callback_pagina(query, datos, partes, user_data, context):
    if len(partes) < 3:
        await query.edit_message_text("No se pudo cambiar de página.")
        return
    sub_accion = partes[1]
    try:
        nueva_pagina = int(partes[2])
    except ValueError:
        await query.edit_message_text("No se pudo cambiar de página.")
        return
    key = f"elementos_{sub_accion}"
    elementos = user_data.get(key, [])
    teclado = crear_teclado_paginado(elementos, nueva_pagina, sub_accion)
    await query.edit_message_reply_markup(reply_markup=teclado)


async def callback_back(query, datos, partes, user_data, context):
    if len(partes) < 2:
        await query.edit_message_text("No se pudo retroceder.")
        return
    target = partes[1]
    if target == "tipo":
        tipos = sorted({d["tipo"] for d in datos})
        botones = [
            InlineKeyboardButton(t.capitalize(), callback_data=f"tipo::{t}")
            for t in tipos
        ]
        filas = [botones[i : i + 2] for i in range(0, len(botones), 2)]
        await query.edit_message_text(
            "¿Qué tipo de entrenamiento buscas?\n"
            "También puedes usar /buscar <palabra> para buscar por texto.",
            reply_markup=InlineKeyboardMarkup(filas),
        )
    elif target == "subtipo":
        tipo = user_data.get("nav_tipo")
        if not tipo:
            await query.edit_message_text("No se pudo determinar el tipo anterior.")
            return
        subtipos = sorted({d["subtipo"] for d in datos if d["tipo"] == tipo})
        if not subtipos:
            await query.edit_message_text(f"No hay entrenamientos disponibles para '{tipo}'.")
            return
        user_data["subtipos_pendientes"] = subtipos
        botones = [
            InlineKeyboardButton(s.capitalize(), callback_data=f"subtipo::{i}")
            for i, s in enumerate(subtipos)
        ]
        filas = [botones[i : i + 2] for i in range(0, len(botones), 2)]
        filas.append([InlineKeyboardButton("⬅️ Atrás", callback_data="_back::tipo")])
        await query.edit_message_text(
            f"Tipo: {tipo.capitalize()}\n¿Qué subtipo buscas?",
            reply_markup=InlineKeyboardMarkup(filas),
        )
    elif target == "lista":
        sub_accion = user_data.get("nav_sub_accion", "entrenamiento_lista")
        key = f"elementos_{sub_accion}"
        elementos = user_data.get(key, [])
        if not elementos:
            await query.edit_message_text("No hay resultados para mostrar.")
            return
        teclado = crear_teclado_paginado(elementos, 0, sub_accion)
        await query.edit_message_text(
            "Selecciona el entrenamiento que quieras enviar:",
            reply_markup=teclado,
        )
    else:
        await query.edit_message_text("Acción de retroceso no reconocida.")
