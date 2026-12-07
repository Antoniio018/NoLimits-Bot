"""Asignaciones de imágenes de un entrenamiento listas para confirmar.

El flujo es ``resolver → previsualizar → corregir → confirmar → renderizar → limpiar``.
Cada ejercicio se identifica con la clave estable ``bloque:índice`` del modelo, de forma
que la corrección de una imagen no pueda desalinear el render final.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, replace

from src.models.workout import Workout, exercise_key
from src.services.image_provider import (
    ImageAsset,
    _partes_consulta_compuesta,
    buscar_candidatos_imagen,
    listar_imagenes,
    parse_stem,
    resolve_exercise_image,
    resolver_coincidencia_imagen,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ExerciseImageAssignment:
    """Imagen resuelta para un ejercicio, con origen trazable para el usuario."""

    key: str
    exercise_name: str
    asset: ImageAsset | None
    source: str
    match: str = ""
    confidence: float = 0.0

    @property
    def sin_imagen_real(self) -> bool:
        """True si la ficha usará un marcador o ninguna imagen para este ejercicio."""
        return self.source in {"mock", "sin imagen"}

    @property
    def path(self) -> str | None:
        return self.asset.path if self.asset else None

    @property
    def group(self) -> str:
        return self.asset.group if self.asset else ""

    @property
    def label(self) -> str:
        if self.asset is None:
            return "sin imagen"
        if self.group and not self.asset.relative.casefold().startswith(
            f"{self.group}__".casefold()
        ):
            return f"{self.group}/{self.asset.relative}"
        return self.asset.relative


def _asset_desde_ruta(path: str) -> ImageAsset:
    nombre = os.path.basename(path)
    stem, extension = os.path.splitext(nombre)
    slug, grupo, ejercicio = parse_stem(stem)
    try:
        size = os.path.getsize(path)
    except OSError:
        size = 0
    return ImageAsset(
        slug=slug,
        path=path,
        relative=nombre,
        group=grupo,
        extension=extension.lower(),
        size=size,
        exercise_slug=ejercicio,
    )


def resolve_workout_images(
    workout: Workout,
    usuario: object | None = None,
    contexto: str | None = "entreno",
) -> list[ExerciseImageAssignment]:
    """Resuelve una imagen por ejercicio conservando el orden real del Workout."""
    asignaciones: list[ExerciseImageAssignment] = []
    for block_index, block in enumerate(workout.blocks):
        for exercise_index, exercise in enumerate(block.exercises):
            clave = exercise_key(block_index, exercise_index)
            try:
                resultado = resolve_exercise_image(
                    exercise.name, contexto=contexto, usuario=usuario
                )
            except Exception as exc:
                logger.warning("Sin imagen para '%s': %s", exercise.name, exc)
                asignaciones.append(
                    ExerciseImageAssignment(
                        key=clave,
                        exercise_name=exercise.name,
                        asset=None,
                        source="sin imagen",
                        match="sin imagen",
                        confidence=0.0,
                    )
                )
                continue
            asignaciones.append(
                ExerciseImageAssignment(
                    key=clave,
                    exercise_name=exercise.name,
                    asset=_asset_desde_ruta(resultado.path),
                    source=resultado.source,
                    match=resultado.match,
                    confidence=resultado.confidence,
                )
            )
    return asignaciones


def _sin_actual(
    candidatos: list[ImageAsset], actual: str | None, vistos: set[str], limite: int
) -> list[ImageAsset]:
    resultado: list[ImageAsset] = []
    for imagen in candidatos:
        if imagen.path in vistos:
            continue
        vistos.add(imagen.path)
        if actual and os.path.abspath(imagen.path) == os.path.abspath(actual):
            continue
        resultado.append(imagen)
        if len(resultado) >= limite:
            break
    return resultado


def buscar_alternativas(
    assignment: ExerciseImageAssignment,
    texto: str | None = None,
    limite: int = 6,
) -> list[ImageAsset]:
    """Busca imágenes existentes por fuzzy/keywords, grupo y finalmente listado general."""
    if limite <= 0:
        return []

    consulta = (texto or assignment.exercise_name).strip()
    vistos: set[str] = set()
    actual = assignment.path

    partes = _partes_consulta_compuesta(consulta)
    partes_resueltas: list[str] = []
    for parte in partes:
        if parte not in partes_resueltas and resolver_coincidencia_imagen(parte) is not None:
            partes_resueltas.append(parte)
    if partes_resueltas:
        candidatos_por_parte = [
            buscar_candidatos_imagen(parte, limite=limite * 2) for parte in partes_resueltas
        ]
        alternativas: list[ImageAsset] = []
        for candidatos in candidatos_por_parte:
            if len(alternativas) >= limite:
                break
            alternativas.extend(_sin_actual(candidatos, actual, vistos, 1))
        for candidatos in candidatos_por_parte:
            restantes = limite - len(alternativas)
            if restantes <= 0:
                break
            alternativas.extend(_sin_actual(candidatos, actual, vistos, restantes))
        if alternativas:
            return alternativas

    candidatos = buscar_candidatos_imagen(consulta, limite=limite * 2)
    alternativas = _sin_actual(candidatos, actual, vistos, limite)
    if alternativas:
        return alternativas

    if assignment.group:
        candidatos = listar_imagenes(grupo=assignment.group)
        alternativas = _sin_actual(candidatos, actual, vistos, limite)
        if alternativas:
            return alternativas

    return _sin_actual(listar_imagenes(), actual, vistos, limite)


def aplicar_reemplazo(
    assignments: list[ExerciseImageAssignment],
    key: str,
    asset: ImageAsset,
) -> list[ExerciseImageAssignment]:
    """Sustituye únicamente la asignación indicada y devuelve una lista nueva."""
    actualizados: list[ExerciseImageAssignment] = []
    encontrada = False
    for asignacion in assignments:
        if asignacion.key == key:
            encontrada = True
            actualizados.append(
                replace(
                    asignacion,
                    asset=asset,
                    source="cache",
                    match="manual",
                    confidence=100.0,
                )
            )
        else:
            actualizados.append(asignacion)
    if not encontrada:
        raise ValueError(f"No existe la asignación {key} en el entrenamiento.")
    return actualizados


def rutas_confirmadas(assignments: list[ExerciseImageAssignment]) -> dict[str, str]:
    """Devuelve el mapping de rutas por clave que consume el render final."""
    return {a.key: a.path for a in assignments if a.path}


def descripcion_coincidencia(asignacion: ExerciseImageAssignment) -> str:
    """Etiqueta legible del origen y la confianza de una asignación."""
    if asignacion.match == "aproximada":
        return f"aproximada {asignacion.confidence:.0f} %"
    if asignacion.match == "alias":
        return "alias"
    if asignacion.match == "sufijo":
        return "sufijo"
    if asignacion.match == "manual":
        return "manual"
    if asignacion.source == "mock":
        return "marcador sin imagen real"
    if asignacion.asset is None or asignacion.source == "sin imagen":
        return "sin imagen"
    return asignacion.source


def aviso_sin_imagen_real(assignments: list[ExerciseImageAssignment]) -> str:
    """Texto de aviso para la pantalla de confirmación; vacío si todo tiene imagen real."""
    nombres = [a.exercise_name for a in assignments if a.sin_imagen_real]
    if not nombres:
        return ""
    visibles = ", ".join(nombres[:5]) + ("…" if len(nombres) > 5 else "")
    verbo = "saldrán" if len(nombres) > 1 else "saldrá"
    return (
        f"\n\n⚠ Sin imagen real ({len(nombres)}): {visibles}. "
        f"En la ficha {verbo} con un marcador o sin imagen. "
        "Usa «Corregir imagen» para elegir otra, o pide a un administrador "
        "que suba la real desde /admin."
    )


def formatear_resumen(assignments: list[ExerciseImageAssignment]) -> str:
    """Resume qué imagen queda asignada a cada ejercicio."""
    lineas = ["Imágenes asignadas:"]
    for indice, asignacion in enumerate(assignments, 1):
        lineas.append(
            f"{indice}. {asignacion.exercise_name} → {asignacion.label} "
            f"({descripcion_coincidencia(asignacion)})"
        )
    return "\n".join(lineas)
