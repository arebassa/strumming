"""Zoom del vídeo (puro): la zona que se amplía, el rectángulo con que se elige y lo que la zona da al exportar.

La zona siempre tiene la forma del vídeo, así que mide la **misma fracción en ancho y en alto**: se guarda como su esquina
superior izquierda y su lado, en fracciones del vídeo entero (1 = el vídeo entero, 1/8 = el máximo aumento)."""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Optional

from .timecodes import VideoInfo, target_size

MAX_ZOOM = 8.0        # el mayor aumento: la zona mide 1/8 del vídeo
STEP = 1.5            # cada «acercar» o «alejar» cambia el aumento en este factor
MIN_PICK = 0.02       # una zona elegida más pequeña que esta fracción de lo que se ve se descarta (un clic, un temblor)
_EPS = 1e-9


@dataclass(frozen=True)
class Zoom:
    x: float = 0.0    # esquina superior izquierda de la zona (fracción del vídeo)
    y: float = 0.0
    f: float = 1.0    # lado de la zona (fracción del vídeo), igual en ancho y en alto

    @property
    def is_whole(self) -> bool:
        return self.f >= 1.0 - _EPS

    @property
    def factor(self) -> float:
        """Aumento: 1 = el vídeo entero, 2 = la zona mide la mitad."""
        return 1.0 / self.f

    @property
    def can_zoom_in(self) -> bool:
        return self.f > 1.0 / MAX_ZOOM + _EPS

    @property
    def can_zoom_out(self) -> bool:
        return not self.is_whole

    def pick(self, left: float, top: float, side: float) -> Optional["Zoom"]:
        """La zona que sale de elegir, **dentro de lo que ahora se ve**, el cuadrado de esquina (`left`, `top`) y lado `side` (fracciones
        de lo que se ve; con la forma del vídeo vale lo mismo en ancho que en alto). Se compone con el zoom actual. None si es demasiado pequeña."""
        if side < MIN_PICK:
            return None
        cx, cy = self.x + self.f * (left + side / 2), self.y + self.f * (top + side / 2)
        f = _limit(self.f * side)
        return _zone(cx - f / 2, cy - f / 2, f)

    def zoom_by(self, factor: float) -> "Zoom":
        """Acerca (`factor` > 1) o aleja (< 1) alrededor del centro de lo que se ve, sin pasar de los topes ni salir del vídeo."""
        cx, cy = self.x + self.f / 2, self.y + self.f / 2
        f = _limit(self.f / factor)
        return _zone(cx - f / 2, cy - f / 2, f)

    def zoom_in(self) -> "Zoom":
        return self.zoom_by(STEP)

    def zoom_out(self) -> "Zoom":
        return self.zoom_by(1.0 / STEP)

    def pan(self, dx: float, dy: float) -> "Zoom":
        """Mueve la zona (`dx`, `dy` en fracciones del vídeo entero) sin dejarla salir del vídeo."""
        return _zone(self.x + dx, self.y + dy, self.f)


WHOLE = Zoom()


def _limit(f: float) -> float:
    return min(1.0, max(1.0 / MAX_ZOOM, f))


def _zone(x: float, y: float, f: float) -> Zoom:
    """La zona de lado `f` lo más cerca posible de (`x`, `y)` sin salirse del vídeo; con lado 1 es el vídeo entero."""
    if f >= 1.0 - _EPS:
        return WHOLE
    return Zoom(min(max(x, 0.0), 1.0 - f), min(max(y, 0.0), 1.0 - f), f)


def rubber_rect(area: tuple[float, float, float, float], origin: tuple[float, float], current: tuple[float, float]) -> tuple[float, float, float, float]:
    """(izquierda, arriba, ancho, alto) del rectángulo que se dibuja al elegir una zona: sale del punto pulsado `origin` hacia donde está
    `current`, con la forma del vídeo (`area` = dónde se ve: izquierda, arriba, ancho, alto), sin salirse de él. Gana el lado que más se aleja."""
    al, at, aw, ah = area
    ox, oy = min(max(origin[0], al), al + aw), min(max(origin[1], at), at + ah)
    dx, dy = current[0] - ox, current[1] - oy
    right, down = dx >= 0, dy >= 0
    aspect = aw / ah
    w = max(abs(dx), abs(dy) * aspect)
    h = w / aspect
    if w <= 0:
        return ox, oy, 0.0, 0.0
    room_w = (al + aw - ox) if right else (ox - al)
    room_h = (at + ah - oy) if down else (oy - at)
    k = min(1.0, room_w / w, room_h / h)
    w, h = w * k, h * k
    return (ox if right else ox - w), (oy if down else oy - h), w, h


def _even(v: float) -> int:
    return 2 * int(round(v / 2))


def crop_box(zoom: Zoom, width: int, height: int) -> tuple[int, int, int, int]:
    """(x, y, ancho, alto) en píxeles de la zona sobre un vídeo de `width`×`height` (tal como se ve, ya girado): todo par (el H.264 en 4:2:0
    no admite otra cosa) y dentro del vídeo. Sin zoom es el vídeo entero con tamaño par, el mismo que ya da `target_size`."""
    W, H = width - width % 2, height - height % 2
    if zoom.is_whole:
        return 0, 0, W, H
    w, h = min(W, max(2, _even(zoom.f * width))), min(H, max(2, _even(zoom.f * height)))
    return min(_even(zoom.x * width), W - w), min(_even(zoom.y * height), H - h), w, h


def output_size(info: VideoInfo, max_height: Optional[int], zoom: Optional[Zoom] = None) -> tuple[int, int]:
    """Tamaño del vídeo exportado: la regla de siempre (`target_size`, sin ampliar nunca) aplicada al tamaño real de la zona si hay zoom."""
    if zoom is None or zoom.is_whole:
        return target_size(info, max_height)
    _x, _y, w, h = crop_box(zoom, info.width, info.height)
    return target_size(replace(info, width=w, height=h), max_height)
