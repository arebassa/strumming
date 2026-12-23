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
TIPS = {FREE: "Bucles libres: empiezan y acaban donde está la línea de reproducción (o donde sueltas el ratón), sin redondear. Se guardan en segundos.",
        BEATS: "Bucles en pulsos: sus extremos se pegan al pulso más cercano (un pulso como mínimo). Se guardan en segundos.",
        BARS: "Bucles en compases: sus extremos se pegan a la raya de compás más cercana (un compás como mínimo). Se guardan como compases, "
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


START, END = 0, 1          # los dos extremos de una sección


def resize_limits(span: tuple[float, float], others: Sequence[tuple[float, float]], duration: float, eps: float = 1e-3) -> tuple[float, float]:
    """Hasta dónde puede crecer una sección que ocupa `span`: el final de la anterior y el inicio de la siguiente (o los del vídeo).
    Una que ya se solapara con ella (cambió la cuadrícula) no la frena."""
    a, b = span
    lo = max([0.0] + [y for x, y in others if y > x and y <= a + eps])
    hi = min([duration] + [x for x, y in others if y > x and x >= b - eps])
    return lo, hi


def resize_bars(first: int, last: int, side: int, t: float, edges: dict[int, float], limits: tuple[float, float],
                eps: float = 1e-3) -> tuple[int, int]:
    """Compases de una sección de compases al llevar uno de sus extremos a `t`: la raya más cercana que no pase de los límites,
    con un compás como mínimo. Sin ninguna, se queda como está."""
    lo, hi = limits
    if side == START:
        opts = [n for n in edges if n + 1 in edges and n <= last and edges[n] >= lo - eps]
        return (min(opts, key=lambda n: (abs(edges[n] - t), n)) if opts else first), last
    opts = [n for n in edges if n + 1 in edges and n >= first and edges[n + 1] <= hi + eps]
    return first, (min(opts, key=lambda n: (abs(edges[n + 1] - t), n)) if opts else last)


def resize_seconds(start: float, end: float, side: int, t: float, mode: str, points: Sequence[float], limits: tuple[float, float],
                   min_free: float, eps: float = 1e-3) -> tuple[float, float]:
    """Extremos de una sección en segundos al llevar uno a `t`. En Libre cae donde se suelta (dejando `min_free` de sección); en Pulsos y
    Compases, en el punto de `points` (pulsos o rayas) más cercano. En el límite (el vecino o el borde del vídeo) se frena."""
    lo, hi = limits
    a, b = (lo, end - (min_free if mode == FREE else eps)) if side == START else (start + (min_free if mode == FREE else eps), hi)
    if a > b:
        return start, end
    if mode != FREE:
        if (side == START and t <= lo) or (side == END and t >= hi):
            v = lo if side == START else hi                 # frenado contra el vecino, aunque ahí no haya pulso
        else:
            opts = sorted(p for p in points if lo - eps <= p <= hi + eps and (p < end - eps if side == START else p > start + eps))
            if not opts:
                return start, end
            v = opts[_nearest(opts, t)]
    else:
        v = min(max(t, a), b)
    v = round(v, 3)
    return (v, end) if side == START else (start, v)
