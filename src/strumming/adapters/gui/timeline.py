"""Línea de tiempo de rasgueos: flechas, cuadrícula, bucle y corrección manual."""
from __future__ import annotations

from typing import Optional

import numpy as np

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QMenu, QToolTip, QWidget
from ...domain import chords as chordlib

from ...domain.gridtime import GridTime
from ...domain.viewport import Viewport
from ...domain.models import DOWN, FANTASMA, Chord, Grid, SONORO, Strum, UP
from .sections_panel import section_color

HIT = 10  # px de tolerancia para agarrar un rasgueo
ROW_H = 26   # alto de la fila de acordes
SEC_H = 24   # alto de la franja de secciones, igual que la del recorte (solo si hay secciones; en la Práctica, siempre)
CUT_H = 24   # alto de la franja de segmentos del recorte (solo en el modo «Recortar»)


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
    cutMenuRequested = Signal(object)   # QPoint global: clic derecho en la franja del recorte (ya elegido lo que hay debajo)
    cutSelected = Signal()              # el usuario eligió un segmento o una división de la franja del recorte
    sectionClicked = Signal(int)        # clic en la franja de las secciones: índice de la sección pulsada (-1: un hueco)
    sectionActivated = Signal(int)      # doble clic en una sección de la franja
    sectionMenuRequested = Signal(int, object)     # clic derecho en una sección: su índice y el QPoint global
    edgeDragStarted = Signal(int, int)  # se empieza a arrastrar un borde de un bloque de la franja: índice y extremo (0 inicio, 1 final)
    edgeDragged = Signal(float)         # el instante por el que va el ratón
    edgeDragEnded = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(120)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.view = Viewport()     # ventana visible y zoom (lógica pura)
        self.sections: list = []   # (inicio, fin, nombre, color) de cada sección, en segundos
        self.cur_section = -1
        self.sec_sel = -1           # la sección elegida en la franja (borde amarillo); -1: ninguna
        self.sections_always = False    # enseñar la franja aunque aún no haya secciones (en la Práctica, donde se marcan los bucles)
        self.strip_hint = None          # lo que dice la franja vacía (None: EMPTY_STRIP_HINT); lo pone quien sabe si se pueden marcar bucles
        self.pending: Optional[float] = None    # inicio (s) de un bucle a medio marcar: se dibuja como un bloque que crece hasta la línea de reproducción
        self.cuts = None            # `CutList` del recorte (solo se enseña en el modo «Recortar»)
        self.cut_sel = None         # ('seg', i) o ('div', i): lo elegido en la franja del recorte
        self.gt = GridTime()       # cuadrícula con el tiempo real de cada posición (lógica pura)
        self.strums: list[Strum] = []
        self.grid: Optional[Grid] = None
        self.quantized = False
        self.playhead = 0.0
        self._loop: Optional[tuple[float, float]] = None
        self._strum_moved = False
        self._drag = None          # ("strum", idx) | ("loop", t0)
        self.loop_snap = lambda a, b: (a, b)     # dónde caen los extremos de un bucle de Mayús+arrastrar: lo pone quien conoce el modo de los bucles
        self._loop_drag = (0.0, 0.0)             # lo arrastrado hasta ahora, sin pegar: decide si fue un arrastre o solo un clic
        self.chords: list[Chord] = []
        self.show_chords = False   # dibujar la fila «Acordes»
        self.edit_chords = False   # y permitir añadir/arrastrar/borrar en ella
        self.snap_chords = True    # al añadir, ajustar a la cuadrícula
        self.sel_chord = -1
        self.fixed_start: Optional[float] = None   # inicio fijado por el usuario
        self.auto_start = 0.0                      # inicio automático (si no hay fijado)
        self._start_drag: Optional[float] = None
        self._chord_moved = False
        self._press_pos = None

    # ---- la ventana vive en `view`; estos atajos mantienen la API de siempre ----
    MIN_WINDOW = Viewport.MIN_WINDOW
    edit_strums = True                      # solo en el modo Rasgueos se pueden mover, añadir o corregir rasgueos; en los demás la línea de tiempo es solo para mirar y navegar
    DRAG_MIN_PX = 4                         # distancia mínima del ratón para que pulsar un acorde cuente como arrastrarlo
    LEVEL_PX = Viewport.LEVEL_PX
    ARROW_FULL_PX, ARROW_TICK_PX = Viewport.ARROW_FULL_PX, Viewport.ARROW_TICK_PX

    window = property(lambda self: self.view.window, lambda self, v: setattr(self.view, "window", v))
    start = property(lambda self: self.view.start, lambda self, v: setattr(self.view, "start", v))
    follow = property(lambda self: self.view.follow, lambda self, v: setattr(self.view, "follow", v))
    duration = property(lambda self: self.view.duration, lambda self, v: setattr(self.view, "duration", v))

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

    def set_sections(self, sections: list) -> None:
        """Franja con las secciones: (inicio, fin, nombre, índice de color)."""
        self.sections = list(sections)
        self.update()

    def set_current_section(self, i: int) -> None:
        if i != self.cur_section:
            self.cur_section = i
            self.update()

    def set_chosen_section(self, i: int) -> None:
        """La sección elegida de la franja (la del borde amarillo, la que borra la papelera); -1 quita la elección."""
        if i != self.sec_sel:
            self.sec_sel = i
            self.update()

    def set_strip_hint(self, text) -> None:
        if text != self.strip_hint:
            self.strip_hint = text
            self.update()

    def set_sections_always(self, on: bool) -> None:
        if on != self.sections_always:
            self.sections_always = on
            self.update()

    def set_pending(self, t: Optional[float]) -> None:
        """Inicio de un bucle a medio marcar (o None): un bloque punteado desde ahí hasta la línea de reproducción."""
        self.pending = t
        self.update()

    def set_cuts(self, cuts) -> None:
        """Enseña (o quita, con None) la franja de segmentos del recorte."""
        self.cuts, self.cut_sel = cuts, None
        self.update()

    def select_cut(self, sel) -> None:
        self.cut_sel = sel
        self.update()

    def _strip_on(self) -> bool:
        return bool(self.sections) or self.sections_always

    def _top(self) -> float:
        """Alto reservado arriba para las franjas del recorte y de las secciones."""
        return (CUT_H if self.cuts is not None else 0) + (SEC_H if self._strip_on() else 0)

    def _in_sec_strip(self, y) -> bool:
        top = CUT_H if self.cuts is not None else 0
        return self._strip_on() and top <= y < top + SEC_H

    def _section_at(self, x) -> int:
        """Índice de la sección que hay bajo `x` en la franja (-1: un hueco)."""
        for i, (t0, t1, *_rest) in enumerate(self.sections):
            if self._x(t0) <= x <= self._x(t1):
                return i
        return -1

    def _cut_at(self, x):
        """Lo que hay bajo `x` en la franja del recorte: la división más cercana (a 8 px) o el segmento."""
        if not self.cuts or not self.cuts.segments:
            return None
        for d, t in enumerate(self.cuts.divisions()):
            if abs(self._x(t) - x) <= 8:
                return ("div", d)
        return ("seg", self.cuts.index_at(max(0.0, min(self._t(x), self.duration))))

    def _on_flag(self, x, y) -> bool:
        return y - self._top() < 22 and abs(self._x(self._flag_t()) - x) <= 14

    EDGE_PX = 6                             # a cuánto de un borde de bloque se agarra

    def _edge_at(self, x) -> Optional[tuple[int, int]]:
        """El borde de bloque que hay bajo `x`: (índice, 0 inicio / 1 final). En un bloque estrecho la zona encoge por dentro para que
        quede sitio donde hacer clic; entre dos bloques pegados, el lado del ratón dice cuál de los dos."""
        best = None
        for i, (t0, t1, *_rest) in enumerate(self.sections):
            x0, x1 = self._x(t0), self._x(t1)
            if t1 <= t0:
                continue
            inner = min(self.EDGE_PX, (x1 - x0) / 3)
            for side, xe, a, b in ((0, x0, x0 - self.EDGE_PX, x0 + inner), (1, x1, x1 - inner, x1 + self.EDGE_PX)):
                if a <= x <= b:
                    key = (not (x0 <= x <= x1), abs(x - xe))          # primero el bloque que tiene el ratón dentro
                    if best is None or key < best[0]:
                        best = (key, (i, side))
        return best[1] if best else None

    def snap(self, t: float) -> float:
        return self.gt.snap(t) if self.snap_chords else t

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
        at = chordlib.free_time(self.chords, t, self.duration, self.snap if snap else None, fallback_exact)
        if at is None:
            return None                      # duplicado: no cambia nada, así que tampoco hay paso que deshacer
        self.chordsAboutToChange.emit()
        c = chordlib.add_change(self.chords, at)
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
        return self.gt.beat_times()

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
        changed = abs(duration - self.duration) > 1e-6
        self.duration, self.strums, self.grid = duration, strums, grid
        self.gt = GridTime(strums, grid, duration)
        self.update()
        if changed:
            self.viewChanged.emit()          # el desplazamiento y el zoom dependen de la duración: la barra y el deslizador se ponen al día

    def position_at(self, t: float):
        """Compás / pulso / subdivisión en el instante t (None si no hay cuadrícula)."""
        return self.gt.position_at(t)

    def set_playhead(self, t: float):
        self.playhead = t
        if not self._drag and self.view.follow_playhead(t):
            self.viewChanged.emit()
        self.update()

    def max_start(self) -> float:
        return self.view.max_start()

    def set_view_start(self, t: float):
        """Desplaza la ventana visible (acción manual: deja de seguir al cursor)."""
        if self.view.set_start(t):
            self.update()
            self.viewChanged.emit()

    def _set_window(self, window: float, start: float):
        self.view.set_window(window, start)
        self.update()
        self.viewChanged.emit()

    def zoom_by(self, f: float, center: Optional[float] = None):
        """Acerca (f < 1) o aleja (f > 1) manteniendo fijo el instante `center` (por defecto: el cursor si se ve, si no el centro)."""
        self.view.zoom_by(f, self.playhead, center)
        self.update()
        self.viewChanged.emit()

    def zoom_fit(self):
        """Todo el vídeo en la ventana."""
        self.view.zoom_fit()
        self.update()
        self.viewChanged.emit()

    def zoom_to_loop(self, margin: float = 0.12):
        """Ajusta la vista al bucle, con un margen (fracción de su duración) a cada lado."""
        if self.loop:
            self.view.zoom_to(*self.loop, margin)
            self.update()
            self.viewChanged.emit()

    def resume_follow(self):
        self.follow = True

    def set_quantized(self, on: bool):
        self.quantized = on
        self.update()

    def display_time(self, i: int) -> float:
        if self.quantized and i < len(self.gt.slot_times):
            return self.gt.slot_times[i]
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

    HELP_MIN_H = 160                        # con menos altura no se pinta la línea de ayuda
    BEATS_MIN_H = 130                       # ni los números de pulso

    def _refresh_slots(self):
        """Recalcula el tiempo de cada hueco de la cuadrícula tras editar los rasgueos."""
        self.gt = GridTime(self.strums, self.grid, self.duration)

    # ---- coordenadas ----
    def bar_px(self) -> float:
        return self.view.bar_px(self.width(), self.grid)

    def slot_px(self) -> float:
        return self.view.slot_px(self.width(), self.grid)

    def arrow_mode(self) -> str:
        return self.view.arrow_mode(self.width(), self.grid)

    def detail_level(self) -> int:
        return self.view.detail_level(self.width(), self.grid)

    def _x(self, t):
        return self.view.x(t, self.width())

    def _t(self, x):
        return self.view.t(x, self.width())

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
        w, top = self.width(), self._top()
        if self.cuts is not None:
            self._paint_cuts(p, w, fg, dark)
            p.translate(0, CUT_H)                                   # el resto se dibuja bajo las franjas
        if self._strip_on():
            self._paint_sections(p, w, fg, dark)
            p.translate(0, SEC_H)
        h = self.height() - top
        row_top = self._row_top() - top if self.show_chords else h - 24
        mid = (34 + row_top) / 2                                   # los rasgueos ocupan el hueco entre las etiquetas y la banda de acordes
        amode = self.arrow_mode()
        level, bpx = self.detail_level(), self.bar_px()
        stride = 1
        while level >= 2 and bpx * stride < 28:
            stride *= 2                                              # números de compás espaciados: nunca se solapan
        if self.loop:
            a, b = self.loop
            p.fillRect(QRectF(self._x(a), 0, self._x(b) - self._x(a), h), QColor(255, 200, 0, 45))
        if self.pending is not None:                                  # un bucle a medio marcar: su inicio y la zona hasta la línea de reproducción
            a, b = sorted((self.pending, self.playhead))
            p.fillRect(QRectF(self._x(a), 0, self._x(b) - self._x(a), h), QColor(255, 200, 0, 28))
            p.setPen(QPen(QColor(255, 200, 0, 220), 2)); p.drawLine(QPointF(self._x(self.pending), 0), QPointF(self._x(self.pending), h))
        grid_c = QColor(fg); grid_c.setAlpha(40)
        bar_c = QColor(fg); bar_c.setAlpha(110)
        if self.grid:
            g = self.grid
            spb = g.beats_per_bar * g.subdivisions
            kt = self.gt.ktimes
            j0 = max(int(np.searchsorted(kt, self.start)) - 1, 0)
            j1 = min(int(np.searchsorted(kt, self.start + self.window)) + 1, len(kt))
            k0, k1 = self.gt.kmin + j0, self.gt.kmin + j1
            f = QFont(self.font()); f.setPointSize(8); p.setFont(f)
            bar_font = QFont(self.font()); bar_font.setPointSize(11); bar_font.setBold(True)
            for k in range(k0, k1):
                x = self._x(float(kt[k - self.gt.kmin]))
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
                    num = k // spb - self.gt.bar_base + 1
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
            edit = "doble clic: añadir · arrastrar flecha: mover · clic dcho.: editar · " if self.edit_strums else ""
            p.drawText(QPointF(6, h - 6),
                       f"clic: ir · Mayús+arrastrar: bucle · {edit}rueda o barra: desplazar · Mayús+rueda o ⌘+ ⌘−: zoom")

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

    def _paint_cuts(self, p, w, fg, dark):
        """Segmentos del recorte: los conservados en azul; los eliminados en gris, rayados y tachados; las divisiones, elegibles."""
        f = QFont(self.font()); f.setPointSize(9); f.setBold(True); p.setFont(f)
        sel = self.cut_sel
        for i, sg in enumerate(self.cuts.segments):
            x0, x1 = self._x(sg.start), self._x(sg.end)
            if x1 < 0 or x0 > w:
                continue
            r = QRectF(max(x0, 0) + 0.5, 2, max(min(x1, w) - max(x0, 0) - 1, 1), CUT_H - 5)
            chosen = sel == ("seg", i)
            if sg.removed:
                p.setPen(Qt.NoPen); p.setBrush(QColor(130, 130, 130, 90)); p.drawRoundedRect(r, 4, 4)
                p.setBrush(QBrush(QColor(150, 150, 150, 120), Qt.BDiagPattern)); p.drawRoundedRect(r, 4, 4)
                p.setPen(QPen(QColor(160, 160, 160), 1.2)); p.drawLine(QPointF(r.left() + 3, r.center().y()), QPointF(r.right() - 3, r.center().y()))
            else:
                c = QColor(79, 140, 255)
                fill = QColor(c); fill.setAlpha(190 if chosen else 105)
                p.setPen(Qt.NoPen); p.setBrush(fill); p.drawRoundedRect(r, 4, 4)
            if chosen:
                p.setBrush(Qt.NoBrush); p.setPen(QPen(QColor(255, 204, 0), 2.2)); p.drawRoundedRect(r, 4, 4)       # borde amarillo, como en iMovie
            if r.width() >= 60:
                p.setPen(QColor(170, 170, 170) if sg.removed else (QColor("white") if dark or chosen else fg))
                label = ("Eliminado · " if sg.removed else "") + f"{sg.length:.1f} s".replace(".", ",")
                p.drawText(r.adjusted(6, 0, -3, 0), Qt.AlignVCenter | Qt.AlignLeft, p.fontMetrics().elidedText(label, Qt.ElideRight, int(r.width() - 9)))
        for d, t in enumerate(self.cuts.divisions()):
            x = self._x(t)
            if -2 <= x <= w + 2:
                on = sel == ("div", d)
                p.setPen(QPen(QColor(255, 200, 0) if on else (QColor(255, 255, 255, 210) if dark else QColor(30, 30, 30, 210)), 3 if on else 1.5))
                p.drawLine(QPointF(x, 0), QPointF(x, CUT_H - 1))

    def _paint_sections(self, p, w, fg, dark):
        """Franja de las secciones, con el aspecto de la del recorte: bloques redondeados, la elegida con borde amarillo y, si hay un bucle a
        medio marcar, su bloque punteado."""
        f = QFont(self.font()); f.setPointSize(9); f.setBold(True); p.setFont(f)
        if not self.sections and self.pending is None:       # franja vacía (en la Práctica): una pista tenue de para qué sirve
            f2 = QFont(self.font()); f2.setPointSize(9); f2.setItalic(True); p.setFont(f2)
            p.setPen(QColor(150, 154, 163, 150 if dark else 200))
            p.drawText(QRectF(6, 2, w - 12, SEC_H - 5), Qt.AlignVCenter | Qt.AlignLeft, self.strip_hint or self.EMPTY_STRIP_HINT)
            p.setFont(f)
        for i, (t0, t1, name, slot) in enumerate(self.sections):
            x0, x1 = self._x(t0), self._x(t1)
            if t1 <= t0 or x1 < 0 or x0 > w:                 # sin ancho: una sección de compases sin cuadrícula donde ponerla
                continue
            c = section_color(slot)
            chosen, now = i == self.sec_sel, i == self.cur_section
            fill = QColor(c); fill.setAlpha(190 if (chosen or now) else 105)
            r = QRectF(max(x0, 0) + 0.5, 2, max(min(x1, w) - max(x0, 0) - 1, 1), SEC_H - 5)
            p.setPen(Qt.NoPen); p.setBrush(fill); p.drawRoundedRect(r, 4, 4)
            if now:
                p.setBrush(Qt.NoBrush); p.setPen(QPen(c, 1.5)); p.drawRoundedRect(r, 4, 4)
            if chosen:
                p.setBrush(Qt.NoBrush); p.setPen(QPen(QColor(255, 204, 0), 2.2)); p.drawRoundedRect(r, 4, 4)       # borde amarillo, como en el recorte
            if r.width() >= 24:
                p.setPen(QColor("white") if dark or chosen or now else fg)
                p.drawText(r.adjusted(6, 0, -3, 0), Qt.AlignVCenter | Qt.AlignLeft, p.fontMetrics().elidedText(name, Qt.ElideRight, int(r.width() - 9)))
        if self.pending is not None:
            a, b = sorted((self.pending, self.playhead))
            x0, x1 = self._x(a), self._x(b)
            if x1 >= 0 and x0 <= w:
                r = QRectF(max(x0, 0) + 0.5, 2, max(min(x1, w) - max(x0, 0) - 1, 3), SEC_H - 5)
                p.setBrush(QColor(255, 200, 0, 70)); p.setPen(QPen(QColor(255, 200, 0), 1.6, Qt.DashLine)); p.drawRoundedRect(r, 4, 4)
                if r.width() >= 70:
                    p.setPen(QColor("white") if dark else fg)
                    p.drawText(r.adjusted(6, 0, -3, 0), Qt.AlignVCenter | Qt.AlignLeft, "Marcando…")

    def _paint_chords(self, p, w, fg, dark):
        top = self._row_top() - self._top()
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
        if self.cuts is not None and y < CUT_H:                       # franja del recorte: elegir un segmento o una división
            if e.button() == Qt.RightButton:                          # clic derecho: lo elige y pide su menú
                self.cut_sel = self._cut_at(e.position().x())
                self.cutSelected.emit()
                self.update()
                self.cutMenuRequested.emit(e.globalPosition().toPoint())
                return
            if e.button() == Qt.LeftButton:
                self.cut_sel = self._cut_at(e.position().x())
                self.cutSelected.emit()
                self._start_seek(t)
                self.update()
            return
        if self._in_sec_strip(y) and not (e.modifiers() & Qt.ShiftModifier):         # franja de las secciones: elegir una, o pedir su menú
            i = self._section_at(e.position().x())
            edge = self._edge_at(e.position().x())
            if e.button() == Qt.LeftButton and edge is not None:       # un borde: arrastrarlo alarga o acorta; sin moverse, es un clic
                self._press_pos = e.position()
                self._drag = ("edge", [edge, False, i])
                return
            if e.button() == Qt.RightButton:
                if i >= 0:
                    self.sectionMenuRequested.emit(i, e.globalPosition().toPoint())
            elif e.button() == Qt.LeftButton:
                self.sectionClicked.emit(i)
                if i < 0:
                    self._start_seek(t)                                                # un hueco: la línea de reproducción va ahí, como en cualquier otro sitio
            return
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
                        self._press_pos = e.position()     # un clic con temblor no es un arrastre (ver DRAG_MIN_PX)
                        self._drag = ("chord", chordlib.sorted_chords(self.chords)[ci])
                    self.update()
                elif self.edit_chords:
                    self.add_chord_at(t)
                else:
                    self._start_seek(t)
            return
        if e.button() == Qt.RightButton:
            i = self._hit(e.position().x())
            if i >= 0 and self.edit_strums:
                self._menu(i, e.globalPosition().toPoint())
            return
        if e.button() != Qt.LeftButton:
            return
        if e.modifiers() & Qt.ShiftModifier:
            self._drag = ("loop", t)
            self._loop_drag = (t, t)
            self.loop = (t, t)
            self.update()
            return
        i = self._hit(e.position().x())
        if i >= 0 and self.edit_strums:
            self._strum_moved = False
            self._press_pos = e.position()         # un clic con temblor no es un arrastre (ver DRAG_MIN_PX)
            self._drag = ("strum", i)
        else:
            self._start_seek(t)

    def _start_seek(self, t: float) -> None:
        """Clic en un hueco: la línea de reproducción va ahí, y mientras se mantiene pulsado la línea sigue al ratón (hacia delante y hacia atrás)."""
        self.follow = True
        self._drag = ("seek", None)
        self.seekRequested.emit(max(0.0, min(t, self.duration)))

    MANUAL_TIP = "✎ Rasgueo corregido o añadido a mano. Se conserva al reanalizar con «Reanalizar»."
    EMPTY_STRIP_HINT = "Aquí aparecerán tus bucles: márcalos con el botón «Marcar bucle» de abajo o con la tecla B"
    SECTION_TIP = "Clic: elegirla (en Práctica, repetirla) · doble clic: repetirla · arrastrar un borde: alargarla o acortarla · clic derecho: renombrar, ajustar o borrar"
    UNKNOWN_TIP = ("• Rasgueo de dirección desconocida\n"
                   "Se oyó en el audio, pero no se vio moverse la mano en el vídeo,\n"
                   "así que no se sabe si fue hacia abajo o hacia arriba.")
    UNKNOWN_MANUAL_TIP = "• Rasgueo de dirección desconocida\nNo se sabe si fue hacia abajo o hacia arriba."
    GHOST_TIP = ("{sym} Rasgueo fantasma\n"
                 "La mano se movió pero no tocó las cuerdas:\n"
                 "hay movimiento en el vídeo y ningún ataque en el audio.")

    @classmethod
    def strum_tip(cls, s: Strum) -> Optional[str]:
        """Lo que explica el cursor sobre un rasgueo cuyo dibujo no se entiende solo: el punto (dirección desconocida), el fantasma
        y el corregido a mano. Las flechas normales no llevan tooltip."""
        parts = []
        if s.kind == FANTASMA:
            parts.append(cls.GHOST_TIP.format(sym={DOWN: "(↓)", UP: "(↑)"}.get(s.direction, "(•)")))
        elif s.direction is None:
            parts.append(cls.UNKNOWN_MANUAL_TIP if s.manual else cls.UNKNOWN_TIP)
        if s.manual:
            parts.append(cls.MANUAL_TIP)
        return "\n\n".join(parts) or None

    def event(self, e):
        if e.type() == QEvent.ToolTip:
            if self._in_sec_strip(e.pos().y()):                                         # franja de las secciones: el nombre entero y cómo se maneja
                k = self._section_at(e.pos().x())
                if k >= 0:
                    QToolTip.showText(e.globalPos(), f"{self.sections[k][2]}\n{self.SECTION_TIP}", self)
                else:
                    QToolTip.hideText(); e.ignore()
                return True
            i = self._hit(e.pos().x())
            tip = self.strum_tip(self.strums[i]) if 0 <= i < len(self.strums) and self.arrow_mode() == "arrow" else None
            if tip:
                QToolTip.showText(e.globalPos(), tip, self)
            else:
                QToolTip.hideText(); e.ignore()
            return True
        return super().event(e)

    def leaveEvent(self, e):
        self.unsetCursor()
        super().leaveEvent(e)

    def mouseMoveEvent(self, e):
        if not self._drag:
            over = self._in_sec_strip(e.position().y()) and self._edge_at(e.position().x()) is not None
            if over and not (e.modifiers() & Qt.ShiftModifier):
                self.setCursor(Qt.SizeHorCursor)
            else:
                self.unsetCursor()
            return
        t = max(0.0, min(self._t(e.position().x()), self.duration))
        kind, v = self._drag
        if kind == "seek":
            self.seekRequested.emit(t)
            return
        if kind == "edge":
            if not v[1]:
                if (e.position() - self._press_pos).manhattanLength() < self.DRAG_MIN_PX:
                    return
                v[1] = True
                self.edgeDragStarted.emit(*v[0])
            self.edgeDragged.emit(t)
            return
        if kind == "loop":
            self._loop_drag = (min(v, t), max(v, t))
            self.loop = self.loop_snap(*self._loop_drag)          # mientras se arrastra ya se ve donde caerá, pegado o no según el modo
        elif kind == "chord":
            if not self._chord_moved:
                if (e.position() - self._press_pos).manhattanLength() < self.DRAG_MIN_PX:
                    return
                self._chord_moved = True
                self.chordsAboutToChange.emit()   # instantánea ANTES del primer movimiento
            v.time = t            # mientras se arrastra, libre; el imán actúa al soltar
        elif kind == "start":
            self._start_drag = t
        else:
            if not self._strum_moved:
                if (e.position() - self._press_pos).manhattanLength() < self.DRAG_MIN_PX:
                    return                          # pulsar sobre una flecha no la mueve ni la marca como corregida a mano
                self._strum_moved = True
            self.strums[v].time = t
            self.strums[v].manual = True
        self.update()

    def mouseReleaseEvent(self, e):
        if not self._drag:
            return
        kind, v = self._drag
        self._drag = None
        if kind == "seek":
            return
        if kind == "edge":
            _edge, moved, under = v
            if moved:
                self.edgeDragEnded.emit()
            else:                                      # no se movió: el clic de siempre
                self.sectionClicked.emit(under)
                if under < 0:
                    self.seekRequested.emit(max(0.0, min(self._t(e.position().x()), self.duration)))
            return
        if kind == "loop":
            a, b = self._loop_drag                             # lo arrastrado, sin pegar: un clic con temblor no es un bucle aunque se pegue a un pulso
            if b - a <= 0.15:
                self.loop = None
            self.loopChanged.emit(self.loop)
        elif kind == "chord":
            if self._chord_moved and self.snap_chords:
                b = self.gt.snap(v.time)               # con el imán, el acorde se pega al pulso más cercano al soltarlo…
                if all(abs(c.time - b) >= chordlib.MIN_GAP for c in self.chords if c is not v):      # …salvo que choque con otro
                    v.time = b
            self.chords.sort(key=lambda c: c.time)
            self.sel_chord = self.chords.index(v)
            if self._chord_moved:
                self.chordsEdited.emit()
        elif kind == "start":
            t, self._start_drag = self._start_drag, None
            self.startChanged.emit(t)
        elif self._strum_moved:
            self.strums.sort(key=lambda s: s.time)
            self._refresh_slots()
            self.strumsEdited.emit()
        self.update()

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton and self._in_sec_strip(e.position().y()) and not (e.modifiers() & Qt.ShiftModifier):
            i = self._section_at(e.position().x())                                      # en la franja de las secciones: repetir la de debajo (nunca añade un rasgueo)
            if i >= 0:
                self.sectionActivated.emit(i)
            return
        if e.button() != Qt.LeftButton or self.cuts is not None or not self.edit_strums:        # solo se añaden rasgueos en el modo Rasgueos
            return
        t = max(0.0, min(self._t(e.position().x()), self.duration))
        self.strums.append(Strum(t, SONORO, None, manual=True))
        self.strums.sort(key=lambda s: s.time)
        self._refresh_slots()
        self.strumsEdited.emit()
        self.update()

    def wheelEvent(self, e):
        """Rueda: desplazar. Mayús + rueda: zoom (alrededor del cursor). El gesto horizontal del trackpad también desplaza."""
        d = e.angleDelta()
        if e.modifiers() & Qt.ShiftModifier:
            dy = d.y() or d.x()                          # con Mayús macOS puede girar la rueda a horizontal
            if dy:
                self.zoom_by(0.8 if dy > 0 else 1.25, self._t(e.position().x()))
            return
        dx = d.x() if abs(d.x()) > abs(d.y()) else d.y()
        self.set_view_start(self.start - dx / 120.0 * self.window * 0.1)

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
