"""La app propone la tonalidad de una canción a partir de los acordes que la persona ha nombrado (lógica pura).

Es una heurística, no una verdad: de las 84 tonalidades posibles (12 tónicas × 7 modos) gana la que más puntos suma por cuánto de lo que suena cae en su
escala, cuánto tiempo está sobre su acorde de tónica y si la canción empieza y acaba en él. Las que quedan a menos de `TIE` puntos de la ganadora se ofrecen
como alternativas (casi siempre, las mismas notas con otra tónica). Con tonalidades que comparten notas puede fallar: para eso está la corrección de la persona."""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Optional, Sequence

from .tonality import MODES, SCALES, TONICS, ChordName, Key, parse_chord

TIE = 0.05                  # una tonalidad a menos de estos puntos de la ganadora «también encaja»
MAX_ALSO = 3                # y se ofrecen como mucho tres
MIN_DISTINCT = 2            # hacen falta al menos dos acordes distintos que se lean
TONIC_TIME, FIRST, LAST = 0.5, 0.2, 0.2        # puntos por el tiempo sobre el acorde de tónica (en proporción) y por empezar y por acabar en él
PRIOR = {"ionian": 0.05, "aeolian": 0.05}      # una pizca de preferencia por mayor y menor: otro modo solo gana con evidencia
TONIC_QUALITY = {"ionian": "major", "lydian": "major", "mixolydian": "major",
                 "dorian": "minor", "phrygian": "minor", "aeolian": "minor", "locrian": "dim"}      # calidad del acorde de tónica de cada modo
_EPS = 1e-9


@dataclass(frozen=True)
class Proposal:
    key: Key                    # la tonalidad más probable
    also_fit: tuple = ()        # las que casi empatan con ella (como mucho `MAX_ALSO`), de más a menos puntos


# ───────────────────────── las notas de un acorde

_TRIADS = {"major": (0, 4, 7), "minor": (0, 3, 7), "dim": (0, 3, 6), "aug": (0, 4, 8)}
_ADDED = {2: 2, 4: 5, 6: 9, 9: 2, 11: 5, 13: 9}          # `add9` añade la novena (2 semitonos sobre la raíz, una octava más arriba), etc.
_EXTENSION = {9: 2, 11: 5, 13: 9}


@lru_cache(maxsize=2048)
def chord_tones(chord: ChordName) -> frozenset:
    """Las notas del acorde (alturas 0–11): la tríada de su calidad con lo que diga el sufijo (`sus`, `b5`, sexta, séptima, novena…) y el bajo."""
    tail = chord.tail.replace("♭", "b").replace("♯", "#")
    tones = set(_TRIADS[chord.quality])
    for number in re.findall(r"add(\d+)", tail):
        if int(number) in _ADDED:
            tones.add(_ADDED[int(number)])
    tail = re.sub(r"add\d+", "", tail)
    if "sus2" in tail:
        tones -= {3, 4}; tones.add(2)
    elif "sus" in tail:
        tones -= {3, 4}; tones.add(5)
    if "b5" in tail or "ø" in tail:
        tones.discard(7); tones.add(6)
    elif "#5" in tail:
        tones.discard(7); tones.add(8)
    if "ø" in tail:
        tones.add(10)
    major_seventh = re.search(r"(?:maj|M)\d", tail) is not None
    for accidental, digits in re.findall(r"([b#]?)(\d+)", tail):
        number = int(digits)
        if number == 6:
            tones.add(9)
        elif number in (7, 9, 11, 13):
            tones.add(11 if major_seventh else 9 if chord.quality == "dim" else 10)       # la séptima de un disminuido es la disminuida
            if number in _EXTENSION:
                tones.add((_EXTENSION[number] + {"b": -1, "#": 1}.get(accidental, 0)) % 12)
    notes = {(chord.root + t) % 12 for t in tones}
    if chord.bass is not None:
        notes.add(chord.bass)
    return frozenset(notes)


# ───────────────────────── cómo se escribe la tónica

_NAMES = ("C", "D♭", "D", "E♭", "E", "F", "F♯", "G", "A♭", "A", "B♭", "B")
_MINOR_NAMES = {1: "C♯", 8: "G♯"}


def default_tonic(pc: int, mode: str) -> str:
    """La grafía de siempre de una tónica: con bemoles en los modos mayores (D♭, A♭) y con sostenidos en los menores (C♯, G♯)."""
    if TONIC_QUALITY[mode] == "major":
        return _NAMES[pc]
    return _MINOR_NAMES.get(pc, _NAMES[pc])


def tonic_spelling(pc: int, mode: str, chords: Sequence[tuple]) -> str:
    """Cómo se escribe la tónica: como la escribió la persona en su acorde sobre esa nota (el de la calidad de la tónica del modo y, entre esos, el que más
    suena) si es una de las diecisiete; si no, la de siempre. `chords`: (acorde leído, duración)."""
    quality = TONIC_QUALITY[mode]
    time: dict = {}
    for chord, weight in chords:
        if chord.root == pc and chord.spelling in TONICS:
            k = (chord.quality == quality, chord.spelling)
            time[k] = time.get(k, 0.0) + weight
    if not time:
        return default_tonic(pc, mode)
    return max(time.items(), key=lambda item: (item[0][0], item[1]))[0][1]


# ───────────────────────── la propuesta

def _is_tonic(chord: ChordName, pc: int, quality: str) -> bool:
    return chord.root == pc and chord.quality == quality


def _read(chords: Sequence[tuple]) -> list:
    """Los acordes que se leen, como (acorde, duración): una duración negativa cuenta como cero y, si ninguno dura nada, todos pesan lo mismo."""
    song = []
    for name, duration in chords:
        chord = parse_chord(name)
        if chord is not None:
            song.append((chord, max(float(duration), 0.0)))
    if sum(w for _c, w in song) <= 0:
        song = [(c, 1.0) for c, _w in song]
    return song


def _score(song: list, pc: int, mode: str) -> float:
    """Los puntos de la tonalidad (tónica `pc`, `mode`) para la canción `song` (de `_read`): cuánto de cada acorde cae en su escala (ponderado por lo que
    dura), el tiempo que pasa sobre el acorde de tónica, si empieza y si acaba en él, y una pizca de preferencia por mayor y menor."""
    quality = TONIC_QUALITY[mode]
    scale = {(pc + x) % 12 for x in SCALES[mode]}
    total = fit = on_tonic = 0.0
    for chord, w in song:
        notes = chord_tones(chord)
        total += w
        fit += w * len(notes & scale) / len(notes)
        if _is_tonic(chord, pc, quality):
            on_tonic += w
    score = (fit + TONIC_TIME * on_tonic) / total + PRIOR.get(mode, 0.0)
    return score + FIRST * _is_tonic(song[0][0], pc, quality) + LAST * _is_tonic(song[-1][0], pc, quality)


def score(chords: Sequence[tuple], key: Key) -> float:
    """Los puntos que suma una tonalidad para una canción (`chords`: (nombre, duración)); más es mejor. `0.0` si no hay ningún acorde que se lea."""
    song = _read(chords)
    return _score(song, key.pc, key.mode) if song else 0.0


def propose(chords: Sequence[tuple]) -> Optional[Proposal]:
    """La tonalidad más probable de una canción y las que casi empatan con ella. `chords`: (nombre, duración en s) de cada tramo con nombre, en el
    orden de la canción. Los nombres que no se leen (`N.C.`, «Acorde 3», solfeo) no cuentan; `None` si quedan menos de dos acordes distintos."""
    song = _read(chords)
    if len({(c.root, c.quality, c.tail, c.bass) for c, _w in song}) < MIN_DISTINCT:
        return None
    ranked = sorted((-round(_score(song, pc, mode), 9), MODES.index(mode), pc, mode) for mode in MODES for pc in range(12))
    best = -ranked[0][0]                                    # más puntos primero; a igualdad, el modo de menor índice y la tónica más grave
    near = [r for r in ranked[1:] if best + r[0] <= TIE + _EPS][:MAX_ALSO]

    def key_of(rank) -> Key:
        _s, _i, pc, mode = rank
        return Key(tonic_spelling(pc, mode, song), mode)

    return Proposal(key_of(ranked[0]), tuple(key_of(r) for r in near))
