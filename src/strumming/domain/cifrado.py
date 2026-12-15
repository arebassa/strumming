"""El cifrado: los acordes de la canción escritos compás a compás, `| G | C | F | G C |` (lógica pura). Ver «Cifrado» en CONTEXT.md.

Cada cambio de acorde se redondea al pulso más cercano: el acorde de un pulso es el del último tramo que empieza antes de la mitad
de ese pulso. Así un cambio marcado un poco tarde cuenta como en el pulso en que se oye, un acorde de menos de un pulso no aparece y,
si dos cambios caen en el mismo pulso, gana el último."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from . import chords as chordlib
from .models import Chord
from .sections import Section

UNNAMED = "?"
LINE_CHOICES = (2, 4, 6, 8)
DEFAULT_PER_LINE = 4


@dataclass
class CifradoOptions:
    per_line: int = DEFAULT_PER_LINE
    show_beats: bool = False                  # marcar en qué pulso entra cada acorde de un compás con varios (`G . C .`)
    chosen: Optional[set[int]] = None         # índices (en orden de la canción) de las secciones a incluir; None = toda la canción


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
    """Los acordes de cada compás en orden, sin repetir el que sigue igual ({n.º de compás: ['Am', 'G']})."""
    segs = chordlib.segments(chords, duration, start)
    out = {}
    for n, (beats, end) in bars.items():
        per = beat_chords(beats, end, segs)
        out[n] = [c for i, c in enumerate(per) if i == 0 or c != per[i - 1]]
    return out


def bar_cell(per_beat: list[str], show_beats: bool) -> str:
    runs = [c for i, c in enumerate(per_beat) if i == 0 or c != per_beat[i - 1]]
    if len(runs) == 1:
        return runs[0]
    if not show_beats:
        return " ".join(runs)
    return " ".join(c if (i == 0 or c != per_beat[i - 1]) else "." for i, c in enumerate(per_beat))


def blocks(n_bars: int, sections: list[Section], chosen: Optional[set[int]]) -> list[tuple[Optional[str], list[int]]]:
    """Los bloques de compases a escribir, en orden: (título de la sección o None, números de compás)."""
    secs = sorted(sections, key=lambda s: s.first)
    all_chosen = chosen is None or chosen >= set(range(len(secs)))
    out: list[tuple[Optional[str], list[int]]] = []
    bar = 1
    for i, sc in enumerate(secs):
        if sc.first > bar and all_chosen:
            out.append((None, list(range(bar, min(sc.first, n_bars + 1)))))
        if i in (range(len(secs)) if chosen is None else chosen):
            bars = [n for n in range(sc.first, sc.last + 1) if n <= n_bars]
            if bars:
                out.append((sc.name, bars))
        bar = max(bar, sc.last + 1)
    if bar <= n_bars and all_chosen:
        out.append((None, list(range(bar, n_bars + 1))))
    return [b for b in out if b[1]]


def cifrado(bars: dict[int, tuple[list[float], float]], chords: list[Chord], duration: float, start: Optional[float],
            sections: list[Section], opts: Optional[CifradoOptions] = None) -> str:
    """El texto del cifrado. `bars` = {n.º de compás: (instantes de sus pulsos, instante en que termina)}. Vacío si no hay qué escribir."""
    opts = opts or CifradoOptions()
    per = opts.per_line if opts.per_line > 0 else DEFAULT_PER_LINE
    segs = chordlib.segments(chords, duration, start)
    n_bars = max(bars) if bars else 0
    cells = {n: bar_cell(beat_chords(b, e, segs), opts.show_beats) for n, (b, e) in bars.items()}
    paragraphs = []
    for title, nums in blocks(n_bars, sections, opts.chosen):
        lines = [title] if title else []
        for k in range(0, len(nums), per):
            lines.append("| " + " | ".join(cells[n] for n in nums[k:k + per] if n in cells) + " |")
        paragraphs.append("\n".join(lines))
    return "\n\n".join(paragraphs) + "\n" if paragraphs else ""


def can_write(chords: list[Chord], start: Optional[float], duration: float, has_grid: bool) -> tuple[bool, str]:
    """(¿hay algo que escribir?, el motivo si no)."""
    if not has_grid:
        return False, "Hace falta una cuadrícula (tempo) para repartir los acordes en compases."
    if not any(sg.name for sg in chordlib.segments(chords, duration, start)):
        return False, "Aún no hay acordes con nombre."
    return True, ""
