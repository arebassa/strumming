"""Los acordes de cada compás (lógica pura): de los tramos de acorde a «qué acorde suena en cada pulso y en cada compás».

Cada cambio de acorde se redondea al pulso más cercano: el acorde de un pulso es el del último tramo que empieza antes de la mitad
de ese pulso. Así un cambio marcado un poco tarde cuenta como en el pulso en que se oye, un acorde de menos de un pulso no aparece y,
si dos cambios caen en el mismo pulso, gana el último. Sobre esto se escriben los bloques de acordes de la letra (`chordpro.py`)."""
from __future__ import annotations

from typing import Optional

from . import chords as chordlib
from .models import Chord

UNNAMED = "?"


def beat_chords(beats: list[float], end: float, segs: list[chordlib.Segment]) -> list[str]:
    """El acorde de cada pulso de un compás (redondeo al pulso más cercano)."""
    out = []
    for b, t in enumerate(beats):
        nxt = beats[b + 1] if b + 1 < len(beats) else end
        probe = t + (nxt - t) / 2 - 1e-9
        cur = None
        for sg in segs:
            if sg.start <= probe:
                cur = sg
            else:
                break
        out.append(chordlib.NC if cur is None else (cur.name or UNNAMED))
    return out


def bar_runs(bars: dict[int, tuple[list[float], float]], chords: list[Chord], duration: float, start: Optional[float]) -> dict[int, list[str]]:
    """Los acordes de cada compás en orden, sin repetir el que sigue igual ({n.º de compás: ['Am', 'G']}).

    `bars` = {n.º de compás: (instantes de sus pulsos, instante en que termina)}. `N.C.` = sin acorde, `?` = tramo sin nombre."""
    segs = chordlib.segments(chords, duration, start)
    out = {}
    for n, (beats, end) in bars.items():
        per = beat_chords(beats, end, segs)
        out[n] = [c for i, c in enumerate(per) if i == 0 or c != per[i - 1]]
    return out


def can_paste(chords: list[Chord], start: Optional[float], duration: float, has_grid: bool) -> tuple[bool, str]:
    """(¿se pueden calcular los acordes de cada compás?, el motivo si no)."""
    if not has_grid:
        return False, "Hace falta una cuadrícula (tempo) para repartir los acordes en compases."
    if not any(sg.name for sg in chordlib.segments(chords, duration, start)):
        return False, "Aún no hay acordes con nombre."
    return True, ""
