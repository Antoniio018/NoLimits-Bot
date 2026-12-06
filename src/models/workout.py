"""Modelos de datos intermedios para entrenamientos generados por prompt."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


def exercise_key(block_index: int, exercise_index: int) -> str:
    """Clave estable que identifica un ejercicio dentro de un Workout."""
    return f"{block_index}:{exercise_index}"


@dataclass
class Exercise:
    name: str
    sets: Optional[str] = None
    reps: Optional[str] = None
    duration: Optional[str] = None
    distance: Optional[str] = None
    rest: Optional[str] = None
    notes: Optional[str] = None
    intensity: Optional[str] = None
    load: Optional[str] = None
    superset: Optional[str] = None
    superset_order: Optional[int] = None

    def summary_parts(self) -> List[str]:
        parts: List[str] = []
        if self.sets and self.reps:
            parts.append(f"{self.sets} x {self.reps}")
        elif self.sets:
            parts.append(f"{self.sets} series")
        elif self.reps:
            parts.append(f"{self.reps} reps")
        if self.duration:
            parts.append(self.duration)
        if self.distance:
            parts.append(self.distance)
        if self.rest:
            parts.append(f"descanso {self.rest}")
        if self.notes:
            parts.append(self.notes)
        if self.load:
            parts.append(self.load)
        if self.intensity:
            parts.append(self.intensity)
        return parts

    @property
    def display_name(self) -> str:
        if not self.superset:
            return self.name
        etiqueta = (
            f"{self.superset}{self.superset_order}"
            if self.superset_order is not None
            else self.superset
        )
        return f"{etiqueta}: {self.name}"

    def to_telegram_line(self) -> str:
        details = self.summary_parts()
        if details:
            return f"- {self.display_name} ({'; '.join(details)})"
        return f"- {self.display_name}"


@dataclass
class WorkoutBlock:
    name: str
    exercises: List[Exercise] = field(default_factory=list)
    notes: Optional[str] = None
    rounds: Optional[str] = None
    format: Optional[str] = None
    time_limit: Optional[str] = None


@dataclass
class Workout:
    title: str
    source_prompt: str
    blocks: List[WorkoutBlock] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)

    def to_telegram_text(self) -> str:
        lines: List[str] = [f"🏋️ {self.title}"]
        for block in self.blocks:
            lines.append("")
            cabecera = block.name
            metadatos = []
            if block.format:
                metadatos.append(block.format)
            if block.time_limit:
                metadatos.append(block.time_limit)
            if block.rounds:
                metadatos.append(f"{block.rounds} rondas")
            if metadatos:
                cabecera += f" ({'; '.join(metadatos)})"
            lines.append(f"{cabecera}:")
            if block.notes:
                lines.append(f"  Nota: {block.notes}")
            for exercise in block.exercises:
                lines.append(f"  {exercise.to_telegram_line()}")
        if self.notes:
            lines.append("")
            lines.append("Notas:")
            for note in self.notes:
                lines.append(f"- {note}")
        return "\n".join(lines).strip()
