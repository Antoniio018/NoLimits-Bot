import os
import logging

from src import config

logger = logging.getLogger(__name__)


def normalizar_ruta(archivo: str) -> str:
    if os.path.exists(archivo):
        return archivo
    nombre = os.path.basename(archivo)
    ruta_relativa = os.path.join(config.RUTA_CARPETA_PDF, nombre)
    if os.path.exists(ruta_relativa):
        return ruta_relativa
    return archivo


def mtime_archivo(ruta: str) -> float:
    try:
        return os.path.getmtime(ruta)
    except OSError:
        return 0.0


def listar_pdfs() -> list[str]:
    if not os.path.isdir(config.RUTA_CARPETA_PDF):
        os.makedirs(config.RUTA_CARPETA_PDF, exist_ok=True)
        return []
    resultado = []
    for archivo in os.listdir(config.RUTA_CARPETA_PDF):
        if archivo.lower().endswith(".pdf"):
            resultado.append(os.path.join(config.RUTA_CARPETA_PDF, archivo))
    return resultado
