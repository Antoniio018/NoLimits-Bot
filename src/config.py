import logging
import os
from logging.handlers import RotatingFileHandler

from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

load_dotenv()

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "PON_AQUI_TU_TOKEN")


def _parsear_ids(nombre_variable: str) -> list[int]:
    ids: list[int] = []
    for valor in os.getenv(nombre_variable, "").split(","):
        valor = valor.strip()
        if not valor:
            continue
        try:
            ids.append(int(valor))
        except ValueError:
            logging.getLogger(__name__).warning(
                "ID inválido en %s ignorado: %s", nombre_variable, valor
            )
    return ids


USUARIOS_AUTORIZADOS = _parsear_ids("USUARIOS_AUTORIZADOS")
USUARIOS_ADMIN = _parsear_ids("USUARIOS_ADMIN")
REPLY_ON_UNAUTHORIZED = os.getenv("REPLY_ON_UNAUTHORIZED", "false").strip().lower() in {
    "1",
    "true",
    "yes",
    "si",
    "sí",
    "on",
}

RUTA_DATA = os.path.join(BASE_DIR, "data")
RUTA_EJERCICIOS_SIN_IMAGEN = os.path.join(RUTA_DATA, "ejercicios_sin_imagen.jsonl")
RUTA_LATIDO = os.path.join(RUTA_DATA, "heartbeat")
LIMITE_BLOQUES = 6
LOG_DIR = os.path.join(BASE_DIR, "logs")
SHOW_PROMPT_ON_CARD = os.getenv("SHOW_PROMPT_ON_CARD", "false").strip().lower() in {
    "1",
    "true",
    "yes",
    "si",
    "sí",
    "on",
}

# Generación de entrenamientos e imágenes de ejercicios.
# IMAGE_PROVIDER_MODE: mock (default, Pillow local), cache_only (solo caché local),
# ai (API OpenAI-compatible con caché local).
MODOS_IMAGEN = frozenset({"mock", "cache_only", "ai"})
IMAGE_PROVIDER_MODE = os.getenv("IMAGE_PROVIDER_MODE", "mock").strip().lower()
try:
    IMAGE_FUZZY_MIN_SCORE = float(os.getenv("IMAGE_FUZZY_MIN_SCORE", "85"))
except ValueError:
    IMAGE_FUZZY_MIN_SCORE = 85.0
IMAGE_API_URL = os.getenv("IMAGE_API_URL", "").strip()
IMAGE_API_KEY = os.getenv("IMAGE_API_KEY", "").strip()
IMAGE_MODEL = os.getenv("IMAGE_MODEL", "").strip() or os.getenv("IMAGE_API_MODEL", "").strip()
_EXERCISE_ASSETS_DIR_RAW = os.getenv("EXERCISE_ASSETS_DIR", "data/assets/exercises").strip()
RUTA_EJERCICIOS_ASSETS = (
    _EXERCISE_ASSETS_DIR_RAW
    if os.path.isabs(_EXERCISE_ASSETS_DIR_RAW)
    else os.path.join(BASE_DIR, _EXERCISE_ASSETS_DIR_RAW)
)
_ALIASES_FILE_RAW = os.getenv("IMAGE_ALIASES_FILE", "data/aliases.json").strip()
RUTA_ALIASES_IMAGENES = (
    _ALIASES_FILE_RAW
    if os.path.isabs(_ALIASES_FILE_RAW)
    else os.path.join(BASE_DIR, _ALIASES_FILE_RAW)
)
# TEMPLATES_PATH admite una ruta absoluta o relativa a la raíz del proyecto.
_TEMPLATES_PATH_RAW = os.getenv("TEMPLATES_PATH", "assets/templates.toml").strip()
if not _TEMPLATES_PATH_RAW:
    _TEMPLATES_PATH_RAW = "assets/templates.toml"
TEMPLATES_PATH = (
    _TEMPLATES_PATH_RAW
    if os.path.isabs(_TEMPLATES_PATH_RAW)
    else os.path.join(BASE_DIR, _TEMPLATES_PATH_RAW)
)

# Branding del club
CLUB_PALETTE = os.getenv("CLUB_PALETTE", "yellow_accent").strip().lower()
_CLUB_LOGO_RAW = os.getenv("CLUB_LOGO_PATH", "assets/branding/icono.png").strip()
RUTA_LOGO_CLUB = (
    _CLUB_LOGO_RAW if os.path.isabs(_CLUB_LOGO_RAW) else os.path.join(BASE_DIR, _CLUB_LOGO_RAW)
)
_CLUB_FONT_RAW = os.getenv("CLUB_FONT_PATH", "").strip()
RUTA_FUENTE_CLUB = (
    _CLUB_FONT_RAW
    if os.path.isabs(_CLUB_FONT_RAW)
    else os.path.join(BASE_DIR, _CLUB_FONT_RAW)
    if _CLUB_FONT_RAW
    else ""
)


class _OcultarTokenFilter(logging.Filter):
    def __init__(self, token: str = "") -> None:
        super().__init__()
        self.token = token

    def filter(self, record: logging.LogRecord) -> bool:
        token = self.token
        if not token or token == "PON_AQUI_TU_TOKEN":
            return True
        try:
            mensaje = record.getMessage()
        except Exception:
            return True
        if token not in mensaje:
            return True
        mensaje = mensaje.replace(token, "***")
        record.msg = mensaje
        record.args = ()
        return True


class _OcultarTokenFormatter(logging.Formatter):
    def __init__(self, fmt: str | None = None, datefmt: str | None = None, token: str = "") -> None:
        super().__init__(fmt=fmt, datefmt=datefmt)
        self.token = token

    def format(self, record: logging.LogRecord) -> str:
        texto = super().format(record)
        token = self.token
        if not token or token == "PON_AQUI_TU_TOKEN":
            return texto
        return texto.replace(token, "***")


_log_configured = False


def validar_configuracion() -> None:
    """Falla rápido ante una configuración que dejaría el bot inservible."""
    errores: list[str] = []

    if not USUARIOS_AUTORIZADOS and not USUARIOS_ADMIN:
        errores.append("USUARIOS_AUTORIZADOS y USUARIOS_ADMIN están vacíos")
    if IMAGE_PROVIDER_MODE not in MODOS_IMAGEN:
        errores.append(f"IMAGE_PROVIDER_MODE desconocido: {IMAGE_PROVIDER_MODE!r}")
    if not 0 <= IMAGE_FUZZY_MIN_SCORE <= 100:
        errores.append(f"IMAGE_FUZZY_MIN_SCORE debe estar entre 0 y 100: {IMAGE_FUZZY_MIN_SCORE}")

    from src.club_palette import PALETTES

    if CLUB_PALETTE not in PALETTES:
        errores.append(f"CLUB_PALETTE desconocida: {CLUB_PALETTE!r}")

    if IMAGE_PROVIDER_MODE == "ai":
        faltan = [
            nombre
            for nombre, valor in (
                ("IMAGE_API_URL", IMAGE_API_URL),
                ("IMAGE_API_KEY", IMAGE_API_KEY),
                ("IMAGE_MODEL/IMAGE_API_MODEL", IMAGE_MODEL),
            )
            if not valor
        ]
        if faltan:
            errores.append("IMAGE_PROVIDER_MODE=ai requiere: " + ", ".join(faltan))

    if errores:
        raise RuntimeError("Configuración inválida: " + "; ".join(errores))


def configurar_logging() -> None:
    global _log_configured
    if _log_configured:
        return
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
    except OSError:
        logging.getLogger(__name__).warning(
            "No se pudo crear el directorio de logs %s", LOG_DIR, exc_info=True
        )
    filtro_token = _OcultarTokenFilter(TOKEN)
    formatter_token = _OcultarTokenFormatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s", token=TOKEN
    )
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if os.path.isdir(LOG_DIR):
        try:
            handlers.insert(
                0,
                RotatingFileHandler(
                    os.path.join(LOG_DIR, "bot.log"),
                    encoding="utf-8",
                    maxBytes=5 * 1024 * 1024,
                    backupCount=5,
                ),
            )
        except OSError:
            logging.getLogger(__name__).warning(
                "No se pudo abrir el archivo de log en %s", LOG_DIR, exc_info=True
            )
    for handler in handlers:
        handler.addFilter(filtro_token)
        handler.setFormatter(formatter_token)
    logging.basicConfig(
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        level=logging.INFO,
        handlers=handlers,
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    _log_configured = True
