"""Lo que hay que saber de la canción en cada fotograma de una exportación, sin ventana: la usan la app y la línea de comandos."""
from __future__ import annotations

import dataclasses
from typing import Optional

from ..domain import chords as chordlib
from ..domain import click as clickmod
from ..domain.chord_reading import chord_info, song_start
from ..domain.gridtime import GridTime
from ..domain.models import Analysis
from ..domain.sections import name_at


def overlay_state(a: Optional[Analysis], gt: GridTime, t: float, bars: int = 1, sequence=None, at: int = 0):
    """(posición de la cuadrícula, información de acorde) en el instante t del vídeo original: lo mismo que dibuja la pantalla."""
    started = t >= song_start(a) - 1e-6                      # antes del inicio de la canción no se dibuja nada
    pos = gt.position_at(t) if (a and a.grid and started) else None
    if pos is not None and pos.bar >= 1:
        pos = dataclasses.replace(pos, section=name_at(a.sections, pos.bar, t))
    return pos, chord_info(a, gt, t, bars, sequence, at)


def click_events(a: Optional[Analysis], gt: GridTime, settings: Optional[clickmod.ClickSettings], t0: float, t1: Optional[float]) -> list:
    """Disparos del clic de [t0, t1) del vídeo original, para mezclarlos al exportar."""
    if not (a and a.grid and settings and gt.ready):
        return []
    return clickmod.click_events(gt.ktimes, gt.kmin, settings, anchored=a.grid.anchored, song_start=song_start(a),
                                 t0=t0, t1=a.duration if t1 is None else t1)


def trace(a: Analysis, gt: GridTime, snap_chords: bool) -> dict:
    """Lo que la exportación usa de verdad de la canción, para auditarlo (se llama después de `open_in_memory`)."""
    grid = None
    if gt.ready:
        grid = {**a.grid.to_dict(), "song_start": song_start(a), "kmin": int(gt.kmin), "bar_base": int(gt.bar_base), "times": [float(t) for t in gt.ktimes]}
    return {"snap_chords": bool(snap_chords), "chords": [c.to_dict() for c in chordlib.sorted_chords(a.chords)], "grid": grid}


def open_in_memory(a: Analysis, snap_chords: bool) -> GridTime:
    """Lo que la app hace al abrir una canción y afecta a lo que se ve (pegar al pulso los cambios casi en él), sin guardar nada."""
    gt = GridTime(a.strums, a.grid, a.duration)
    if snap_chords:
        chordlib.glue_to_beats(a.chords, gt.beat_times())
    return gt
