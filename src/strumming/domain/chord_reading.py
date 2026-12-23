"""Lo que la capa de vídeo dice de los acordes en un instante: acorde actual, siguiente y acordes del compás (lógica pura)."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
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


_PIECES_CACHE: dict = {}


def _pieces(a: Analysis, gt: GridTime, sequence) -> list:
    """Los trozos de compás de la secuencia (se recuerdan: una exportación pregunta por cada fotograma)."""
    g = a.grid
    key = (sequence, id(gt), a.duration, (g.bpm, g.beats_per_bar, g.first_beat, g.subdivisions) if g else None)
    got = _PIECES_CACHE.get(key)
    if got is None:
        bars = {n: v for n, v in gt.bar_beats().items() if v[0][0] < a.duration - playback.MIN_PIECE_S} if g else {}    # la cuadrícula sigue más allá del vídeo
        if len(_PIECES_CACHE) > 16:
            _PIECES_CACHE.clear()
        got = _PIECES_CACHE[key] = playback.pieces(sequence, bars)
    return got


def _rows(a: Analysis, gt: GridTime, t: float, segs, active: Optional[int], grade, sequence, at: int, count: int) -> list:
    """La fila del compás que suena y las de los `count - 1` que vienen en la secuencia de reproducción."""
    wanted = playback.window(_pieces(a, gt, sequence), sequence.circular, at, t, count)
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


def _same_stretch(a_end: float, b_start: float) -> bool:
    return abs(a_end - b_start) < playback.EPS


def _label_at(segs, t: float) -> str:
    return next((s.label for s in reversed(segs) if s.start <= t + 1e-6), chordlib.NC)


def next_in_sequence(segs, sequence, at: int, t: float) -> Optional[tuple]:
    """El primer cambio de acorde que se va a oír después de `t` (en el tramo `at`): (nombre, [(desde, hasta), …] que se recorre hasta él), o
    None. Saltar de un tramo a otro (la vuelta de un bucle) solo cuenta como cambio si el nombre es otro."""
    spans, ranges = sequence.spans, []
    here, origin, previous = at, t, None
    for step in range(len(spans) + 1):
        a, b = spans[here]
        jump = previous is not None and not _same_stretch(previous, a)
        if jump and _label_at(segs, a) != _label_at(segs, previous - 1e-3):
            return _label_at(segs, a), ranges
        floor = a - 1e-6 if previous is not None and not jump else max(origin, a) + 1e-6
        found = next((s for s in segs if floor < s.start < b - 1e-6 and s.label != (_label_at(segs, a) if jump and s.start <= a + 1e-3 else None)), None)
        if found is not None:
            return found.label, ranges + [(origin, found.start)]
        ranges.append((origin, b))
        previous = b
        here += 1
        if here == len(spans):
            if not sequence.circular:
                return None
            here = 0
        origin = spans[here][0]
    return None


def _distance(a: Analysis, gt: GridTime, ranges: list) -> tuple[str, Optional[str]]:
    """(texto de {in}, número de {beats}) de lo que se recorre hasta un cambio."""
    g = a.grid
    units = 0
    for i, (x, y) in enumerate(ranges):
        p0, p1 = (gt.position_at(x if i == 0 else x + 1e-4), gt.position_at(y + 1e-4)) if g else (None, None)
        if not (p0 and p1):
            return f"{sum(q - p for p, q in ranges):.1f} s".replace(".", ","), None
        units += p1.k - p0.k
    n = max(1, math.ceil(units / g.subdivisions - 1e-6))
    return _pulses(n), str(n)


def _jumped_in(segs, sequence, at: int) -> Optional[float]:
    """Si al entrar en este tramo se ha saltado desde otro sitio y el acorde es distinto: el instante del salto."""
    a = sequence.spans[at][0]
    if at == 0 and not sequence.circular:
        return None
    end = sequence.spans[at - 1][1]
    if _same_stretch(end, a) or a <= 0:
        return None
    return a if _label_at(segs, a) != _label_at(segs, end - 1e-3) else None


_TOP_CACHE: dict = {}


def _sequence_beats(a: Analysis, gt: GridTime, segs, sequence, song: SongChords) -> SongChords:
    """El sitio de los pulsos restantes tiene que valer también para lo que la secuencia pueda contar (a través de un salto)."""
    if not a.grid:
        return song
    key = (sequence, song)
    got = _TOP_CACHE.get(key)
    if got is None:
        top = 0
        for at, (x, y) in enumerate(sequence.spans):
            for t in [x] + [s.start for s in segs if x < s.start < y]:
                found = next_in_sequence(segs, sequence, at, t)
                n = _distance(a, gt, found[1])[1] if found and found[1] else None
                top = max(top, int(n or 0))
        have = {n for _text, n in song.beats}
        got = replace(song, beats=song.beats + tuple((_pulses(n), str(n)) for n in range(1, top + 1) if str(n) not in have))
        if len(_TOP_CACHE) > 16:
            _TOP_CACHE.clear()
        _TOP_CACHE[key] = got
    return got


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


def chord_info(a: Optional[Analysis], gt: GridTime, t: float, bars: int = 1, sequence=None, at: int = 0) -> Optional[ChordInfo]:
    """El acorde en el instante t (None si no hay acordes o la canción aún no ha empezado). `bars` = cuántos compases se enseñan.
    `sequence` = la secuencia de reproducción y `at` el tramo que suena; None = la canción de principio a fin."""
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
    if sequence is None:
        if nx is not None:
            info.next_label, info.next_degree = nx.label, grade(nx.label)
            n = _beats_left(a, gt, t, nx.start)
            if n is None:
                info.next_in = f"{nx.start - t:.1f} s".replace(".", ",")
            else:
                info.next_in, info.next_beats = _pulses(n), str(n)
    else:
        a0, b0 = sequence.spans[at]
        t = min(max(t, a0), b0 - 1e-6)
        found = next_in_sequence(segs, sequence, at, t)
        if found is not None:
            info.next_label, info.next_degree = found[0], grade(found[0])
            if found[1]:
                info.next_in, info.next_beats = _distance(a, gt, found[1])
        landed = _jumped_in(segs, sequence, at)
        if landed is not None and (sg is None or sg.start < landed):
            info.since, info.changed = t - landed, True
    if bars > 1 or sequence is not None:
        rows = _rows(a, gt, t, segs, sg.index if sg else None, grade, sequence or playback.SONG, at, bars)
        info.row, info.upcoming = rows[0], tuple(rows[1:])
    else:
        info.row = bar_row(a, gt, t, segs, sg.index if sg else None, grade)
    info.song = song_chords(a, gt)
    if sequence is not None:
        info.song = _sequence_beats(a, gt, segs, sequence, info.song)
    return info
