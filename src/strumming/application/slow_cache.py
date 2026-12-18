"""Caso de uso: la caché de ralentización (ver los vídeos ralentizados que hay y borrarlos). Ver «Vídeo ralentizado» y «Obsoleto» en CONTEXT.md.

Cada vídeo ralentizado se explica con su nombre de archivo (vídeo y velocidad) y con lo que Ralentizar anotó al renderizarlo (de qué vídeo salió y con
qué calidad); lo hecho antes de anotarlo queda «sin datos»."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

from ..domain import quality as Q
from ..domain.projects import project_of
from ..domain.slow_cache import UNKNOWN, VALID, is_obsolete, parse_name, state_of
from .ports import RenderOrigins
from .slow_video import SlowVideo


@dataclass(frozen=True)
class CachedRender:
    """Un vídeo ralentizado de la caché."""
    path: Path
    video: str                          # el nombre del vídeo del que salió, según el nombre del archivo
    speed: Optional[float]              # None si el nombre del archivo no la dice
    size: int                           # bytes
    when: float                         # segundos desde 1970: cuándo se hizo
    quality: Optional[str] = None       # None si no se sabe (se hizo antes de anotar el origen)
    state: str = UNKNOWN                # vigente, cambiado, falta o sin datos (ver `domain.slow_cache`)
    source: Optional[Path] = None       # el vídeo del que salió, tal como estaba al renderizarlo, si se sabe
    project: Optional[Path] = None      # la carpeta de su proyecto, si ese vídeo estaba en uno
    of_loaded: bool = False             # ¿salió del vídeo que está abierto?

    @property
    def obsolete(self) -> bool:
        return is_obsolete(self.state)

    @property
    def folder(self) -> Optional[Path]:
        """La carpeta del vídeo del que salió (la del proyecto, si estaba en uno), si se sabe."""
        return self.source.parent if self.source is not None else None


class SlowCache:
    def __init__(self, slow_video: SlowVideo, origins: RenderOrigins):
        self.slow_video, self.origins = slow_video, origins

    def renders(self, cache_dir: Optional[Path] = None, projects_root: Optional[Path] = None,
                loaded: Optional[Path] = None) -> list[CachedRender]:
        """Los vídeos ralentizados que hay ahora en la caché, con lo que se sabe de cada uno. `projects_root` es la carpeta de proyectos actual
        (para decir el proyecto de cada vídeo) y `loaded` el vídeo abierto: los suyos se reconocen igual que hace el desplegable de velocidades (por
        la clave de la caché), así que están vigentes y dicen su calidad aunque se hicieran antes de anotar el origen. Orden: los del vídeo abierto, luego por
        proyecto (los que no están en ninguno, al final), por vídeo y, dentro de cada uno, de la velocidad más rápida a la más lenta."""
        cache = self.slow_video.folder(cache_dir)
        if not cache.is_dir():
            return []
        origins = self.origins.load(cache)
        root = Path(projects_root).resolve() if projects_root else None
        mine = loaded.resolve() if loaded is not None else None
        out = []
        for f in cache.glob("*.mp4"):
            try:
                st = f.stat()
            except OSError:
                continue                                  # se borró mientras se leía la carpeta
            if not f.is_file():
                continue
            video, speed = parse_name(f.name)
            origin = origins.get(f.name)
            source = Path(origin.video) if origin is not None else None
            quality, state = (origin.quality if origin is not None else None), state_of(origin, self._now(source))
            of_loaded = source is not None and source == mine
            q = self._made_from(loaded, speed, f.name, cache) if loaded is not None and speed is not None else None
            if q is not None:                              # es de este vídeo, tal como está ahora: vigente, lo diga o no el registro
                quality, state, source, of_loaded = q, VALID, mine, True
            out.append(CachedRender(f, video, speed, st.st_size, st.st_mtime, quality, state, source,
                                    project_of(source, root) if source is not None and root is not None else None, of_loaded))
        return sorted(out, key=lambda r: (not r.of_loaded, r.project is None, r.project.name.lower() if r.project else "", r.video.lower(),
                                          -(r.speed or 0.0), r.quality or "", r.path.name))

    def _made_from(self, video: Path, speed: float, name: str, cache: Path) -> Optional[str]:
        """La calidad con la que ralentizar `video` a `speed` da un archivo con ese nombre, o None si ese archivo no es de este vídeo tal como está."""
        for level in Q.LEVELS:
            try:
                if self.slow_video.cache_file(video, speed, cache, level).name == name:
                    return level
            except OSError:                                # el vídeo abierto ya no está
                return None
        return None

    @staticmethod
    def _now(source: Optional[Path]) -> Optional[tuple[int, int]]:
        """(tamaño, fecha en segundos) que tiene hoy el vídeo del que salió, o None si ya no está."""
        if source is None:
            return None
        try:
            st = source.stat()
        except OSError:
            return None
        return st.st_size, int(st.st_mtime)

    def delete(self, renders: Iterable[CachedRender], cache_dir: Optional[Path] = None) -> list[CachedRender]:
        """Borra esos vídeos ralentizados y devuelve los que de verdad se borraron. Solo toca archivos `.mp4` que estén directamente en la
        carpeta de la caché (nunca nada fuera de ella ni en sus subcarpetas, como la caché de stems de la Práctica); uno que ya no está o que no se
        puede borrar se salta."""
        cache = self.slow_video.folder(cache_dir).resolve()
        done = []
        for r in renders:
            if r.path.suffix != ".mp4" or r.path.parent.resolve() != cache:
                continue
            try:
                r.path.unlink()
            except OSError:
                continue                                  # ya no estaba, o no se puede borrar: no cuenta como borrado
            done.append(r)
        if done:
            try:
                self.origins.forget(cache, [r.path.name for r in done])
            except OSError:
                pass                                      # los restos del registro se podan solos la próxima vez que se anota algo
        return done
