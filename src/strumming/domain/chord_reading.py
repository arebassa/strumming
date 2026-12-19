"""Lo que la capa de vídeo dice de los acordes en un instante: acorde actual, siguiente y acordes del compás (lógica pura)."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

from . import chords as chordlib
from .gridtime import GridTime
from .models import Analysis
from .song_key import effective_key
from .tonality import degree


@dataclass
class ChordInfo:
    label: str                      # acorde actual ("Am", "Acorde 3" o "N.C.")
    since: float                    # s desde el último cambio (para el destello); grande si no hay
    next_label: Optional[str] = None
    next_in: Optional[str] = None   # "2 pulsos", "1,3 s"…
    changed: bool = False           # hubo un cambio reciente (el destello solo se dibuja entonces)
    bar: Optional[list] = None      # acordes del compás: [(etiqueta, inicio 0..1, fin 0..1, "past"|"now"|"next")]
    bar_progress: float = 0.0       # 0..1: por dónde va el compás
    bar_beats: int = 4
    degree: Optional[str] = None    # grado del acorde actual en la tonalidad ("vi"); None si no hay tonalidad o el acorde no tiene grado
    next_degree: Optional[str] = None
    bar_degrees: Optional[list] = None    # los grados de los acordes de `bar`, en el mismo orden (None donde no hay)

    def values(self) -> dict:
        """Lo que vale cada etiqueta de la plantilla del cuadro de acordes (`domain/chord_template`); None = sin valor."""
        return {"current": self.label, "grade": self.degree, "next": self.next_label, "next_grade": self.next_degree, "in": self.next_in}


def song_start(a: Optional[Analysis]) -> float:
    return chordlib.effective_start(a.start, a.strums, a.chords) if a else 0.0


def bar_chords(a: Analysis, gt: GridTime, t: float, cur):
    """Acordes del compás en el que está t: ([(etiqueta, inicio 0..1, fin 0..1, estado)], avance del compás). None si no se sabe."""
    ext = gt.bar_extent(t) if a.grid else None
    if ext is None:
        return None
    t0, t1 = ext
    g = a.grid
    tol = 0.25 * (t1 - t0) / g.beats_per_bar                       # un cambio casi al inicio del compás cuenta como de ese compás
    inside = [s for s in chordlib.segments(a.chords, a.duration, a.start) if s.start < t1 - tol and s.end > t0 + tol]
    if not inside:
        return None
    out = []
    for s in inside:
        lo, hi = max(s.start, t0), min(s.end, t1)
        state = "now" if s.index == cur.index else ("past" if s.start < cur.start else "next")
        out.append((s.label, (lo - t0) / (t1 - t0), (hi - t0) / (t1 - t0), state))
    return out, (t - t0) / (t1 - t0)


def chord_info(a: Optional[Analysis], gt: GridTime, t: float) -> Optional[ChordInfo]:
    """El acorde en el instante t (None si no hay acordes o la canción aún no ha empezado)."""
    if not (a and a.chords):
        return None
    if t < song_start(a) - 1e-6:
        return None                              # aún no ha empezado la canción: la capa no dice nada
    sg = chordlib.segment_at(a.chords, a.duration, t, a.start)
    if sg is None:
        return ChordInfo(label=chordlib.NC, since=1e9)
    key = effective_key(a)

    def grade(label: str) -> Optional[str]:
        return degree(label, key) if key is not None else None

    nx = chordlib.next_segment(a.chords, a.duration, t, a.start)
    n_in = None
    if nx is not None:
        g = a.grid
        p0, p1 = gt.position_at(t), gt.position_at(nx.start + 1e-4)
        if g and p0 and p1:
            beats = max(1, math.ceil((p1.k - p0.k) / g.subdivisions - 1e-6))
            n_in = f"{beats} {'pulso' if beats == 1 else 'pulsos'}"
        else:
            n_in = f"{nx.start - t:.1f} s".replace(".", ",")
    info = ChordInfo(label=sg.label, since=t - sg.start, next_label=nx.label if nx else None, next_in=n_in, changed=True,
                     degree=grade(sg.label), next_degree=grade(nx.label) if nx else None)
    r = bar_chords(a, gt, t, sg)
    if r is not None:
        info.bar, info.bar_progress = r
        info.bar_beats = a.grid.beats_per_bar
        info.bar_degrees = [grade(row[0]) for row in info.bar]
    return info
