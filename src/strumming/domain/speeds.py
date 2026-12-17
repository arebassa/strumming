"""Las velocidades que ofrece la pastilla de velocidad (PRD 0005): el original y las que el vídeo ya tiene renderizadas.

Ver «Velocidad en caché» en CONTEXT.md. Una velocidad es una fracción (0,5 = la mitad); en la interfaz se pide en pasos de 1 %."""
from __future__ import annotations

from typing import Iterable

MIN_PCT, MAX_PCT = 25, 150          # el rango de la casilla de Ralentizar (en pasos de 1 %)
ORIGINAL = 1.0                      # el vídeo original no necesita renderizarse


def pct(speed: float) -> int:
    return round(speed * 100)


def choices(cached: Iterable[float], current: float) -> list[float]:
    """Las velocidades del desplegable, de la más rápida a la más lenta y sin repetir: el original (100 %), las que están en caché y la
    que suena ahora (que sigue en la lista aunque ya no esté en caché, p. ej. tras vaciarla con el render aún cargado)."""
    steps = {pct(s) for s in cached} | {pct(ORIGINAL), pct(current)}
    return [p / 100 for p in sorted(steps, reverse=True)]
