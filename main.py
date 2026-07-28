"""
NoLimitsBot - Bot de Telegram para distribuir entrenamientos en PDF
====================================================================

Flujo:
  /buscar     -> botones: Género -> Modalidad -> envía el/los PDF que coincidan
  /actualizar -> reescanea la carpeta de PDFs y regenera datos.json (solo autorizados)

Requisitos (requirements.txt):
  python-telegram-bot==22.*

Variables de entorno recomendadas (evita dejar el token en el código):
  TELEGRAM_BOT_TOKEN=xxxxx:yyyyy
  USUARIOS_AUTORIZADOS=123456789,987654321
"""

import asyncio
import io
import os
import json
import logging
import re

from dotenv import load_dotenv
from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Update,
)

from thefuzz import fuzz

try:
    from telegram import InputFile
except ImportError:  # pragma: no cover - fallback para tests y entornos sin ese tipo
    class InputFile:
        def __init__(self, fileobj, filename=None):
            self.fileobj = fileobj
            self.filename = filename

try:
    from telegram import KeyboardButton, ReplyKeyboardMarkup
except ImportError:  # pragma: no cover - fallback para tests y entornos sin esos tipos
    class KeyboardButton:
        def __init__(self, text: str):
            self.text = text

    class ReplyKeyboardMarkup:
        def __init__(self, keyboard, resize_keyboard=True, one_time_keyboard=False, is_persistent=True):
            self.keyboard = keyboard
            self.resize_keyboard = resize_keyboard
            self.one_time_keyboard = one_time_keyboard
            self.is_persistent = is_persistent
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

try:
    from telegram.ext import MessageHandler, filters
except ImportError:
    MessageHandler = None
    filters = None

# ---------------------------------------------------------------------------
# CONFIGURACIÓN
# ---------------------------------------------------------------------------

# Logging: se configura lo primero para poder usarlo desde el arranque.
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# Carga variables desde .env (si existe) y luego lee el token.
load_dotenv()
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "PON_AQUI_TU_TOKEN")

# IDs de Telegram autorizados a usar el bot.
# Se leen desde .env como listas separadas por comas.
raw_usuarios = os.getenv("USUARIOS_AUTORIZADOS", "")
USUARIOS_AUTORIZADOS = []
for valor in raw_usuarios.split(","):
    valor = valor.strip()
    if not valor:
        continue
    try:
        USUARIOS_AUTORIZADOS.append(int(valor))
    except ValueError:
        logger.warning("ID de usuario inválido ignorado: %s", valor)

raw_admins = os.getenv("USUARIOS_ADMIN", "")
USUARIOS_ADMIN = []
for valor in raw_admins.split(","):
    valor = valor.strip()
    if not valor:
        continue
    try:
        USUARIOS_ADMIN.append(int(valor))
    except ValueError:
        logger.warning("ID de admin inválido ignorado: %s", valor)

# Carpeta donde están los PDFs (montada desde el NAS en el contenedor Docker)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RUTA_CARPETA_PDF = os.path.join(BASE_DIR, "Entrenamientos_PDF")
# Ruta del índice
RUTA_JSON = os.path.join(BASE_DIR, "datos.json")


# ---------------------------------------------------------------------------
# TECLADO PERSISTENTE Y MENÚ DE COMANDOS
# ---------------------------------------------------------------------------

def construir_teclado_principal() -> ReplyKeyboardMarkup:
    botones = [
        [
            KeyboardButton("🔍 Buscar entrenamiento"),
            KeyboardButton("🔤 Cambiar descripción"),
        ]
    ]
    return ReplyKeyboardMarkup(
        botones,
        resize_keyboard=True,
        one_time_keyboard=False,
        is_persistent=True,
    )


async def responder_con_teclado(update: Update, text: str, **kwargs) -> None:
    reply_markup = kwargs.pop("reply_markup", construir_teclado_principal())
    try:
        await update.message.reply_text(text, reply_markup=reply_markup, **kwargs)
    except TypeError as exc:
        if "reply_markup" not in str(exc):
            raise
        await update.message.reply_text(text, **kwargs)


async def configurar_menu_comandos(application: Application) -> None:
    comandos = [
        ("start", "Iniciar el bot y mostrar acciones rápidas"),
        ("buscar", "Buscar entrenamientos por texto o navegar por tipos"),
        ("actualizar", "Actualizar el índice desde la carpeta de PDFs"),
        ("descripcion", "Asignar o editar la descripción de un entrenamiento"),
    ]
    await application.bot.set_my_commands(comandos)


# ---------------------------------------------------------------------------
# UTILIDADES DE AUTENTICACIÓN
# ---------------------------------------------------------------------------

def usuario_autorizado(update: Update) -> bool:
    user = update.effective_user
    if user is None:
        return False
    return user.id in USUARIOS_AUTORIZADOS or user.id in USUARIOS_ADMIN


def usuario_admin(update: Update) -> bool:
    user = update.effective_user
    if user is None:
        return False
    return user.id in USUARIOS_ADMIN


async def rechazar_si_no_autorizado(update: Update) -> bool:
    """Devuelve True si el usuario NO está autorizado (y ya le ha respondido)."""
    if not usuario_autorizado(update):
        if update.effective_message:
            await update.effective_message.reply_text(
                "Acceso denegado. No tienes permisos para usar este bot."
            )
        logger.info(
            "Intento de acceso no autorizado de user_id=%s",
            update.effective_user.id if update.effective_user else "desconocido",
        )
        return True
    return False


async def rechazar_si_no_admin(update: Update) -> bool:
    """Devuelve True si el usuario NO es administrador."""
    if not usuario_admin(update):
        if update.effective_message:
            await update.effective_message.reply_text(
                "Acceso denegado. Solo administradores pueden usar este comando."
            )
        logger.info(
            "Intento de acceso admin no autorizado de user_id=%s",
            update.effective_user.id if update.effective_user else "desconocido",
        )
        return True
    return False


# ---------------------------------------------------------------------------
# ÍNDICE (datos.json)
# ---------------------------------------------------------------------------

def cargar_indice() -> list:
    if not os.path.exists(RUTA_JSON):
        return []
    try:
        with open(RUTA_JSON, "r", encoding="utf-8") as f:
            contenido = f.read().strip()
            if not contenido:
                return []
            datos = json.loads(contenido)
            if not isinstance(datos, list):
                return []

            for item in datos:
                if not isinstance(item, dict):
                    continue
                if "nombre" not in item and "descripcion" in item:
                    item["nombre"] = item.pop("descripcion")
                    item["descripcion"] = ""
                if "descripcion" not in item:
                    item["descripcion"] = ""
                if "nombre" not in item:
                    item["nombre"] = ""

            return datos
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("No se pudo leer datos.json: %s. Se usará índice vacío.", exc)
        return []


def reconstruir_indice() -> list:
    datos = []

    if not os.path.isdir(RUTA_CARPETA_PDF):
        os.makedirs(RUTA_CARPETA_PDF, exist_ok=True)
        logger.info("Se creó la carpeta %s.", RUTA_CARPETA_PDF)

    for archivo in os.listdir(RUTA_CARPETA_PDF):
        if not archivo.lower().endswith(".pdf"):
            continue

        nombre_sin_ext = archivo[:-4]  # quita ".pdf"
        partes = nombre_sin_ext.split("_")

        if len(partes) >= 2:
            tipo = partes[0].lower()
            subtipo = partes[1].lower()
            descripcion = " ".join(partes[2:]).replace("_", " ") if len(partes) > 2 else ""
            datos.append(
                {
                    "archivo": os.path.join(RUTA_CARPETA_PDF, archivo),
                    "tipo": tipo,
                    "subtipo": subtipo,
                    "nombre": descripcion,
                    "descripcion": "",
                }
            )
        else:
            logger.warning(
                "Archivo '%s' no sigue el patrón tipo_subtipo_descripcion.pdf, se omite.",
                archivo,
            )

    return datos


def ordenar_indice(datos: list) -> list:
    return sorted(
        datos,
        key=lambda d: (
            d.get("archivo", ""),
            d.get("tipo", ""),
            d.get("subtipo", ""),
            d.get("nombre", ""),
            d.get("descripcion", ""),
        ),
    )


def guardar_indice(datos: list) -> None:
    with open(RUTA_JSON, "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=4, ensure_ascii=False)


def actualizar_json() -> tuple[int, bool]:
    """
    Reconstruye el índice a partir de los PDFs en Entrenamientos_PDF.
    Devuelve el número de archivos indexados y si hubo cambios respecto al índice previo.
    """
    indice_antiguo = ordenar_indice(cargar_indice())
    indice_nuevo = reconstruir_indice()

    indice_previo_por_archivo = {
        item.get("archivo"): item
        for item in indice_antiguo
        if isinstance(item, dict) and item.get("archivo")
    }

    for item in indice_nuevo:
        if not isinstance(item, dict):
            continue
        item_anterior = indice_previo_por_archivo.get(item.get("archivo"))
        if isinstance(item_anterior, dict):
            item["descripcion"] = item_anterior.get("descripcion", "")

    indice_nuevo = ordenar_indice(indice_nuevo)

    if not indice_nuevo:
        guardar_indice([])
        return 0, False

    if indice_nuevo == indice_antiguo:
        return len(indice_nuevo), False

    guardar_indice(indice_nuevo)
    return len(indice_nuevo), True


# ---------------------------------------------------------------------------
# COMANDO /actualizar
# ---------------------------------------------------------------------------

async def cmd_actualizar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await rechazar_si_no_admin(update):
        return

    total, cambiado = actualizar_json()
    if total == 0:
        await responder_con_teclado(
            update,
            "⚠️ No se detectó ningún archivo PDF válido en la carpeta Entrenamientos_PDF.\n"
            "Sube los entrenamientos con el formato adecuado, vuelve a ejecutar /actualizar y luego usa /buscar.",
        )
        return

    if not cambiado:
        await responder_con_teclado(
            update,
            "⚠️ Se detectaron archivos, pero no se encontró ninguna modificación nueva en el índice.\n"
            "Si has cambiado nombres, subido nuevos archivos o eliminado PDFs, verifica que estén en la carpeta Entrenamientos_PDF "
            "y vuelve a ejecutar /actualizar.",
        )
        return

    await responder_con_teclado(
        update,
        f"✅ Índice actualizado correctamente. {total} entrenamiento(s) indexado(s).",
    )


# ---------------------------------------------------------------------------
# COMANDO /buscar Y NAVEGACIÓN POR BOTONES
# ---------------------------------------------------------------------------

def crear_teclado_paginado(elementos: list, pagina_actual: int, accion: str, elementos_por_pagina: int = 5) -> InlineKeyboardMarkup:
    """
    Crea un teclado Inline paginado.
    'accion' debe ser el prefijo del callback, ej: 'resultado_busqueda::termino'
    """
    inicio = pagina_actual * elementos_por_pagina
    fin = inicio + elementos_por_pagina
    elementos_pagina = elementos[inicio:fin]
    
    botones = []
    # Generar los botones de los elementos de esta página
    for i, elemento in enumerate(elementos_pagina):
        indice_real = inicio + i
        botones.append([InlineKeyboardButton(elemento['etiqueta'], callback_data=f"{accion}::{indice_real}")])
    
    # Añadir botones de navegación si es necesario
    navegacion = []
    if pagina_actual > 0:
        navegacion.append(InlineKeyboardButton("⬅️ Anterior", callback_data=f"pagina::{accion}::{pagina_actual - 1}"))
    if fin < len(elementos):
        navegacion.append(InlineKeyboardButton("Siguiente ➡️", callback_data=f"pagina::{accion}::{pagina_actual + 1}"))
        
    if navegacion:
        botones.append(navegacion)
        
    return InlineKeyboardMarkup(botones)

def _etiqueta_entrenamiento(entrenamiento: dict) -> str:
    nombre = (entrenamiento.get("nombre") or "").strip()
    if nombre:
        return nombre
    return os.path.splitext(os.path.basename(entrenamiento["archivo"]))[0]

def _actualizar_descripcion(datos: list, archivo: str, nueva_descripcion: str) -> bool:
    # 1. Limitar a 500 caracteres
    nueva_descripcion = nueva_descripcion.strip()[:500]
    
    # 2. Eliminar caracteres que puedan interferir con MarkdownV2 o HTML de Telegram
    nueva_descripcion = re.sub(r'[<>\*`_]', '', nueva_descripcion).strip()
    
    if not nueva_descripcion:
        return False

    for entrenamiento in datos:
        if entrenamiento.get("archivo") == archivo:
            entrenamiento["descripcion"] = nueva_descripcion
            return True
    return False


async def _previsualizar_pdf(context: ContextTypes.DEFAULT_TYPE, chat_id: int, ruta: str, caption: str) -> None:
    if not os.path.exists(ruta):
        return

    try:
        import pypdfium2  # type: ignore
    except Exception as exc:
        logger.warning(
            "No se pudo cargar pypdfium2 para previsualizar PDFs: %s",
            exc,
        )
        return

    try:
        pdf = pypdfium2.PdfDocument(ruta)
        page = pdf[0]
        bitmap = page.render(scale=1.5)
        pil_image = bitmap.to_pil()

        buffer = io.BytesIO()
        pil_image.save(buffer, format="PNG")
        buffer.seek(0)
        pdf.close()

        await context.bot.send_photo(
            chat_id=chat_id,
            photo=InputFile(buffer, filename="preview.png"),
            caption=caption,
        )
    except Exception as exc:
        logger.warning("No se pudo generar la previsualización del PDF %s: %s", ruta, exc)


def _coincide_con_busqueda(entrenamiento: dict, termino: str) -> bool:
    texto = " ".join(
        [
            entrenamiento.get("tipo", ""),
            entrenamiento.get("subtipo", ""),
            entrenamiento.get("nombre", ""),
            entrenamiento.get("descripcion", ""),
            os.path.splitext(os.path.basename(entrenamiento["archivo"]))[0],
        ]
    ).lower().replace("_", " ")
    return termino in texto


def _buscar_entrenamientos(datos: list, termino: str, umbral: int = 65) -> list:
    termino = termino.lower().strip()
    resultados = []
    
    for entrenamiento in datos:
        texto = " ".join([
            entrenamiento.get("tipo", ""),
            entrenamiento.get("subtipo", ""),
            entrenamiento.get("nombre", ""),
            entrenamiento.get("descripcion", ""),
        ]).lower()
        
        # token_set_ratio ignora el orden de las palabras ("fuerza piernas" == "piernas fuerza")
        ratio = fuzz.token_set_ratio(termino, texto)
        
        if ratio >= umbral:
            resultados.append(entrenamiento)
            
    # Opcional: ordenar por mayor nivel de coincidencia
    return resultados


async def _enviar_entrenamiento(context: ContextTypes.DEFAULT_TYPE, chat_id: int, entrenamiento: dict) -> None:
    ruta = entrenamiento["archivo"]
    if not os.path.exists(ruta):
        await context.bot.send_message(
            chat_id=chat_id,
            text=f"Aviso: no se encontró el archivo {ruta}",
        )
        return

    caption = (
        entrenamiento.get("descripcion", "")
        or entrenamiento.get("nombre", "")
        or os.path.splitext(os.path.basename(ruta))[0]
    )

    with open(ruta, "rb") as pdf_file:
        await context.bot.send_document(
            chat_id=chat_id,
            document=pdf_file,
            caption=caption,
        )


async def _preguntar_confirmacion_envio(
    context: ContextTypes.DEFAULT_TYPE,
    query,
    entrenamiento: dict,
) -> None:
    ruta = entrenamiento["archivo"]
    if not os.path.exists(ruta):
        await query.edit_message_text(
            f"No se encontró el archivo para {_etiqueta_entrenamiento(entrenamiento)}."
        )
        return

    caption = (
        entrenamiento.get("descripcion", "")
        or entrenamiento.get("nombre", "")
        or os.path.splitext(os.path.basename(ruta))[0]
    )
    
    # 1. Enviar la previsualización del PDF (Imagen) SIEMPRE
    await _previsualizar_pdf(context, query.message.chat_id, ruta, caption)

    user_data = getattr(context, "user_data", None)
    if user_data is None:
        user_data = {}
        setattr(context, "user_data", user_data)
    user_data["entrenamiento_pendiente"] = dict(entrenamiento)

    # 2. Actualizar el mensaje original para confirmar que se mostró la vista previa
    await query.edit_message_text(
        f"Vista previa generada para:\n{_etiqueta_entrenamiento(entrenamiento)}"
    )

    # -----------------------------------------------------------------------
    # OPCIÓN A: ENVÍO DIRECTO DEL PDF
    # Descomenta la siguiente línea si quieres que, tras la imagen, envíe el PDF automáticamente.
    # -----------------------------------------------------------------------
    # await _enviar_entrenamiento(context, query.message.chat_id, entrenamiento)

    # -----------------------------------------------------------------------
    # OPCIÓN B: PREGUNTAR ANTES DE ENVIAR EL PDF (Botones Sí/No)
    # Descomenta el siguiente bloque (y comenta el "edit_message_text" del paso 2) 
    # si prefieres que el usuario confirme si quiere descargar el archivo.
    # -----------------------------------------------------------------------
    # botones = [
    #     [
    #         InlineKeyboardButton("Sí, enviar PDF", callback_data="confirmar_entrenamiento::si"),
    #         InlineKeyboardButton("No", callback_data="confirmar_entrenamiento::no"),
    #     ]
    # ]
    # await query.edit_message_text(
    #     f"¿Quieres descargar el PDF de este entrenamiento?\n{_etiqueta_entrenamiento(entrenamiento)}",
    #     reply_markup=InlineKeyboardMarkup(botones),
    # )


async def cmd_buscar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await rechazar_si_no_autorizado(update):
        return

    datos = cargar_indice()
    if not datos:
        await responder_con_teclado(
            update,
            "El índice está vacío. Pide al administrador que ejecute /actualizar.",
        )
        return

    if context.args:
        termino = " ".join(context.args).lower().replace("_", " ").strip()
        resultados = _buscar_entrenamientos(datos, termino)

        if not resultados:
            await responder_con_teclado(
                update,
                f"No se encontraron entrenamientos para '{termino}'.\n"
                "Prueba con otra palabra clave o usa /buscar sin argumentos para navegar por tipos.",
            )
            return

        # Guardamos los archivos (no el dict completo) para reconstruir después
        context.user_data["busqueda_resultados"] = [ent["archivo"] for ent in resultados]
        context.user_data["busqueda_termino"] = termino

        elementos = [
            {"etiqueta": _etiqueta_entrenamiento(ent), "archivo": ent["archivo"]}
            for ent in resultados
        ]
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


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if not usuario_autorizado(update):
        await query.answer("Acceso denegado.", show_alert=True)
        return

    await query.answer()  # quita el "reloj" de carga en el botón

    data = query.data  # ej: "tipo::carrera" o "subtipo::carrera::series"
    partes = data.split("::")
    accion = partes[0]

    datos = cargar_indice()
    user_data = getattr(context, "user_data", None)
    if user_data is None:
        user_data = {}
        setattr(context, "user_data", user_data)

    if accion == "tipo":
        tipo = partes[1]
        subtipos = sorted({d["subtipo"] for d in datos if d["tipo"] == tipo})

        if not subtipos:
            await query.edit_message_text(
                f"No hay entrenamientos disponibles para '{tipo}'."
            )
            return

        botones = [
            InlineKeyboardButton(
                s.capitalize(), callback_data=f"subtipo::{tipo}::{s}"
            )
            for s in subtipos
        ]
        filas = [botones[i : i + 2] for i in range(0, len(botones), 2)]

        await query.edit_message_text(
            f"Tipo: {tipo.capitalize()}\n¿Qué subtipo buscas?",
            reply_markup=InlineKeyboardMarkup(filas),
        )

    elif accion == "subtipo":
        tipo, subtipo = partes[1], partes[2]
        coincidencias = [
            d for d in datos if d["tipo"] == tipo and d["subtipo"] == subtipo
        ]

        if not coincidencias:
            await query.edit_message_text("No se encontraron archivos.")
            return

        user_data["entrenamiento_lista"] = [ent["archivo"] for ent in coincidencias]

        elementos = [
            {"etiqueta": _etiqueta_entrenamiento(ent), "archivo": ent["archivo"]}
            for ent in coincidencias
        ]
        teclado = crear_teclado_paginado(elementos, 0, "entrenamiento_lista")

        mensaje = (
            f"Se encontraron {len(coincidencias)} entrenamiento(s) para "
            f"{tipo.capitalize()} / {subtipo.capitalize()}.\n"
            "Selecciona el que quieras enviar:"
        )
        await query.edit_message_text(mensaje, reply_markup=teclado)

    elif accion == "entrenamiento_lista":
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

        await _preguntar_confirmacion_envio(context, query, entrenamiento)

    elif accion == "resultado_busqueda":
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

        await _preguntar_confirmacion_envio(context, query, entrenamiento)

    elif accion == "confirmar_entrenamiento":
        if len(partes) < 2:
            await query.edit_message_text("No se pudo confirmar la selección.")
            return
        
        entrenamiento = user_data.get("entrenamiento_pendiente")
        if not isinstance(entrenamiento, dict):
            await query.edit_message_text("No hay ningún entrenamiento pendiente de envío.")
            return
        
        if partes[1].lower() == "si":
            await _enviar_entrenamiento(context, query.message.chat_id, entrenamiento)
            await query.edit_message_text(
                f"Entrenamiento enviado: {_etiqueta_entrenamiento(entrenamiento)}"
            )
        else:
            await query.edit_message_text(
                f"No se enviará el entrenamiento: {_etiqueta_entrenamiento(entrenamiento)}"
            )
        user_data.pop("entrenamiento_pendiente", None)

    elif accion == "pagina":
        if len(partes) < 3:
            await query.edit_message_text("No se pudo cambiar de página.")
            return

        sub_accion = partes[1]
        try:
            nueva_pagina = int(partes[2])
        except ValueError:
            await query.edit_message_text("No se pudo cambiar de página.")
            return

        if sub_accion == "entrenamiento_lista":
            archivos = user_data.get("entrenamiento_lista", [])
            elementos = []
            for archivo in archivos:
                ent = next((d for d in datos if d["archivo"] == archivo), None)
                if ent:
                    elementos.append({"etiqueta": _etiqueta_entrenamiento(ent), "archivo": archivo})
            teclado = crear_teclado_paginado(elementos, nueva_pagina, "entrenamiento_lista")
            await query.edit_message_reply_markup(reply_markup=teclado)

        elif sub_accion == "resultado_busqueda":
            archivos = user_data.get("busqueda_resultados", [])
            elementos = []
            for archivo in archivos:
                ent = next((d for d in datos if d["archivo"] == archivo), None)
                if ent:
                    elementos.append({"etiqueta": _etiqueta_entrenamiento(ent), "archivo": archivo})
            teclado = crear_teclado_paginado(elementos, nueva_pagina, "resultado_busqueda")
            await query.edit_message_reply_markup(reply_markup=teclado)

        else:
            await query.edit_message_text("Página no reconocida.")
        
    elif accion == "descripcion":
        if len(partes) < 2:
            await query.edit_message_text("No se pudo identificar el entrenamiento seleccionado.")
            return

        try:
            indice = int(partes[1])
        except ValueError:
            await query.edit_message_text("No se pudo identificar el entrenamiento seleccionado.")
            return

        descripcion = user_data.get("descripcion_pendiente", "")
        archivos = user_data.get("descripcion_resultados", [])
        if not descripcion or not archivos:
            await query.edit_message_text("No hay una descripción pendiente para asignar.")
            return

        if not 0 <= indice < len(archivos):
            await query.edit_message_text("El entrenamiento seleccionado ya no está disponible.")
            return

        archivo_seleccionado = archivos[indice]
        entrenamiento = next(
            (d for d in datos if d["archivo"] == archivo_seleccionado), None
        )
        if entrenamiento is None:
            await query.edit_message_text("El entrenamiento seleccionado ya no está disponible.")
            return

        if _actualizar_descripcion(datos, entrenamiento["archivo"], descripcion):
            guardar_indice(datos)
            await query.edit_message_text(
                f"Descripción asignada a {_etiqueta_entrenamiento(entrenamiento)}"
            )
        else:
            await query.edit_message_text("No se pudo asignar la descripción.")

        user_data.pop("descripcion_pendiente", None)
        user_data.pop("descripcion_termino", None)
        user_data.pop("descripcion_resultados", None)

    elif accion == "editar_descripcion":
        if len(partes) < 2:
            await query.edit_message_text("No se pudo identificar el entrenamiento seleccionado.")
            return

        try:
            indice = int(partes[1])
        except ValueError:
            await query.edit_message_text("No se pudo identificar el entrenamiento seleccionado.")
            return

        archivos = context.user_data.get("descripcion_resultados", [])
        if not 0 <= indice < len(archivos):
            await query.edit_message_text("El entrenamiento seleccionado ya no está disponible.")
            return

        archivo_seleccionado = archivos[indice]
        entrenamiento = next(
            (d for d in datos if d["archivo"] == archivo_seleccionado), None
        )
        if entrenamiento is None:
            await query.edit_message_text("El entrenamiento seleccionado ya no está disponible.")
            return

        user_data["descripcion_editar_archivo"] = archivo_seleccionado
        await query.edit_message_text(
            f"Envía la nueva descripción para {_etiqueta_entrenamiento(entrenamiento)}."
        )


# ---------------------------------------------------------------------------
# COMANDO /start (opcional, ayuda básica)
# ---------------------------------------------------------------------------

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await rechazar_si_no_autorizado(update):
        return
    await responder_con_teclado(
        update,
        "Bienvenido. Comandos disponibles:\n"
        "/buscar - buscar un entrenamiento por tipo y subtipo\n"
        "/buscar <palabra> - buscar por texto en nombres de PDF\n"
        "/actualizar - regenerar el índice de PDFs (tras subir archivos nuevos) (solo administradores)\n"
        "/descripcion - asignar o editar la descripción de un entrenamiento",
    )


async def cmd_descripcion(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await rechazar_si_no_autorizado(update):
        return

    if not context.args:
        datos = cargar_indice()
        if not datos:
            await responder_con_teclado(
                update,
                "El índice está vacío. Pide al administrador que ejecute /actualizar.",
            )
            return

        botones = []
        for index, entrenamiento in enumerate(datos):
            descripcion_actual = (entrenamiento.get("descripcion") or "").strip()
            if not descripcion_actual:
                descripcion_actual = "(sin descripción)"
            botones.append(
                InlineKeyboardButton(
                    f"{_etiqueta_entrenamiento(entrenamiento)} - {descripcion_actual}",
                    callback_data=f"editar_descripcion::{index}",
                )
            )

        filas = [botones[i : i + 1] for i in range(0, len(botones), 1)]
        context.user_data["descripcion_resultados"] = [ent["archivo"] for ent in datos]

        await update.message.reply_text(
            "Selecciona el PDF cuya descripción quieres editar:",
            reply_markup=InlineKeyboardMarkup(filas),
        )
        return

    termino = context.args[0].lower().strip()
    descripcion = " ".join(context.args[1:]).strip()
    if not descripcion:
        await responder_con_teclado(
            update,
            "Falta la descripción. Ejemplo: /descripcion series 4x400 con recuperación 2 minutos",
        )
        return

    datos = cargar_indice()
    resultados = _buscar_entrenamientos(datos, termino)

    if not resultados:
        await responder_con_teclado(
            update,
            f"No se encontraron entrenamientos para '{termino}'.",
        )
        return

    if len(resultados) == 1:
        entrenamiento = resultados[0]
        if _actualizar_descripcion(datos, entrenamiento["archivo"], descripcion):
            guardar_indice(datos)
            await responder_con_teclado(
                update,
                f"Descripción actualizada para {os.path.basename(entrenamiento['archivo'])}:\n{descripcion}",
            )
        else:
            await responder_con_teclado(update, "No se pudo actualizar la descripción.")
        return

    context.user_data["descripcion_pendiente"] = descripcion
    context.user_data["descripcion_termino"] = termino
    context.user_data["descripcion_resultados"] = [ent["archivo"] for ent in resultados]

    botones = [
        InlineKeyboardButton(
            _etiqueta_entrenamiento(entrenamiento),
            callback_data=f"descripcion::{index}",
        )
        for index, entrenamiento in enumerate(resultados)
    ]
    filas = [botones[i : i + 1] for i in range(0, len(botones), 1)]

    await responder_con_teclado(
        update,
        f"Se encontraron {len(resultados)} entrenamientos para '{termino}'. Selecciona uno para asignarle la descripción:",
        reply_markup=InlineKeyboardMarkup(filas),
    )


async def cmd_text_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await rechazar_si_no_autorizado(update):
        return

    texto = update.message.text.strip()
    if texto == "🔍 Buscar entrenamiento":
        await cmd_buscar(update, context)
        return

    if texto == "🔤 Cambiar descripción":
        await cmd_descripcion(update, context)
        return

    archivo = context.user_data.get("descripcion_editar_archivo")
    if not archivo:
        return

    descripcion = texto
    if not descripcion:
        await responder_con_teclado(
            update,
            "La descripción no puede estar vacía. Envía una descripción válida.",
        )
        return

    datos = cargar_indice()
    entrenamiento = next((d for d in datos if d["archivo"] == archivo), None)
    if entrenamiento is None:
        await update.message.reply_text(
            "El entrenamiento seleccionado ya no está disponible. Vuelve a intentar con /descripcion."
        )
        context.user_data.pop("descripcion_editar_archivo", None)
        return

    if _actualizar_descripcion(datos, archivo, descripcion):
        guardar_indice(datos)
        await responder_con_teclado(
            update,
            f"Descripción actualizada para {_etiqueta_entrenamiento(entrenamiento)}:\n{descripcion}",
        )
    else:
        await responder_con_teclado(update, "No se pudo actualizar la descripción.")

    context.user_data.pop("descripcion_editar_archivo", None)


# ---------------------------------------------------------------------------
# ARRANQUE
# ---------------------------------------------------------------------------

async def arrancar_app() -> None:
    if TOKEN == "PON_AQUI_TU_TOKEN":
        raise RuntimeError(
            "Configura TELEGRAM_BOT_TOKEN como variable de entorno o edita TOKEN en el script."
        )

    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("buscar", cmd_buscar))
    app.add_handler(CommandHandler("actualizar", cmd_actualizar))
    app.add_handler(CommandHandler("descripcion", cmd_descripcion))
    app.add_handler(CallbackQueryHandler(on_callback))

    if MessageHandler is not None and filters is not None:
        app.add_handler(
            MessageHandler(filters.TEXT & ~filters.COMMAND, cmd_text_message)
        )

    await app.initialize()
    await configurar_menu_comandos(app)

    try:
        await app.bot.delete_webhook(drop_pending_updates=True)
    except Exception:
        logger.debug("No se pudo limpiar el webhook previo", exc_info=True)

    logger.info("Bot arrancado. Escuchando actualizaciones...")
    await app.start()
    await app.updater.start_polling(drop_pending_updates=True)

    try:
        await asyncio.Event().wait()
    finally:
        try:
            await app.updater.stop()
        except Exception:
            logger.debug("No se pudo detener el updater limpiamente", exc_info=True)
        await app.stop()
        await app.shutdown()


def main() -> None:
    try:
        asyncio.run(arrancar_app())
    except KeyboardInterrupt:
        logger.info("Bot detenido por el usuario.")
    except Exception:
        logger.exception("Error inesperado al arrancar el bot.")


if __name__ == "__main__":
    main()