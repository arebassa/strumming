"""La secuencia de reproducción (ver CONTEXT.md, PRD 0027): lo que de verdad va a sonar, como tramos del vídeo original, y los trozos de
compás que salen de ella. Lógica pura."""
from __future__ import annotations

from typing import NamedTuple, Optional

MIN_PIECE_S = 0.040          # un trozo de compás más corto que esto no se enseña (la tolerancia de la fila)
EPS = 1e-3


class Sequence(NamedTuple):
    spans: tuple             # ((inicio, fin), …) en el orden en que suenan
    circular: bool = False


SONG = Sequence(((float("-inf"), float("inf")),))       # la canción de principio a fin


class Piece(NamedTuple):
    bar: int
    start: float
    end: float
    first: int               # primer y último tramo de la secuencia que abarca
    last: int


def pieces(sequence: Sequence, bars: dict) -> list[Piece]:
    """La secuencia partida por compases. `bars` = {número: (instante de cada pulso, final)}. Dos tramos seguidos del vídeo que parten
    un compás por la mitad dan un solo trozo."""
    out: list[Piece] = []
    ordered = sorted(bars.items())
    for i, (a, b) in enumerate(sequence.spans):
        for number, (times, end) in ordered:
            lo, hi = max(a, times[0]), min(b, end)
            if hi - lo <= MIN_PIECE_S:
                continue
            prev = out[-1] if out else None
            if prev and prev.bar == number and abs(prev.end - lo) < EPS and prev.last != i:
                out[-1] = prev._replace(end=hi, last=i)
            else:
                out.append(Piece(number, lo, hi, i, i))
    return out


def window(parts: list[Piece], circular: bool, at: int, t: float, count: int) -> list[Optional[Piece]]:
    """El trozo que suena en `t` (en el tramo `at`) y los `count - 1` que le siguen; None donde ya no hay nada."""
    i = next((k for k, p in enumerate(parts) if p.first <= at <= p.last and p.start - EPS <= t < p.end), None)
    if i is None:
        return [None] * count
    out = []
    for k in range(i, i + count):
        out.append(parts[k % len(parts)] if circular else (parts[k] if k < len(parts) else None))
    return out
