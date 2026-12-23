"""Dónde va cada elemento de la superposición de acordes (PRD 0021): geometría pura, con las medidas ya tomadas.

Un rectángulo es (x, y, ancho, alto) respecto a la esquina del vídeo. El grupo (acorde actual, siguiente y pulsos) cuelga del punto de referencia:
el centro del nombre del acorde actual. Cada elemento tiene su hueco reservado, se vea o no, así que apagar uno no mueve a los demás."""
from __future__ import annotations

from typing import NamedTuple, Optional

SIDES = ("right", "left", "up", "down")
BEATS_WITH = ("next", "current")


class Rect(NamedTuple):
    x: float
    y: float
    w: float
    h: float

    @property
    def right(self):
        return self.x + self.w

    @property
    def bottom(self):
        return self.y + self.h

    @property
    def cx(self):
        return self.x + self.w / 2

    @property
    def cy(self):
        return self.y + self.h / 2

    def moved(self, dx: float, dy: float) -> "Rect":
        return Rect(self.x + dx, self.y + dy, self.w, self.h)


def centred(cx: float, cy: float, w: float, h: float) -> Rect:
    return Rect(cx - w / 2, cy - h / 2, w, h)


def union(rects) -> Rect:
    rects = [r for r in rects if r.w > 0 and r.h > 0]
    if not rects:
        return Rect(0, 0, 0, 0)
    x, y = min(r.x for r in rects), min(r.y for r in rects)
    return Rect(x, y, max(r.right for r in rects) - x, max(r.bottom for r in rects) - y)


def overlaps(a: Rect, b: Rect) -> bool:
    return a.w > 0 and a.h > 0 and b.w > 0 and b.h > 0 and a.x < b.right - 0.5 and b.x < a.right - 0.5 and a.y < b.bottom - 0.5 and b.y < a.bottom - 0.5


def group(current: tuple, nxt: tuple, beats: tuple, side: str, beats_with: str, gap: float, beats_gap: float) -> dict:
    """Los huecos del grupo con el punto de referencia en (0, 0). `current`, `nxt`, `beats` = (ancho, alto); un hueco de ancho 0 no ocupa."""
    cw, ch = current
    nw, nh = nxt
    bw, bh = beats
    cur_col = max(cw, bw if beats_with == "current" else 0)
    nxt_col = max(nw, bw if beats_with == "next" else 0)
    cur = centred(0, 0, cw, ch)
    if side in ("right", "left"):
        sign = 1 if side == "right" else -1
        nx = centred(sign * (cur_col / 2 + gap + nxt_col / 2), 0, nw, nh)
    else:
        sign = 1 if side == "down" else -1
        nx = centred(0, sign * (ch / 2 + gap + nh / 2), nw, nh)
    host, occupied = (nx, side == "up") if beats_with == "next" else (cur, side == "down")
    # debajo de su acorde; si ahí está el otro, encima
    y = host.y - beats_gap - bh if occupied else host.bottom + beats_gap
    return {"current": cur, "next": nx, "beats": Rect(host.cx - bw / 2, y, bw, bh)}


def keep_inside(box: Rect, width: float, height: float, margin: float) -> tuple[float, float]:
    """Lo mínimo que hay que moverlo para que no se salga; si no cabe, queda pegado al margen de arriba o de la izquierda."""
    def fix(lo, size, total):
        if size > total - 2 * margin or lo < margin:
            return margin - lo
        over = lo + size - (total - margin)
        return -over if over > 0 else 0.0
    return fix(box.x, box.w, width), fix(box.y, box.h, height)


def overflow(box: Rect, width: float, height: float, margin: float) -> tuple[float, float]:
    """Cuánto sobra de ancho y de alto, como fracción del espacio disponible (0 = cabe)."""
    fw, fh = max(width - 2 * margin, 1.0), max(height - 2 * margin, 1.0)
    return max(0.0, box.w - fw) / fw, max(0.0, box.h - fh) / fh


def place_group(rects: dict, width: float, height: float, margin: float, point: Optional[tuple] = None,
                corner: tuple = (1.0, 0.0)) -> tuple[dict, tuple[float, float]]:
    """Coloca el grupo: con `point` (0–1, 0–1 del vídeo) el punto de referencia va ahí; si no, el grupo entero va al rincón `corner`.
    Después se mete dentro del vídeo. Devuelve (huecos, punto de referencia en píxeles)."""
    box = union(rects.values())
    if point is not None:
        ax, ay = point[0] * width, point[1] * height
    else:
        ax = margin + corner[0] * max(0.0, width - 2 * margin - box.w) - box.x
        ay = margin + corner[1] * max(0.0, height - 2 * margin - box.h) - box.y
    dx, dy = keep_inside(box.moved(ax, ay), width, height, margin)
    ax, ay = ax + dx, ay + dy
    return {k: r.moved(ax, ay) for k, r in rects.items()}, (ax, ay)


def place_row(size: tuple, anchor_group: Rect, width: float, height: float, margin: float, gap: float,
              point: Optional[tuple] = None, first: Optional[float] = None) -> Rect:
    """La fila (o las filas): con `point` (0–1) va suelta, con el centro de la **primera** fila (de alto `first`) ahí y las demás debajo;
    si no, unida debajo del grupo, o encima si debajo no cabe. Nunca mueve el grupo."""
    w, h = size
    if point is not None:
        r = Rect(point[0] * width - w / 2, point[1] * height - (first or h) / 2, w, h)
    else:
        y = anchor_group.bottom + gap
        if y + h > height - margin and anchor_group.y - gap - h >= margin:
            y = anchor_group.y - gap - h
        r = Rect(anchor_group.cx - w / 2, y, w, h)
    return r.moved(*keep_inside(r, width, height, margin))
