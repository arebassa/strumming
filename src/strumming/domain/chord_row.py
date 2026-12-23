"""La fila del compás (PRD 0021): qué acorde va en la casilla de cada pulso y cuánto dura, en unidades de pulso. Lógica pura.

Las posiciones se miden en pulsos desde el principio del compás (0 … n) y se calculan con la duración real de cada pulso, así que todos miden lo
mismo en pantalla aunque el tempo varíe. La tolerancia solo decide en qué casilla se escribe un nombre y si se marca como «entra dentro del pulso»:
los tramos de la línea, el acorde activo y las marcas guardadas usan el instante real."""
from __future__ import annotations

from dataclasses import dataclass
from typing import NamedTuple, Optional, Sequence

TOLERANCE_S = 0.040          # hasta aquí antes o después de un pulso, el cambio cuenta como en el pulso


class RowItem(NamedTuple):
    label: str
    degree: Optional[str]
    start: float            # en pulsos, recortado al compás
    end: float
    cell: int               # casilla donde se escribe el nombre; -1 = no se escribe en este compás (solo su tramo en la línea)
    late: bool              # entra dentro del pulso (se escribe con «›»)
    active: bool


@dataclass(frozen=True)
class Row:
    beats: int
    items: tuple                 # RowItem, en orden
    beat: int                    # pulso que suena (0 … beats-1)
    ticks: tuple                 # por cada pulso, las posiciones (0 … 1) de sus subdivisiones internas
    audible: Optional[tuple] = None     # (primer pulso, el siguiente al último) que suenan; None = el compás entero

    @property
    def changing(self) -> tuple:
        """Los pulsos con un cambio dentro."""
        return tuple(sorted({i.cell for i in self.items if i.late and i.cell >= 0}))


def tolerance(beat_s: float, subdivisions: int) -> float:
    """40 ms, y nunca más de media subdivisión."""
    return min(TOLERANCE_S, beat_s / max(subdivisions, 1) / 2)


def position(times: Sequence[float], t: float) -> float:
    """El instante `t` en pulsos desde `times[0]`; `times` son los pulsos del compás y su final."""
    n = len(times) - 1
    if t <= times[0]:
        return 0.0
    for b in range(n):
        if t < times[b + 1]:
            return b + (t - times[b]) / (times[b + 1] - times[b])
    return float(n)


def build_row(segments, times: Sequence[float], subdivisions: int, t: float, active: Optional[int],
              degree=lambda label: None, ticks: Optional[tuple] = None, heard: Optional[tuple] = None,
              keep_empty: bool = False) -> Optional[Row]:
    """La fila del compás cuyos pulsos son `times` (n+1 instantes) en el instante `t`. `segments` = los tramos de acorde de la canción
    (`domain/chords.segments`) y `active`, el índice del que suena. None si en el compás no hay ningún nombre que escribir (salvo con
    `keep_empty`). `heard` = (desde, hasta) si del compás solo suena esa parte: la primera casilla que suena lleva el acorde vigente."""
    n = len(times) - 1
    t0, t1 = times[0], times[n]
    tol = tolerance((t1 - t0) / n, subdivisions)
    lo, hi = t0, t1
    if heard is not None:
        lo = heard[0] if heard[0] > t0 + tol else t0
        hi = heard[1] if heard[1] < t1 - tol else t1
    first = min(int(position(times, lo + tol)), n - 1) if lo > t0 else 0
    last = min(int(position(times, hi - tol - 1e-6)) + 1, n) if hi < t1 else n
    items = []
    for s in segments:
        if s.end <= lo + 1e-6 or s.start >= hi - 1e-6:
            continue
        cell, late = -1, False
        if s.end > lo + tol + 1e-6 and s.start < hi - tol - 1e-6:
            if s.start <= lo + tol + 1e-6:
                cell = first
            else:
                near = next((b for b in range(1, n) if abs(s.start - times[b]) <= tol + 1e-6), None)
                if near is not None:
                    cell = near
                else:
                    cell, late = min(int(position(times, s.start)), n - 1), True
        items.append(RowItem(s.label, degree(s.label), position(times, max(s.start, lo) if lo > t0 else s.start),
                             position(times, min(s.end, hi) if hi < t1 else s.end), cell, late, s.index == active))
    if not keep_empty and not any(i.cell >= 0 for i in items):
        return None
    if ticks is None:
        ticks = tuple(tuple(q / subdivisions for q in range(1, subdivisions)) for _ in range(n))
    return Row(n, tuple(items), min(int(position(times, t)), n - 1), ticks, (first, last) if (first, last) != (0, n) else None)
