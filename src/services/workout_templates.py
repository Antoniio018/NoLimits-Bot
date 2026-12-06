"""Carga y acceso a plantillas de entrenamiento definidas en TOML."""

from __future__ import annotations

import logging
import os
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.config import LIMITE_BLOQUES, TEMPLATES_PATH
from src.models.workout import Exercise, Workout, WorkoutBlock

logger = logging.getLogger(__name__)
_PREFIJO_PROMPT_RE = re.compile(
    r"^\s*(Plantilla|T[ií]tulo)\s*:\s*([^|;\n]*?)\s*(?:[|;\n]\s*|$)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class BloquePlantilla:
    nombre: str
    formato: str | None = None
    descripcion: str | None = None


@dataclass(frozen=True)
class Plantilla:
    id: str
    nombre: str
    alias: tuple[str, ...]
    bloques: tuple[BloquePlantilla, ...]


_cache: tuple[str, int | None, tuple[Plantilla, ...]] | None = None


def _normalizar(valor: str) -> str:
    return " ".join(valor.casefold().split())


def _texto_requerido(datos: dict[str, Any], clave: str, contexto: str) -> str:
    valor = datos.get(clave)
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"{contexto}: '{clave}' debe ser un texto no vacío")
    return valor.strip()


def _parsear_datos(datos: dict[str, Any]) -> tuple[Plantilla, ...]:
    filas = datos.get("plantillas")
    if not isinstance(filas, list):
        raise ValueError("El archivo debe contener una lista 'plantillas'")

    resultado: list[Plantilla] = []
    ids: set[str] = set()
    alias_vistos: dict[str, str] = {}
    nombres_vistos: set[str] = set()

    for indice, fila in enumerate(filas, start=1):
        contexto = f"Plantilla {indice}"
        if not isinstance(fila, dict):
            raise ValueError(f"{contexto}: se esperaba una tabla")
        identificador = _texto_requerido(fila, "id", contexto)
        nombre = _texto_requerido(fila, "nombre", contexto)
        id_normalizado = _normalizar(identificador)
        nombre_normalizado = _normalizar(nombre)
        if id_normalizado in ids:
            raise ValueError(f"ID de plantilla duplicado: {identificador}")
        if nombre_normalizado in nombres_vistos:
            raise ValueError(f"Nombre de plantilla duplicado: {nombre}")
        ids.add(id_normalizado)
        nombres_vistos.add(nombre_normalizado)

        alias_datos = fila.get("alias", [])
        if not isinstance(alias_datos, list) or not all(
            isinstance(alias, str) and alias.strip() for alias in alias_datos
        ):
            raise ValueError(f"{contexto}: 'alias' debe ser una lista de textos no vacíos")
        alias = tuple(alias.strip() for alias in alias_datos)
        for valor_alias in alias:
            clave_alias = _normalizar(valor_alias)
            propietario = alias_vistos.get(clave_alias)
            if propietario is not None:
                raise ValueError(
                    f"Alias duplicado entre plantillas: {valor_alias} "
                    f"({propietario} y {identificador})"
                )
            alias_vistos[clave_alias] = identificador

        bloques_datos = fila.get("bloques")
        if not isinstance(bloques_datos, list) or not bloques_datos:
            raise ValueError(f"{contexto}: debe definir al menos un bloque")
        if len(bloques_datos) > LIMITE_BLOQUES:
            raise ValueError(
                f"{contexto}: excede el máximo de {LIMITE_BLOQUES} bloques"
            )
        bloques: list[BloquePlantilla] = []
        for numero, bloque in enumerate(bloques_datos, start=1):
            bloque_contexto = f"{contexto}, bloque {numero}"
            if not isinstance(bloque, dict):
                raise ValueError(f"{bloque_contexto}: se esperaba una tabla")
            bloque_nombre = _texto_requerido(bloque, "nombre", bloque_contexto)
            formato = bloque.get("formato")
            descripcion = bloque.get("descripcion")
            if formato is not None and not isinstance(formato, str):
                raise ValueError(f"{bloque_contexto}: 'formato' debe ser texto")
            if descripcion is not None and not isinstance(descripcion, str):
                raise ValueError(f"{bloque_contexto}: 'descripcion' debe ser texto")
            bloques.append(
                BloquePlantilla(
                    nombre=bloque_nombre,
                    formato=formato.strip() if formato and formato.strip() else None,
                    descripcion=(
                        descripcion.strip()
                        if descripcion and descripcion.strip()
                        else None
                    ),
                )
            )
        resultado.append(
            Plantilla(
                id=identificador,
                nombre=nombre,
                alias=alias,
                bloques=tuple(bloques),
            )
        )
    return tuple(resultado)


def cargar_plantillas(ruta: str | os.PathLike[str] | None = None) -> tuple[Plantilla, ...]:
    """Carga las plantillas y devuelve una tupla vacía si el archivo no es válido."""
    global _cache
    ruta_archivo = Path(ruta or TEMPLATES_PATH)
    ruta_clave = str(ruta_archivo.resolve())
    try:
        mtime = ruta_archivo.stat().st_mtime_ns
    except OSError:
        mtime = None

    if _cache is not None and _cache[:2] == (ruta_clave, mtime):
        return _cache[2]

    try:
        with ruta_archivo.open("rb") as archivo:
            datos = tomllib.load(archivo)
        plantillas = _parsear_datos(datos)
    except (OSError, tomllib.TOMLDecodeError, ValueError) as error:
        logger.error("Plantillas desactivadas; no se pudo cargar %s: %s", ruta_archivo, error)
        plantillas = ()

    _cache = (ruta_clave, mtime, plantillas)
    return plantillas


def buscar_plantilla(
    identificador: str, plantillas: tuple[Plantilla, ...] | None = None
) -> Plantilla | None:
    """Busca una plantilla por ID, nombre o alias, sin distinguir mayúsculas."""
    consulta = _normalizar(identificador)
    for plantilla in plantillas if plantillas is not None else cargar_plantillas():
        if consulta in {
            _normalizar(plantilla.id),
            _normalizar(plantilla.nombre),
            *(_normalizar(alias) for alias in plantilla.alias),
        }:
            return plantilla
    return None


def aplicar_plantilla(workout: Workout, plantilla: Plantilla) -> Workout:
    """Reubica ejercicios en los bloques de plantilla y descarta bloques vacíos."""
    bloques = [
        WorkoutBlock(
            name=bloque.nombre,
            notes=bloque.descripcion,
            format=bloque.formato,
        )
        for bloque in plantilla.bloques
    ]
    indices_por_nombre: dict[str, int] = {}
    for indice, bloque in enumerate(plantilla.bloques):
        indices_por_nombre.setdefault(_normalizar(bloque.nombre), indice)

    indices_con_cabecera: set[int] = set()
    ejercicios_sueltos: list[Exercise] = []
    for bloque_origen in workout.blocks:
        indice = indices_por_nombre.get(_normalizar(bloque_origen.name))
        if indice is None:
            ejercicios_sueltos.extend(bloque_origen.exercises)
            continue
        destino = bloques[indice]
        destino.exercises.extend(bloque_origen.exercises)
        destino.notes = bloque_origen.notes or destino.notes
        destino.rounds = bloque_origen.rounds
        destino.format = bloque_origen.format or destino.format
        destino.time_limit = bloque_origen.time_limit
        indices_con_cabecera.add(indice)

    destinos_sueltos = [
        indice for indice in range(len(bloques)) if indice not in indices_con_cabecera
    ] or [0]
    cursor = 0
    for posicion, indice in enumerate(destinos_sueltos):
        restantes = len(ejercicios_sueltos) - cursor
        bloques_restantes = len(destinos_sueltos) - posicion
        cantidad = (restantes + bloques_restantes - 1) // bloques_restantes
        bloques[indice].exercises.extend(ejercicios_sueltos[cursor : cursor + cantidad])
        cursor += cantidad

    bloques_con_ejercicios = [bloque for bloque in bloques if bloque.exercises]
    return Workout(
        title=workout.title,
        source_prompt=workout.source_prompt,
        blocks=bloques_con_ejercicios,
        notes=list(workout.notes),
    )


def extraer_prefijos_prompt(prompt: str) -> tuple[str | None, str | None, str]:
    """Extrae Plantilla y Título consecutivos al inicio, en cualquier orden."""
    cuerpo = prompt
    nombre_plantilla: str | None = None
    titulo: str | None = None
    while (coincidencia := _PREFIJO_PROMPT_RE.match(cuerpo)) is not None:
        tipo, valor = coincidencia.group(1).casefold(), coincidencia.group(2).strip()
        if tipo == "plantilla":
            nombre_plantilla = valor
        else:
            titulo = valor or None
        cuerpo = cuerpo[coincidencia.end() :]
    if nombre_plantilla is None:
        return None, None, prompt
    return nombre_plantilla, titulo, cuerpo.strip()
