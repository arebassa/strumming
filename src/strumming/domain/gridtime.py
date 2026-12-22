"""La cuadrícula con el tiempo real de cada posición (siguiendo la deriva del tempo): lógica pura de la línea de tiempo."""
from __future__ import annotations

from typing import Optional

import numpy as np

from . import chords as chordlib
from .grid import BeatPosition, assign_slots, bar_base, position_at, slot_timeline
from .models import Chord, Grid, Strum


class GridTime:
    """Dado un conjunto de rasgueos y una cuadrícula, calcula el instante real de cada posición (`ktimes[j]` = posición `kmin + j`),
    el hueco de cada rasgueo y cómo numerar los compases. Sin cuadrícula, todo queda vacío."""

    def __init__(self, strums: list[Strum] | None = None, grid: Optional[Grid] = None, duration: float = 0.0):
        self.grid = grid
        self.kmin = 0
        self.ktimes = None                 # tiempo real de cada posición de la cuadrícula
        self.idx: list[int] = []           # hueco (posición) de cada rasgueo
        self.slot_times: list[float] = []  # instante ideal de cada rasgueo en la cuadrícula (vista cuantizada)
        self.bar_base = 0                  # para numerar los compases igual que la lista
        if not grid:
            return
        self.kmin, self.ktimes = slot_timeline(strums or [], grid, duration)
        if strums:
            self.idx = assign_slots(strums, grid)
            self.slot_times = [float(self.ktimes[k - self.kmin]) for k in self.idx]
            self.bar_base = bar_base(self.idx, grid)

    @property
    def ready(self) -> bool:
        return bool(self.grid) and self.ktimes is not None

    def position_at(self, t: float) -> Optional[BeatPosition]:
        """Compás / pulso / subdivisión en el instante t (None si no hay cuadrícula)."""
        return position_at(self.kmin, self.ktimes, self.grid, self.bar_base, t) if self.ready else None

    def beat_times(self):
        """Instantes de los pulsos (no de las subdivisiones), siguiendo la deriva del tempo; None sin cuadrícula."""
        if not self.ready:
            return None
        kt = np.asarray(self.ktimes, dtype=float)
        return kt[(self.kmin + np.arange(len(kt))) % self.grid.subdivisions == 0]

    def bar_edges(self) -> dict[int, float]:
        """Instante en que empieza cada compás (numerado como la lista), con el borde final del último: {n: segundos}.
        Los compases que la cuadrícula no cubre por completo no aparecen."""
        if not self.ready:
            return {}
        spb = self.grid.beats_per_bar * self.grid.subdivisions
        kt = self.ktimes
        out: dict[int, float] = {}
        n = 1
        while True:
            j = (n - 1 + self.bar_base) * spb - self.kmin
            if j >= len(kt):
                break
            if j >= 0:
                out[n] = float(kt[j])
            n += 1
        return out

    def bar_beats(self) -> dict[int, tuple[list[float], float]]:
        """Para cada compás completo (numerado como la lista): (instante de cada uno de sus pulsos, instante en que termina)."""
        if not self.ready:
            return {}
        subs = self.grid.subdivisions
        spb = self.grid.beats_per_bar * subs
        kt = self.ktimes
        out: dict[int, tuple[list[float], float]] = {}
        n = 1
        while True:
            j = (n - 1 + self.bar_base) * spb - self.kmin
            if j + spb >= len(kt):
                break
            if j >= 0:
                out[n] = ([float(kt[j + b * subs]) for b in range(self.grid.beats_per_bar)], float(kt[j + spb]))
            n += 1
        return out

    def bar_count(self) -> int:
        """Número de compases completos (con principio y fin conocidos)."""
        e = self.bar_edges()
        return sum(1 for n in e if n + 1 in e)

    def snap(self, t: float) -> float:
        """Pulso más cercano a t (siempre al pulso, no a la subdivisión); t si no hay cuadrícula."""
        bt = self.beat_times()
        return chordlib.snap_time(t, 0, bt) if bt is not None and len(bt) else t

    def bar_times(self, t: float) -> Optional[tuple[list[float], list[tuple]]]:
        """Del compás en el que está t: (instante de cada pulso y el del final; por pulso, dónde caen sus subdivisiones, 0 … 1). None si no se sabe."""
        pos = self.position_at(t)
        if self.bar_extent(t, pos) is None:
            return None
        subs = self.grid.subdivisions
        spb = self.grid.beats_per_bar * subs
        j = (pos.k // spb) * spb - self.kmin
        kt = self.ktimes
        times = [float(kt[j + b * subs]) for b in range(self.grid.beats_per_bar + 1)]
        ticks = [tuple((float(kt[j + b * subs + q]) - times[b]) / (times[b + 1] - times[b]) for q in range(1, subs))
                 for b in range(self.grid.beats_per_bar)]
        return times, ticks

    def bar_extent(self, t: float, pos: Optional[BeatPosition] = None) -> Optional[tuple[float, float]]:
        """(inicio, fin) en segundos del compás en el que está t; None si no se sabe (sin cuadrícula, antes del compás 1 o fuera)."""
        pos = pos or self.position_at(t)
        if pos is None or pos.bar < 1:
            return None
        spb = self.grid.beats_per_bar * self.grid.subdivisions
        kb = (pos.k // spb) * spb
        j0, j1 = kb - self.kmin, kb + spb - self.kmin
        if j0 < 0 or j1 >= len(self.ktimes):
            return None
        return float(self.ktimes[j0]), float(self.ktimes[j1])
