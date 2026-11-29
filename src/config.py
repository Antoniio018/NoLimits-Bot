import os
import logging

from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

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
        logging.getLogger(__name__).warning("ID de usuario inválido ignorado: %s", valor)

raw_admins = os.getenv("USUARIOS_ADMIN", "")
USUARIOS_ADMIN = []
for valor in raw_admins.split(","):
    valor = valor.strip()
    if not valor:
        continue
    try:
        USUARIOS_ADMIN.append(int(valor))
    except ValueError:
        logging.getLogger(__name__).warning("ID de admin inválido ignorado: %s", valor)

RUTA_DATA = os.path.join(BASE_DIR, "data")
RUTA_PERSISTENCIA = os.path.join(RUTA_DATA, "bot_data.pickle")
RUTA_LATIDO = os.path.join(RUTA_DATA, "heartbeat")
LOG_DIR = os.path.join(BASE_DIR, "logs")

# Generación de entrenamientos e imágenes de ejercicios.
# IMAGE_PROVIDER_MODE: mock (default, Pillow local), cache_only (solo caché local),
# ai (solo caché; sin integración de API).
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

# Branding del club
CLUB_PALETTE = os.getenv("CLUB_PALETTE", "yellow_accent").strip().lower()
_CLUB_LOGO_RAW = os.getenv("CLUB_LOGO_PATH", "assets/branding/icono.png").strip()
RUTA_LOGO_CLUB = (
    _CLUB_LOGO_RAW
    if os.path.isabs(_CLUB_LOGO_RAW)
    else os.path.join(BASE_DIR, _CLUB_LOGO_RAW)
)

_log_configured = False


def validar_configuracion() -> None:
    """Falla rápido ante una configuración que dejaría el bot inservible."""
    errores: list[str] = []

    if not USUARIOS_AUTORIZADOS and not USUARIOS_ADMIN:
        errores.append("USUARIOS_AUTORIZADOS y USUARIOS_ADMIN están vacíos")
    if IMAGE_PROVIDER_MODE not in MODOS_IMAGEN:
        errores.append(f"IMAGE_PROVIDER_MODE desconocido: {IMAGE_PROVIDER_MODE!r}")
    if not 0 <= IMAGE_FUZZY_MIN_SCORE <= 100:
        errores.append(
            f"IMAGE_FUZZY_MIN_SCORE debe estar entre 0 y 100: {IMAGE_FUZZY_MIN_SCORE}"
        )

    from src.club_palette import PALETTES

    if CLUB_PALETTE not in PALETTES:
        errores.append(f"CLUB_PALETTE desconocida: {CLUB_PALETTE!r}")

    if errores:
        raise RuntimeError("Configuración inválida: " + "; ".join(errores))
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
        logging.getLogger(__name__).warning(
            "IMAGE_PROVIDER_MODE=ai sirve solo imágenes en caché: no hay API integrada. "
            "Variables pendientes: %s",
            ", ".join(faltan) if faltan else "ninguna; falta la integración",
        )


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
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if os.path.isdir(LOG_DIR):
        try:
            handlers.insert(
                0,
                logging.FileHandler(os.path.join(LOG_DIR, "bot.log"), encoding="utf-8"),
            )
        except OSError:
            logging.getLogger(__name__).warning(
                "No se pudo abrir el archivo de log en %s", LOG_DIR, exc_info=True
            )
    logging.basicConfig(
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        level=logging.INFO,
        handlers=handlers,
    )
    _log_configured = True
