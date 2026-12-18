"""Caché de ralentización: el nombre de un vídeo ralentizado y lo que dice de él. Ver «Vídeo ralentizado» y «Obsoleto» en CONTEXT.md.

Reglas puras, sin tocar el disco."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

# Estado de un vídeo ralentizado (ver «Obsoleto» en CONTEXT.md)
VALID = "vigente"           # su vídeo sigue siendo el mismo, en el mismo sitio
CHANGED = "cambiado"        # su vídeo cambió de tamaño o de fecha: obsoleto
GONE = "falta"              # su vídeo ya no está donde estaba (movido, renombrado o borrado): obsoleto
UNKNOWN = "sin datos"       # se hizo antes de anotar el origen: no se puede juzgar

# <vídeo>_<velocidad>x_<clave de 16 cifras hexadecimales>.mp4: el nombre que da `render_name`
_NAME = re.compile(r"^(?P<video>.+)_(?P<speed>\d+(?:\.\d+)?)x_[0-9a-f]{16}\.mp4$")


def render_name(video_stem: str, speed: float, key: str) -> str:
    """El nombre del archivo de un vídeo ralentizado en la caché: el vídeo, la velocidad y la clave de la caché."""
    return f"{video_stem}_{speed:g}x_{key}.mp4"


def parse_name(name: str) -> tuple[str, Optional[float]]:
    """Lo que dice el nombre de un vídeo ralentizado: (nombre del vídeo, velocidad). Si no tiene la forma de `render_name`, (nombre sin
    extensión, None)."""
    m = _NAME.match(name)
    if m is None:
        return Path(name).stem, None
    return m["video"], float(m["speed"])


@dataclass(frozen=True)
class Origin:
    """De qué vídeo salió un vídeo ralentizado, tal como era al renderizarlo."""
    video: str          # su ruta absoluta
    size: int           # bytes
    mtime: int          # fecha de modificación, en segundos desde 1970
    quality: str        # calidad de procesado (ver `quality`)


def state_of(origin: Optional[Origin], now: Optional[tuple[int, int]]) -> str:
    """Estado de un vídeo ralentizado. `origin` es lo que se anotó al renderizarlo (None si no se anotó) y `now` el (tamaño, fecha en segundos)
    que tiene hoy su vídeo, o None si ya no está donde estaba."""
    if origin is None:
        return UNKNOWN
    if now is None:
        return GONE
    return VALID if now == (origin.size, origin.mtime) else CHANGED


def is_obsolete(state: str) -> bool:
    """Obsoleto: su vídeo cambió o ya no está. «Sin datos» nunca lo es (no se puede saber)."""
    return state in (CHANGED, GONE)
