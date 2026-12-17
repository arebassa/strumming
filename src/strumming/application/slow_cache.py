"""Caso de uso: la caché de ralentización (ver los vídeos ralentizados que hay y borrarlos). Ver «Vídeo ralentizado» en CONTEXT.md."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

from ..domain.slow_cache import parse_name
from .slow_video import SlowVideo


@dataclass(frozen=True)
class CachedRender:
    """Un vídeo ralentizado de la caché."""
    path: Path
    video: str                # el nombre del vídeo del que salió, según el nombre del archivo
    speed: Optional[float]    # None si el nombre del archivo no la dice
    size: int                 # bytes
    when: float               # segundos desde 1970: cuándo se hizo


class SlowCache:
    def __init__(self, slow_video: SlowVideo):
        self.slow_video = slow_video

    def renders(self, cache_dir: Optional[Path] = None) -> list[CachedRender]:
        """Los vídeos ralentizados que hay ahora en la caché: por vídeo y, dentro de cada uno, de la velocidad más rápida a la más lenta."""
        cache = self.slow_video.folder(cache_dir)
        out = []
        for f in cache.glob("*.mp4") if cache.is_dir() else ():
            try:
                st = f.stat()
            except OSError:
                continue                                  # se borró mientras se leía la carpeta
            video, speed = parse_name(f.name)
            out.append(CachedRender(f, video, speed, st.st_size, st.st_mtime))
        return sorted(out, key=lambda r: (r.video.lower(), -(r.speed or 0.0), r.path.name))

    def delete(self, renders: Iterable[CachedRender], cache_dir: Optional[Path] = None) -> list[CachedRender]:
        """Borra esos vídeos ralentizados y devuelve los que de verdad se borraron. Solo toca archivos `.mp4` que estén directamente en la
        carpeta de la caché (nunca nada fuera de ella ni en sus subcarpetas, como la caché de stems de la Práctica); uno que ya no está se salta."""
        cache = self.slow_video.folder(cache_dir).resolve()
        done = []
        for r in renders:
            if r.path.suffix != ".mp4" or r.path.parent.resolve() != cache:
                continue
            try:
                r.path.unlink()
            except FileNotFoundError:
                continue
            done.append(r)
        return done
