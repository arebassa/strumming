"""Reglas para volver a analizar un vídeo sin perder lo que el usuario ya corrigió."""
from __future__ import annotations

from typing import Optional

from .models import Analysis


def merge_keep_manual(new: Analysis, old: Optional[Analysis], tol: float = 0.05) -> Analysis:
    """Al volver a analizar, conserva las correcciones manuales previas."""
    if old is None:
        return new
    manual = [s for s in old.strums if s.manual]
    kept = [s for s in new.strums
            if not any(abs(s.time - m.time) <= tol for m in manual)]
    new.strums = sorted(kept + manual, key=lambda s: s.time)
    if old.grid:
        new.grid = old.grid
    new.chords = list(old.chords)     # los acordes no dependen de los rasgueos detectados
    new.start = old.start             # ni el inicio de la canción que fijó el usuario
    new.click = old.click             # ni los ajustes del clic
    new.sections = list(old.sections)  # ni sus secciones (van ligadas a compases, no a rasgueos)
    new.lyrics = old.lyrics            # ni su letra
    new.key = old.key                  # ni la tonalidad que fijó
    new.overlay = dict(old.overlay)    # ni su colocación de la superposición
    return new
