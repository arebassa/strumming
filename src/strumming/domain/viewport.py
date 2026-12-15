"""Ventana visible de la línea de tiempo: desplazamiento, zoom y niveles de detalle (lógica pura, sin widgets)."""
from __future__ import annotations

from typing import Optional

from .models import Grid


class Viewport:
    MIN_WINDOW = 1.5
    # niveles de detalle según el ancho que ocupa un compás en pantalla (px)
    LEVEL_PX = (140.0, 60.0, 20.0)          # ≥140: 0 todo · ≥60: 1 · ≥20: 2 · <20: 3 solo acordes y líneas de compás
    ARROW_FULL_PX, ARROW_TICK_PX = 24.0, 4.0    # separación entre rasgueos (px): ≥24 flechas · ≥4 trazos · menos, nada

    def __init__(self):
        self.duration = 0.0
        self.window = 8.0          # segundos visibles
        self.start = 0.0
        self.follow = True         # la ventana sigue al cursor

    # ---- desplazamiento y zoom ----
    def max_start(self) -> float:
        return max(0.0, self.duration - self.window)

    def follow_playhead(self, t: float) -> bool:
        """Si se sigue al cursor y se sale de la ventana, la desplaza. Devuelve si cambió el inicio."""
        if self.follow and (t < self.start or t > self.start + self.window * 0.85):
            self.start = max(0.0, t - self.window * 0.15)
            return True
        return False

    def set_start(self, t: float) -> bool:
        """Desplazamiento manual (deja de seguir al cursor). Devuelve si cambió."""
        t = min(max(0.0, t), self.max_start())
        if abs(t - self.start) < 1e-9:
            return False
        self.start = t
        self.follow = False
        return True

    def set_window(self, window: float, start: float) -> None:
        self.window = min(max(window, self.MIN_WINDOW), max(self.duration, 3.0))
        self.start = min(max(0.0, start), self.max_start())
        self.follow = False

    def zoom_by(self, f: float, playhead: float, center: Optional[float] = None) -> None:
        """Acerca (f < 1) o aleja (f > 1) manteniendo fijo el instante `center` (por defecto: el cursor si se ve, si no el centro)."""
        if center is None:
            center = playhead if self.start <= playhead <= self.start + self.window else self.start + self.window / 2
        frac = (center - self.start) / max(self.window, 1e-9)
        w = min(max(self.window * f, self.MIN_WINDOW), max(self.duration, 3.0))
        self.set_window(w, center - frac * w)

    def zoom_fit(self) -> None:
        """Todo el vídeo en la ventana."""
        self.set_window(max(self.duration, 3.0), 0.0)

    def zoom_to(self, a: float, b: float, margin: float = 0.12) -> None:
        """Ajusta la vista al tramo [a, b], con un margen (fracción de su duración) a cada lado."""
        w = max((b - a) * (1 + 2 * margin), self.MIN_WINDOW)
        self.set_window(w, (a + b) / 2 - w / 2)

    # ---- coordenadas y detalle (dependen del ancho en píxeles) ----
    def x(self, t: float, width: float) -> float:
        return (t - self.start) / self.window * width

    def t(self, x: float, width: float) -> float:
        return self.start + x / max(width, 1) * self.window

    def bar_px(self, width: float, grid: Optional[Grid]) -> float:
        """Ancho de un compás en pantalla (sin cuadrícula, se toma como compás un tramo de 2 s)."""
        spb_s = grid.beats_per_bar * 60.0 / grid.bpm if grid else 2.0
        return width / max(self.window, 1e-9) * spb_s

    def slot_px(self, width: float, grid: Optional[Grid]) -> float:
        """Separación en pantalla entre dos huecos consecutivos de la cuadrícula."""
        slots = grid.beats_per_bar * grid.subdivisions if grid else 8
        return self.bar_px(width, grid) / max(slots, 1)

    def arrow_mode(self, width: float, grid: Optional[Grid]) -> str:
        px = self.slot_px(width, grid)
        return "arrow" if px >= self.ARROW_FULL_PX else "tick" if px >= self.ARROW_TICK_PX else "none"

    def detail_level(self, width: float, grid: Optional[Grid]) -> int:
        px = self.bar_px(width, grid)
        return 0 if px >= self.LEVEL_PX[0] else 1 if px >= self.LEVEL_PX[1] else 2 if px >= self.LEVEL_PX[2] else 3
