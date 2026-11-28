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
RUTA_CARPETA_PDF = os.path.join(BASE_DIR, "Entrenamientos_PDF")
RUTA_JSON = os.path.join(RUTA_DATA, "datos.json")
RUTA_CACHE = os.path.join(RUTA_DATA, "cache")
RUTA_JSON_LEGACY = os.path.join(BASE_DIR, "datos.json")
RUTA_PERSISTENCIA = os.path.join(RUTA_DATA, "bot_data.pickle")
LOG_DIR = os.path.join(BASE_DIR, "logs")

# Generación de entrenamientos e imágenes de ejercicios.
# IMAGE_PROVIDER_MODE: mock (default, Pillow local), ai (futuro), cache_only (solo caché local).
IMAGE_PROVIDER_MODE = os.getenv("IMAGE_PROVIDER_MODE", "mock").strip().lower()
IMAGE_API_URL = os.getenv("IMAGE_API_URL", "").strip()
IMAGE_API_KEY = os.getenv("IMAGE_API_KEY", "").strip()
IMAGE_MODEL = os.getenv("IMAGE_MODEL", "").strip()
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


def configurar_logging() -> None:
    global _log_configured
    if _log_configured:
        return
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
    _log_configured = True
