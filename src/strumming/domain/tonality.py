"""Tonalidad y grados (ver CONTEXT.md y PRD 0019). Lógica pura, sin Qt ni ficheros.

La **tonalidad** es una tónica y uno de los siete modos de la escala mayor. El **grado** de un acorde es su lugar en la escala de
esa tonalidad, escrito con números romanos: mayúscula si el acorde es mayor, minúscula si es menor (La menor: i, ii°, III, iv, v,
VI, VII). Un ♭ o un ♯ delante marca una raíz que no es de la escala. El nombre del acorde es texto libre: lo que no se lee como
un acorde (`N.C.`, «Acorde 3», «antes del inicio»…) no tiene grado."""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Optional

MODES = ("ionian", "dorian", "phrygian", "lydian", "mixolydian", "aeolian", "locrian")
MODE_NAMES = {"ionian": "mayor", "dorian": "dórico", "phrygian": "frigio", "lydian": "lidio",
              "mixolydian": "mixolidio", "aeolian": "menor", "locrian": "locrio"}
_MAJOR = (0, 2, 4, 5, 7, 9, 11)
# Cada modo es la escala mayor empezando por otro de sus grados: semitonos sobre la tónica de cada uno de sus siete grados.
SCALES = {m: tuple(sorted((x - _MAJOR[i]) % 12 for x in _MAJOR)) for i, m in enumerate(MODES)}
TONICS = ("C", "C♯", "D♭", "D", "D♯", "E♭", "E", "F", "F♯", "G♭", "G", "G♯", "A♭", "A", "A♯", "B♭", "B")

ROMAN = ("I", "II", "III", "IV", "V", "VI", "VII")
# Dónde cae cada semitono en la numeración habitual de la escala mayor (los que no son de ella: ♭II, ♭III, ♯IV, ♭VI, ♭VII).
_MAJOR_DEGREE = {0: 0, 1: 1, 2: 1, 3: 2, 4: 2, 5: 3, 6: 3, 7: 4, 8: 5, 9: 5, 10: 6, 11: 6}
_LETTERS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_FLAT, _SHARP = "♭", "♯"


def _symbols(text: str) -> str:
    """`b` y `#` como símbolos ♭ y ♯ (los de las alteraciones del acorde y la tónica)."""
    return text.replace("b", _FLAT).replace("#", _SHARP)


def note_pc(text: str) -> Optional[int]:
    """Altura (0 = do … 11 = si) de una nota escrita con mayúscula y una alteración opcional (`#`, `b`, `♯`, `♭`); `None` si no es una nota."""
    if not isinstance(text, str) or not text or text[0] not in _LETTERS or len(text) > 2:
        return None
    pc = _LETTERS[text[0]]
    if len(text) == 2:
        if text[1] in "#♯":
            pc += 1
        elif text[1] in "b♭":
            pc -= 1
        else:
            return None
    return pc % 12


@dataclass(frozen=True)
class Key:
    """La tonalidad de una canción: una de las 17 grafías de la tónica y uno de los siete modos."""
    tonic: str
    mode: str

    def __post_init__(self):
        tonic = _symbols(self.tonic) if isinstance(self.tonic, str) else self.tonic
        if tonic not in TONICS:
            raise ValueError(f"tónica desconocida: {self.tonic!r}")
        if self.mode not in MODES:
            raise ValueError(f"modo desconocido: {self.mode!r}")
        object.__setattr__(self, "tonic", tonic)

    @property
    def pc(self) -> int:
        return note_pc(self.tonic)

    @property
    def scale(self) -> tuple:
        return SCALES[self.mode]

    def label(self) -> str:
        return f"{self.tonic} {MODE_NAMES[self.mode]}"

    def to_dict(self) -> dict:
        return {"tonic": self.tonic, "mode": self.mode}

    @staticmethod
    def from_dict(d) -> Optional["Key"]:
        """La tonalidad guardada, o `None` si falta o no se entiende (un archivo de otra versión no debe romper al abrirse)."""
        if not isinstance(d, dict):
            return None
        try:
            return Key(d.get("tonic"), d.get("mode"))
        except ValueError:
            return None


# ───────────────────────── leer el nombre de un acorde

@dataclass(frozen=True)
class ChordName:
    root: int                    # altura de la raíz (0–11)
    spelling: str                # la raíz como se escribió, con ♯/♭ (F♯, B♭…)
    quality: str                 # "major", "minor", "dim" o "aug"
    tail: str                    # el resto del nombre sin la raíz, la calidad ni el bajo: `7`, `maj7`, `sus4`, `7b5`…
    bass: Optional[int] = None   # altura del bajo en un acorde con inversión (`G/B`)


_WORD = r"(?:maj|Maj|min|Min|dim|Dim|aug|Aug|sus|Sus|add|Add)"
_TAIL = re.compile(rf"(?:{_WORD}|[mM0-9b#♭♯+°ø\-()])*")
_ROOT = re.compile(r"([A-G])([#b♯♭]?)")
_BASS = re.compile(r"[A-G][#b♯♭]?")


def _balanced(text: str) -> bool:
    depth = 0
    for ch in text:
        depth += (ch == "(") - (ch == ")")
        if depth < 0:
            return False
    return depth == 0


def _quality(rest: str) -> tuple[str, str]:
    """(calidad, lo que queda del nombre) a partir de lo que sigue a la raíz. `maj`, `M` y `ø` se quedan en el resto."""
    if rest.startswith("maj"):
        return "major", rest                    # «maj7» no es una «m» de menor
    for word, quality in (("min", "minor"), ("Min", "minor"), ("dim", "dim"), ("Dim", "dim"), ("aug", "aug"), ("Aug", "aug")):
        if rest.startswith(word):
            return quality, rest[len(word):]
    for mark, quality in (("m", "minor"), ("°", "dim"), ("+", "aug"), ("-", "minor")):
        if rest.startswith(mark):
            return quality, rest[1:]
    if rest.startswith("ø"):
        return "minor", rest                    # el semidisminuido se escribe con minúscula; la «ø» se queda en el resto
    return "major", rest                        # nada, sus, add, 7, M7…: mayor


def parse_chord(name) -> Optional[ChordName]:
    """Lee el nombre de un acorde (`Am7`, `F#m`, `G/B`, `Bdim`, `Cmaj7`…); `None` si no es uno (`N.C.`, «Acorde 3», `C/9`…). Estricto a propósito:
    el nombre es texto libre y un tramo sin nombre se muestra como «Acorde 3», que no debe tomarse por un La con basura."""
    return _parse(name) if isinstance(name, str) else None


@lru_cache(maxsize=1024)
def _parse(name: str) -> Optional[ChordName]:        # con caché: el cuadro de acordes lo pide en cada fotograma
    text = name.strip()
    body, slash, bass_text = text.partition("/")
    m = _ROOT.match(body)
    if not m:
        return None
    root = note_pc(m.group(1) + m.group(2))
    quality, tail = _quality(body[m.end():])
    if not _TAIL.fullmatch(tail) or not _balanced(tail):
        return None
    bass = None
    if slash:
        if not _BASS.fullmatch(bass_text):
            return None
        bass = note_pc(bass_text)
    return ChordName(root, m.group(1) + _symbols(m.group(2)), quality, tail, bass)


# ───────────────────────── el grado

def scale_position(pc: int, key: Key) -> tuple[int, int]:
    """(grado de 0 a 6, alteración −1/0/+1) de una nota en la escala de la tonalidad: la nota de la escala es su grado sin alteración;
    una que no es de la escala toma el número habitual de la escala mayor para ese semitono y la alteración que le separa del grado de
    la propia escala (♭ o ♯, nunca más de uno)."""
    offset = (pc - key.pc) % 12
    scale = key.scale
    if offset in scale:
        return scale.index(offset), 0
    index = _MAJOR_DEGREE[offset]
    return index, offset - scale[index]


def _accidental(alteration: int) -> str:
    return _FLAT if alteration < 0 else _SHARP if alteration > 0 else ""


def degree_of(chord: ChordName, key: Key) -> str:
    index, alteration = scale_position(chord.root, key)
    roman = ROMAN[index]
    if chord.quality in ("minor", "dim"):
        roman = roman.lower()
    text = _accidental(alteration) + roman + {"dim": "°", "aug": "+"}.get(chord.quality, "") + _symbols(chord.tail)
    if chord.bass is not None:
        b_index, b_alteration = scale_position(chord.bass, key)
        text += "/" + _accidental(b_alteration) + str(b_index + 1)
    return text


def degree(name, key: Key) -> Optional[str]:
    """El grado del acorde `name` en la tonalidad (`Am7` en Do mayor → `vi7`); `None` si el nombre no es un acorde."""
    chord = parse_chord(name)
    return None if chord is None else degree_of(chord, key)
