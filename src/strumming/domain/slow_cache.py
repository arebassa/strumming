"""Caché de ralentización: el nombre de un vídeo ralentizado y lo que dice de él. Ver «Vídeo ralentizado» y «Obsoleto» en CONTEXT.md.

Reglas puras, sin tocar el disco."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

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
