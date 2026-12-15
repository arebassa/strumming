"""Caso de uso: el cifrado de los acordes de una canción (texto) y su guardado en un archivo .txt."""
from __future__ import annotations

from pathlib import Path

from ..domain import chordpro as cp
from ..domain import cifrado as cif
from ..domain.gridtime import GridTime
from ..domain.models import Analysis
from .ports import TextFiles


class ChordSheet:
    def __init__(self, files: TextFiles):
        self.files = files

    @staticmethod
    def can_write(a: Analysis | None) -> tuple[bool, str]:
        """(¿se puede escribir el cifrado de esta canción?, el motivo si no)."""
        if a is None:
            return False, "Abre un vídeo primero."
        return cif.can_write(a.chords, a.start, a.duration, bool(a.grid))

    @staticmethod
    def sections(a: Analysis) -> list[tuple[str, str]]:
        """Las secciones en orden de la canción: (texto de la etiqueta, nombre)."""
        return [(f"{s.name} · {s.first}-{s.last}" if s.first != s.last else f"{s.name} · {s.first}", s.name)
                for s in sorted(a.sections, key=lambda s: s.first)]

    @staticmethod
    def render(a: Analysis, opts: cif.CifradoOptions | None = None) -> str:
        """El cifrado de la canción con esas opciones ('' si no hay nada que escribir)."""
        gt = GridTime(a.strums, a.grid, a.duration)
        return cif.cifrado(gt.bar_beats(), a.chords, a.duration, a.start, a.sections, opts)

    @staticmethod
    def ordered_sections(a: Analysis):
        return sorted(a.sections, key=lambda s: (s.first, s.last))

    @staticmethod
    def can_paste(a: Analysis | None) -> tuple[bool, str]:
        """(¿se pueden pegar los acordes de una sección?, el motivo si no)."""
        if a is None:
            return False, "Abre un vídeo primero."
        ok, why = cif.can_write(a.chords, a.start, a.duration, bool(a.grid))
        if not ok:
            return False, why
        if not a.sections:
            return False, "Aún no hay secciones: guárdalas desde un bucle."
        return True, ""

    def chordpro_header(self, a: Analysis, title: str) -> str:
        """La cabecera ChordPro de la canción (el compás y el tempo solo si hay cuadrícula)."""
        g = a.grid
        return cp.header(title, g.bpm if g else None, g.beats_per_bar if g else None)

    def chordpro_block(self, a: Analysis, index: int, per_line: int, mode: str) -> str:
        """El bloque ChordPro de la sección `index` (en orden de la canción), con sus acordes por compás."""
        sc = self.ordered_sections(a)[index]
        gt = GridTime(a.strums, a.grid, a.duration)
        runs = cif.bar_runs(gt.bar_beats(), a.chords, a.duration, a.start)
        return cp.block(sc.name, [runs[n] for n in range(sc.first, sc.last + 1) if n in runs], per_line, mode)

    def chordpro(self, a: Analysis, title: str) -> str:
        """El texto que se exporta en ChordPro: la letra tal cual o, si está vacía, la cabecera."""
        return a.lyrics if a.lyrics.strip() else self.chordpro_header(a, title)

    def save(self, path: Path, text: str) -> Path:
        return self.files.write(path, text)
