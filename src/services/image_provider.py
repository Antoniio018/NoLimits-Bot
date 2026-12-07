"""Proveedor desacoplado de imágenes de ejercicios con caché local prioritaria.

Convención de la carpeta plana: ``<grupo>__<ejercicio>.png`` o ``<ejercicio>.png``.
Solo se leen PNG de la raíz; los WebP archivados en ``webp/`` no se cargan.

Flujo:
1. Normaliza el nombre y conserva el separador de grupo ``__``.
2. Busca solo en la raíz de la librería: exacto, sufijo, palabras clave y difuso.
3. Si no hay imagen, delega en el proveedor configurado y guarda un PNG canónico.
4. Usa filelock por ejercicio para evitar carreras y escrituras parciales.
"""

from __future__ import annotations

import base64
import binascii
import io
import json
import logging
import os
import re
import threading
import time
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Protocol

import httpx
from filelock import FileLock
from PIL import Image, ImageDraw, PngImagePlugin
from rapidfuzz import fuzz

from src import config
from src.club_palette import PALETTE, STYLE
from src.utils.fonts import load_font

logger = logging.getLogger(__name__)

_EXTENSIONES = (".png",)
_ARCHIVO_WEBP = "webp"
_MARCA_PLACEHOLDER = "club-placeholder"
_CARPETA_PLACEHOLDERS = ".placeholders"
_CARPETA_TRASH = ".trash"


class ImageProviderError(RuntimeError):
    pass


@dataclass(frozen=True)
class ImageResult:
    path: str
    source: str  # cache | mock | ai
    exercise_name: str
    match: str = "sin imagen"  # exacta | sufijo | alias | aproximada | manual | sin imagen
    confidence: float = 0.0


@dataclass(frozen=True)
class ImageAsset:
    slug: str
    path: str
    relative: str
    group: str
    extension: str
    size: int
    exercise_slug: str = ""


@dataclass(frozen=True)
class ImageMatch:
    asset: ImageAsset
    match: str
    confidence: float


_INDICE_TTL_SEGUNDOS = 30.0
_INDICE: tuple[str, int | float, float, list[ImageAsset]] | None = None
_INDICE_LOCK = threading.Lock()
_REGISTRO_LOCK = threading.Lock()
_MAX_BYTES_REGISTRO = 256 * 1024
_DIRS_PREPARADOS: set[str] = set()
_DIRS_LOCK = threading.Lock()
_ALIAS_TTL_SEGUNDOS = 5.0
_ALIAS_CACHE: tuple[str, int | float | None, dict[str, str], float] | None = None
_ALIAS_LOCK = threading.Lock()
_TOKENS_ALIAS_CACHE: dict[str, frozenset[str]] = {}
_TOKENS_ALIAS_REF: dict[str, str] | None = None
_TOKENS_ALIAS_LOCK = threading.Lock()
_TOKENS_ALIAS_MAX = 20_000

_STOPWORDS = frozenset(
    {
        "de",
        "del",
        "con",
        "a",
        "al",
        "por",
        "para",
        "el",
        "la",
        "los",
        "las",
        "un",
        "una",
        "unos",
        "unas",
        "en",
        "y",
        "o",
    }
)
_SEPARADOR_NOMBRE_COMPUESTO_RE = re.compile(r"\s+(?:y|\+)\s+", re.I)


class ExerciseImageProvider(Protocol):
    mode: str

    def get_image(self, exercise_name: str) -> ImageResult: ...


def normalizar_slug(valor: str) -> str:
    """Sin acentos, en minúsculas y con separadores unificados a ``_``."""
    texto = unicodedata.normalize("NFKD", valor or "")
    texto = "".join(ch for ch in texto if not unicodedata.combining(ch))
    texto = re.sub(r"[^a-z0-9]+", "_", texto.lower())
    return re.sub(r"_+", "_", texto).strip("_") or "ejercicio"


def normalizar_nombre_asset(ejercicio: str, grupo: str | None = None) -> str:
    """Devuelve el stem canónico: ``grupo__ejercicio`` o ``ejercicio``."""
    slug_ejercicio = normalizar_slug(ejercicio)
    slug_grupo = normalizar_slug(grupo) if grupo and grupo.strip() else ""
    return f"{slug_grupo}__{slug_ejercicio}" if slug_grupo else slug_ejercicio


def asset_filename(ejercicio: str, grupo: str | None = None) -> str:
    return f"{normalizar_nombre_asset(ejercicio, grupo)}.png"


def _ensure_dirs() -> str:
    assets_dir = config.RUTA_EJERCICIOS_ASSETS
    if assets_dir in _DIRS_PREPARADOS and os.path.isdir(assets_dir):
        return assets_dir
    with _DIRS_LOCK:
        if assets_dir not in _DIRS_PREPARADOS or not os.path.isdir(assets_dir):
            os.makedirs(assets_dir, exist_ok=True)
            os.makedirs(os.path.join(assets_dir, ".locks"), exist_ok=True)
            _DIRS_PREPARADOS.add(assets_dir)
    return assets_dir


def invalidar_indice_listado() -> None:
    """Fuerza a reconstruir el índice de la caché en la próxima consulta."""
    global _INDICE
    with _INDICE_LOCK:
        _INDICE = None


def _ruta_alias() -> str:
    return getattr(
        config,
        "RUTA_ALIASES_IMAGENES",
        os.path.join(config.RUTA_DATA, "aliases.json"),
    )


def _cargar_alias() -> dict[str, str]:
    """Lee ``aliases.json``; comprueba su mtime como mucho cada ``_ALIAS_TTL_SEGUNDOS``."""
    global _ALIAS_CACHE
    ruta = _ruta_alias()
    ahora = time.monotonic()
    with _ALIAS_LOCK:
        cache = _ALIAS_CACHE
        if cache is not None and cache[0] == ruta and ahora - cache[3] < _ALIAS_TTL_SEGUNDOS:
            return cache[2]

    try:
        firma = os.stat(ruta).st_mtime_ns
    except OSError:
        firma = None

    with _ALIAS_LOCK:
        cache = _ALIAS_CACHE
        if cache is not None and cache[0] == ruta and cache[1] == firma:
            _ALIAS_CACHE = (ruta, firma, cache[2], ahora)
            return cache[2]

        datos = {"polea": "cable"}
        if firma is not None:
            try:
                with open(ruta, "r", encoding="utf-8") as archivo:
                    crudo = json.load(archivo)
            except (OSError, ValueError):
                logger.warning("No se pudo leer el archivo de alias %s", ruta, exc_info=True)
                crudo = {}
            if isinstance(crudo, dict):
                for clave, valor in crudo.items():
                    clave_texto = str(clave or "").strip()
                    valor_texto = str(valor or "").strip()
                    if not clave_texto or not valor_texto:
                        continue
                    clave_slug = normalizar_slug(clave_texto)
                    valor_slug = normalizar_slug(valor_texto)
                    if clave_slug and valor_slug:
                        datos[clave_slug] = valor_slug
        _ALIAS_CACHE = (ruta, firma, datos, ahora)
        return datos


def _lock_for(asset_path: str) -> FileLock:
    assets_dir = _ensure_dirs()
    stem = os.path.splitext(os.path.basename(asset_path))[0]
    lock_name = f"{normalizar_slug(stem).replace('__', '_')}.lock"
    return FileLock(os.path.join(assets_dir, ".locks", lock_name), timeout=30)


def _atomic_save(image: Image.Image, path: str, placeholder: bool = False) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp_path = f"{path}.{os.getpid()}.tmp"
    pnginfo = None
    if placeholder:
        pnginfo = PngImagePlugin.PngInfo()
        pnginfo.add_text(_MARCA_PLACEHOLDER, "1")
    try:
        if pnginfo is None:
            image.save(tmp_path, format="PNG")
        else:
            image.save(tmp_path, format="PNG", pnginfo=pnginfo)
        os.replace(tmp_path, path)
        invalidar_indice_listado()
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                logger.debug("No se pudo borrar el temporal %s", tmp_path, exc_info=True)


def es_placeholder(path: str) -> bool:
    """Indica si un PNG fue generado como placeholder local."""
    try:
        with Image.open(path) as imagen:
            return str(imagen.info.get(_MARCA_PLACEHOLDER, "")).strip() == "1"
    except (OSError, ValueError):
        return False


def archivar_imagen(path: str) -> str:
    """Mueve una imagen existente a una carpeta oculta con marca de tiempo."""
    if not path or not os.path.exists(path):
        raise FileNotFoundError(f"No existe la imagen a archivar: {path}")

    trash_dir = os.path.join(_ensure_dirs(), _CARPETA_TRASH)
    os.makedirs(trash_dir, exist_ok=True)
    nombre = os.path.basename(path)
    base, extension = os.path.splitext(nombre)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    destino = os.path.join(trash_dir, f"{timestamp}_{nombre}")
    intento = 1
    while os.path.exists(destino):
        destino = os.path.join(trash_dir, f"{timestamp}_{intento}_{base}{extension}")
        intento += 1
    os.replace(path, destino)
    invalidar_indice_listado()
    logger.info("Imagen archivada: %s -> %s", path, destino)
    return destino


def _ruta_registro_sin_imagen() -> str:
    return getattr(
        config,
        "RUTA_EJERCICIOS_SIN_IMAGEN",
        os.path.join(config.RUTA_DATA, "ejercicios_sin_imagen.jsonl"),
    )


def registrar_ejercicio_sin_imagen(
    exercise_name: str,
    grupo: str | None = None,
    contexto: str | None = None,
    usuario: object | None = None,
) -> None:
    """Añade un registro JSONL con las ausencias de imagen real."""
    nombre = (exercise_name or "").strip()
    if not nombre:
        return
    registro = {
        "fecha": datetime.now().astimezone().isoformat(timespec="seconds"),
        "ejercicio": nombre,
        "grupo": (grupo or "").strip() or None,
        "contexto": (contexto or "").strip() or None,
        "usuario": str(usuario) if usuario is not None else None,
    }
    ruta = _ruta_registro_sin_imagen()
    try:
        directorio = os.path.dirname(ruta)
        if directorio:
            os.makedirs(directorio, exist_ok=True)
        with _REGISTRO_LOCK:
            with open(ruta, "a", encoding="utf-8") as archivo:
                archivo.write(json.dumps(registro, ensure_ascii=False) + "\n")
            if os.path.getsize(ruta) > _MAX_BYTES_REGISTRO:
                _compactar_registro(ruta)
    except OSError:
        logger.warning("No se pudo registrar la ausencia de imagen %s", nombre, exc_info=True)


def _leer_registros_sin_imagen() -> list[dict]:
    ruta = _ruta_registro_sin_imagen()
    try:
        with open(ruta, "r", encoding="utf-8") as archivo:
            lineas = archivo.readlines()
    except FileNotFoundError:
        return []
    except OSError:
        logger.warning("No se pudo leer %s", ruta, exc_info=True)
        return []

    registros: list[dict] = []
    for linea in lineas:
        linea = linea.strip()
        if not linea:
            continue
        try:
            registro = json.loads(linea)
        except (TypeError, ValueError):
            continue
        if isinstance(registro, dict):
            registros.append(registro)
    return registros


_RESUELTOS = frozenset({"exacta", "alias", "sufijo"})


def _agrupar_registros(registros: list[dict]) -> dict[str, dict]:
    """Agrupa por slug del ejercicio, sumando 'veces' (también de registros compactados)."""
    por_ejercicio: dict[str, dict] = {}
    for registro in registros:
        nombre = str(registro.get("ejercicio") or "").strip()
        if not nombre:
            continue
        try:
            veces = max(1, int(registro.get("veces") or 1))
        except (TypeError, ValueError):
            veces = 1
        clave = normalizar_slug(nombre)
        actual = por_ejercicio.get(clave)
        if actual is None:
            por_ejercicio[clave] = {
                "ejercicio": nombre,
                "grupo": registro.get("grupo"),
                "veces": veces,
                "ultima": registro.get("fecha"),
            }
            continue
        actual["veces"] += veces
        actual["ultima"] = registro.get("fecha") or actual.get("ultima")
        actual["grupo"] = registro.get("grupo") or actual.get("grupo")
    return por_ejercicio


def _ya_tiene_imagen(nombre: str) -> bool:
    """True si el ejercicio ya resuelve a una imagen real con coincidencia fiable."""
    coincidencia = resolver_coincidencia_imagen(nombre)
    return coincidencia is not None and coincidencia.match in _RESUELTOS


def _pendientes_sin_imagen() -> dict[str, dict]:
    agrupados = _agrupar_registros(_leer_registros_sin_imagen())
    return {
        clave: item for clave, item in agrupados.items() if not _ya_tiene_imagen(item["ejercicio"])
    }


def _compactar_registro(ruta: str) -> None:
    """Reescribe el JSONL con una línea por ejercicio pendiente (llamar con el lock)."""
    pendientes = _pendientes_sin_imagen()
    tmp_path = f"{ruta}.{os.getpid()}.tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as archivo:
            for item in pendientes.values():
                archivo.write(
                    json.dumps(
                        {
                            "fecha": item["ultima"],
                            "ejercicio": item["ejercicio"],
                            "grupo": item["grupo"],
                            "contexto": None,
                            "usuario": None,
                            "veces": item["veces"],
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
        os.replace(tmp_path, ruta)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def resumen_ejercicios_sin_imagen(limite: int = 20) -> tuple[int, list[dict]]:
    """Devuelve el total de ejercicios pendientes y los más recientes."""
    pendientes = _pendientes_sin_imagen()
    items = sorted(
        pendientes.values(),
        key=lambda item: (str(item.get("ultima") or ""), item["ejercicio"].lower()),
        reverse=True,
    )
    if limite > 0:
        items = items[:limite]
    return len(pendientes), items


def parse_stem(stem: str) -> tuple[str, str, str]:
    partes = re.split(r"__+", (stem or "").strip().lower(), maxsplit=1)
    if len(partes) == 2:
        grupo = normalizar_slug(partes[0])
        ejercicio = normalizar_slug(partes[1])
    else:
        grupo = ""
        ejercicio = normalizar_slug(partes[0])
    slug = f"{grupo}__{ejercicio}" if grupo else ejercicio
    return slug, grupo, ejercicio


def _firma_directorio(root: str) -> int | float:
    try:
        return os.stat(root).st_mtime_ns
    except OSError:
        return 0


def _escanear_directorio(root: str) -> list[ImageAsset]:
    """Recorre la raíz una sola vez; ignora ``webp/``, ``.locks/`` y subcarpetas."""
    resultados: list[ImageAsset] = []

    with os.scandir(root) as entradas:
        for entrada in entradas:
            try:
                es_archivo = entrada.is_file()
            except OSError:
                continue
            if entrada.name.startswith(".") or entrada.name == _ARCHIVO_WEBP or not es_archivo:
                continue
            stem, extension = os.path.splitext(entrada.name)
            extension = extension.lower()
            if extension not in _EXTENSIONES:
                continue
            slug, grupo_asset, ejercicio_slug = parse_stem(stem)
            try:
                size = entrada.stat().st_size
            except OSError:
                size = 0
            resultados.append(
                ImageAsset(
                    slug=slug,
                    path=entrada.path,
                    relative=entrada.name,
                    group=grupo_asset,
                    extension=extension,
                    size=size,
                    exercise_slug=ejercicio_slug,
                )
            )

    resultados.sort(
        key=lambda a: (
            a.group or "~",
            a.exercise_slug,
            a.relative.lower(),
        )
    )
    return resultados


def listar_imagenes(grupo: str | None = None) -> list[ImageAsset]:
    """Lista solo los PNG de la raíz usando un índice con TTL de 30 segundos."""
    global _INDICE
    root = _ensure_dirs()
    grupo_slug = normalizar_slug(grupo) if grupo and grupo.strip() else ""
    firma = _firma_directorio(root)
    ahora = time.monotonic()

    with _INDICE_LOCK:
        if (
            _INDICE is None
            or _INDICE[0] != root
            or _INDICE[1] != firma
            or ahora - _INDICE[2] > _INDICE_TTL_SEGUNDOS
        ):
            _INDICE = (root, firma, ahora, _escanear_directorio(root))
        imagenes = list(_INDICE[3])

    if grupo_slug:
        return [imagen for imagen in imagenes if imagen.group == grupo_slug]
    return imagenes


def _umbral_fuzzy() -> float:
    try:
        return float(config.IMAGE_FUZZY_MIN_SCORE)
    except (TypeError, ValueError):
        return 85.0


def _dedupe(imagenes: list[ImageAsset]) -> list[ImageAsset]:
    vistos: set[str] = set()
    resultado: list[ImageAsset] = []
    for imagen in imagenes:
        if imagen.path in vistos:
            continue
        vistos.add(imagen.path)
        resultado.append(imagen)
    return resultado


def _extraer_grupo(consulta_slug: str, grupos: set[str]) -> tuple[str, str]:
    tokens = consulta_slug.replace("__", "_").split("_")
    for grupo in sorted((g for g in grupos if g), key=len, reverse=True):
        grupo_tokens = grupo.split("_")
        for inicio in range(len(tokens) - len(grupo_tokens) + 1):
            if tokens[inicio : inicio + len(grupo_tokens)] == grupo_tokens:
                resto = tokens[:inicio] + tokens[inicio + len(grupo_tokens) :]
                return grupo, "_".join(resto).strip("_")
    return "", "_".join(tokens).strip("_")


def _singularizar(token: str) -> str:
    if len(token) > 4 and token.endswith("es"):
        return token[:-2]
    if len(token) > 3 and token.endswith("s"):
        return token[:-1]
    return token


def _tokens(slug: str) -> set[str]:
    return {
        _singularizar(token)
        for token in slug.replace("__", "_").split("_")
        if token and token not in _STOPWORDS
    }


def _tokens_con_alias(slug: str) -> frozenset[str]:
    global _TOKENS_ALIAS_REF
    aliases = _cargar_alias()
    with _TOKENS_ALIAS_LOCK:
        if _TOKENS_ALIAS_REF is not aliases or len(_TOKENS_ALIAS_CACHE) >= _TOKENS_ALIAS_MAX:
            _TOKENS_ALIAS_CACHE.clear()
            _TOKENS_ALIAS_REF = aliases
        cacheado = _TOKENS_ALIAS_CACHE.get(slug)
    if cacheado is not None:
        return cacheado

    resultado: set[str] = set()
    for token in _tokens(slug):
        resultado.update(_tokens(aliases.get(token, token)))
    tokens = frozenset(resultado)
    with _TOKENS_ALIAS_LOCK:
        if _TOKENS_ALIAS_REF is aliases:
            _TOKENS_ALIAS_CACHE[slug] = tokens
    return tokens


def _partes_consulta_compuesta(texto: str) -> list[str]:
    partes = [
        parte.strip() for parte in _SEPARADOR_NOMBRE_COMPUESTO_RE.split(texto) if parte.strip()
    ]
    return partes if len(partes) > 1 else []


def _score_keywords(consulta_slug: str, imagen: ImageAsset, grupo_hint: str = "") -> float:
    """Puntúa cobertura de consulta con una penalización acotada por tokens extra."""
    _, resto = _extraer_grupo(consulta_slug, {grupo_hint} if grupo_hint else set())
    consulta_tokens = _tokens_con_alias(resto)
    candidato_tokens = _tokens_con_alias(imagen.exercise_slug)
    if not consulta_tokens or not candidato_tokens:
        return 0.0
    cobertura = len(consulta_tokens & candidato_tokens) / len(consulta_tokens)
    penalizacion = min(15.0, 2.0 * len(candidato_tokens - consulta_tokens))
    return max(0.0, 100.0 * cobertura - penalizacion)


def _score_fuzzy(consulta_slug: str, imagen: ImageAsset, grupo_hint: str = "") -> float:
    _, resto = _extraer_grupo(consulta_slug, {grupo_hint} if grupo_hint else set())
    consulta_tokens = sorted(_tokens_con_alias(resto))
    candidato_tokens = sorted(_tokens_con_alias(imagen.exercise_slug))
    if not consulta_tokens or not candidato_tokens:
        return 0.0
    consulta = "_".join(consulta_tokens)
    candidato = "_".join(candidato_tokens)
    return max(
        fuzz.ratio(consulta, candidato),
        fuzz.token_sort_ratio(consulta, candidato),
    )


def _puntuar(consulta_slug: str, imagen: ImageAsset, grupo_hint: str) -> float:
    score = max(
        _score_keywords(consulta_slug, imagen, grupo_hint),
        _score_fuzzy(consulta_slug, imagen, grupo_hint),
    )
    if grupo_hint and imagen.group != grupo_hint:
        score -= 10
    return score


def _orden_por_cercania(consulta_slug: str, grupo_hint: str = ""):
    _, resto = _extraer_grupo(consulta_slug, {grupo_hint} if grupo_hint else set())
    consulta_tokens = _tokens_con_alias(resto)

    def clave(item: tuple[float, ImageAsset]):
        score, imagen = item
        candidato_tokens = _tokens_con_alias(imagen.exercise_slug)
        cobertura = (
            len(consulta_tokens & candidato_tokens) / len(consulta_tokens)
            if consulta_tokens
            else 0.0
        )
        sobrantes = len(candidato_tokens - consulta_tokens)
        if grupo_hint:
            preferencia_grupo = 0 if imagen.group == grupo_hint else 1
        else:
            preferencia_grupo = bool(imagen.group)
        return (
            -score,
            -cobertura,
            sobrantes,
            preferencia_grupo,
            imagen.relative.casefold(),
        )

    return clave


def buscar_candidatos_imagen(texto: str, limite: int = 5) -> list[ImageAsset]:
    """Devuelve candidatos existentes ordenados por afinidad difusa."""
    consulta = normalizar_slug(texto)
    imagenes = listar_imagenes()
    if not imagenes or limite <= 0:
        return []

    grupos = {imagen.group for imagen in imagenes if imagen.group}
    grupo_hint, _ = _extraer_grupo(consulta, grupos)
    puntuados = [(_puntuar(consulta, imagen, grupo_hint), imagen) for imagen in imagenes]
    puntuados.sort(key=_orden_por_cercania(consulta, grupo_hint))
    return [imagen for _, imagen in puntuados[:limite]]


def resolver_coincidencia_imagen(
    exercise_name: str, solo_exacto: bool = False
) -> ImageMatch | None:
    """Resuelve una imagen indicando el nivel de confianza de la coincidencia."""
    texto = (exercise_name or "").strip()
    if not texto:
        return None

    consulta_original = normalizar_slug(texto)
    consulta = consulta_original
    es_alias = False
    if not solo_exacto:
        alias = _cargar_alias()
        consulta = alias.get(consulta_original, consulta_original)
        es_alias = consulta != consulta_original

    imagenes = listar_imagenes()
    if not imagenes:
        return None

    grupos = {imagen.group for imagen in imagenes if imagen.group}
    grupo_hint, resto = _extraer_grupo(consulta, grupos)

    exactos = [
        imagen
        for imagen in imagenes
        if imagen.exercise_slug == resto and (not grupo_hint or imagen.group == grupo_hint)
    ]
    exactos += [
        imagen
        for imagen in imagenes
        if imagen.slug.replace("__", "_") == consulta.replace("__", "_")
    ]
    if grupo_hint:
        exactos += [
            imagen for imagen in imagenes if imagen.exercise_slug == resto and not imagen.group
        ]
        preferidos = [imagen for imagen in exactos if imagen.group == grupo_hint]
        if preferidos:
            exactos = preferidos
    else:
        genericos = [imagen for imagen in exactos if not imagen.group]
        if genericos:
            exactos = genericos

    exactos = _dedupe(exactos)
    if exactos:
        return ImageMatch(
            asset=exactos[0],
            match="alias" if es_alias else "exacta",
            confidence=100.0,
        )
    if solo_exacto:
        return None

    sufijos = _dedupe([imagen for imagen in imagenes if imagen.exercise_slug == resto])
    if grupo_hint:
        preferidos = [imagen for imagen in sufijos if imagen.group == grupo_hint]
        if preferidos:
            sufijos = preferidos
    if sufijos:
        logger.info("Imagen por sufijo '%s' -> %s", texto, sufijos[0].relative)
        return ImageMatch(
            asset=sufijos[0],
            match="alias" if es_alias else "sufijo",
            confidence=95.0,
        )

    puntuados = [(_puntuar(consulta, imagen, grupo_hint), imagen) for imagen in imagenes]
    puntuados.sort(key=_orden_por_cercania(consulta, grupo_hint))
    mejor_score, mejor = puntuados[0] if puntuados else (-1.0, None)
    hay_empate = sum(score == mejor_score for score, _ in puntuados) > 1
    if mejor is not None and mejor_score >= _umbral_fuzzy():
        logger.info(
            "Resolución aproximada consulta=%r candidato=%r puntuación=%.1f",
            texto,
            mejor.relative,
            mejor_score,
        )
        return ImageMatch(
            asset=mejor,
            match="aproximada" if hay_empate or not es_alias else "alias",
            confidence=round(float(mejor_score), 1),
        )

    partes_compuestas = _partes_consulta_compuesta(texto)
    coincidencias_parciales: list[ImageMatch] = []
    for parte in partes_compuestas:
        coincidencia = resolver_coincidencia_imagen(parte)
        if coincidencia is not None:
            coincidencias_parciales.append(coincidencia)
    if coincidencias_parciales:
        mejor_parcial = max(coincidencias_parciales, key=lambda match: match.confidence)
        return ImageMatch(
            asset=mejor_parcial.asset,
            match="aproximada",
            confidence=round(
                mejor_parcial.confidence * len(coincidencias_parciales) / len(partes_compuestas),
                1,
            ),
        )
    return None


def resolver_ruta_imagen(exercise_name: str, solo_exacto: bool = False) -> ImageAsset | None:
    coincidencia = resolver_coincidencia_imagen(exercise_name, solo_exacto=solo_exacto)
    return coincidencia.asset if coincidencia is not None else None


def _ruta_para_nuevo_asset(exercise_name: str) -> str:
    consulta = normalizar_slug(exercise_name)
    grupos = {imagen.group for imagen in listar_imagenes() if imagen.group}
    grupo_hint, resto = _extraer_grupo(consulta, grupos)
    return os.path.join(_ensure_dirs(), f"{normalizar_nombre_asset(resto, grupo_hint)}.png")


def _ruta_placeholder(exercise_name: str) -> str:
    ruta_real = _ruta_para_nuevo_asset(exercise_name)
    return os.path.join(_ensure_dirs(), _CARPETA_PLACEHOLDERS, os.path.basename(ruta_real))


def invalidar_cache_imagen(exercise_name: str) -> bool:
    invalidar_indice_listado()
    imagen = resolver_ruta_imagen(exercise_name, solo_exacto=True)
    if imagen is None:
        return False
    with _lock_for(imagen.path):
        if not os.path.exists(imagen.path):
            return False
        archivar_imagen(imagen.path)
        logger.info("Imagen archivada desde la caché: %s", imagen.relative)
        return True


def regenerar_imagen(exercise_name: str) -> ImageResult:
    invalidar_indice_listado()
    imagen = resolver_ruta_imagen(exercise_name, solo_exacto=True)
    if imagen is not None and not es_placeholder(imagen.path):
        raise ImageProviderError(
            f"La imagen existente para '{exercise_name}' no es un placeholder. "
            "Archívala primero en .trash si quieres reemplazarla."
        )

    destino = _ruta_placeholder(exercise_name)

    with _lock_for(destino):
        actual = resolver_ruta_imagen(exercise_name, solo_exacto=True)
        if actual is not None and not es_placeholder(actual.path):
            raise ImageProviderError(
                f"La imagen existente para '{exercise_name}' no es un placeholder. "
                "Archívala primero en .trash si quieres reemplazarla."
            )
        _atomic_save(generate_mock_exercise_image(exercise_name), destino, placeholder=True)
        if (
            actual is not None
            and os.path.abspath(actual.path) != os.path.abspath(destino)
            and es_placeholder(actual.path)
        ):
            try:
                archivar_imagen(actual.path)
            except OSError:
                logger.warning(
                    "No se pudo archivar el placeholder antiguo %s",
                    actual.path,
                    exc_info=True,
                )
    return ImageResult(path=destino, source="mock", exercise_name=exercise_name)


def generate_mock_exercise_image(exercise_name: str) -> Image.Image:
    width, height = STYLE.exercise_image_size
    img = Image.new("RGB", (width, height), PALETTE.background_rgb)
    draw = ImageDraw.Draw(img)

    margin = 24
    draw.rounded_rectangle(
        [margin, margin, width - margin, height - margin],
        radius=STYLE.card_radius,
        outline=PALETTE.border_rgb,
        width=STYLE.border_width,
        fill=PALETTE.surface_rgb,
    )
    draw.rectangle([margin, margin, width - margin, margin + 90], fill=PALETTE.primary_rgb)
    draw.text(
        (margin + 24, margin + 24),
        "EJERCICIO",
        fill=PALETTE.text_on_primary_rgb,
        font=load_font(28),
    )

    display_name = (exercise_name or "Ejercicio").strip()
    body_font = load_font(STYLE.font_heading_size)
    max_width = width - (margin * 2) - 48
    words = display_name.split() or [display_name]
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        bbox = draw.textbbox((0, 0), candidate, font=body_font)
        if bbox[2] - bbox[0] <= max_width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)

    y = margin + 150
    for line in lines[:6]:
        bbox = draw.textbbox((0, 0), line, font=body_font)
        x = (width - (bbox[2] - bbox[0])) // 2
        draw.text((x, y), line, fill=PALETTE.text_primary_rgb, font=body_font)
        y += (bbox[3] - bbox[1]) + 12

    footer = "Mock local / caché NAS"
    footer_font = load_font(STYLE.font_small_size)
    bbox = draw.textbbox((0, 0), footer, font=footer_font)
    draw.text(
        ((width - (bbox[2] - bbox[0])) // 2, height - margin - 48),
        footer,
        fill=PALETTE.text_secondary_rgb,
        font=footer_font,
    )
    return img


class LocalMockImageProvider:
    mode = "mock"

    def get_image(self, exercise_name: str) -> ImageResult:
        imagen = resolver_ruta_imagen(exercise_name)
        if imagen is not None:
            return ImageResult(path=imagen.path, source="cache", exercise_name=exercise_name)

        path = _ruta_placeholder(exercise_name)
        with _lock_for(path):
            imagen = resolver_ruta_imagen(exercise_name)
            if imagen is not None:
                return ImageResult(path=imagen.path, source="cache", exercise_name=exercise_name)
            if not os.path.exists(path) or not es_placeholder(path):
                _atomic_save(
                    generate_mock_exercise_image(exercise_name),
                    path,
                    placeholder=True,
                )
                logger.info("Placeholder mock aislado generado: %s", path)
            return ImageResult(path=path, source="mock", exercise_name=exercise_name)


class CacheOnlyImageProvider:
    mode = "cache_only"

    def get_image(self, exercise_name: str) -> ImageResult:
        imagen = resolver_ruta_imagen(exercise_name)
        if imagen is not None:
            return ImageResult(path=imagen.path, source="cache", exercise_name=exercise_name)
        raise ImageProviderError(
            f"No hay imagen en caché para '{exercise_name}' y IMAGE_PROVIDER_MODE=cache_only."
        )


def _abrir_imagen_generada(data: bytes) -> Image.Image:
    try:
        imagen = Image.open(io.BytesIO(data))
        imagen.load()
        return imagen.convert("RGB")
    except (OSError, ValueError) as exc:
        raise ImageProviderError("La API de imágenes devolvió datos PNG inválidos.") from exc


def _descargar_respuesta_ai(response: httpx.Response) -> Image.Image:
    content_type = response.headers.get("content-type", "").lower()
    if "application/json" not in content_type:
        return _abrir_imagen_generada(response.content)

    try:
        payload = response.json()
    except (json.JSONDecodeError, ValueError) as exc:
        raise ImageProviderError("La API de imágenes devolvió JSON inválido.") from exc

    if not isinstance(payload, dict):
        raise ImageProviderError("La respuesta de la API de imágenes no tiene el formato esperado.")

    data = payload.get("data")
    if not isinstance(data, list) or not data or not isinstance(data[0], dict):
        raise ImageProviderError("La API de imágenes no devolvió ninguna imagen.")

    item = data[0]
    if item.get("b64_json"):
        try:
            bytes_imagen = base64.b64decode(item["b64_json"], validate=True)
        except (ValueError, binascii.Error) as exc:
            raise ImageProviderError("La imagen base64 de la API no es válida.") from exc
        return _abrir_imagen_generada(bytes_imagen)

    url = item.get("url")
    if not isinstance(url, str) or not url.strip():
        raise ImageProviderError("La API no devolvió b64_json ni una URL de imagen.")

    try:
        descarga = httpx.get(url.strip(), timeout=60.0, follow_redirects=True)
        descarga.raise_for_status()
    except httpx.HTTPError as exc:
        raise ImageProviderError("No se pudo descargar la imagen generada por la API.") from exc
    return _abrir_imagen_generada(descarga.content)


class ConfiguredAIImageProvider:
    """Proveedor OpenAI-compatible para APIs de generación de imágenes."""

    mode = "ai"

    def get_image(self, exercise_name: str) -> ImageResult:
        imagen = resolver_ruta_imagen(exercise_name)
        if imagen is not None:
            return ImageResult(path=imagen.path, source="cache", exercise_name=exercise_name)

        if not config.IMAGE_API_URL or not config.IMAGE_API_KEY or not config.IMAGE_MODEL:
            raise ImageProviderError(
                "El modo ai requiere IMAGE_API_URL, IMAGE_API_KEY e IMAGE_MODEL."
            )

        payload = {
            "model": config.IMAGE_MODEL,
            "prompt": (
                f"Exercise illustration for '{exercise_name}', clean fitness reference "
                "photo, neutral background, full body, no text, no watermark"
            ),
            "n": 1,
            "size": "1024x1024",
            "response_format": "b64_json",
        }
        headers = {
            "Authorization": f"Bearer {config.IMAGE_API_KEY}",
            "Accept": "application/json",
        }

        try:
            respuesta = httpx.post(
                config.IMAGE_API_URL,
                json=payload,
                headers=headers,
                timeout=60.0,
                follow_redirects=True,
            )
            respuesta.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise ImageProviderError(
                f"La API de imágenes respondió con HTTP {exc.response.status_code}."
            ) from exc
        except httpx.HTTPError as exc:
            raise ImageProviderError("No se pudo contactar con la API de imágenes.") from exc

        imagen_generada = _descargar_respuesta_ai(respuesta)
        destino = _ruta_para_nuevo_asset(exercise_name)
        with _lock_for(destino):
            actual = resolver_ruta_imagen(exercise_name)
            if actual is not None:
                return ImageResult(
                    path=actual.path,
                    source="cache",
                    exercise_name=exercise_name,
                )
            _atomic_save(imagen_generada, destino)
        logger.info("Imagen AI guardada en caché: %s", destino)
        return ImageResult(path=destino, source="ai", exercise_name=exercise_name)


def get_image_provider(mode: Optional[str] = None) -> ExerciseImageProvider:
    selected = (mode or config.IMAGE_PROVIDER_MODE or "mock").strip().lower()
    if selected == "cache_only":
        return CacheOnlyImageProvider()
    if selected == "ai":
        return ConfiguredAIImageProvider()
    if selected != "mock":
        logger.warning("IMAGE_PROVIDER_MODE desconocido '%s', usando mock", selected)
    return LocalMockImageProvider()


def resolve_exercise_image(
    exercise_name: str,
    mode: Optional[str] = None,
    grupo: str | None = None,
    contexto: str | None = None,
    usuario: object | None = None,
) -> ImageResult:
    nombre = (exercise_name or "").strip()
    if not nombre:
        raise ImageProviderError("El nombre del ejercicio está vacío.")

    coincidencia = resolver_coincidencia_imagen(nombre)
    if coincidencia is not None:
        return ImageResult(
            path=coincidencia.asset.path,
            source="cache",
            exercise_name=nombre,
            match=coincidencia.match,
            confidence=coincidencia.confidence,
        )

    registrar_ejercicio_sin_imagen(nombre, grupo=grupo, contexto=contexto, usuario=usuario)
    provider = get_image_provider(mode)
    resultado = provider.get_image(nombre)
    if resultado.match == "sin imagen" and resultado.source == "cache":
        return ImageResult(
            path=resultado.path,
            source=resultado.source,
            exercise_name=resultado.exercise_name,
            match="exacta",
            confidence=100.0,
        )
    return resultado
