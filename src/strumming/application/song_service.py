"""Caso de uso: la vida de una canción (abrirla, integrar un análisis nuevo, guardarla) sin interfaz."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from ..domain.merge import merge_keep_manual
from ..domain.models import Analysis
from .ports import SongRepository, TempoEstimator


class SongService:
    def __init__(self, repository: SongRepository, tempo: TempoEstimator):
        self.repository, self.tempo = repository, tempo

    def open(self, video: Path) -> Optional[Analysis]:
        """El análisis guardado de ese vídeo (con la cuadrícula completada si faltaba), o None si aún no se analizó."""
        a = self.repository.load(video)
        if a is not None:
            self.complete_grid(a, video)
        return a

    def complete_grid(self, a: Analysis, video: Optional[Path] = None) -> None:
        if a.grid is None and a.analyzed:             # sin analizar (solo bucles guardados) no hay cuadrícula que completar
            a.grid = self.tempo.estimate(a.strums, video)

    def integrate(self, new: Analysis, video: Path, current: Optional[Analysis], keep_manual: bool) -> Analysis:
        """Mezcla un análisis recién hecho con lo que el usuario ya tenía y lo guarda.

        Reanalizar nunca toca los acordes, el inicio de la canción, la tonalidad fijada ni los ajustes del clic; con `keep_manual` conserva además
        los rasgueos corregidos a mano y la cuadrícula."""
        old = current or self.repository.load(video)
        if keep_manual:
            new = merge_keep_manual(new, self.repository.load(video) or current)
        elif old is not None:
            new.chords = list(old.chords)
            new.start = old.start
            new.click = old.click
            new.sections = list(old.sections)
            new.lyrics = old.lyrics
            new.key = old.key
            new.overlay = dict(old.overlay)
        if new.start is not None and new.grid is not None:
            new.grid.first_beat, new.grid.anchored = new.start, True
        self.repository.save(new, video)
        return new

    def save(self, a: Analysis, video: Path) -> Path:
        return self.repository.save(a, video)

    def location(self, video: Path) -> Path:
        return self.repository.location(video)
