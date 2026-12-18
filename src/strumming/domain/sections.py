"""Secciones de la canción (ver CONTEXT.md): intervalos de compases consecutivos con nombre. Reglas puras, sin Qt ni ficheros.

Los compases se numeran como en la lista y la línea de tiempo (1 = el primero con rasgueos). Una sección guarda números de compás,
no segundos: si cambia la cuadrícula, se mueve con ella."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

import numpy as np

SUGGESTED = ("Intro", "Verso", "Estribillo", "Puente", "Solo", "Final")
LOOP_NAME = "Bucle"              # nombre automático de la sección que crea «Marcar bucle»: «Bucle 1», «Bucle 2»…
START_TOLERANCE_S = 1.0          # «sección anterior» a menos de esto de su inicio salta a la anterior, no a este mismo inicio


@dataclass
class Section:
    name: str
    first: int          # primer compás (incluido)
    last: int           # último compás (incluido)

    @property
    def bars(self) -> int:
        return self.last - self.first + 1

    def to_dict(self) -> dict:
        return {"name": self.name, "first": self.first, "last": self.last}

    @staticmethod
    def from_dict(d: dict) -> "Section":
        return Section(str(d["name"]), int(d["first"]), int(d["last"]))


def ordered(sections: list[Section]) -> list[Section]:
    return sorted(sections, key=lambda s: (s.first, s.last))


def round_loop(loop: tuple[float, float], edges: dict[int, float]) -> Optional[tuple[int, int]]:
    """Compases (primero, último) que mejor representan un bucle en segundos.

    `edges[n]` = instante en que empieza el compás n; el último compás tiene además su borde final (`edges[último + 1]`).
    El inicio se lleva al compás más cercano y el final al compás cuyo fin está más cerca; ocupa al menos un compás.
    None si no hay compases."""
    nums = sorted(edges)
    bars = [n for n in nums if n + 1 in edges]
    if not bars:
        return None
    a, b = loop
    first = min(bars, key=lambda n: (abs(edges[n] - a), n))
    last = min(bars, key=lambda n: (abs(edges[n + 1] - b), n))
    return first, max(first, last)


def bars_between_marks(t0: float, t1: float, edges: dict[int, float]) -> Optional[tuple[int, int]]:
    """Compases (primero, último) de un bucle marcado con dos clics (el inicio y el final).

    Las marcas valen en cualquier orden (si el final cae antes que el inicio se intercambian) y se redondean como cualquier bucle: cada
    extremo al compás más cercano, mínimo un compás (dos clics en el mismo sitio son ese compás). None si no hay compases."""
    return round_loop((min(t0, t1), max(t0, t1)), edges)


def next_loop_name(sections: list[Section]) -> str:
    """Nombre automático del bucle que se guarda: «Bucle 1», «Bucle 2»… el primer número que ninguna sección usa (el de un bucle borrado o
    renombrado vuelve a estar libre)."""
    used = {s.name for s in sections}
    n = 1
    while f"{LOOP_NAME} {n}" in used:
        n += 1
    return f"{LOOP_NAME} {n}"


def overlapping(sections: list[Section], first: int, last: int, ignore: Optional[Section] = None) -> Optional[Section]:
    """La primera sección que comparte algún compás con first–last (o None)."""
    for s in ordered(sections):
        if s is not ignore and not (last < s.first or first > s.last):
            return s
    return None


def section_at(sections: list[Section], bar: Optional[int]) -> Optional[Section]:
    if bar is None:
        return None
    return next((s for s in sections if s.first <= bar <= s.last), None)


def next_start(sections: list[Section], t: float, start_of: Callable[[Section], float], eps: float = 0.05) -> Optional[Section]:
    """Primera sección que empieza después de t."""
    for s in ordered(sections):
        if start_of(s) > t + eps:
            return s
    return None


def previous_start(sections: list[Section], t: float, start_of: Callable[[Section], float],
                   tolerance: float = START_TOLERANCE_S) -> Optional[Section]:
    """Sección a la que lleva «anterior»: la que contiene a t si estás más allá de su inicio, y si no, la anterior a ella."""
    best = None
    for s in ordered(sections):
        if start_of(s) < t - tolerance:
            best = s
    return best


def fit_to_bars(sections: list[Section], n_bars: int) -> tuple[list[Section], list[Section], list[Section]]:
    """Ajusta las secciones a una canción con `n_bars` compases: (resultado, recortadas, eliminadas).

    Se recorta la que se sale por el final y se elimina la que queda entera fuera."""
    result, clipped, removed = [], [], []
    for s in ordered(sections):
        if s.first > n_bars:
            removed.append(s)
        elif s.last > n_bars:
            clipped.append(s)
            result.append(Section(s.name, s.first, n_bars))
        else:
            result.append(s)
    return result, clipped, removed


def color_slots(sections: list[Section]) -> list[int]:
    """Índice de color de cada sección (en el orden de `ordered`): mismo nombre, o misma primera palabra, mismo color."""
    seen: list[str] = []
    out = []
    for s in ordered(sections):
        key = s.name.strip().split(" ")[0].lower() if s.name.strip() else ""
        if key not in seen:
            seen.append(key)
        out.append(seen.index(key))
    return out


def suggested_names(sections: list[Section]) -> list[str]:
    """Nombres ya usados (por orden de aparición) y después los habituales que aún no se usaron."""
    used: list[str] = []
    for s in ordered(sections):
        if s.name not in used:
            used.append(s.name)
    return used + [n for n in SUGGESTED if n not in used]


def describe(s: Section) -> str:
    return f"compás {s.first}" if s.first == s.last else f"compases {s.first}–{s.last}"
