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

import logging
import os
import re
import unicodedata
from dataclasses import dataclass
from typing import Optional, Protocol

from filelock import FileLock
from PIL import Image, ImageDraw, ImageFont
from rapidfuzz import fuzz

from src import config
from src.club_palette import PALETTE, STYLE

logger = logging.getLogger(__name__)

_EXTENSIONES = (".png",)
_ARCHIVO_WEBP = "webp"


class ImageProviderError(RuntimeError):
    pass


@dataclass(frozen=True)
class ImageResult:
    path: str
    source: str  # cache | mock | ai
    exercise_name: str


@dataclass(frozen=True)
class ImageAsset:
    slug: str
    path: str
    relative: str
    group: str
    extension: str
    size: int
    exercise_slug: str = ""


class ExerciseImageProvider(Protocol):
    mode: str

    def get_image(self, exercise_name: str) -> ImageResult:
        ...


def normalizar_slug(valor: str) -> str:
    """Sin acentos, en minúsculas y con separadores unificados a ``_``."""
    texto = unicodedata.normalize("NFKD", valor or "")
    texto = "".join(ch for ch in texto if not unicodedata.combining(ch))
    texto = re.sub(r"[^a-z0-9]+", "_", texto.lower())
    return re.sub(r"_+", "_", texto).strip("_") or "ejercicio"


def normalize_exercise_name(name: str) -> str:
    return normalizar_slug(name)


def normalizar_nombre_asset(ejercicio: str, grupo: str | None = None) -> str:
    """Devuelve el stem canónico: ``grupo__ejercicio`` o ``ejercicio``."""
    slug_ejercicio = normalizar_slug(ejercicio)
    slug_grupo = normalizar_slug(grupo) if grupo and grupo.strip() else ""
    return f"{slug_grupo}__{slug_ejercicio}" if slug_grupo else slug_ejercicio


def asset_filename(ejercicio: str, grupo: str | None = None) -> str:
    return f"{normalizar_nombre_asset(ejercicio, grupo)}.png"


def exercise_filename(exercise_name: str, group: str | None = None) -> str:
    return asset_filename(exercise_name, group)


def _ensure_dirs() -> str:
    assets_dir = config.RUTA_EJERCICIOS_ASSETS
    os.makedirs(assets_dir, exist_ok=True)
    os.makedirs(os.path.join(assets_dir, ".locks"), exist_ok=True)
    return assets_dir


def _lock_for(asset_path: str) -> FileLock:
    assets_dir = _ensure_dirs()
    stem = os.path.splitext(os.path.basename(asset_path))[0]
    lock_name = f"{normalizar_slug(stem).replace('__', '_')}.lock"
    return FileLock(os.path.join(assets_dir, ".locks", lock_name), timeout=30)


def _atomic_save(image: Image.Image, path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp_path = f"{path}.{os.getpid()}.tmp"
    try:
        image.save(tmp_path, format="PNG")
        os.replace(tmp_path, path)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                logger.debug("No se pudo borrar el temporal %s", tmp_path, exc_info=True)


def _parse_stem(stem: str) -> tuple[str, str, str]:
    partes = re.split(r"__+", (stem or "").strip().lower(), maxsplit=1)
    if len(partes) == 2:
        grupo = normalizar_slug(partes[0])
        ejercicio = normalizar_slug(partes[1])
    else:
        grupo = ""
        ejercicio = normalizar_slug(partes[0])
    slug = f"{grupo}__{ejercicio}" if grupo else ejercicio
    return slug, grupo, ejercicio


def listar_imagenes(grupo: str | None = None) -> list[ImageAsset]:
    """Lista solo los PNG de la raíz; ignora ``webp/``, ``.locks/`` y subcarpetas."""
    root = _ensure_dirs()
    grupo_slug = normalizar_slug(grupo) if grupo and grupo.strip() else ""
    resultados: list[ImageAsset] = []

    with os.scandir(root) as entradas:
        for entrada in entradas:
            try:
                es_archivo = entrada.is_file()
            except OSError:
                continue
            if (
                entrada.name.startswith(".")
                or entrada.name == _ARCHIVO_WEBP
                or not es_archivo
            ):
                continue
            stem, extension = os.path.splitext(entrada.name)
            extension = extension.lower()
            if extension not in _EXTENSIONES:
                continue
            slug, grupo_asset, ejercicio_slug = _parse_stem(stem)
            if grupo_slug and grupo_asset != grupo_slug:
                continue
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
    texto = consulta_slug.replace("__", "_")
    for grupo in sorted((g for g in grupos if g), key=len, reverse=True):
        prefijo = f"{grupo}_"
        if texto.startswith(prefijo):
            return grupo, texto[len(prefijo):].strip("_")
    return "", texto.strip("_")


def _tokens(slug: str) -> set[str]:
    return {token for token in slug.replace("__", "_").split("_") if token}


def _score_keywords(consulta_slug: str, imagen: ImageAsset) -> float:
    consulta_tokens = _tokens(consulta_slug)
    candidato_tokens = _tokens(imagen.slug)
    if not consulta_tokens or not candidato_tokens:
        return 0.0
    return 100.0 * len(consulta_tokens & candidato_tokens) / len(consulta_tokens)


def _score_fuzzy(consulta_slug: str, imagen: ImageAsset) -> float:
    consulta = consulta_slug.replace("__", "_")
    candidato = imagen.slug.replace("__", "_")
    return max(
        fuzz.WRatio(consulta, candidato),
        fuzz.token_sort_ratio(consulta, candidato),
        fuzz.token_set_ratio(consulta, candidato),
    )


def _puntuar(consulta_slug: str, imagen: ImageAsset, grupo_hint: str) -> float:
    score = max(_score_keywords(consulta_slug, imagen), _score_fuzzy(consulta_slug, imagen))
    if grupo_hint and imagen.group != grupo_hint:
        score -= 10
    return score


def buscar_candidatos_imagen(texto: str, limite: int = 5) -> list[ImageAsset]:
    """Devuelve candidatos existentes ordenados por palabras clave/fuzzy."""
    consulta = normalizar_slug(texto)
    imagenes = listar_imagenes()
    if not imagenes or limite <= 0:
        return []

    grupos = {imagen.group for imagen in imagenes if imagen.group}
    grupo_hint, _ = _extraer_grupo(consulta, grupos)
    umbral = _umbral_fuzzy()
    puntuados = [
        (_puntuar(consulta, imagen, grupo_hint), imagen) for imagen in imagenes
    ]
    puntuados = [(score, imagen) for score, imagen in puntuados if score >= umbral]
    puntuados.sort(
        key=lambda item: (
            -item[0],
            bool(item[1].group),
            item[1].exercise_slug,
        )
    )
    return [imagen for _, imagen in puntuados[:limite]]


def resolver_ruta_imagen(exercise_name: str, solo_exacto: bool = False) -> ImageAsset | None:
    texto = (exercise_name or "").strip()
    if not texto:
        return None

    consulta = normalizar_slug(texto)
    imagenes = listar_imagenes()
    if not imagenes:
        return None

    grupos = {imagen.group for imagen in imagenes if imagen.group}
    grupo_hint, resto = _extraer_grupo(consulta, grupos)
    objetivo = f"{grupo_hint}__{resto}" if grupo_hint else resto

    exactos = [
        imagen
        for imagen in imagenes
        if imagen.exercise_slug == resto
        and (not grupo_hint or imagen.group == grupo_hint)
    ]
    exactos += [
        imagen
        for imagen in imagenes
        if imagen.slug.replace("__", "_") == consulta.replace("__", "_")
    ]
    if grupo_hint:
        exactos += [
            imagen
            for imagen in imagenes
            if imagen.exercise_slug == resto and not imagen.group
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
        return exactos[0]
    if solo_exacto:
        return None

    sufijos = _dedupe([imagen for imagen in imagenes if imagen.exercise_slug == resto])
    if grupo_hint:
        preferidos = [imagen for imagen in sufijos if imagen.group == grupo_hint]
        if preferidos:
            sufijos = preferidos
    if sufijos:
        logger.info("Imagen por sufijo '%s' -> %s", texto, sufijos[0].relative)
        return sufijos[0]

    puntuados = [(_puntuar(consulta, imagen, grupo_hint), imagen) for imagen in imagenes]
    mejor_score, mejor = min(
        puntuados,
        key=lambda item: (
            -item[0],
            bool(item[1].group),
            item[1].exercise_slug,
        ),
        default=(-1.0, None),
    )
    if mejor is not None and mejor_score >= _umbral_fuzzy():
        logger.info(
            "Imagen por keywords/fuzzy '%s' -> %s (%.1f)",
            texto,
            mejor.relative,
            mejor_score,
        )
        return mejor
    return None


def _ruta_para_nuevo_asset(exercise_name: str) -> str:
    consulta = normalizar_slug(exercise_name)
    grupos = {imagen.group for imagen in listar_imagenes() if imagen.group}
    grupo_hint, resto = _extraer_grupo(consulta, grupos)
    return os.path.join(_ensure_dirs(), f"{normalizar_nombre_asset(resto, grupo_hint)}.png")


def invalidar_cache_imagen(exercise_name: str) -> bool:
    imagen = resolver_ruta_imagen(exercise_name, solo_exacto=True)
    if imagen is None:
        return False
    with _lock_for(imagen.path):
        if not os.path.exists(imagen.path):
            return False
        os.remove(imagen.path)
        logger.info("Imagen eliminada de la caché: %s", imagen.relative)
        return True


def regenerar_imagen(exercise_name: str) -> ImageResult:
    imagen = resolver_ruta_imagen(exercise_name, solo_exacto=True)
    if imagen is not None:
        destino = os.path.join(_ensure_dirs(), f"{imagen.slug}.png")
    else:
        destino = _ruta_para_nuevo_asset(exercise_name)

    with _lock_for(destino):
        _atomic_save(generate_mock_exercise_image(exercise_name), destino)
        if (
            imagen is not None
            and os.path.abspath(imagen.path) != os.path.abspath(destino)
            and os.path.exists(imagen.path)
        ):
            try:
                os.remove(imagen.path)
            except OSError:
                logger.warning(
                    "No se pudo borrar la imagen anterior %s", imagen.path, exc_info=True
                )
    return ImageResult(path=destino, source="mock", exercise_name=exercise_name)


def _load_font(size: int) -> ImageFont.ImageFont:
    for candidate in ("DejaVuSans.ttf", "arial.ttf", "Arial.ttf"):
        try:
            return ImageFont.truetype(candidate, size=size)
        except Exception:
            continue
    return ImageFont.load_default()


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
    draw.text((margin + 24, margin + 24), "EJERCICIO", fill=PALETTE.text_on_primary_rgb, font=_load_font(28))

    display_name = (exercise_name or "Ejercicio").strip()
    body_font = _load_font(STYLE.font_heading_size)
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
    footer_font = _load_font(STYLE.font_small_size)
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

        path = _ruta_para_nuevo_asset(exercise_name)
        with _lock_for(path):
            imagen = resolver_ruta_imagen(exercise_name)
            if imagen is not None:
                return ImageResult(path=imagen.path, source="cache", exercise_name=exercise_name)
            _atomic_save(generate_mock_exercise_image(exercise_name), path)
            logger.info("Imagen mock generada en caché: %s", path)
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


class ConfiguredAIImageProvider:
    """Punto de extensión para una API de IA generativa real.

    No se integra con ningún proveedor de pago por defecto. Para activarlo en el
    futuro, implementar la llamada HTTP usando IMAGE_API_URL/KEY/MODEL y guardar
    el PNG resultante con ``_ruta_para_nuevo_asset``.
    """

    mode = "ai"

    def get_image(self, exercise_name: str) -> ImageResult:
        imagen = resolver_ruta_imagen(exercise_name)
        if imagen is not None:
            return ImageResult(path=imagen.path, source="cache", exercise_name=exercise_name)

        if not config.IMAGE_API_URL:
            raise ImageProviderError(
                "IMAGE_PROVIDER_MODE=ai pero IMAGE_API_URL no está configurado. "
                "Añade la integración del proveedor o usa IMAGE_PROVIDER_MODE=mock/cache_only."
            )

        raise ImageProviderError(
            "Proveedor IA no implementado. Configura la integración en "
            "src/services/image_provider.py o usa IMAGE_PROVIDER_MODE=mock."
        )


def get_image_provider(mode: Optional[str] = None) -> ExerciseImageProvider:
    selected = (mode or config.IMAGE_PROVIDER_MODE or "mock").strip().lower()
    if selected == "cache_only":
        return CacheOnlyImageProvider()
    if selected == "ai":
        return ConfiguredAIImageProvider()
    if selected != "mock":
        logger.warning("IMAGE_PROVIDER_MODE desconocido '%s', usando mock", selected)
    return LocalMockImageProvider()


def resolve_exercise_image(exercise_name: str, mode: Optional[str] = None) -> ImageResult:
    nombre = (exercise_name or "").strip()
    if not nombre:
        raise ImageProviderError("El nombre del ejercicio está vacío.")

    imagen = resolver_ruta_imagen(nombre)
    if imagen is not None:
        return ImageResult(path=imagen.path, source="cache", exercise_name=nombre)

    provider = get_image_provider(mode)
    return provider.get_image(nombre)
