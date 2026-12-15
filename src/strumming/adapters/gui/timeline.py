"""Línea de tiempo de rasgueos: flechas, cuadrícula, bucle y corrección manual."""
from __future__ import annotations

from typing import Optional

import numpy as np

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QMenu, QWidget
from ...domain import chords as chordlib

from ...domain.grid import assign_slots, bar_base, position_at, slot_timeline
from ...domain.models import DOWN, FANTASMA, Chord, Grid, SONORO, Strum, UP

HIT = 10  # px de tolerancia para agarrar un rasgueo
ROW_H = 26   # alto de la fila de acordes


class Timeline(QWidget):
    seekRequested = Signal(float)       # s (tiempo del vídeo original)
    loopChanged = Signal(object)        # (a, b) o None (solo cuando lo cambia el usuario con el ratón)
    loopSet = Signal(bool)              # hay bucle o no, lo cambie quien lo cambie
    strumsEdited = Signal()
    activeChanged = Signal(int)
    viewChanged = Signal()              # cambió el inicio o el ancho de la ventana visible
    chordsAboutToChange = Signal()      # antes de cualquier edición de acordes (para deshacer)
    chordsEdited = Signal()
    chordSelected = Signal(int)         # índice (ordenado) del cambio pulsado
    startChanged = Signal(float)        # el usuario arrastró la bandera de inicio de la canción

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(120)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.duration = 0.0
        self.strums: list[Strum] = []
        self.grid: Optional[Grid] = None
        self.quantized = False
        self.playhead = 0.0
        self._loop: Optional[tuple[float, float]] = None
        self.window = 8.0          # segundos visibles
        self.start = 0.0
        self.follow = True
        self._drag = None          # ("strum", idx) | ("loop", t0)
        self._slot_times: list[float] = []
        self._idx: list[int] = []
        self._kmin = 0
        self._ktimes = None        # tiempo real de cada posición de la cuadrícula
        self._bar_base = 0         # para numerar los compases igual que la lista
        self.chords: list[Chord] = []
        self.show_chords = False   # dibujar la fila «Acordes»
        self.edit_chords = False   # y permitir añadir/arrastrar/borrar en ella
        self.snap_chords = True    # al añadir, ajustar a la cuadrícula
        self.sel_chord = -1
        self.fixed_start: Optional[float] = None   # inicio fijado por el usuario
        self.auto_start = 0.0                      # inicio automático (si no hay fijado)
        self._start_drag: Optional[float] = None
        self._chord_moved = False

    # ---- datos ----
    def set_chords(self, chords):
        self.chords = chords
        self.sel_chord = -1
        self.update()

    def set_start(self, fixed: Optional[float], auto: float):
        self.fixed_start, self.auto_start = fixed, auto
        self.update()

    def _flag_t(self) -> float:
        if self._start_drag is not None:
            return self._start_drag
        return self.fixed_start if self.fixed_start is not None else self.auto_start

    def _on_flag(self, x, y) -> bool:
        return y < 22 and abs(self._x(self._flag_t()) - x) <= 14

    def snap(self, t: float) -> float:
        if not (self.snap_chords and self.grid and self._ktimes is not None):
            return t
        bt = self.chord_beat_times()
        return chordlib.snap_time(t, 0, bt) if bt is not None and len(bt) else t          # siempre al pulso, no a la subdivisión

    def _row_top(self) -> float:
        return self.height() - ROW_H - 24

    def _in_row(self, y) -> bool:
        return self.show_chords and self._row_top() <= y <= self._row_top() + ROW_H

    def _chord_hit(self, x) -> int:
        best, bd = -1, HIT + 1
        for i, c in enumerate(chordlib.sorted_chords(self.chords)):
            d = abs(self._x(c.time) - x)
            if d < bd:
                best, bd = i, d
        return best

    def add_chord_at(self, t: float, snap: bool = True, fallback_exact: bool = False):
        """Añade un cambio de acorde (ajustado a la cuadrícula si procede). Devuelve el Chord o None.

        `fallback_exact`: si la casilla de la cuadrícula ya tiene una marca, usa el instante exacto en vez de rechazarlo."""
        t0 = max(0.0, min(t, self.duration))
        t = self.snap(t) if snap else t
        t = max(0.0, min(t, self.duration))
        taken = lambda x: any(abs(c.time - x) < chordlib.MIN_GAP for c in self.chords)
        if taken(t) and fallback_exact:
            t = t0
        if taken(t):
            return None                      # duplicado: no cambia nada, así que tampoco hay paso que deshacer
        self.chordsAboutToChange.emit()
        c = chordlib.add_change(self.chords, t)
        if c is not None:
            self.sel_chord = chordlib.sorted_chords(self.chords).index(c)
            self.chordsEdited.emit()
        self.update()
        return c

    def delete_chord(self, i: int):
        cs = chordlib.sorted_chords(self.chords)
        if 0 <= i < len(cs):
            self.chordsAboutToChange.emit()
            self.chords.remove(cs[i])
            self.sel_chord = -1
            self.chordsEdited.emit()
            self.update()

    def chord_beat_times(self):
        """Instantes de los pulsos (no de las subdivisiones) de la cuadrícula, siguiendo la deriva del tempo; None sin cuadrícula."""
        if not self.grid or self._ktimes is None:
            return None
        kt = np.asarray(self._ktimes, dtype=float)
        return kt[(self._kmin + np.arange(len(kt))) % self.grid.subdivisions == 0]

    def set_chord_times(self, times, select=None):
        """Pone los instantes de los cambios (en el orden de `chords.sorted_chords`) como una sola edición."""
        cs = chordlib.sorted_chords(self.chords)
        self.chordsAboutToChange.emit()
        for c, t in zip(cs, times):
            c.time = float(t)
        self.chords.sort(key=lambda c: c.time)
        if select is not None:
            self.sel_chord = select
        self.chordsEdited.emit()
        self.update()

    def set_data(self, duration, strums, grid):
        self.duration, self.strums, self.grid = duration, strums, grid
        self._refresh_slots()
        self.update()

    def _refresh_slots(self):
        """Tiempo ideal de cada rasgueo en la cuadrícula (vista cuantizada)."""
        self._ktimes = None
        if not self.grid:
            self._slot_times, self._idx, self._bar_base = [], [], 0
            return
        g = self.grid
        self._kmin, self._ktimes = slot_timeline(self.strums, g, self.duration)
        if not self.strums:
            self._slot_times, self._idx, self._bar_base = [], [], 0
            return
        self._idx = assign_slots(self.strums, g)
        self._slot_times = [float(self._ktimes[k - self._kmin]) for k in self._idx]
        self._bar_base = bar_base(self._idx, g)

    def position_at(self, t: float):
        """Compás / pulso / subdivisión en el instante t (None si no hay cuadrícula)."""
        if not self.grid or self._ktimes is None:
            return None
        return position_at(self._kmin, self._ktimes, self.grid, self._bar_base, t)

    def set_playhead(self, t: float):
        self.playhead = t
        if self.follow and not self._drag and (t < self.start or t > self.start + self.window * 0.85):
            self.start = max(0.0, t - self.window * 0.15)
            self.viewChanged.emit()
        self.update()

    def max_start(self) -> float:
        return max(0.0, self.duration - self.window)

    def set_view_start(self, t: float):
        """Desplaza la ventana visible (acción manual: deja de seguir al cursor)."""
        t = min(max(0.0, t), self.max_start())
        if abs(t - self.start) < 1e-9:
            return
        self.start = t
        self.follow = False
        self.update()
        self.viewChanged.emit()

    MIN_WINDOW = 1.5

    def _set_window(self, window: float, start: float):
        self.window = min(max(window, self.MIN_WINDOW), max(self.duration, 3.0))
        self.start = min(max(0.0, start), self.max_start())
        self.follow = False
        self.update()
        self.viewChanged.emit()

    def zoom_by(self, f: float, center: Optional[float] = None):
        """Acerca (f < 1) o aleja (f > 1) manteniendo fijo el instante `center` (por defecto: el cursor si se ve, si no el centro)."""
        if center is None:
            center = self.playhead if self.start <= self.playhead <= self.start + self.window else self.start + self.window / 2
        frac = (center - self.start) / max(self.window, 1e-9)
        w = min(max(self.window * f, self.MIN_WINDOW), max(self.duration, 3.0))
        self._set_window(w, center - frac * w)

    def zoom_fit(self):
        """Todo el vídeo en la ventana."""
        self._set_window(max(self.duration, 3.0), 0.0)

    def zoom_to_loop(self, margin: float = 0.12):
        """Ajusta la vista al bucle, con un margen (fracción de su duración) a cada lado."""
        if not self.loop:
            return
        a, b = self.loop
        w = max((b - a) * (1 + 2 * margin), self.MIN_WINDOW)
        self._set_window(w, (a + b) / 2 - w / 2)

    def resume_follow(self):
        self.follow = True

    def set_quantized(self, on: bool):
        self.quantized = on
        self.update()

    def display_time(self, i: int) -> float:
        if self.quantized and i < len(self._slot_times):
            return self._slot_times[i]
        return self.strums[i].time

    def active_index(self) -> int:
        """Último rasgueo cuyo instante ya pasó."""
        a = -1
        for i, s in enumerate(self.strums):
            if s.time <= self.playhead + 0.02:
                a = i
            else:
                break
        return a

    # ---- coordenadas ----
    # niveles de detalle según el ancho que ocupa un compás en pantalla (px)
    LEVEL_PX = (140.0, 60.0, 20.0)          # ≥140: 0 todo · ≥60: 1 · ≥20: 2 · <20: 3 solo acordes y líneas de compás
    HELP_MIN_H = 160                        # con menos altura no se pinta la línea de ayuda
    BEATS_MIN_H = 130                       # ni los números de pulso

    def bar_px(self) -> float:
        """Ancho de un compás en pantalla (sin cuadrícula, se toma como compás un tramo de 2 s)."""
        spb_s = self.grid.beats_per_bar * 60.0 / self.grid.bpm if self.grid else 2.0
        return self.width() / max(self.window, 1e-9) * spb_s

    ARROW_FULL_PX, ARROW_TICK_PX = 24.0, 4.0    # separación entre rasgueos (px): ≥24 flechas · ≥4 trazos · menos, nada

    def slot_px(self) -> float:
        """Separación en pantalla entre dos huecos consecutivos de la cuadrícula (lo más juntos que pueden estar dos rasgueos)."""
        slots = self.grid.beats_per_bar * self.grid.subdivisions if self.grid else 8
        return self.bar_px() / max(slots, 1)

    def arrow_mode(self) -> str:
        px = self.slot_px()
        return "arrow" if px >= self.ARROW_FULL_PX else "tick" if px >= self.ARROW_TICK_PX else "none"

    def detail_level(self) -> int:
        px = self.bar_px()
        return 0 if px >= self.LEVEL_PX[0] else 1 if px >= self.LEVEL_PX[1] else 2 if px >= self.LEVEL_PX[2] else 3

    def _x(self, t):
        return (t - self.start) / self.window * self.width()

    def _t(self, x):
        return self.start + x / max(self.width(), 1) * self.window

    def _hit(self, x) -> int:
        best, bd = -1, HIT + 1
        for i in range(len(self.strums)):
            d = abs(self._x(self.display_time(i)) - x)
            if d < bd:
                best, bd = i, d
        return best

    # ---- pintado ----
    @property
    def loop(self) -> Optional[tuple[float, float]]:
        return self._loop

    @loop.setter
    def loop(self, v) -> None:
        had = self._loop is not None
        self._loop = v
        if had != (v is not None):
            self.loopSet.emit(v is not None)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pal = self.palette()
        bg, fg = pal.window().color(), pal.windowText().color()
        dark = bg.lightness() < 128
        p.fillRect(self.rect(), bg)
        w, h = self.width(), self.height()
        row_top = self._row_top() if self.show_chords else h - 24
        mid = (34 + row_top) / 2                                   # los rasgueos ocupan el hueco entre las etiquetas y la banda de acordes
        amode = self.arrow_mode()
        level, bpx = self.detail_level(), self.bar_px()
        stride = 1
        while level >= 2 and bpx * stride < 28:
            stride *= 2                                              # números de compás espaciados: nunca se solapan
        if self.loop:
            a, b = self.loop
            p.fillRect(QRectF(self._x(a), 0, self._x(b) - self._x(a), h), QColor(255, 200, 0, 45))
        grid_c = QColor(fg); grid_c.setAlpha(40)
        bar_c = QColor(fg); bar_c.setAlpha(110)
        if self.grid:
            g = self.grid
            spb = g.beats_per_bar * g.subdivisions
            kt = self._ktimes
            j0 = max(int(np.searchsorted(kt, self.start)) - 1, 0)
            j1 = min(int(np.searchsorted(kt, self.start + self.window)) + 1, len(kt))
            k0, k1 = self._kmin + j0, self._kmin + j1
            f = QFont(self.font()); f.setPointSize(8); p.setFont(f)
            bar_font = QFont(self.font()); bar_font.setPointSize(11); bar_font.setBold(True)
            for k in range(k0, k1):
                x = self._x(float(kt[k - self._kmin]))
                if k % spb == 0:
                    p.setPen(QPen(bar_c, 2))
                elif k % g.subdivisions == 0:
                    if level >= 2:
                        continue                                     # compás estrecho: solo líneas de compás
                    p.setPen(QPen(grid_c, 1.2))
                else:
                    if level >= 1:
                        continue                                     # sin subdivisiones si el compás no es ancho
                    p.setPen(QPen(grid_c, 1, Qt.DotLine))
                p.drawLine(QPointF(x, 18), QPointF(x, h))
                if k % spb == 0:
                    num = k // spb - self._bar_base + 1
                    if num >= 1 and (num - 1) % stride == 0:
                        p.setFont(bar_font)
                        p.setPen(fg)
                        p.drawText(QPointF(x + 4, 14), f"Compás {num}" if level == 0 else str(num))
                        p.setFont(f)
                if k % g.subdivisions == 0 and level == 0 and h >= self.BEATS_MIN_H:
                    p.setPen(fg)
                    p.drawText(QPointF(x + 4, 32), str((k // g.subdivisions) % g.beats_per_bar + 1))
        else:
            p.setPen(grid_c)
            step = next((c for c in (1, 2, 5, 10, 15, 30, 60, 120, 300, 600) if w / max(self.window, 1e-9) * c >= 56), 600)
            for s in range(int(self.start // step) * step, int(self.start + self.window) + 1, step):
                x = self._x(s)
                p.drawLine(QPointF(x, 22), QPointF(x, h))
                p.setPen(fg)
                p.drawText(QPointF(x + 3, 14), f"{s}s")
                p.setPen(grid_c)
        act = self.active_index()
        big = QFont(self.font()); big.setPointSize(int(min(max(h * 0.112, 12), 34, (row_top - 34) * 0.45))); big.setBold(True)    # crecen con la altura
        small = QFont(self.font()); small.setPointSize(10)
        for i, s in enumerate(self.strums if amode != "none" else ()):     # rasgueos demasiado juntos: no se pintan
            t = self.display_time(i)
            if t < self.start - 0.5 or t > self.start + self.window + 0.5:
                continue
            x = self._x(t)
            ghost = s.kind == FANTASMA
            col = QColor(150, 150, 150) if ghost else (QColor(110, 180, 255) if dark else QColor(20, 90, 200))
            if i == act and abs(self.playhead - s.time) < 0.25:
                col = QColor(255, 170, 0)
            p.setPen(col)
            if amode == "tick":                                          # muy juntos: trazos cortos en vez de flechas
                a = QColor(col); a.setAlpha(150 if ghost else 255); p.setPen(QPen(a, 2, Qt.SolidLine, Qt.RoundCap))
                dy = {DOWN: 9, UP: -9, None: 0}[s.direction]
                p.drawLine(QPointF(x, mid - dy), QPointF(x, mid + dy)) if dy else p.drawPoint(QPointF(x, mid))
                continue
            p.setFont(big)
            sym = {DOWN: "↓", UP: "↑", None: "•"}[s.direction]
            if ghost:
                sym = f"({sym})" if s.direction else "(•)"
                big2 = QFont(big); big2.setPointSize(15); p.setFont(big2)
            p.drawText(QRectF(x - 30, mid - 22, 60, 44), Qt.AlignCenter, sym)
            if s.manual and amode == "arrow":
                p.setFont(small)
                p.drawText(QRectF(x - 10, mid + 22, 20, 14), Qt.AlignCenter, "✎")
        if self.show_chords:
            self._paint_chords(p, w, fg, dark)
        self._paint_start_flag(p, h)
        # cabeza de reproducción
        px = self._x(self.playhead)
        p.setPen(QPen(QColor(230, 60, 60), 2))
        p.drawLine(QPointF(px, 0), QPointF(px, h))
        p.setPen(fg); p.setFont(small)
        if h >= self.HELP_MIN_H:
            p.drawText(QPointF(6, h - 6),
                       "clic: ir · Mayús+arrastrar: bucle · doble clic: añadir · arrastrar flecha: mover · "
                       "clic dcho.: editar · rueda o ⌘+ ⌘−: zoom · Mayús+rueda o barra: desplazar")

    def _paint_start_flag(self, p, h):
        t = self._flag_t()
        x = self._x(t)
        if x < -20 or x > self.width() + 20:
            return
        fixed = self.fixed_start is not None or self._start_drag is not None
        col = QColor(255, 140, 0) if fixed else QColor(150, 150, 150)
        pen = QPen(col, 2.5 if fixed else 1.5)
        if not fixed:
            pen.setStyle(Qt.DashLine)
        p.setPen(pen)
        p.drawLine(QPointF(x, 0), QPointF(x, h))
        p.setPen(Qt.NoPen); p.setBrush(col)
        p.drawPolygon([QPointF(x, 0), QPointF(x + 13, 5), QPointF(x, 10)])      # banderín
        f = QFont(self.font()); f.setPointSize(8); f.setBold(fixed); p.setFont(f)
        p.setPen(col)
        p.drawText(QRectF(x - 124, 0, 120, 12), Qt.AlignRight | Qt.AlignVCenter, "Inicio" if fixed else "inicio automático")

    def _paint_chords(self, p, w, fg, dark):
        top = self._row_top()
        p.fillRect(QRectF(0, top, w, ROW_H), QColor(255, 255, 255, 14) if dark else QColor(0, 0, 0, 12))
        f = QFont(self.font()); f.setPointSize(10); f.setBold(True); p.setFont(f)
        p.setPen(QColor(150, 150, 150)); p.drawText(QPointF(4, top - 3), "Acordes")
        segs = chordlib.segments(self.chords, self.duration, self.fixed_start, include_prior=True)
        col = QColor(170, 90, 230)
        for sg in segs:
            x0, x1 = self._x(sg.start), self._x(sg.end)
            if x1 < 0 or x0 > w:
                continue
            sel = sg.index == self.sel_chord
            colr = QColor(130, 130, 130) if sg.prior else col        # previos al inicio: atenuados
            c = QColor(colr); c.setAlpha(110 if sel else (22 if sg.prior else 60))
            p.fillRect(QRectF(x0, top + 2, max(x1 - x0 - 1, 1), ROW_H - 4), c)
            p.setPen(QPen(colr, 3 if sel else 2, Qt.DotLine if sg.prior else Qt.SolidLine))
            p.drawLine(QPointF(x0, top), QPointF(x0, top + ROW_H))
            p.setPen(fg if (sg.name and not sg.prior) else QColor(150, 150, 150))
            pos = self.position_at(sg.start + 1e-4) if (self.grid and not sg.prior) else None
            txt = sg.label + (f"  ({pos.bar}.{pos.beat})" if pos is not None and pos.bar >= 1 else "")
            if x1 - max(x0, 0) >= 26:                                    # tramo demasiado estrecho: sin texto (solo "…")
                p.drawText(QRectF(max(x0, 0) + 4, top, max(x1 - max(x0, 0) - 6, 10), ROW_H), Qt.AlignVCenter | Qt.AlignLeft,
                           p.fontMetrics().elidedText(txt, Qt.ElideRight, int(max(x1 - max(x0, 0) - 8, 10))))

    # ---- ratón ----
    def mousePressEvent(self, e):
        self.setFocus()
        t = self._t(e.position().x())
        y = e.position().y()
        if e.button() == Qt.LeftButton and not (e.modifiers() & Qt.ShiftModifier) and self._on_flag(e.position().x(), y):
            self._start_drag = max(0.0, min(t, self.duration))
            self._drag = ("start", None)
            self.update()
            return
        if self._in_row(y) and not (e.modifiers() & Qt.ShiftModifier):
            ci = self._chord_hit(e.position().x())
            if e.button() == Qt.RightButton:
                if ci >= 0 and self.edit_chords:
                    self._chord_menu(ci, e.globalPosition().toPoint())
                return
            if e.button() == Qt.LeftButton:
                if ci >= 0:
                    self.sel_chord = ci
                    self.chordSelected.emit(ci)
                    if self.edit_chords:
                        self._chord_moved = False          # el paso de deshacer se crea al mover de verdad
                        self._drag = ("chord", chordlib.sorted_chords(self.chords)[ci])
                    self.update()
                elif self.edit_chords:
                    self.add_chord_at(t)
                else:
                    self.follow = True
                    self.seekRequested.emit(max(0.0, min(t, self.duration)))
            return
        if e.button() == Qt.RightButton:
            i = self._hit(e.position().x())
            if i >= 0:
                self._menu(i, e.globalPosition().toPoint())
            return
        if e.button() != Qt.LeftButton:
            return
        if e.modifiers() & Qt.ShiftModifier:
            self._drag = ("loop", t)
            self.loop = (t, t)
            self.update()
            return
        i = self._hit(e.position().x())
        if i >= 0:
            self._drag = ("strum", i)
        else:
            self.follow = True
            self.seekRequested.emit(max(0.0, min(t, self.duration)))

    def mouseMoveEvent(self, e):
        if not self._drag:
            return
        t = max(0.0, min(self._t(e.position().x()), self.duration))
        kind, v = self._drag
        if kind == "loop":
            self.loop = (min(v, t), max(v, t))
        elif kind == "chord":
            if not self._chord_moved:
                self._chord_moved = True
                self.chordsAboutToChange.emit()   # instantánea ANTES del primer movimiento
            v.time = t            # movimiento libre, sin ajuste (ADR 0002)
        elif kind == "start":
            self._start_drag = t
        else:
            self.strums[v].time = t
            self.strums[v].manual = True
        self.update()

    def mouseReleaseEvent(self, e):
        if not self._drag:
            return
        kind, v = self._drag
        self._drag = None
        if kind == "loop":
            a, b = self.loop
            self.loop = (a, b) if b - a > 0.15 else None
            self.loopChanged.emit(self.loop)
        elif kind == "chord":
            self.chords.sort(key=lambda c: c.time)
            self.sel_chord = self.chords.index(v)
            if self._chord_moved:
                self.chordsEdited.emit()
        elif kind == "start":
            t, self._start_drag = self._start_drag, None
            self.startChanged.emit(t)
        else:
            self.strums.sort(key=lambda s: s.time)
            self._refresh_slots()
            self.strumsEdited.emit()
        self.update()

    def mouseDoubleClickEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        t = max(0.0, min(self._t(e.position().x()), self.duration))
        self.strums.append(Strum(t, SONORO, None, manual=True))
        self.strums.sort(key=lambda s: s.time)
        self._refresh_slots()
        self.strumsEdited.emit()
        self.update()

    def wheelEvent(self, e):
        d = e.angleDelta()
        if abs(d.x()) > abs(d.y()):  # gesto horizontal del trackpad -> desplazar
            self.set_view_start(self.start - d.x() / 120.0 * self.window * 0.1)
            return
        if e.modifiers() & Qt.ShiftModifier:  # Mayús + rueda -> desplazar
            self.set_view_start(self.start - d.y() / 120.0 * self.window * 0.1)
            return
        self.zoom_by(0.8 if d.y() > 0 else 1.25, self._t(e.position().x()))

    def _chord_menu(self, i, pos):
        m = QMenu(self)
        a_name = m.addAction("Quitar nombre")
        m.addSeparator()
        a_del = m.addAction("Borrar cambio de acorde")
        r = m.exec(pos)
        if r is a_del:
            self.delete_chord(i)
        elif r is a_name:
            self.chordsAboutToChange.emit()
            chordlib.sorted_chords(self.chords)[i].name = None
            self.chordsEdited.emit(); self.update()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Delete, Qt.Key_Backspace) and self.edit_chords and self.sel_chord >= 0:
            self.delete_chord(self.sel_chord)
            return
        super().keyPressEvent(e)

    def _menu(self, i, pos):
        s = self.strums[i]
        m = QMenu(self)
        a_kind = m.addAction("Marcar como fantasma" if s.kind == SONORO else "Marcar como sonoro")
        m.addSeparator()
        a_down = m.addAction("Dirección: abajo ↓")
        a_up = m.addAction("Dirección: arriba ↑")
        a_none = m.addAction("Dirección: desconocida")
        m.addSeparator()
        a_del = m.addAction("Borrar")
        r = m.exec(pos)
        if r is None:
            return
        if r is a_del:
            del self.strums[i]
        else:
            if r is a_kind:
                s.kind = FANTASMA if s.kind == SONORO else SONORO
            elif r is a_down:
                s.direction = DOWN
            elif r is a_up:
                s.direction = UP
            elif r is a_none:
                s.direction = None
            s.manual = True
        self._refresh_slots()
        self.strumsEdited.emit()
        self.update()

    def refresh(self):
        self._refresh_slots()
        self.update()
