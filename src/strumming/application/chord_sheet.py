"""Caso de uso: el cifrado de los acordes de una canción (texto) y su guardado en un archivo .txt."""
from __future__ import annotations

from pathlib import Path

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

    def save(self, path: Path, text: str) -> Path:
        return self.files.write(path, text)
