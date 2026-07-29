"""
NoLimitsBot - Bot de Telegram para distribuir entrenamientos en PDF
====================================================================

Flujo:
  /buscar     -> botones: Tipo -> Subtipo -> envía el/los PDF que coincidan
  /actualizar -> reescanea la carpeta de PDFs diferencialmente (solo administradores)

Variables de entorno:
  TELEGRAM_BOT_TOKEN=xxxxx:yyyyy
  USUARIOS_AUTORIZADOS=123456789,987654321
  USUARIOS_ADMIN=987654321
"""

import asyncio
import hashlib
import io
import os
import json
import logging
import re

from dotenv import load_dotenv
from filelock import FileLock
from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Update,
)

try:
    from telegram.error import RetryAfter, TimedOut
except ImportError:
    class RetryAfter(Exception):
        def __init__(self, retry_after=5):
            self.retry_after = retry_after

    class TimedOut(Exception):
        pass
from thefuzz import fuzz

try:
    from telegram import InputFile
except ImportError:
    class InputFile:
        def __init__(self, fileobj, filename=None):
            self.fileobj = fileobj
            self.filename = filename

try:
    from telegram import KeyboardButton, ReplyKeyboardMarkup
except ImportError:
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

LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
if os.path.isdir(LOG_DIR):
    logging.basicConfig(
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        level=logging.INFO,
        handlers=[
            logging.FileHandler(os.path.join(LOG_DIR, "bot.log"), encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )
else:
    logging.basicConfig(
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        level=logging.INFO,
    )
logger = logging.getLogger(__name__)

load_dotenv()
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "PON_AQUI_TU_TOKEN")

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

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RUTA_CARPETA_PDF = os.path.join(BASE_DIR, "Entrenamientos_PDF")
RUTA_JSON = os.path.join(BASE_DIR, "datos.json")
RUTA_CACHE = os.path.join(BASE_DIR, "cache")

_lock_instance = None

def _get_lock() -> FileLock:
    global _lock_instance
    lock_path = RUTA_JSON + ".lock"
    if _lock_instance is None or _lock_instance.lock_file != lock_path:
        _lock_instance = FileLock(lock_path, timeout=10)
    return _lock_instance


async def _api_call_with_retry(coro_factory, max_retries=3):
    for attempt in range(max_retries):
        try:
            return await coro_factory()
        except RetryAfter as e:
            if attempt == max_retries - 1:
                raise
            logger.warning("Rate limited, esperando %s s (intento %d/%d)", e.retry_after, attempt + 1, max_retries)
            await asyncio.sleep(e.retry_after)
        except TimedOut:
            if attempt == max_retries - 1:
                raise
            logger.warning("Timeout en llamada a Telegram (intento %d/%d)", attempt + 1, max_retries)
            await asyncio.sleep(2 ** attempt)


_indice_cache = {"mtime": 0.0, "datos": []}


def _invalidar_cache() -> None:
    _indice_cache["mtime"] = 0.0


def _normalizar_ruta(archivo: str) -> str:
    if os.path.exists(archivo):
        return archivo
    nombre = os.path.basename(archivo)
    ruta_relativa = os.path.join(RUTA_CARPETA_PDF, nombre)
    if os.path.exists(ruta_relativa):
        return ruta_relativa
    return archivo


# ---------------------------------------------------------------------------
# TECLADO PERSISTENTE Y MENÚ DE COMANDOS
# ---------------------------------------------------------------------------

def construir_teclado_principal() -> ReplyKeyboardMarkup:
    botones = [
        [
            KeyboardButton("🔍 Buscar entrenamiento"),
            KeyboardButton("🏷️ Gestionar etiquetas"),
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
        ("etiquetas", "Gestionar etiquetas de los entrenamientos"),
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
# ÍNDICE (datos.json) — CON LOCK E ÍNDICE INCREMENTAL
# ---------------------------------------------------------------------------

def _migrar_entrada(item: dict) -> None:
    """Asegura que toda entrada tenga los campos modernos (tags, mtime)."""
    if "nombre" not in item and "descripcion" in item:
        item["nombre"] = item.pop("descripcion")
        item["descripcion"] = ""
    if "descripcion" not in item:
        item["descripcion"] = ""
    if "nombre" not in item:
        item["nombre"] = ""
    if "tags" not in item or not isinstance(item["tags"], list):
        desc = (item.get("descripcion") or "").strip()
        if desc:
            item["tags"] = [desc]
        else:
            item["tags"] = []
    if "mtime" not in item:
        item["mtime"] = 0.0
    if item["tags"]:
        item["descripcion"] = " ".join(item["tags"])
    else:
        item["descripcion"] = ""


def _cargar_indice_sync() -> list:
    if not os.path.exists(RUTA_JSON):
        return []
    try:
        with _get_lock():
            with open(RUTA_JSON, "r", encoding="utf-8") as f:
                contenido = f.read().strip()
                if not contenido:
                    return []
                datos = json.loads(contenido)
                if not isinstance(datos, list):
                    return []
                for item in datos:
                    if isinstance(item, dict):
                        _migrar_entrada(item)
                        item["archivo"] = _normalizar_ruta(item.get("archivo", ""))
                return datos
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("No se pudo leer datos.json: %s. Se usará índice vacío.", exc)
        return []


def _guardar_indice_sync(datos: list) -> None:
    with _get_lock():
        with open(RUTA_JSON, "w", encoding="utf-8") as f:
            json.dump(datos, f, indent=4, ensure_ascii=False)


async def cargar_indice() -> list:
    try:
        mtime = await asyncio.to_thread(os.path.getmtime, RUTA_JSON)
    except OSError:
        return []
    if mtime == _indice_cache["mtime"]:
        return _indice_cache["datos"]
    datos = await asyncio.to_thread(_cargar_indice_sync)
    _indice_cache["mtime"] = mtime
    _indice_cache["datos"] = datos
    return datos


async def guardar_indice(datos: list) -> None:
    _invalidar_cache()
    await asyncio.to_thread(_guardar_indice_sync, datos)


def _mtime_archivo(ruta: str) -> float:
    try:
        return os.path.getmtime(ruta)
    except OSError:
        return 0.0


def _parsear_nombre_pdf(archivo: str) -> dict | None:
    nombre_sin_ext = archivo[:-4] if archivo.lower().endswith(".pdf") else archivo
    partes = nombre_sin_ext.split("_")
    if len(partes) >= 2:
        descripcion = " ".join(partes[2:]).replace("_", " ") if len(partes) > 2 else ""
        return {
            "tipo": partes[0].lower(),
            "subtipo": partes[1].lower(),
            "nombre": descripcion,
        }
    return None


def _listar_pdfs() -> list[str]:
    if not os.path.isdir(RUTA_CARPETA_PDF):
        os.makedirs(RUTA_CARPETA_PDF, exist_ok=True)
        return []
    resultado = []
    for archivo in os.listdir(RUTA_CARPETA_PDF):
        if archivo.lower().endswith(".pdf"):
            resultado.append(os.path.join(RUTA_CARPETA_PDF, archivo))
    return resultado


def actualizar_json() -> tuple[int, bool]:
    indice_antiguo = _cargar_indice_sync()
    antiguo_por_ruta = {
        item["archivo"]: item
        for item in indice_antiguo
        if isinstance(item, dict) and item.get("archivo")
    }

    pdfs_actuales = _listar_pdfs()
    rutas_actuales = set(pdfs_actuales)

    indice_nuevo = []

    for ruta in pdfs_actuales:
        mtime = _mtime_archivo(ruta)
        entrada_antigua = antiguo_por_ruta.get(ruta)

        if entrada_antigua and entrada_antigua.get("mtime") == mtime:
            indice_nuevo.append(entrada_antigua)
            continue

        if entrada_antigua:
            entrada_nueva = dict(entrada_antigua)
            entrada_nueva["mtime"] = mtime
        else:
            entrada_nueva = {"archivo": ruta, "mtime": mtime, "tags": [], "descripcion": ""}

        datos_parseados = _parsear_nombre_pdf(os.path.basename(ruta))
        if datos_parseados:
            entrada_nueva["tipo"] = datos_parseados["tipo"]
            entrada_nueva["subtipo"] = datos_parseados["subtipo"]
            entrada_nueva["nombre"] = datos_parseados["nombre"]
        else:
            logger.warning("Archivo '%s' no sigue el patrón tipo_subtipo_descripcion.pdf, se omite.", ruta)
            continue

        _migrar_entrada(entrada_nueva)
        indice_nuevo.append(entrada_nueva)

    indice_nuevo.sort(key=lambda d: (
        d.get("archivo", ""),
        d.get("tipo", ""),
        d.get("subtipo", ""),
        d.get("nombre", ""),
    ))

    if not indice_nuevo:
        _guardar_indice_sync([])
        return 0, False

    if indice_nuevo == indice_antiguo:
        return len(indice_nuevo), False

    _guardar_indice_sync(indice_nuevo)
    return len(indice_nuevo), True


# ---------------------------------------------------------------------------
# COMANDO /actualizar
# ---------------------------------------------------------------------------

async def cmd_actualizar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await rechazar_si_no_admin(update):
        return

    try:
        total, cambiado = await asyncio.to_thread(actualizar_json)
    except Exception:
        logger.exception("Error al actualizar el índice")
        await responder_con_teclado(
            update,
            "Error al actualizar el índice. Revisa los logs del servidor.",
        )
        return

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
            "⚠️ No se detectaron cambios en los archivos.\n"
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
    inicio = pagina_actual * elementos_por_pagina
    fin = inicio + elementos_por_pagina
    elementos_pagina = elementos[inicio:fin]

    botones = []
    for i, elemento in enumerate(elementos_pagina):
        indice_real = inicio + i
        botones.append([InlineKeyboardButton(elemento['etiqueta'], callback_data=f"{accion}::{indice_real}")])

    navegacion = []
    if pagina_actual > 0:
        navegacion.append(InlineKeyboardButton("⬅️ Anterior", callback_data=f"pagina::{accion}::{pagina_actual - 1}"))
    if fin < len(elementos):
        navegacion.append(InlineKeyboardButton("Siguiente ➡️", callback_data=f"pagina::{accion}::{pagina_actual + 1}"))

    if navegacion:
        botones.append(navegacion)

    return InlineKeyboardMarkup(botones)


def _etiqueta_entrenamiento(entrenamiento: dict) -> str:
    tags = entrenamiento.get("tags", [])
    if tags:
        return " ".join(f"#{t}" for t in tags)
    nombre = (entrenamiento.get("nombre") or "").strip()
    if nombre:
        return nombre
    return os.path.splitext(os.path.basename(entrenamiento["archivo"]))[0]


def _asignar_tags(datos: list, archivo: str, nuevos_tags: list) -> bool:
    nuevos_tags = [re.sub(r'[<>\*`_]', '', t).strip()[:50] for t in nuevos_tags if t.strip()]
    if not nuevos_tags:
        return False
    for entrenamiento in datos:
        if entrenamiento.get("archivo") == archivo:
            entrenamiento["tags"] = nuevos_tags
            entrenamiento["descripcion"] = " ".join(nuevos_tags)
            return True
    return False


async def _previsualizar_pdf(context: ContextTypes.DEFAULT_TYPE, chat_id: int, ruta: str, caption: str) -> bool:
    if not os.path.exists(ruta):
        return False

    cache_key = hashlib.md5(ruta.encode()).hexdigest() + ".png"
    cache_path = os.path.join(RUTA_CACHE, cache_key)

    if os.path.exists(cache_path):
        try:
            with open(cache_path, "rb") as f:
                await _api_call_with_retry(
                    lambda: context.bot.send_photo(
                        chat_id=chat_id,
                        photo=InputFile(f, filename="preview.png"),
                        caption=caption,
                    )
                )
            return True
        except Exception as exc:
            logger.warning("No se pudo enviar preview en caché %s: %s", ruta, exc)
            return False

    try:
        import pypdfium2
    except Exception as exc:
        logger.warning("No se pudo cargar pypdfium2 para previsualizar PDFs: %s", exc)
        return False

    try:
        pdf = pypdfium2.PdfDocument(ruta)
        page = pdf[0]
        bitmap = page.render(scale=1.5)
        pil_image = bitmap.to_pil()

        os.makedirs(RUTA_CACHE, exist_ok=True)

        buffer = io.BytesIO()
        pil_image.save(buffer, format="PNG")
        buffer.seek(0)

        with open(cache_path, "wb") as f:
            f.write(buffer.getvalue())

        buffer.seek(0)
        pdf.close()

        await _api_call_with_retry(
            lambda: context.bot.send_photo(
                chat_id=chat_id,
                photo=InputFile(buffer, filename="preview.png"),
                caption=caption,
            )
        )
        return True
    except Exception as exc:
        logger.warning("No se pudo generar o enviar la previsualización del PDF %s: %s", ruta, exc)
        return False


def _buscar_entrenamientos(datos: list, termino: str, umbral: int = 65) -> list:
    termino = termino.lower().strip()
    resultados = []

    for entrenamiento in datos:
        tags_str = " ".join(entrenamiento.get("tags", []))
        texto = " ".join([
            entrenamiento.get("tipo", ""),
            entrenamiento.get("subtipo", ""),
            entrenamiento.get("nombre", ""),
            tags_str,
            entrenamiento.get("descripcion", ""),
        ]).lower()

        ratio = fuzz.token_set_ratio(termino, texto)

        if ratio >= umbral:
            resultados.append(entrenamiento)

    return resultados


async def _enviar_entrenamiento(context: ContextTypes.DEFAULT_TYPE, chat_id: int, entrenamiento: dict) -> None:
    ruta = entrenamiento["archivo"]
    if not os.path.exists(ruta):
        await _api_call_with_retry(
            lambda: context.bot.send_message(
                chat_id=chat_id,
                text=f"Aviso: no se encontró el archivo {ruta}",
            )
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

    await _api_call_with_retry(
        lambda: _send_pdf_with_retry(context, chat_id, ruta, caption)
    )


async def _send_pdf_with_retry(context: ContextTypes.DEFAULT_TYPE, chat_id: int, ruta: str, caption: str) -> None:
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

    tags = entrenamiento.get("tags", [])
    if tags:
        caption = ", ".join(tags)
    else:
        caption = (
            entrenamiento.get("nombre", "")
            or os.path.splitext(os.path.basename(ruta))[0]
        )

    preview_ok = await _previsualizar_pdf(context, query.message.chat_id, ruta, caption)

    context.user_data["entrenamiento_pendiente"] = dict(entrenamiento)

    botones = [
        [
            InlineKeyboardButton("Sí, enviar PDF", callback_data="confirmar_entrenamiento::si"),
            InlineKeyboardButton("No", callback_data="confirmar_entrenamiento::no"),
        ]
    ]
    texto = (
        f"¿Quieres descargar el PDF de este entrenamiento?\n{_etiqueta_entrenamiento(entrenamiento)}"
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
            resultados = _buscar_entrenamientos(datos, termino)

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
    except Exception:
        logger.exception("Error en comando /buscar")
        await responder_con_teclado(
            update,
            "Ocurrió un error inesperado. Por favor, intenta de nuevo.",
        )


# ---------------------------------------------------------------------------
# CALLBACK HANDLER
# ---------------------------------------------------------------------------

async def _callback_tipo(query, datos, partes, user_data=None, context=None):
    tipo = partes[1]
    subtipos = sorted({d["subtipo"] for d in datos if d["tipo"] == tipo})
    if not subtipos:
        await query.edit_message_text(f"No hay entrenamientos disponibles para '{tipo}'.")
        return
    botones = [
        InlineKeyboardButton(s.capitalize(), callback_data=f"subtipo::{tipo}::{s}")
        for s in subtipos
    ]
    filas = [botones[i : i + 2] for i in range(0, len(botones), 2)]
    await query.edit_message_text(
        f"Tipo: {tipo.capitalize()}\n¿Qué subtipo buscas?",
        reply_markup=InlineKeyboardMarkup(filas),
    )


async def _callback_subtipo(query, datos, partes, user_data, context=None):
    tipo, subtipo = partes[1], partes[2]
    coincidencias = [d for d in datos if d["tipo"] == tipo and d["subtipo"] == subtipo]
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


async def _callback_lista_entrenamiento(query, datos, partes, user_data, context):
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


async def _callback_resultado_busqueda(query, datos, partes, user_data, context):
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


async def _callback_confirmar(query, datos, partes, user_data, context):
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


async def _callback_pagina(query, datos, partes, user_data):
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


async def _callback_asignar_etiqueta(query, datos, partes, user_data):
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
    if _asignar_tags(datos, entrenamiento["archivo"], nuevas_tags):
        await guardar_indice(datos)
        await query.edit_message_text(
            f"Etiquetas asignadas a {_etiqueta_entrenamiento(entrenamiento)}"
        )
    else:
        await query.edit_message_text("No se pudieron asignar las etiquetas.")
    user_data.pop("etiqueta_pendiente", None)
    user_data.pop("etiqueta_termino", None)
    user_data.pop("etiqueta_resultados", None)


async def _callback_editar_etiqueta(query, datos, partes, user_data):
    if len(partes) < 2:
        await query.edit_message_text("No se pudo identificar el entrenamiento seleccionado.")
        return
    try:
        indice = int(partes[1])
    except ValueError:
        await query.edit_message_text("No se pudo identificar el entrenamiento seleccionado.")
        return
    archivos = user_data.get("etiqueta_resultados", [])
    if not 0 <= indice < len(archivos):
        await query.edit_message_text("El entrenamiento seleccionado ya no está disponible.")
        return
    archivo_seleccionado = archivos[indice]
    entrenamiento = next((d for d in datos if d["archivo"] == archivo_seleccionado), None)
    if entrenamiento is None:
        await query.edit_message_text("El entrenamiento seleccionado ya no está disponible.")
        return
    user_data["etiqueta_editar_archivo"] = archivo_seleccionado
    tags_actuales = " ".join(entrenamiento.get("tags", []))
    await query.edit_message_text(
        f"Envía las nuevas etiquetas para {_etiqueta_entrenamiento(entrenamiento)}.\n"
        f"Actuales: {tags_actuales or '(ninguna)'}"
    )


_CALLBACK_DISPATCH = {
    "tipo": _callback_tipo,
    "subtipo": _callback_subtipo,
    "entrenamiento_lista": _callback_lista_entrenamiento,
    "resultado_busqueda": _callback_resultado_busqueda,
    "confirmar_entrenamiento": _callback_confirmar,
    "pagina": _callback_pagina,
    "etiqueta": _callback_asignar_etiqueta,
    "editar_etiqueta": _callback_editar_etiqueta,
}


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if not usuario_autorizado(update):
        await query.answer("Acceso denegado.", show_alert=True)
        return

    await query.answer()

    data = query.data
    partes = data.split("::")
    accion = partes[0]

    try:
        datos = await cargar_indice()
        user_data = context.user_data

        handler = _CALLBACK_DISPATCH.get(accion)
        if handler is None:
            await query.edit_message_text("Acción no reconocida.")
            return

        await handler(query, datos, partes, user_data, context)
    except Exception:
        logger.exception("Error en callback %s", data)
        try:
            await query.edit_message_text("Ocurrió un error inesperado. Por favor, intenta de nuevo.")
        except Exception:
            pass


# ---------------------------------------------------------------------------
# COMANDO /start
# ---------------------------------------------------------------------------

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await rechazar_si_no_autorizado(update):
        return
    await responder_con_teclado(
        update,
        "Bienvenido. Comandos disponibles:\n"
        "/buscar - buscar un entrenamiento por tipo y subtipo\n"
        "/buscar <palabra> - buscar por texto en nombres de PDF\n"
        "/actualizar - regenerar el índice de PDFs (solo administradores)\n"
        "/etiquetas - gestionar etiquetas de los entrenamientos",
    )


# ---------------------------------------------------------------------------
# COMANDO /etiquetas (y /descripcion como alias)
# ---------------------------------------------------------------------------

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
                        f"{_etiqueta_entrenamiento(entrenamiento)} - {tags_actuales}",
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
        resultados = _buscar_entrenamientos(datos, termino)

        if not resultados:
            await responder_con_teclado(
                update,
                f"No se encontraron entrenamientos para '{termino}'.",
            )
            return

        if len(resultados) == 1:
            entrenamiento = resultados[0]
            if _asignar_tags(datos, entrenamiento["archivo"], nuevas_tags):
                await guardar_indice(datos)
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
                _etiqueta_entrenamiento(entrenamiento),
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
# MANEJADOR DE MENSAJES DE TEXTO
# ---------------------------------------------------------------------------

async def cmd_text_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await rechazar_si_no_autorizado(update):
        return

    texto = update.message.text.strip()
    if texto == "🔍 Buscar entrenamiento":
        await cmd_buscar(update, context)
        return

    if texto == "🏷️ Gestionar etiquetas":
        await cmd_etiquetas(update, context)
        return

    archivo = context.user_data.get("etiqueta_editar_archivo")
    if not archivo:
        return

    try:
        nuevas_tags = [t.strip() for t in texto.split() if t.strip()]
        if not nuevas_tags:
            await responder_con_teclado(
                update,
                "Las etiquetas no pueden estar vacías. Envía al menos una etiqueta.",
            )
            return

        datos = await cargar_indice()
        entrenamiento = next((d for d in datos if d["archivo"] == archivo), None)
        if entrenamiento is None:
            await update.message.reply_text(
                "El entrenamiento seleccionado ya no está disponible. Vuelve a intentar con /etiquetas."
            )
            context.user_data.pop("etiqueta_editar_archivo", None)
            return

        if _asignar_tags(datos, archivo, nuevas_tags):
            await guardar_indice(datos)
            await responder_con_teclado(
                update,
                f"Etiquetas actualizadas para {_etiqueta_entrenamiento(entrenamiento)}:\n"
                + " ".join(f"#{t}" for t in nuevas_tags),
            )
        else:
            await responder_con_teclado(update, "No se pudieron actualizar las etiquetas.")

        context.user_data.pop("etiqueta_editar_archivo", None)
    except Exception:
        logger.exception("Error al editar etiquetas desde mensaje de texto")
        await responder_con_teclado(
            update,
            "Ocurrió un error al guardar las etiquetas. Por favor, intenta de nuevo.",
        )


# ---------------------------------------------------------------------------
# ARRANQUE
# ---------------------------------------------------------------------------

async def arrancar_app() -> None:
    if TOKEN == "PON_AQUI_TU_TOKEN":
        raise RuntimeError(
            "Configura TELEGRAM_BOT_TOKEN como variable de entorno o edita TOKEN en el script."
        )

    os.makedirs(RUTA_CACHE, exist_ok=True)

    app = Application.builder().token(TOKEN).concurrent_updates(8).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("buscar", cmd_buscar))
    app.add_handler(CommandHandler("actualizar", cmd_actualizar))
    app.add_handler(CommandHandler("etiquetas", cmd_etiquetas))
    app.add_handler(CommandHandler("descripcion", cmd_etiquetas))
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
