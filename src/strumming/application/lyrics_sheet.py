"""Caso de uso: la letra de una canción en ChordPro (cabecera, bloques de acordes de una sección) y su guardado en un archivo .cho."""
from __future__ import annotations

from pathlib import Path

from ..domain import chord_bars as bars
from ..domain import chordpro as cp
from ..domain.gridtime import GridTime
from ..domain.models import Analysis
from .ports import TextFiles


class LyricsSheet:
    def __init__(self, files: TextFiles):
        self.files = files

    @staticmethod
    def ordered_sections(a: Analysis):
        return sorted(a.sections, key=lambda s: (s.first, s.last))

    @staticmethod
    def can_paste(a: Analysis | None) -> tuple[bool, str]:
        """(¿se pueden pegar los acordes de una sección?, el motivo si no)."""
        if a is None:
            return False, "Abre un vídeo primero."
        ok, why = bars.can_paste(a.chords, a.start, a.duration, bool(a.grid))
        if not ok:
            return False, why
        if not a.sections:
            return False, "Aún no hay secciones: guárdalas desde un bucle."
        return True, ""

    @staticmethod
    def header(a: Analysis, title: str) -> str:
        """La cabecera ChordPro de la canción (el compás y el tempo solo si hay cuadrícula)."""
        g = a.grid
        return cp.header(title, g.bpm if g else None, g.beats_per_bar if g else None)

    def block(self, a: Analysis, index: int, per_line: int, mode: str) -> str:
        """El bloque ChordPro de la sección `index` (en orden de la canción), con sus acordes por compás."""
        sc = self.ordered_sections(a)[index]
        gt = GridTime(a.strums, a.grid, a.duration)
        runs = bars.bar_runs(gt.bar_beats(), a.chords, a.duration, a.start)
        return cp.block(sc.name, [runs[n] for n in range(sc.first, sc.last + 1) if n in runs], per_line, mode)

    def text(self, a: Analysis, title: str) -> str:
        """El texto que se exporta: la letra tal cual o, si está vacía, la cabecera."""
        return a.lyrics if a.lyrics.strip() else self.header(a, title)

    def save(self, path: Path, text: str) -> Path:
        return self.files.write(path, text)
