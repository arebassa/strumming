"""Adaptador `TempoEstimator` por defecto: ajusta una rejilla periódica a los instantes de los rasgueos."""
from __future__ import annotations

from ..domain.grid import estimate_grid


class StrokesTempo:
    name = "strokes"
    label = "Rasgueos detectados (por defecto)"
    tip = "Ajusta una rejilla periódica a los instantes de los rasgueos; sigue lo que tocas, no un pulso teórico."

    def estimate(self, strums, video=None, y=None):
        return estimate_grid(strums)
