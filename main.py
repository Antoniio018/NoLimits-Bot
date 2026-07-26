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

import os
import json
import logging

from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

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
# Se leen desde .env como una lista separada por comas.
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

# Carpeta donde están los PDFs (montada desde el NAS en el contenedor Docker)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RUTA_CARPETA_PDF = os.path.join(BASE_DIR, "Entrenamientos_PDF")
# Ruta del índice
RUTA_JSON = os.path.join(BASE_DIR, "datos.json")


# ---------------------------------------------------------------------------
# UTILIDADES DE AUTENTICACIÓN
# ---------------------------------------------------------------------------

def usuario_autorizado(update: Update) -> bool:
    user = update.effective_user
    if user is None:
        return False
    return user.id in USUARIOS_AUTORIZADOS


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


# ---------------------------------------------------------------------------
# ÍNDICE (datos.json)
# ---------------------------------------------------------------------------

def cargar_indice() -> list:
    if not os.path.exists(RUTA_JSON):
        return []
    with open(RUTA_JSON, "r", encoding="utf-8") as f:
        return json.load(f)


def actualizar_json() -> int:
    """
    Escanea RUTA_CARPETA_PDF, reconstruye el índice a partir del nombre de archivo
    (patrón genero_modalidad_nombre.pdf) y sobrescribe datos.json.
    Devuelve el número de archivos indexados.
    """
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
            genero = partes[0].lower()
            modalidad = partes[1].lower()
            datos.append(
                {
                    "archivo": os.path.join(RUTA_CARPETA_PDF, archivo),
                    "genero": genero,
                    "modalidad": modalidad,
                    "descripcion": "Entrenamiento sin métricas de zonas.",
                }
            )
        else:
            logger.warning(
                "Archivo '%s' no sigue el patrón genero_modalidad_nombre.pdf, se omite.",
                archivo,
            )

    with open(RUTA_JSON, "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=4, ensure_ascii=False)

    return len(datos)


# ---------------------------------------------------------------------------
# COMANDO /actualizar
# ---------------------------------------------------------------------------

async def cmd_actualizar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await rechazar_si_no_autorizado(update):
        return

    total = actualizar_json()
    await update.message.reply_text(
        f"Índice actualizado correctamente. {total} entrenamiento(s) indexado(s)."
    )


# ---------------------------------------------------------------------------
# COMANDO /buscar Y NAVEGACIÓN POR BOTONES
# ---------------------------------------------------------------------------

async def cmd_buscar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await rechazar_si_no_autorizado(update):
        return

    datos = cargar_indice()
    if not datos:
        await update.message.reply_text(
            "El índice está vacío. Pide al administrador que ejecute /actualizar."
        )
        return

    generos = sorted({d["genero"] for d in datos})
    botones = [
        InlineKeyboardButton(g.capitalize(), callback_data=f"genero::{g}")
        for g in generos
    ]
    # Filas de 2 botones
    filas = [botones[i : i + 2] for i in range(0, len(botones), 2)]

    await update.message.reply_text(
        "¿Qué género de entrenamiento buscas?",
        reply_markup=InlineKeyboardMarkup(filas),
    )


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if not usuario_autorizado(update):
        await query.answer("Acceso denegado.", show_alert=True)
        return

    await query.answer()  # quita el "reloj" de carga en el botón

    data = query.data  # ej: "genero::mujer" o "modalidad::mujer::hibrido"
    partes = data.split("::")
    accion = partes[0]

    datos = cargar_indice()

    if accion == "genero":
        genero = partes[1]
        modalidades = sorted(
            {d["modalidad"] for d in datos if d["genero"] == genero}
        )

        if not modalidades:
            await query.edit_message_text(
                f"No hay entrenamientos disponibles para '{genero}'."
            )
            return

        botones = [
            InlineKeyboardButton(
                m.capitalize(), callback_data=f"modalidad::{genero}::{m}"
            )
            for m in modalidades
        ]
        filas = [botones[i : i + 2] for i in range(0, len(botones), 2)]

        await query.edit_message_text(
            f"Género: {genero.capitalize()}\n¿Qué modalidad buscas?",
            reply_markup=InlineKeyboardMarkup(filas),
        )

    elif accion == "modalidad":
        genero, modalidad = partes[1], partes[2]
        coincidencias = [
            d
            for d in datos
            if d["genero"] == genero and d["modalidad"] == modalidad
        ]

        if not coincidencias:
            await query.edit_message_text("No se encontraron archivos.")
            return

        await query.edit_message_text(
            f"Encontrado{'s' if len(coincidencias) > 1 else ''} "
            f"{len(coincidencias)} entrenamiento(s). Enviando..."
        )

        for entrenamiento in coincidencias:
            ruta = entrenamiento["archivo"]
            if not os.path.exists(ruta):
                await context.bot.send_message(
                    chat_id=query.message.chat_id,
                    text=f"Aviso: no se encontró el archivo {ruta}",
                )
                continue

            with open(ruta, "rb") as pdf_file:
                await context.bot.send_document(
                    chat_id=query.message.chat_id,
                    document=pdf_file,
                    caption=entrenamiento.get("descripcion", ""),
                )


# ---------------------------------------------------------------------------
# COMANDO /start (opcional, ayuda básica)
# ---------------------------------------------------------------------------

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await rechazar_si_no_autorizado(update):
        return
    await update.message.reply_text(
        "Bienvenido. Comandos disponibles:\n"
        "/buscar - buscar un entrenamiento por género y modalidad\n"
        "/actualizar - regenerar el índice de PDFs (tras subir archivos nuevos)"
    )


# ---------------------------------------------------------------------------
# ARRANQUE
# ---------------------------------------------------------------------------

def main():
    if TOKEN == "PON_AQUI_TU_TOKEN":
        raise RuntimeError(
            "Configura TELEGRAM_BOT_TOKEN como variable de entorno o edita TOKEN en el script."
        )

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("buscar", cmd_buscar))
    app.add_handler(CommandHandler("actualizar", cmd_actualizar))
    app.add_handler(CallbackQueryHandler(on_callback))

    logger.info("Bot arrancado. Escuchando actualizaciones...")
    app.run_polling()


if __name__ == "__main__":
    main()