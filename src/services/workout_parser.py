"""Parser simple de prompts de entrenamiento a un modelo intermedio."""

from __future__ import annotations

import re
from typing import Iterable, List, Optional

from src.models.workout import Exercise, Workout, WorkoutBlock

_BLOCK_HEADER_RE = re.compile(r"^(calentamiento|warm\s*up|bloque\s+[^\n:]+|principal|fuerza|metcon|wod|core|accesorio|vuelta\s+a\s+la\s+calma|cool\s*down)\s*:\s*(.*)$", re.I)
_BLOCK_RE = re.compile(r"^(calentamiento|warm\s*up|bloque\s+[^\n:]+|principal|fuerza|metcon|wod|core|accesorio|vuelta\s+a\s+la\s+calma|cool\s*down)\s*:?\s*$", re.I)
_REST_RE = re.compile(r"\b(?:descanso|rest)\s*(?:de\s*)?(\d+\s*(?:s|seg|segundos|min|m|minutos)?)\b", re.I)
_SETS_REPS_RE = re.compile(r"\b(\d+)\s*[xX×]\s*(\d+(?:-\d+)?)\b")
_SETS_ONLY_RE = re.compile(r"\b(\d+)\s*(?:series|rondas|sets)\b", re.I)
_REPS_ONLY_RE = re.compile(r"\b(\d+(?:-\d+)?)\s*(?:reps?|repeticiones)\b", re.I)
_DURATION_RE = re.compile(r"\b(\d+(?:[\.,]\d+)?\s*(?:min(?:utos?)?|m(?:in)?|s|seg(?:undos?)?))\b", re.I)
_DISTANCE_RE = re.compile(r"\b(\d+(?:[\.,]\d+)?\s*(?:km|m|metros?|kil[oó]metros?))\b", re.I)


def _clean_line(line: str) -> str:
    line = line.strip()
    # Quitar viñetas/marcadores de lista, pero no números que formen parte del ejercicio (4x8, 400m...).
    line = re.sub(r"^(?:[\-*•]+|\d+[\).\-:](?!\d*\s*[xX×]))\s*", "", line).strip()
    return line


def _split_prompt(prompt: str) -> List[str]:
    raw_parts = re.split(r"[\n;]+", prompt)
    parts: List[str] = []
    for part in raw_parts:
        cleaned = _clean_line(part)
        if not cleaned:
            continue
        match = _BLOCK_HEADER_RE.match(cleaned)
        if match and match.group(2).strip():
            parts.append(f"{match.group(1).strip()}:")
            remainder = match.group(2).strip()
            parts.extend([_clean_line(p) for p in re.split(r",(?=\s*\d+\s*[xX×]|\s*\d+\s*(?:series|rondas|sets|reps?|repeticiones|min|s|seg|km|m)\b)", remainder) if _clean_line(p)])
        else:
            parts.append(cleaned)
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
    rest_match = _REST_RE.search(work)
    rest = _normalize_token(rest_match.group(1)) if rest_match else None
    if rest_match:
        work = (work[: rest_match.start()] + " " + work[rest_match.end() :]).strip(" ,-")

    sets = reps = duration = distance = None
    sets_reps = _SETS_REPS_RE.search(work)
    if sets_reps:
        sets, reps = sets_reps.group(1), sets_reps.group(2)
        work = (work[: sets_reps.start()] + " " + work[sets_reps.end() :]).strip(" ,-")
    else:
        sets_match = _SETS_ONLY_RE.search(work)
        reps_match = _REPS_ONLY_RE.search(work)
        if sets_match:
            sets = sets_match.group(1)
            work = (work[: sets_match.start()] + " " + work[sets_match.end() :]).strip(" ,-")
        if reps_match:
            reps = reps_match.group(1)
            work = (work[: reps_match.start()] + " " + work[reps_match.end() :]).strip(" ,-")

    dist_match = _DISTANCE_RE.search(work)
    if dist_match:
        distance = _normalize_token(dist_match.group(1))
        work = (work[: dist_match.start()] + " " + work[dist_match.end() :]).strip(" ,-")

    dur_match = _DURATION_RE.search(work)
    if dur_match and not _looks_like_rest_only(line, dur_match.group(1)):
        duration = _normalize_token(dur_match.group(1))
        work = (work[: dur_match.start()] + " " + work[dur_match.end() :]).strip(" ,-")

    name = re.sub(r"\b(de|con|a|por)\b", " ", work, flags=re.I)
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
    )


def _looks_like_rest_only(line: str, token: str) -> bool:
    return bool(re.search(rf"\b(?:descanso|rest)\s*(?:de\s*)?{re.escape(token)}\b", line, re.I))


def _default_block_name(index: int) -> str:
    return "Bloque principal" if index == 0 else f"Bloque {index + 1}"


def parse_workout_prompt(prompt: str, title: Optional[str] = None) -> Workout:
    prompt = (prompt or "").strip()
    if not prompt:
        raise ValueError("El prompt de entrenamiento está vacío.")

    lines = _split_prompt(prompt)
    blocks: List[WorkoutBlock] = []
    current = WorkoutBlock(name=_default_block_name(0))
    notes: List[str] = []

    for line in lines:
        if _BLOCK_RE.match(line):
            if current.exercises or current.notes:
                blocks.append(current)
            name = line.rstrip(":").strip().capitalize()
            current = WorkoutBlock(name=name)
            continue

        exercise = _extract_exercise(line)
        if exercise:
            current.exercises.append(exercise)
        else:
            notes.append(line)

    if current.exercises or current.notes or not blocks:
        blocks.append(current)

    if not any(b.exercises for b in blocks):
        # Fallback: tratar el prompt completo como un ejercicio/sesión.
        blocks = [WorkoutBlock(name="Bloque principal", exercises=[Exercise(name=prompt)])]

    workout_title = title or "Entrenamiento generado"
    return Workout(title=workout_title, source_prompt=prompt, blocks=blocks, notes=notes)


def format_workout_text(workout: Workout) -> str:
    return workout.to_telegram_text()
