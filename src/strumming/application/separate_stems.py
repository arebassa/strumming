"""Caso de uso: separar el audio de una canción en stems (con caché) para la Práctica."""
from __future__ import annotations

import tempfile
import threading
from pathlib import Path
from typing import Callable, Optional

from ..domain.practice import StemSet
from .errors import StemsUnavailable
from .ports import MediaTool, StemInstaller, StemSeparator


class SeparateStems:
    def __init__(self, media: MediaTool, separator: StemSeparator, installer: StemInstaller):
        self.media, self.separator, self.installer = media, separator, installer

    def cached(self, video: Path) -> Optional[StemSet]:
        return self.separator.cached(Path(video))

    def ready(self) -> bool:
        """¿Se puede separar ya (dependencias instaladas)?"""
        return self.separator.available()

    def run(self, video: str | Path, progress: Optional[Callable[[str, float], None]] = None,
            cancel: Optional[threading.Event] = None) -> StemSet:
        video = Path(video)
        say = progress or (lambda m, f: None)
        hit = self.separator.cached(video)
        if hit is not None:
            return hit
        if not self.separator.available():
            raise StemsUnavailable("Faltan las dependencias para separar el audio en stems.")
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "audio.wav"
            say("Extrayendo el audio…", 0.0)
            self.media.extract_audio(video, wav, first_stream=True)
            return self.separator.separate(video, wav, say, cancel)
