import asyncio
import json
import logging
import os
import re

from filelock import FileLock

from src import config
from src.utils.file_helpers import normalizar_ruta, mtime_archivo, listar_pdfs

logger = logging.getLogger(__name__)

_lock_instance = None
_indice_cache = {"mtime": 0.0, "datos": []}


def _get_lock() -> FileLock:
    global _lock_instance
    lock_path = config.RUTA_JSON + ".lock"
    if _lock_instance is None or _lock_instance.lock_file != lock_path:
        _lock_instance = FileLock(lock_path, timeout=10)
    return _lock_instance


def _invalidar_cache() -> None:
    _indice_cache["mtime"] = 0.0


def migrar_entrada(item: dict) -> None:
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
    if not os.path.exists(config.RUTA_JSON):
        return []
    try:
        with _get_lock():
            with open(config.RUTA_JSON, "r", encoding="utf-8") as f:
                contenido = f.read().strip()
                if not contenido:
                    return []
                datos = json.loads(contenido)
                if not isinstance(datos, list):
                    return []
                for item in datos:
                    if isinstance(item, dict):
                        migrar_entrada(item)
                        item["archivo"] = normalizar_ruta(item.get("archivo", ""))
                return datos
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("No se pudo leer datos.json: %s. Se usará índice vacío.", exc)
        return []


def _guardar_indice_sync(datos: list) -> None:
    datos_a_guardar = []
    for item in datos:
        if isinstance(item, dict) and "archivo" in item:
            item = dict(item)
            item["archivo"] = os.path.basename(item["archivo"])
        datos_a_guardar.append(item)

    serializado = json.dumps(datos_a_guardar, indent=4, ensure_ascii=False)
    ruta_tmp = config.RUTA_JSON + ".tmp"
    with _get_lock():
        os.makedirs(os.path.dirname(config.RUTA_JSON), exist_ok=True)
        with open(ruta_tmp, "w", encoding="utf-8") as f:
            f.write(serializado)
        os.replace(ruta_tmp, config.RUTA_JSON)


async def cargar_indice() -> list:
    try:
        mtime = await asyncio.to_thread(os.path.getmtime, config.RUTA_JSON)
    except OSError:
        return []
    if mtime != _indice_cache["mtime"]:
        datos = await asyncio.to_thread(_cargar_indice_sync)
        _indice_cache["mtime"] = mtime
        _indice_cache["datos"] = datos
    return [dict(item) for item in _indice_cache["datos"]]


async def guardar_indice(datos: list) -> None:
    _invalidar_cache()
    await asyncio.to_thread(_guardar_indice_sync, datos)


_lock_edicion = asyncio.Lock()


async def editar_etiquetas(archivo: str, nuevas_tags: list) -> bool:
    async with _lock_edicion:
        datos = await cargar_indice()
        if not asignar_tags(datos, archivo, nuevas_tags):
            return False
        await guardar_indice(datos)
        return True


def parsear_nombre_pdf(archivo: str) -> dict | None:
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


def actualizar_json() -> tuple[int, bool]:
    indice_antiguo = _cargar_indice_sync()
    antiguo_por_ruta = {
        item["archivo"]: item
        for item in indice_antiguo
        if isinstance(item, dict) and item.get("archivo")
    }

    pdfs_actuales = listar_pdfs()
    indice_nuevo = []

    for ruta in pdfs_actuales:
        mtime = mtime_archivo(ruta)
        entrada_antigua = antiguo_por_ruta.get(ruta)

        if entrada_antigua and entrada_antigua.get("mtime") == mtime:
            indice_nuevo.append(entrada_antigua)
            continue

        if entrada_antigua:
            entrada_nueva = dict(entrada_antigua)
            entrada_nueva["mtime"] = mtime
        else:
            entrada_nueva = {
                "archivo": ruta,
                "mtime": mtime,
                "tags": [],
                "descripcion": "",
            }

        datos_parseados = parsear_nombre_pdf(os.path.basename(ruta))
        if datos_parseados:
            entrada_nueva["tipo"] = datos_parseados["tipo"]
            entrada_nueva["subtipo"] = datos_parseados["subtipo"]
            entrada_nueva["nombre"] = datos_parseados["nombre"]
        else:
            logger.warning(
                "Archivo '%s' no sigue el patrón tipo_subtipo_descripcion.pdf, se omite.", ruta
            )
            continue

        migrar_entrada(entrada_nueva)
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


def etiqueta_entrenamiento(entrenamiento: dict) -> str:
    tags = entrenamiento.get("tags", [])
    if tags:
        return " ".join(f"#{t}" for t in tags)
    return nombre_entrenamiento(entrenamiento)


def nombre_entrenamiento(entrenamiento: dict) -> str:
    nombre = (entrenamiento.get("nombre") or "").strip()
    if nombre:
        return nombre
    return os.path.splitext(os.path.basename(entrenamiento["archivo"]))[0]


def _sanear_etiquetas(etiquetas: list) -> list:
    return [re.sub(r'[<>\*`_]', '', t).strip()[:50] for t in etiquetas if t.strip()]


def asignar_tags(datos: list, archivo: str, nuevos_tags: list) -> bool:
    nuevos_tags = _sanear_etiquetas(nuevos_tags)
    if not nuevos_tags:
        return False
    for entrenamiento in datos:
        if entrenamiento.get("archivo") == archivo:
            entrenamiento["tags"] = nuevos_tags
            entrenamiento["descripcion"] = " ".join(nuevos_tags)
            return True
    return False


async def anadir_etiquetas(archivo: str, nuevas_tags: list) -> tuple[list, list] | None:
    nuevas_tags = _sanear_etiquetas(nuevas_tags)
    if not nuevas_tags:
        return None
    async with _lock_edicion:
        datos = await cargar_indice()
        for entrenamiento in datos:
            if entrenamiento.get("archivo") == archivo:
                existentes = entrenamiento.get("tags", [])
                anadidas = [t for t in nuevas_tags if t not in existentes]
                resultado = existentes + anadidas
                entrenamiento["tags"] = resultado
                entrenamiento["descripcion"] = " ".join(resultado)
                await guardar_indice(datos)
                return resultado, anadidas
        return None


async def borrar_etiquetas(archivo: str, etiquetas_a_borrar: list) -> list | None:
    async with _lock_edicion:
        datos = await cargar_indice()
        for entrenamiento in datos:
            if entrenamiento.get("archivo") == archivo:
                existentes = entrenamiento.get("tags", [])
                resultado = [t for t in existentes if t not in etiquetas_a_borrar]
                entrenamiento["tags"] = resultado
                entrenamiento["descripcion"] = " ".join(resultado)
                await guardar_indice(datos)
                return resultado
        return None
