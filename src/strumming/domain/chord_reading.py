"""Lo que la capa de vídeo dice de los acordes en un instante: acorde actual, siguiente y acordes del compás (lógica pura)."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

from . import chords as chordlib
from . import playback_sequence as playback
from .chord_row import Row, build_row
from .gridtime import GridTime
from .models import Analysis
from .song_key import effective_key
from .tonality import degree


@dataclass(frozen=True)
class SongChords:
    """Todo lo que la superposición puede llegar a escribir en la canción: con esto se reserva el sitio de cada elemento."""
    currents: tuple = ()        # (nombre, grado, compás)
    nexts: tuple = ()           # (nombre, grado, compás)
    beats: tuple = ()           # (texto de {in}, número de {beats})
    cells: tuple = ()           # (compás, pulso, ((nombre, grado, entra dentro), …)): cada casilla de la fila que tiene algún nombre
    bar_beats: int = 4


@dataclass
class ChordInfo:
    label: str                      # acorde actual ("Am", "Acorde 3" o "N.C.")
    since: float                    # s desde el último cambio (para el destello); grande si no hay
    next_label: Optional[str] = None
    next_in: Optional[str] = None   # "2 pulsos", "1,3 s"…
    changed: bool = False           # hubo un cambio reciente (el destello solo se dibuja entonces)
    next_beats: Optional[str] = None    # "2": los pulsos que faltan, solo el número
    row: Optional[Row] = None           # la fila del compás
    song: Optional[SongChords] = None   # lo de toda la canción, para reservar sitio
    upcoming: tuple = ()                # las filas de los compases que vienen (None: ya no hay nada)
    degree: Optional[str] = None    # grado del acorde actual en la tonalidad ("vi"); None si no hay tonalidad o el acorde no tiene grado
    next_degree: Optional[str] = None

    def values(self) -> dict:
        """Lo que vale cada etiqueta de la plantilla del cuadro de acordes (`domain/chord_template`); None = sin valor."""
        return {"current": self.label, "grade": self.degree, "next": self.next_label, "next_grade": self.next_degree,
                "in": self.next_in, "beats": self.next_beats}


def song_start(a: Optional[Analysis]) -> float:
    return chordlib.effective_start(a.start, a.strums, a.chords) if a else 0.0


def _grader(a: Analysis):
    key = effective_key(a)
    return lambda label: degree(label, key) if key is not None else None


def _beats_left(a: Analysis, gt: GridTime, t: float, when: float) -> Optional[int]:
    """Pulsos que faltan de `t` a `when`; None sin cuadrícula."""
    g = a.grid
    p0, p1 = gt.position_at(t), gt.position_at(when + 1e-4)
    if not (g and p0 and p1):
        return None
    return max(1, math.ceil((p1.k - p0.k) / g.subdivisions - 1e-6))


def _pulses(n: int) -> str:
    return f"{n} {'pulso' if n == 1 else 'pulsos'}"


def bar_row(a: Analysis, gt: GridTime, t: float, segs, active: Optional[int], grade) -> Optional[Row]:
    bar = gt.bar_times(t) if a.grid else None
    if bar is None:
        return None
    return build_row(segs, bar[0], a.grid.subdivisions, t, active, grade, tuple(bar[1]))


def _rows(a: Analysis, gt: GridTime, t: float, segs, active: Optional[int], grade, sequence, at: int, count: int) -> list:
    """La fila del compás que suena y las de los `count - 1` que vienen en la secuencia de reproducción."""
    bars = {n: v for n, v in gt.bar_beats().items() if v[0][0] < a.duration - playback.MIN_PIECE_S} if a.grid else {}    # la cuadrícula sigue más allá del vídeo
    wanted = playback.window(playback.pieces(sequence, bars), sequence.circular, at, t, count)
    out = []
    for i, piece in enumerate(wanted):
        if piece is None:
            out.append(None)
            continue
        times, ticks = gt.bar_times(piece.start + 1e-4) or (None, None)
        if times is None:
            out.append(None)
            continue
        out.append(build_row(segs, times, a.grid.subdivisions, t if i == 0 else piece.start, active if i == 0 else None, grade,
                             tuple(ticks), heard=(piece.start, piece.end), keep_empty=count > 1))
    return out


_SONG_CACHE: dict = {}


def song_chords(a: Analysis, gt: GridTime) -> SongChords:
    """Recorre la canción una vez (se recuerda mientras no cambien los acordes, la cuadrícula ni la tonalidad)."""
    g = a.grid
    key = (tuple((c.time, c.name) for c in a.chords), a.duration, a.start, effective_key(a),
           (g.bpm, g.beats_per_bar, g.first_beat, g.subdivisions) if g else None, id(gt))
    got = _SONG_CACHE.get(key)
    if got is not None:
        return got
    grade = _grader(a)
    segs = chordlib.segments(a.chords, a.duration, a.start)

    def bar_of(when: float) -> Optional[int]:
        p = gt.position_at(when + 1e-4) if g else None
        return p.bar if p else None

    currents = [(s.label, grade(s.label), bar_of(s.start)) for s in segs] or [(chordlib.NC, None, None)]
    beats = []
    top = 1
    for s, nx in zip(segs, segs[1:]):
        n = _beats_left(a, gt, s.start, nx.start)
        if n is None:
            beats.append((f"{nx.start - s.start:.1f} s".replace(".", ","), None))
        else:
            top = max(top, n)
    if segs:                                                  # antes del primer cambio también se avisa
        n = _beats_left(a, gt, song_start(a), segs[0].start)
        top = max(top, n or 1)
    if g:
        beats += [(_pulses(n), str(n)) for n in range(1, top + 1)]
    cells = []
    for number, (times, end) in (gt.bar_beats().items() if g else ()):
        row = build_row(segs, times + [end], g.subdivisions, times[0], None, grade)
        if row is None:
            continue
        for c in range(row.beats):
            items = tuple((i.label, i.degree, i.late) for i in row.items if i.cell == c)
            if items:
                cells.append((number, c + 1, items))
    out = SongChords(tuple(currents), tuple((n, d, b) for n, d, b in currents), tuple(beats), tuple(cells), g.beats_per_bar if g else 4)
    if len(_SONG_CACHE) > 8:
        _SONG_CACHE.clear()
    _SONG_CACHE[key] = out
    return out


def chord_info(a: Optional[Analysis], gt: GridTime, t: float, bars: int = 1) -> Optional[ChordInfo]:
    """El acorde en el instante t (None si no hay acordes o la canción aún no ha empezado). `bars` = cuántos compases se enseñan."""
    if not (a and a.chords):
        return None
    if t < song_start(a) - 1e-6:
        return None                              # aún no ha empezado la canción: la capa no dice nada
    grade = _grader(a)
    segs = chordlib.segments(a.chords, a.duration, a.start)
    sg = chordlib.segment_at(a.chords, a.duration, t, a.start)
    nx = chordlib.next_segment(a.chords, a.duration, t, a.start)
    info = ChordInfo(label=sg.label if sg else chordlib.NC, since=t - sg.start if sg else 1e9, changed=sg is not None,
                     degree=grade(sg.label) if sg else None)
    if nx is not None:
        info.next_label, info.next_degree = nx.label, grade(nx.label)
        n = _beats_left(a, gt, t, nx.start)
        if n is None:
            info.next_in = f"{nx.start - t:.1f} s".replace(".", ",")
        else:
            info.next_in, info.next_beats = _pulses(n), str(n)
    if bars > 1:
        rows = _rows(a, gt, t, segs, sg.index if sg else None, grade, playback.SONG, 0, bars)
        info.row, info.upcoming = rows[0], tuple(rows[1:])
    else:
        info.row = bar_row(a, gt, t, segs, sg.index if sg else None, grade)
    info.song = song_chords(a, gt)
    return info
