"""Modo de los bucles (ver «Modo de los bucles» en CONTEXT.md): cómo se colocan los extremos de un bucle nuevo. Reglas puras, sin Qt.

*Libre* deja las marcas donde están, *Pulsos* las pega al pulso más cercano y *Compases* a la raya de compás más cercana. Pulsos y Compases
necesitan cuadrícula: sin ella se aplica Libre. El modo solo decide dónde caen los extremos de un bucle nuevo; lo que se guarda lo decide la
ventana: Compases da una sección de compases y los otros dos, una en segundos (`sections.py`)."""
from __future__ import annotations

from bisect import bisect_left
from typing import Optional, Sequence

from . import sections as S

FREE, BEATS, BARS = "free", "beats", "bars"
MODES = (FREE, BEATS, BARS)
DEFAULT = FREE                   # el de entrada: no depende de que el análisis haya acertado con la cuadrícula
LABELS = {FREE: "Libre", BEATS: "Pulsos", BARS: "Compases"}
TIPS = {FREE: "Libre: los bucles empiezan y acaban donde está la línea de reproducción (o donde sueltas el ratón), sin redondear. Se guardan en segundos.",
        BEATS: "Pulsos: los extremos de los bucles se pegan al pulso más cercano (un pulso como mínimo). Se guardan en segundos.",
        BARS: "Compases: los extremos de los bucles se pegan a la raya de compás más cercana (un compás como mínimo). Se guardan como compases, "
              "que la Letra ofrece."}
NO_GRID_TIP = "Este vídeo no tiene compases: analízalo para pegar los bucles a los pulsos o a los compases."


def parse(value) -> str:
    """El modo que dice un valor guardado; lo que no sea un modo conocido da el de entrada."""
    return value if value in MODES else DEFAULT


def effective(mode: str, has_grid: bool) -> str:
    """El modo que de verdad se aplica: sin cuadrícula no hay pulsos ni compases a los que pegarse, y se aplica Libre."""
    return mode if has_grid else FREE


def _nearest(points: Sequence[float], t: float) -> int:
    """Índice del punto más cercano a t (el anterior si están a la misma distancia). `points` va ordenado y no está vacío."""
    i = bisect_left(points, t)
    if i == 0:
        return 0
    if i == len(points):
        return len(points) - 1
    return i - 1 if t - points[i - 1] <= points[i] - t else i


def nearest_beat(t: float, beats: Sequence[float]) -> Optional[float]:
    """El pulso más cercano a t (el anterior si están a la misma distancia); None si no hay pulsos."""
    pts = sorted(beats)
    return pts[_nearest(pts, t)] if pts else None


def snap_to_beats(a: float, b: float, beats: Sequence[float]) -> Optional[tuple[float, float]]:
    """Los extremos de un bucle entre las marcas a y b, cada uno en el pulso más cercano; ocupa al menos un pulso (dos marcas que caen en
    el mismo pulso son ese pulso, hasta el siguiente). Las marcas valen en cualquier orden. None si hay menos de dos pulsos."""
    pts = sorted(beats)
    if len(pts) < 2:
        return None
    i, j = _nearest(pts, min(a, b)), _nearest(pts, max(a, b))
    if j <= i:
        j = i + 1
        if j == len(pts):                    # el último pulso no tiene siguiente: el bucle es el pulso que lo precede
            i, j = i - 1, i
    return pts[i], pts[j]


def snap_loop(mode: str, a: float, b: float, edges: dict[int, float], beats: Sequence[float]) -> tuple[float, float]:
    """Los extremos (en segundos) de un bucle entre las marcas a y b según el modo. Si no hay pulsos o compases donde pegarlos, quedan como están."""
    lo, hi = min(a, b), max(a, b)
    if mode == BEATS:
        return snap_to_beats(lo, hi, beats) or (lo, hi)
    if mode == BARS:
        r = S.round_loop((lo, hi), edges)
        return (edges[r[0]], edges[r[1] + 1]) if r else (lo, hi)
    return lo, hi
