"""Caso de uso: la letra de una canción en ChordPro (cabecera, bloques de acordes de una sección) y su guardado en un archivo .cho."""
from __future__ import annotations

from pathlib import Path

from ..domain import chord_bars as bars
from ..domain import chordpro as cp
from ..domain.gridtime import GridTime
from ..domain.models import Analysis
from ..domain.sections import ordered
from .ports import TextFiles


class LyricsSheet:
    WHOLE_SONG = "Canción"          # nombre del bloque cuando no hay secciones

    def __init__(self, files: TextFiles):
        self.files = files

    @staticmethod
    def ordered_sections(a: Analysis):
        return [s for s in ordered(a.sections) if not s.timed]          # la letra va por compases: una sección en segundos no tiene

    @staticmethod
    def can_paste(a: Analysis | None) -> tuple[bool, str]:
        """(¿se pueden pegar los acordes (de una sección o, sin secciones, de toda la canción)?, el motivo si no)."""
        if a is None:
            return False, "Abre un vídeo primero."
        return bars.can_paste(a.chords, a.start, a.duration, bool(a.grid))

    @staticmethod
    def header(a: Analysis, title: str) -> str:
        """La cabecera ChordPro de la canción (el compás y el tempo solo si hay cuadrícula)."""
        g = a.grid
        return cp.header(title, g.bpm if g else None, g.beats_per_bar if g else None)

    def block(self, a: Analysis, index: int, per_line: int, mode: str) -> str:
        """El bloque ChordPro de la sección `index` (en orden de la canción), con sus acordes por compás.
        Sin secciones definidas, el bloque es el de toda la canción (`WHOLE_SONG`)."""
        gt = GridTime(a.strums, a.grid, a.duration)
        runs = bars.bar_runs(gt.bar_beats(), a.chords, a.duration, a.start)
        secs = self.ordered_sections(a)
        if not secs:
            return cp.block(self.WHOLE_SONG, [runs[n] for n in sorted(runs)], per_line, mode)
        sc = secs[index]
        return cp.block(sc.name, [runs[n] for n in range(sc.first, sc.last + 1) if n in runs], per_line, mode)

    def text(self, a: Analysis, title: str) -> str:
        """El texto que se exporta: la letra tal cual o, si está vacía, la cabecera."""
        return a.lyrics if a.lyrics.strip() else self.header(a, title)

    def save(self, path: Path, text: str) -> Path:
        return self.files.write(path, text)
