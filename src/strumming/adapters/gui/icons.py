"""Iconos vectoriales de la interfaz: un único estilo de trazo, en vez de emojis de colores mezclados con texto."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

FG = "#d7d9de"
KINDS = {"play", "pause", "undo", "redo", "open", "export", "gear", "metro", "note", "next", "volume", "mute", "eye", "slow",
         "strum", "pin", "tag", "pulse", "loop", "cancel", "panel", "flag", "grid", "back", "hit", "dot", "resnap", "plus", "trash",
         "repeat", "repeat_off", "repeat_loop", "panel_bottom", "zoom_fit", "zoom_loop", "scissors", "to_start", "rewind", "forward", "sliders", "click",
         "save", "loop_in", "loop_out", "loop_free", "loop_beats", "loop_bars", "lupa", "minus", "zoom_all", "lyrics"}


# ───────────────────────────── iconos dibujados (un único estilo de trazo) ─────────────────────────────
def icon(kind: str, color: str = FG, size: int = 22, on_color=None) -> QIcon:
    """Icono de trazo. Con `on_color`, el estado «marcado» (botón de dos estados) se dibuja con ese color y el normal con `color`."""
    ic = QIcon()
    states = [(color, QIcon.Normal, QIcon.Off), ("#5d6068", QIcon.Disabled, QIcon.Off), ("#ffffff", QIcon.Active, QIcon.Off)]
    if on_color:
        states += [(on_color, QIcon.Normal, QIcon.On), ("#5d6068", QIcon.Disabled, QIcon.On), (on_color, QIcon.Active, QIcon.On)]
    for mode_color, mode, state in states:
        pm = QPixmap(size * 2, size * 2); pm.setDevicePixelRatio(2); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
        c = QColor(mode_color)
        pen = QPen(c, 1.7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin); p.setPen(pen); p.setBrush(Qt.NoBrush)
        s = float(size); m = s * 0.18
        r = QRectF(m, m, s - 2 * m, s - 2 * m)
        L, T, R, B = r.left(), r.top(), r.right(), r.bottom(); cx, cy = r.center().x(), r.center().y()
        path = QPainterPath()
        if kind == "play":
            path.moveTo(L + 2, T); path.lineTo(R, cy); path.lineTo(L + 2, B); path.closeSubpath(); p.setBrush(c); p.drawPath(path)
        elif kind == "pause":
            p.setBrush(c); p.setPen(Qt.NoPen)
            p.drawRoundedRect(QRectF(L + 1, T, 3.6, r.height()), 1.2, 1.2); p.drawRoundedRect(QRectF(R - 4.6, T, 3.6, r.height()), 1.2, 1.2)
        elif kind in ("undo", "redo"):
            sx = 1 if kind == "undo" else -1
            def X(x): return cx + sx * (x - cx)
            path.moveTo(X(L + 1), T + 3); path.lineTo(X(L + 1), cy - 1); path.lineTo(X(L + 5), cy - 1)
            p.drawPath(path)
            arc = QPainterPath(); arc.moveTo(X(L + 1), cy - 1)
            arc.cubicTo(X(L + 3), T - 1, X(R), T, X(R), cy + 2); arc.cubicTo(X(R), B - 1, X(cx), B, X(cx - 2), B)
            p.drawPath(arc)
        elif kind == "open":
            path.moveTo(L, B); path.lineTo(L, T + 2); path.lineTo(cx - 1, T + 2); path.lineTo(cx + 1, T + 4); path.lineTo(R, T + 4)
            path.lineTo(R, B); path.closeSubpath(); p.drawPath(path)
        elif kind == "export":
            p.drawLine(QPointF(cx, B - 5), QPointF(cx, T)); p.drawLine(QPointF(cx, T), QPointF(cx - 3.5, T + 3.5)); p.drawLine(QPointF(cx, T), QPointF(cx + 3.5, T + 3.5))
            path.moveTo(L, cy + 1); path.lineTo(L, B); path.lineTo(R, B); path.lineTo(R, cy + 1); p.drawPath(path)
        elif kind == "save":            # una flecha que baja a una bandeja (guardar; «export» es la misma bandeja con la flecha hacia arriba)
            p.drawLine(QPointF(cx, T), QPointF(cx, B - 5)); p.drawLine(QPointF(cx, B - 5), QPointF(cx - 3.5, B - 8.5)); p.drawLine(QPointF(cx, B - 5), QPointF(cx + 3.5, B - 8.5))
            path.moveTo(L, cy + 1); path.lineTo(L, B); path.lineTo(R, B); path.lineTo(R, cy + 1); p.drawPath(path)
        elif kind == "lyrics":          # una hoja con renglones
            path.addRoundedRect(QRectF(L + 1.5, T, R - L - 3, B - T), 2, 2); p.drawPath(path)
            for y, short in ((T + 4, 0), (cy, 0), (B - 4, 3)):
                p.drawLine(QPointF(L + 5, y), QPointF(R - 5 - short, y))
        elif kind == "gear":
            p.drawEllipse(QPointF(cx, cy), 3.0, 3.0)
            for i in range(8):
                a = i * math.pi / 4
                p.drawLine(QPointF(cx + math.cos(a) * 5.4, cy + math.sin(a) * 5.4), QPointF(cx + math.cos(a) * 8.0, cy + math.sin(a) * 8.0))
            p.drawEllipse(QPointF(cx, cy), 5.4, 5.4)
        elif kind == "metro":
            path.moveTo(L + 2, B); path.lineTo(cx - 2, T); path.lineTo(cx + 2, T); path.lineTo(R - 2, B); path.closeSubpath(); p.drawPath(path)
            p.drawLine(QPointF(cx, B - 2), QPointF(cx + 3.5, T + 4))
        elif kind == "note":
            p.setBrush(c); p.drawEllipse(QPointF(L + 3.5, B - 3), 3.2, 2.6); p.setBrush(Qt.NoBrush)
            p.drawLine(QPointF(L + 6.5, B - 3.5), QPointF(L + 6.5, T)); p.drawLine(QPointF(L + 6.5, T), QPointF(R, T + 2.5))
        elif kind == "next":
            path.moveTo(L + 1, T + 1); path.lineTo(R - 4, cy); path.lineTo(L + 1, B - 1); path.closeSubpath(); p.setBrush(c); p.drawPath(path)
            p.drawLine(QPointF(R - 1, T + 1), QPointF(R - 1, B - 1))
        elif kind in ("volume", "mute"):
            path.moveTo(L, cy - 3); path.lineTo(L + 4, cy - 3); path.lineTo(cx + 1, T + 1); path.lineTo(cx + 1, B - 1); path.lineTo(L + 4, cy + 3); path.lineTo(L, cy + 3)
            path.closeSubpath(); p.drawPath(path)
            if kind == "volume":
                p.drawArc(QRectF(cx - 1, cy - 4.5, 9, 9), -50 * 16, 100 * 16); p.drawArc(QRectF(cx - 1, cy - 7.5, 15, 15), -50 * 16, 100 * 16)
            else:
                p.drawLine(QPointF(cx + 4, cy - 3.5), QPointF(R, cy + 3.5)); p.drawLine(QPointF(R, cy - 3.5), QPointF(cx + 4, cy + 3.5))
        elif kind == "panel":
            p.drawRoundedRect(r, 3, 3); p.drawLine(QPointF(R - 6, T), QPointF(R - 6, B))
        elif kind == "panel_bottom":
            p.drawRoundedRect(r, 3, 3); p.drawLine(QPointF(L, B - 6), QPointF(R, B - 6))
        elif kind == "flag":
            p.drawLine(QPointF(L + 2, T), QPointF(L + 2, B)); p.setBrush(c)
            p.drawPolygon([QPointF(L + 2, T), QPointF(R, T + 3.5), QPointF(L + 2, T + 7)])
        elif kind == "grid":
            for f in (0.33, 0.66):
                p.drawLine(QPointF(L + r.width() * f, T), QPointF(L + r.width() * f, B))
                p.drawLine(QPointF(L, T + r.height() * f), QPointF(R, T + r.height() * f))
            p.drawRect(r)
        elif kind == "back":
            p.drawLine(QPointF(L + 1, T), QPointF(L + 1, B)); p.setBrush(c)
            p.drawPolygon([QPointF(R, T + 1), QPointF(L + 4, cy), QPointF(R, B - 1)])
        elif kind == "to_start":
            p.drawLine(QPointF(L + 1, T), QPointF(L + 1, B)); p.setBrush(c)
            p.drawPolygon([QPointF(R, T + 1), QPointF(L + 4, cy), QPointF(R, B - 1)])
        elif kind in ("rewind", "forward"):
            sgn = 1 if kind == "rewind" else -1
            p.setBrush(c)
            for off in (-3.6, 3.6):
                x = cx + off
                p.drawPolygon([QPointF(x + sgn * 3.4, T + 2), QPointF(x - sgn * 3.4, cy), QPointF(x + sgn * 3.4, B - 2)])
        elif kind == "click":                         # metrónomo con una onda de sonido: el que suena
            bx = L + (R - L) * 0.30
            p.drawLine(QPointF(L + 1, B), QPointF(bx - 1.5, T)); p.drawLine(QPointF(bx + 1.5, T), QPointF(bx + 4.5, B))
            p.drawLine(QPointF(L + 1, B), QPointF(bx + 4.5, B)); p.drawLine(QPointF(bx + 1, B - 2), QPointF(bx + 3, T + 4))
            p.drawArc(QRectF(R - 8, cy - 3.5, 7, 7), -50 * 16, 100 * 16); p.drawArc(QRectF(R - 11, cy - 7, 14, 14), -50 * 16, 100 * 16)
        elif kind == "sliders":
            for y, kx in ((T + 2.5, cx + 3.5), (cy, cx - 3.5), (B - 2.5, cx + 2)):
                p.drawLine(QPointF(L, y), QPointF(kx - 3.2, y)); p.drawLine(QPointF(kx + 3.2, y), QPointF(R, y)); p.drawEllipse(QPointF(kx, y), 2.4, 2.4)
        elif kind == "hit":
            p.drawLine(QPointF(cx, T), QPointF(cx, B - 3))
            p.drawLine(QPointF(cx, B - 3), QPointF(cx - 3.5, B - 6.5)); p.drawLine(QPointF(cx, B - 3), QPointF(cx + 3.5, B - 6.5))
            p.drawLine(QPointF(L, B), QPointF(R, B))
        elif kind == "dot":
            p.setBrush(c); p.setPen(Qt.NoPen); p.drawEllipse(QPointF(cx, cy), 5.5, 5.5)
        elif kind == "resnap":
            p.drawArc(QRectF(L, T, r.width(), r.height()), 40 * 16, 270 * 16)
            p.drawLine(QPointF(R - 1, T + 1), QPointF(R - 1, T + 5.5)); p.drawLine(QPointF(R - 1, T + 1), QPointF(R - 5.5, T + 1.5))
        elif kind == "plus":
            p.drawLine(QPointF(cx, T + 1), QPointF(cx, B - 1)); p.drawLine(QPointF(L + 1, cy), QPointF(R - 1, cy))
        elif kind == "minus":
            p.drawLine(QPointF(L + 1, cy), QPointF(R - 1, cy))
        elif kind == "lupa":            # una lupa vacía: elegir una zona (las de «ver todo» y «bucle» llevan algo dentro)
            zx, zy = cx - 1.5, cy - 1.5
            p.drawEllipse(QPointF(zx, zy), 6, 6); p.drawLine(QPointF(zx + 4.4, zy + 4.4), QPointF(R + 1, B + 1))
        elif kind == "zoom_all":        # cuatro esquinas: el vídeo entero
            for sx, x in ((1, L), (-1, R)):
                for sy, y in ((1, T), (-1, B)):
                    p.drawLine(QPointF(x, y), QPointF(x + sx * 3.8, y)); p.drawLine(QPointF(x, y), QPointF(x, y + sy * 3.8))
        elif kind == "scissors":
            p.drawEllipse(QPointF(L + 3.2, B - 2.6), 2.5, 2.5); p.drawEllipse(QPointF(R - 3.2, B - 2.6), 2.5, 2.5)
            p.drawLine(QPointF(L + 4.8, B - 4.6), QPointF(R - 0.5, T + 0.5)); p.drawLine(QPointF(R - 4.8, B - 4.6), QPointF(L + 0.5, T + 0.5))
        elif kind == "trash":
            p.drawLine(QPointF(L, T + 3), QPointF(R, T + 3)); p.drawLine(QPointF(cx - 2.5, T + 3), QPointF(cx - 2.5, T + 1))
            p.drawLine(QPointF(cx - 2.5, T + 1), QPointF(cx + 2.5, T + 1)); p.drawLine(QPointF(cx + 2.5, T + 1), QPointF(cx + 2.5, T + 3))
            path.moveTo(L + 2, T + 3); path.lineTo(L + 3, B); path.lineTo(R - 3, B); path.lineTo(R - 2, T + 3); p.drawPath(path)
            p.drawLine(QPointF(cx, T + 6), QPointF(cx, B - 3))
        elif kind == "pulse":
            pts = [(L, cy), (L + 3, cy), (L + 5, T), (L + 8, B), (L + 10.5, cy - 2), (L + 12, cy), (R, cy)]
            for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        elif kind == "loop":
            p.drawRoundedRect(QRectF(L, T + 3, r.width(), r.height() - 6), 4, 4)
            p.drawLine(QPointF(cx - 1, T + 3), QPointF(cx + 2.5, T)); p.drawLine(QPointF(cx - 1, T + 3), QPointF(cx + 2.5, T + 6))
            p.drawLine(QPointF(R - 2, B + 1), QPointF(R + 2, B - 4)); p.drawLine(QPointF(R + 2, B + 1), QPointF(R - 2, B - 4))
        elif kind in ("repeat", "repeat_off", "repeat_loop"):     # dos flechas que se persiguen; tachadas / con corchetes
            top = QPainterPath(); top.moveTo(L + 1, cy - 1); top.cubicTo(L + 1, T, R - 4, T - 1, R - 1, cy - 4); p.drawPath(top)
            p.drawLine(QPointF(R - 1, cy - 4), QPointF(R - 1, cy - 8)); p.drawLine(QPointF(R - 1, cy - 4), QPointF(R - 5, cy - 4))
            bot = QPainterPath(); bot.moveTo(R - 1, cy + 1); bot.cubicTo(R - 1, B, L + 4, B + 1, L + 1, cy + 4); p.drawPath(bot)
            p.drawLine(QPointF(L + 1, cy + 4), QPointF(L + 1, cy + 8)); p.drawLine(QPointF(L + 1, cy + 4), QPointF(L + 5, cy + 4))
            if kind == "repeat_off":
                p.drawLine(QPointF(L - 1, B + 1), QPointF(R + 1, T - 1))
            elif kind == "repeat_loop":
                for sx, d in ((-3, 2), (3, -2)):
                    p.drawLine(QPointF(cx + sx, cy - 3), QPointF(cx + sx, cy + 3))
                    p.drawLine(QPointF(cx + sx, cy - 3), QPointF(cx + sx + d, cy - 3)); p.drawLine(QPointF(cx + sx, cy + 3), QPointF(cx + sx + d, cy + 3))
        elif kind == "cancel":
            p.drawEllipse(r); p.drawLine(QPointF(cx - 3.2, cy - 3.2), QPointF(cx + 3.2, cy + 3.2)); p.drawLine(QPointF(cx + 3.2, cy - 3.2), QPointF(cx - 3.2, cy + 3.2))
        elif kind == "eye":
            path.moveTo(L - 1, cy); path.quadTo(cx, T - 3, R + 1, cy); path.quadTo(cx, B + 3, L - 1, cy); p.drawPath(path)
            p.drawEllipse(QPointF(cx, cy), 2.4, 2.4)
        elif kind == "slow":
            p.drawEllipse(r); p.drawLine(QPointF(cx, cy), QPointF(cx, T + 3)); p.drawLine(QPointF(cx, cy), QPointF(cx + 3.6, cy + 1.6))
        elif kind == "strum":
            p.drawLine(QPointF(L + 3, T), QPointF(L + 3, B)); p.drawLine(QPointF(L + 3, B), QPointF(L, B - 3.4)); p.drawLine(QPointF(L + 3, B), QPointF(L + 6, B - 3.4))
            p.drawLine(QPointF(R - 3, B), QPointF(R - 3, T)); p.drawLine(QPointF(R - 3, T), QPointF(R - 6, T + 3.4)); p.drawLine(QPointF(R - 3, T), QPointF(R, T + 3.4))
        elif kind == "pin":
            p.drawLine(QPointF(L + 3, T), QPointF(L + 3, B)); path.moveTo(L + 3, T); path.lineTo(R, T + 3.5); path.lineTo(L + 3, T + 7); p.setBrush(c); p.drawPath(path)
        elif kind == "tag":
            path.moveTo(L, T + 2); path.lineTo(cx + 2, T + 2); path.lineTo(R, cy + 1); path.lineTo(cx + 3, B); path.lineTo(L, cy + 1); path.closeSubpath(); p.drawPath(path)
            p.drawEllipse(QPointF(L + 3.5, T + 5.5), 1.3, 1.3)
        elif kind == "loop_in":         # «el bucle empieza aquí»: un corchete de apertura y una flecha que sigue hacia delante
            p.drawLine(QPointF(L + 2.5, T), QPointF(L + 2.5, B))
            p.drawLine(QPointF(L + 2.5, T), QPointF(L + 6.5, T)); p.drawLine(QPointF(L + 2.5, B), QPointF(L + 6.5, B))
            p.drawLine(QPointF(L + 6.5, cy), QPointF(R, cy))
            p.drawLine(QPointF(R, cy), QPointF(R - 3.2, cy - 3)); p.drawLine(QPointF(R, cy), QPointF(R - 3.2, cy + 3))
        elif kind == "loop_out":        # «el bucle acaba aquí»: una flecha que llega a un corchete de cierre
            p.drawLine(QPointF(R - 2.5, T), QPointF(R - 2.5, B))
            p.drawLine(QPointF(R - 2.5, T), QPointF(R - 6.5, T)); p.drawLine(QPointF(R - 2.5, B), QPointF(R - 6.5, B))
            p.drawLine(QPointF(L, cy), QPointF(R - 6, cy))
            p.drawLine(QPointF(R - 6, cy), QPointF(R - 9.2, cy - 3)); p.drawLine(QPointF(R - 6, cy), QPointF(R - 9.2, cy + 3))
        elif kind == "loop_free":       # modo Libre: una línea continua con dos asas, que se pueden dejar en cualquier punto
            p.drawLine(QPointF(L, cy), QPointF(R, cy)); p.setBrush(c); p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(L + 2.5, cy), 2.3, 2.3); p.drawEllipse(QPointF(R - 2.5, cy), 2.3, 2.3)
        elif kind == "loop_beats":      # modo Pulsos: una fila de puntos, los pulsos
            p.setBrush(c); p.setPen(Qt.NoPen)
            for x in (L + 1.5, cx, R - 1.5):
                p.drawEllipse(QPointF(x, cy), 2.1, 2.1)
        elif kind == "loop_bars":       # modo Compases: tres rayas de compás
            for x in (L + 1.5, cx, R - 1.5):
                p.drawLine(QPointF(x, T + 0.5), QPointF(x, B - 0.5))
        elif kind in ("zoom_fit", "zoom_loop"):     # lupa; dentro, un punto (ver todo) o unos corchetes (bucle)
            zx, zy = cx - 1.5, cy - 1.5
            p.drawEllipse(QPointF(zx, zy), 6, 6); p.drawLine(QPointF(zx + 4.4, zy + 4.4), QPointF(R + 1, B + 1))
            if kind == "zoom_fit":
                p.drawLine(QPointF(zx - 3, zy), QPointF(zx + 3, zy))
                for sx in (-1, 1):
                    p.drawLine(QPointF(zx + sx * 3, zy), QPointF(zx + sx * 0.8, zy - 2.2)); p.drawLine(QPointF(zx + sx * 3, zy), QPointF(zx + sx * 0.8, zy + 2.2))
            else:
                for sx in (-1, 1):
                    x = zx + sx * 2.5
                    p.drawLine(QPointF(x, zy - 2.5), QPointF(x, zy + 2.5))
                    p.drawLine(QPointF(x, zy - 2.5), QPointF(x - sx * 1.5, zy - 2.5)); p.drawLine(QPointF(x, zy + 2.5), QPointF(x - sx * 1.5, zy + 2.5))
        p.end()
        ic.addPixmap(pm, mode, state)
    return ic
