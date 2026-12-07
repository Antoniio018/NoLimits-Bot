"""Parser simple de prompts de entrenamiento a un modelo intermedio."""

from __future__ import annotations

import re
from typing import List, Optional

from src.models.workout import Exercise, Workout, WorkoutBlock

_BLOCK_KEYWORDS = (
    r"(?:calentamiento|warm\s*up|bloque\s+[^\n:]+|principal|fuerza|metcon|"
    r"wod|core|accesorio|vuelta\s+a\s+la\s+calma|cool\s*down)"
)
_BLOCK_HEADER_RE = re.compile(rf"^({_BLOCK_KEYWORDS})\s*:\s*(.*)$", re.I)
_BLOCK_RE = re.compile(rf"^{_BLOCK_KEYWORDS}\s*:?\s*$", re.I)
_UNIDAD = r"(?:km|kil[oó]metros?|metros?|min(?:utos?)?|seg(?:undos?)?|m|s)"
_REST_RE = re.compile(
    rf"(?<![\w.])(?:descanso|rest)\s*(?:de\s*)?"
    rf"(\d+(?:[\.,]\d+)?\s*(?:{_UNIDAD})?)(?!\d|[A-Za-z])",
    re.I,
)
_SETS_QTY_RE = re.compile(
    rf"(?<![\w.])(\d+)\s*[xX×]\s*(\d+(?:[\.,]\d+)?\s*{_UNIDAD})(?!\d|[A-Za-z])",
    re.I,
)
_SETS_REPS_RE = re.compile(r"(?<![\w.])(\d+)\s*[xX×]\s*(\d+(?:-\d+)?)(?!\d|[A-Za-z])")
_WEIGHT_RE = re.compile(r"(?<![\w.])(\d+(?:[\.,]\d+)?\s*(?:kg|lbs?))(?=\s|$|[.,;])", re.I)
_SETS_ONLY_RE = re.compile(r"(?<![\w.])(\d+)\s*(?:series|sets)(?!\d|[A-Za-z])", re.I)
_ROUNDS_RE = re.compile(r"(?<![\w.])(\d+)\s*(?:rondas?|rounds?)(?!\d|[A-Za-z])", re.I)
_REPS_INICIALES_RE = re.compile(r"^(\d+(?:-\d+)?)\s+(\D.*)$")
_REPS_ONLY_RE = re.compile(
    r"(?<![\w.])(\d+(?:-\d+)?)\s*(?:reps?|repeticiones)(?!\d|[A-Za-z])", re.I
)
_DURATION_RE = re.compile(rf"(?<![\w.])(\d+(?:[\.,]\d+)?\s*{_UNIDAD})(?!\d|[A-Za-z])", re.I)
_DISTANCE_RE = re.compile(
    r"(?<![\w.])(\d+(?:[\.,]\d+)?\s*(?:km|kil[oó]metros?|metros?|m))"
    r"(?!\d|[A-Za-z])",
    re.I,
)
_SPLIT_COMMA_RE = re.compile(r"(?<!\d),(?=\s*\d)")
_DISTANCE_UNIT_RE = re.compile(r"(?:km|kil[oó]metros?|metros?|m)$", re.I)
_CARGA_RE = re.compile(
    r"(?<![\w.])\d+\s*[xX×]\s*\d|"
    r"(?<![\w.])\d+(?:[.,]\d+)?\s*(?:series|rondas|sets|reps?|min|seg|s|km|m)"
    r"(?![A-Za-z])",
    re.I,
)
_Y_RE = re.compile(r"\s+\by\b\s+", re.I)
_INTENSITY_RE = re.compile(
    r"(?<![\w.])(?:@\s*)?(RPE\s*\d+(?:[.,]\d)?|RIR\s*\d+|"
    r"\d+(?:[.,]\d)?\s*%)(?!\d|[A-Za-z])",
    re.I,
)
_BLOCK_FORMAT_RE = re.compile(
    r"^\s*(AMRAP|EMOM)\s*(\d+(?:[\.,]\d+)?\s*(?:min(?:utos?)?|s(?:eg(?:undos?)?)?))?"
    r"\s*:?\s*",
    re.I,
)
_SUPERSET_PREFIX_RE = re.compile(r"^\s*([A-Z])([12])\s*[).:]\s*", re.I)


def _clean_line(line: str) -> str:
    line = line.strip()
    # Quitar viñetas/marcadores, pero conservar números que formen parte del ejercicio.
    line = re.sub(r"^(?:[\-*•]+|\d+[\).\-:](?!\d*\s*[xX×]))\s*", "", line).strip()
    return line


def _tiene_carga(texto: str) -> bool:
    return bool(_CARGA_RE.search(_REST_RE.sub(" ", texto)))


def _split_por_y(fragmento: str) -> List[str]:
    piezas = _Y_RE.split(fragmento)
    resultado: List[str] = []
    actual = piezas[0]
    for siguiente in piezas[1:]:
        if _tiene_carga(actual) and _tiene_carga(siguiente):
            resultado.append(actual)
            actual = siguiente
        else:
            actual = f"{actual} y {siguiente}"
    resultado.append(actual)
    return resultado


def _split_prompt(prompt: str) -> List[str]:
    parts: List[str] = []
    for part in re.split(r"[\n;]+", prompt):
        cleaned = _clean_line(part)
        if not cleaned:
            continue
        match = _BLOCK_HEADER_RE.match(cleaned)
        if match and match.group(2).strip():
            parts.append(f"{match.group(1).strip()}:")
            cleaned = match.group(2).strip()
        for fragmento in _SPLIT_COMMA_RE.split(cleaned):
            for ejercicio in _split_por_y(fragmento):
                ejercicio = _clean_line(ejercicio)
                if ejercicio:
                    parts.append(ejercicio)
    return parts


def _normalize_token(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    value = value.strip().lower().replace(",", ".")
    value = re.sub(r"\s+", " ", value)
    value = value.replace("minutos", "min").replace("minuto", "min")
    value = value.replace("segundos", "s").replace("segundo", "s")
    value = value.replace("metros", "m").replace("metro", "m")
    value = value.replace("kilómetros", "km").replace("kilometros", "km")
    value = re.sub(r"\bseg\b", "s", value)
    value = re.sub(r"\bmin\b", "min", value)
    return value


def _extract_exercise(line: str) -> Optional[Exercise]:
    if not line or _BLOCK_RE.match(line):
        return None

    work = line
    superset_match = _SUPERSET_PREFIX_RE.match(work)
    superset = superset_match.group(1).upper() if superset_match else None
    superset_order = int(superset_match.group(2)) if superset_match else None
    if superset_match:
        work = work[superset_match.end() :].strip()
        if not work:
            return None

    intensity_match = _INTENSITY_RE.search(work)
    intensity = _normalize_token(intensity_match.group(1)) if intensity_match else None
    if intensity_match:
        work = (work[: intensity_match.start()] + " " + work[intensity_match.end() :]).strip(" ,-")
    rest_match = _REST_RE.search(work)
    rest = _normalize_token(rest_match.group(1)) if rest_match else None
    if rest_match:
        work = (work[: rest_match.start()] + " " + work[rest_match.end() :]).strip(" ,-")

    sets = reps = duration = distance = notes = load = None
    weight_match = _WEIGHT_RE.search(work)
    if weight_match:
        load = (_normalize_token(weight_match.group(1)) or "").replace(" ", "")
        work = (work[: weight_match.start()] + " " + work[weight_match.end() :]).strip(" ,-")

    sets_qty = _SETS_QTY_RE.search(work)
    if sets_qty:
        sets = sets_qty.group(1)
        cantidad = (_normalize_token(sets_qty.group(2)) or "").replace(" ", "")
        if _DISTANCE_UNIT_RE.search(cantidad):
            distance = cantidad
        else:
            duration = cantidad
        work = (work[: sets_qty.start()] + " " + work[sets_qty.end() :]).strip(" ,-")

    sets_reps = None if sets_qty else _SETS_REPS_RE.search(work)
    if sets_reps:
        sets, reps = sets_reps.group(1), sets_reps.group(2)
        work = (work[: sets_reps.start()] + " " + work[sets_reps.end() :]).strip(" ,-")
    elif not sets_qty:
        sets_match = _SETS_ONLY_RE.search(work)
        reps_match = _REPS_ONLY_RE.search(work)
        if sets_match:
            sets = sets_match.group(1)
            work = (work[: sets_match.start()] + " " + work[sets_match.end() :]).strip(" ,-")
        if reps_match:
            reps = reps_match.group(1)
            work = (work[: reps_match.start()] + " " + work[reps_match.end() :]).strip(" ,-")

    dist_match = _DISTANCE_RE.search(work)
    if distance is None and dist_match:
        distance = _normalize_token(dist_match.group(1))
        work = (work[: dist_match.start()] + " " + work[dist_match.end() :]).strip(" ,-")

    dur_match = _DURATION_RE.search(work)
    if duration is None and dur_match and not _looks_like_rest_only(line, dur_match.group(1)):
        duration = _normalize_token(dur_match.group(1))
        work = (work[: dur_match.start()] + " " + work[dur_match.end() :]).strip(" ,-")

    name = re.sub(
        r"^(?:de|con|a|por)\s+|\s+(?:de|con|a|por|al)$",
        " ",
        work,
        flags=re.I,
    )
    name = re.sub(r"\s+", " ", name).strip(" :-,")
    if not name:
        name = line.strip()
    if len(name) < 2:
        return None

    return Exercise(
        name=name,
        sets=sets,
        reps=reps,
        duration=duration,
        distance=distance,
        rest=rest,
        notes=notes,
        intensity=intensity,
        load=load,
        superset=superset,
        superset_order=superset_order,
    )


def _looks_like_rest_only(line: str, token: str) -> bool:
    return bool(re.search(rf"\b(?:descanso|rest)\s*(?:de\s*)?{re.escape(token)}\b", line, re.I))


def _default_block_name(index: int) -> str:
    return "Bloque principal" if index == 0 else f"Bloque {index + 1}"


def _promover_reps_iniciales(bloque: WorkoutBlock) -> None:
    """En bloques con rondas o formato, '12 burpees' pasa a reps=12 y nombre 'burpees'."""
    if not (bloque.format or bloque.rounds):
        return
    for ejercicio in bloque.exercises:
        if ejercicio.reps or ejercicio.sets:
            continue
        coincidencia = _REPS_INICIALES_RE.match(ejercicio.name)
        if coincidencia:
            ejercicio.reps = coincidencia.group(1)
            ejercicio.name = coincidencia.group(2).strip()


_TITLE_RE = re.compile(
    r"^\s*t[ií]tulo\s*:\s*([^|;\n]+?)\s*(?:[|;\n]\s*|$)(.*)$",
    re.I | re.S,
)


def _extraer_titulo(prompt: str) -> tuple[str | None, str]:
    """Extrae el título solo si aparece al inicio del prompt."""
    match = _TITLE_RE.match(prompt)
    if not match:
        return None, prompt
    titulo = match.group(1).strip()
    resto = match.group(2).strip()
    if not titulo:
        return None, prompt
    if not resto:
        return titulo, ""
    return titulo, resto


def parse_workout_prompt(prompt: str, title: Optional[str] = None) -> Workout:
    prompt = (prompt or "").strip()
    if not prompt:
        raise ValueError("El prompt de entrenamiento está vacío.")

    titulo_prompt, prompt_cuerpo = _extraer_titulo(prompt)
    lines = _split_prompt(prompt_cuerpo or prompt)
    blocks: List[WorkoutBlock] = []
    current = WorkoutBlock(name=_default_block_name(0))
    notes: List[str] = []

    for line in lines:
        if _BLOCK_RE.match(line):
            if current.exercises or current.notes:
                blocks.append(current)
            name = line.rstrip(":").strip()
            if name:
                name = name[0].upper() + name[1:]
            current = WorkoutBlock(name=name)
            continue

        formato = _BLOCK_FORMAT_RE.match(line)
        if formato:
            current.format = formato.group(1).upper()
            limite = formato.group(2)
            if limite:
                current.time_limit = _normalize_token(limite)
            line = line[formato.end() :].strip(" :-,")
            if not line:
                continue

        rondas = _ROUNDS_RE.search(line)
        if rondas:
            if current.rounds is None:
                current.rounds = rondas.group(1)
            line = (line[: rondas.start()] + " " + line[rondas.end() :]).strip(" :-,")
            if not line:
                continue

        exercise = _extract_exercise(line)
        if exercise:
            current.exercises.append(exercise)
        else:
            notes.append(line)

    if current.exercises or current.notes or not blocks:
        blocks.append(current)

    for bloque in blocks:
        _promover_reps_iniciales(bloque)

    if not any(b.exercises for b in blocks):
        # Fallback: tratar el prompt completo como un ejercicio/sesión.
        blocks = [WorkoutBlock(name="Bloque principal", exercises=[Exercise(name=prompt)])]

    workout_title = title or titulo_prompt or "Entrenamiento generado"
    return Workout(title=workout_title, source_prompt=prompt, blocks=blocks, notes=notes)
