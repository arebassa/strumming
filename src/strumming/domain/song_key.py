"""La tonalidad con la que se calculan los grados de una canción: la que fijó la persona o, si no hay ninguna, la que propone la app (lógica pura)."""
from __future__ import annotations

from functools import lru_cache
from typing import Optional

from . import chords as chordlib
from .key_proposal import Proposal, propose
from .models import Analysis
from .tonality import Key


def named_chords(a: Analysis) -> tuple:
    """(nombre, duración en s) de cada tramo de la canción que tiene nombre, en orden: lo único de los acordes de lo que depende la propuesta."""
    return tuple((s.name, s.end - s.start) for s in chordlib.segments(a.chords, a.duration, a.start) if s.name)


@lru_cache(maxsize=16)
def _proposal_for(chords: tuple) -> Optional[Proposal]:
    return propose(chords)


def proposal(a: Optional[Analysis]) -> Optional[Proposal]:
    """La tonalidad que propone la app para la canción (con las que casi empatan); `None` si hay menos de dos acordes distintos con nombre.
    Se recuerda por los acordes con nombre: el cuadro de acordes la pide en cada fotograma y solo se recalcula cuando cambian."""
    return None if a is None else _proposal_for(named_chords(a))


def effective_key(a: Optional[Analysis]) -> Optional[Key]:
    """La tonalidad vigente de la canción: la que fijó la persona o, si no hay, la que propone la app. `None` si ninguna (sin tonalidad no hay grados)."""
    if a is None:
        return None
    if a.key is not None:
        return a.key
    p = proposal(a)
    return None if p is None else p.key
