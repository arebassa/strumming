"""Caso de uso: generar el vídeo recortado (los rangos que se conservan, unidos) junto al original. Ver «Recorte» en CONTEXT.md. Sin interfaz."""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Callable, Optional

from ..domain.cuts import MIN_SEGMENT, trimmed_path
from .errors import Cancelled
from .ports import ProjectFiles, VideoProbe, VideoTrimmer


class TrimVideo:
    def __init__(self, probe: VideoProbe, trimmer: VideoTrimmer, files: ProjectFiles):
        self.probe, self.trimmer, self.files = probe, trimmer, files

    def output_path(self, video: Path) -> Path:
        return trimmed_path(Path(video), self.files.exists)

    def run(self, video: Path, kept: list[tuple[float, float]], progress: Optional[Callable[[float, str], None]] = None,
            cancel: Optional[threading.Event] = None) -> Path:
        """Crea «<vídeo> recortado» con lo que se conserva y devuelve su ruta. El original no se toca; si se cancela o falla no queda nada a medias."""
        video = Path(video)
        say = progress or (lambda f, m: None)
        info = self.probe.info(video)
        kept = [(max(0.0, a), min(b, info.duration)) for a, b in kept if min(b, info.duration) - max(0.0, a) > 0]
        if sum(b - a for a, b in kept) < MIN_SEGMENT:
            raise ValueError("No queda nada que conservar.")
        out = self.output_path(video)
        part = out.with_name(out.stem + ".part" + out.suffix)
        try:
            self.trimmer.trim(video, part, kept, info, say, cancel)
            self.files.move(part, out)
        except BaseException:
            self.files.remove_tree(part)
            raise
        say(1.0, "Listo")
        return out
