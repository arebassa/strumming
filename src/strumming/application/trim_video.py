"""Caso de uso: generar el vídeo recortado (los rangos que se conservan, unidos; o un solo segmento, que es un rango) con el nombre y en la carpeta que se elijan. Ver «Recorte» en CONTEXT.md. Sin interfaz."""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Callable, Optional

from ..domain.cuts import MIN_SEGMENT, output_problem, segment_path, trimmed_output, trimmed_path
from .errors import Cancelled
from .ports import ProjectFiles, SongRepository, VideoProbe, VideoTrimmer


class TrimVideo:
    def __init__(self, probe: VideoProbe, trimmer: VideoTrimmer, files: ProjectFiles, repository: SongRepository):
        self.probe, self.trimmer, self.files, self.repository = probe, trimmer, files, repository

    def _has_analysis(self, video: Path) -> bool:
        return self.files.exists(self.repository.location(video))

    def suggested_path(self, video: Path) -> Path:
        """Lo que se propone al exportar: «<vídeo> recortado» junto al original, con un número si ese nombre ya está cogido (por un vídeo o por un análisis)."""
        return trimmed_path(Path(video), lambda p: self.files.exists(p) or self._has_analysis(p))

    def suggested_segment_path(self, video: Path, start: float, end: float) -> Path:
        """Lo que se propone al guardar un segmento (`run` con un solo rango): «<vídeo> - <inicio>-<fin>» junto al original, con un número si ese nombre ya está cogido."""
        return segment_path(Path(video), start, end, lambda p: self.files.exists(p) or self._has_analysis(p))

    def resolve(self, video: Path, chosen: Path) -> Path:
        """El fichero que se creará con el nombre elegido (con el contenedor que toque si no lo lleva)."""
        return trimmed_output(Path(video), Path(chosen))

    def output_problem(self, video: Path, out: Path) -> Optional[str]:
        """Por qué el recortado no puede guardarse en `out` (None si puede): ni encima del original ni con un nombre que ya tiene análisis."""
        video, out = Path(video), Path(out)
        is_original = self.files.exists(out) and self.files.same_file(out, video)
        return output_problem(out.name, is_original, self._has_analysis(out))

    def run(self, video: Path, kept: list[tuple[float, float]], progress: Optional[Callable[[float, str], None]] = None,
            cancel: Optional[threading.Event] = None, out: Optional[Path] = None) -> Path:
        """Crea el vídeo recortado con lo que se conserva y devuelve su ruta: `out` si se elige (con el contenedor que toque) o, si no, «<vídeo> recortado»
        junto al original. El original no se toca; si se cancela o falla no queda nada a medias (el fichero que se reemplaza sigue igual hasta el final)."""
        video = Path(video)
        say = progress or (lambda f, m: None)
        info = self.probe.info(video)
        kept = [(max(0.0, a), min(b, info.duration)) for a, b in kept if min(b, info.duration) - max(0.0, a) > 0]
        if sum(b - a for a, b in kept) < MIN_SEGMENT:
            raise ValueError("No queda nada que conservar.")
        out = self.suggested_path(video) if out is None else self.resolve(video, out)
        problem = self.output_problem(video, out)
        if problem:
            raise ValueError(problem)
        part = out.with_name(out.stem + ".part" + out.suffix)
        try:
            self.trimmer.trim(video, part, kept, info, say, cancel)
            self.files.move(part, out)
        except BaseException:
            self.files.remove_tree(part)
            raise
        say(1.0, "Listo")
        return out
