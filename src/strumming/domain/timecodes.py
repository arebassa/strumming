"""Datos y cuentas de tiempo/tamaño de un vídeo y de su exportación (puro)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class VideoInfo:
    width: int            # tamaño con el que se ve (ya girado)
    height: int
    fps: float
    duration: float
    has_audio: bool
    trc: str = ""         # función de transferencia (arib-std-b67 = HLG, smpte2084 = PQ)
    primaries: str = ""
    space: str = ""


def target_size(info: VideoInfo, max_height: Optional[int]) -> tuple[int, int]:
    """Tamaño de salida (pares), sin ampliar nunca."""
    w, h = info.width, info.height
    if max_height and h > max_height:
        w, h = round(w * max_height / h), max_height
    return w - w % 2, h - h % 2


def overlay_gain(info: VideoInfo) -> float:
    """En vídeos HDR el blanco a todo brillo deslumbra: la capa se dibuja a ~«blanco de referencia»."""
    return {"arib-std-b67": 0.75, "smpte2084": 0.58}.get(info.trc, 1.0)


def parse_time(text: str) -> Optional[float]:
    """«18,8», «18.8», «0:18,8», «1:05» o «1:02:03» → segundos; None si no se entiende."""
    t = (text or "").strip().replace(",", ".")
    if not t:
        return None
    try:
        parts = [float(x) for x in t.split(":")]
    except ValueError:
        return None
    if len(parts) > 3 or any(x < 0 or x != x for x in parts):
        return None
    if any(x >= 60 for x in parts[1:]):
        return None
    secs = 0.0
    for x in parts:
        secs = secs * 60 + x
    return secs


def format_time(t: float) -> str:
    """Segundos → «m:ss,d» (como se ve en la línea de tiempo, con coma decimal)."""
    m, s = divmod(max(t, 0.0), 60.0)
    return f"{int(m)}:{s:04.1f}".replace(".", ",")


def span_label(a: float, b: float) -> str:
    """Un tramo [a, b] como texto para el nombre de un archivo, «0.18_8-1.05_3»: sin «:» (que el Finder enseña como «/») ni «,»."""
    return f"{format_time(a).replace(':', '.')}-{format_time(b).replace(':', '.')}".replace(",", "_")


def bar_range_span(spans: dict, first: int, last: int) -> Optional[tuple[float, float]]:
    """(inicio, fin) en segundos de los compases `first`..`last` (numerados desde 1, ambos incluidos).

    `spans` es la tabla de compases con rasgueos (clave = número de compás − 1). Si el primero o el último no tienen
    rasgueos se usa el compás más cercano dentro del rango pedido. None si no hay ninguno."""
    if last < first:
        first, last = last, first
    inside = [b for b in sorted(spans) if first - 1 <= b <= last - 1]
    if not inside:
        return None
    return max(0.0, spans[inside[0]][0]), spans[inside[-1]][1]


def frame_times(info: VideoInfo, speed: float, start: float = 0.0, end: Optional[float] = None) -> list[float]:
    """Instante (en el vídeo ORIGINAL) de cada fotograma de salida; misma cuenta que usa `export_video`."""
    end = info.duration if end is None else min(end, info.duration)
    n = max(1, round(max(end - start, 0.0) / speed * info.fps))
    return [start + i / info.fps * speed for i in range(n)]
