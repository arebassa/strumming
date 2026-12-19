"""Lo que se ve en el modo «Pulso» fuera del panel de opciones: la zona principal (en la fase 1, el metrónomo visual), la franja de
transporte con el botón de empezar y parar y, en las fases siguientes, la franja de desvío, los huecos del compás y la línea de la toma.

Son vistas: se rellenan con `set_*` y avisan con señales; no conocen la sesión de audio."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget

from ...domain.pulse import GapTable, LiveStats, Objective, fmt_ms
from ...domain.take import fmt_clock, medians
from .click_dialog import sub_name
from .widgets import segmented

BG, FG, MUTED = "#101114", "#d7d9de", "#8d919b"
BLUE, ORANGE, RED, GREEN = "#3b78f0", "#f0a020", "#e5534b", "#4fbf7a"


def _icon(kind: str) -> QIcon:
    """Los dos iconos del botón redondo: un punto (empezar) o un cuadrado (parar), en blanco."""
    pm = QPixmap(36, 36); pm.fill(Qt.transparent)
    p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); p.setPen(Qt.NoPen); p.setBrush(QColor("#ffffff"))
    if kind == "stop":
        p.drawRoundedRect(QRectF(11, 11, 14, 14), 2.5, 2.5)
    else:
        p.drawEllipse(QPointF(18, 18), 7, 7)
    p.end()
    return QIcon(pm)


class LevelMeter(QWidget):
    """Medidor de nivel de la entrada: una barra de pico en dB (de −60 a 0), verde, ámbar y roja cerca de saturar."""
    FLOOR_DB, WARN_DB, CLIP_DB = -60.0, -12.0, -3.0
    FALL = 0.82                                          # lo que queda del nivel en cada lectura (~30 por segundo) si no hay un pico mayor

    def __init__(self):
        super().__init__()
        self.level = 0.0                                 # pico lineal (0–1; más de 1 = saturado)
        self.setFixedHeight(10)
        self.setMinimumWidth(60)
        self.setToolTip("Nivel de la entrada de la guitarra: si llega al rojo, baja la ganancia en la tarjeta")

    def set_level(self, peak: float) -> None:
        self.level = max(float(peak), self.level * self.FALL)
        self.update()

    def reset(self) -> None:
        self.level = 0.0
        self.update()

    @property
    def db(self) -> float:
        return 20.0 * math.log10(max(self.level, 1e-6))

    @property
    def fraction(self) -> float:
        return min(1.0, max(0.0, (self.db - self.FLOOR_DB) / -self.FLOOR_DB))

    @property
    def clipping(self) -> bool:
        return self.db >= self.CLIP_DB

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(Qt.NoPen); p.setBrush(QColor("#1d1f24")); p.drawRoundedRect(r, 4, 4)
        w, f = r.width(), self.fraction
        p.setClipRect(QRectF(r.left(), r.top(), w * f, r.height()))
        p.setBrush(QColor(GREEN)); p.drawRoundedRect(r, 4, 4)
        warn, clip = (self.WARN_DB - self.FLOOR_DB) / -self.FLOOR_DB, (self.CLIP_DB - self.FLOOR_DB) / -self.FLOOR_DB
        for lo, col in ((warn, ORANGE), (clip, RED)):
            p.setClipRect(QRectF(r.left() + w * lo, r.top(), max(0.0, w * (f - lo)), r.height()))
            p.setBrush(QColor(col)); p.drawRoundedRect(r, 4, 4)
        p.end()


class BeatDots(QWidget):
    """El metrónomo visual: un punto por hueco del compás, mayores los pulsos, y encendido el que suena."""

    def __init__(self):
        super().__init__()
        self.beats, self.subs, self.current, self.counting = 4, 2, -1, False
        self.setFixedHeight(54)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_state(self, beats: int, subs: int, current: int = -1, counting: bool = False) -> None:
        """`current`: posición en el compás del hueco que suena (-1 = ninguno); `counting`: es la cuenta atrás."""
        if (beats, subs, current, counting) != (self.beats, self.subs, self.current, self.counting):
            self.beats, self.subs, self.current, self.counting = beats, subs, current, counting
            self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        n = self.beats * self.subs
        cw = self.width() / n
        cy = self.height() * 0.38
        f = QFont(self.font()); f.setPointSize(10); p.setFont(f)
        for i in range(n):
            b, s = divmod(i, self.subs)
            on = i == self.current
            r = min(9.0, cw * 0.4) if s == 0 else min(5.0, cw * 0.25)
            cx = (i + 0.5) * cw
            p.setPen(QPen(QColor("#3a3c44"), 1))
            p.setBrush(QColor(ORANGE if self.counting else BLUE) if on else QColor("#2a2c31" if s == 0 else "#222328"))
            p.drawEllipse(QPointF(cx, cy), r, r)
            if cw >= 22:
                p.setPen(QColor(FG if s == 0 else MUTED))
                p.drawText(QRectF(cx - cw / 2, cy + 12, cw, 18), Qt.AlignCenter, sub_name(self.subs, s, b + 1))


ZONE_FILL = QColor(79, 191, 122, 52)


def _text_color(in_zone: bool) -> str:
    return GREEN if in_zone else ORANGE


class DeviationStrip(QWidget):
    """Franja de desvío: un punto por rasgueo (los 16 últimos, el más nuevo abajo y grande, los viejos apagándose), el pulso en el 0, la zona del
    objetivo en verde y la media en una raya de puntos. Verde dentro de la zona, naranja fuera."""
    RANGE = 100.0                                         # ms a cada lado del pulso
    ROWS = 16

    def __init__(self):
        super().__init__()
        self.devs: tuple = ()
        self.objective = Objective()
        self.mean = None
        self.setMinimumHeight(220)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_data(self, devs, objective: Objective, mean) -> None:
        self.devs, self.objective, self.mean = tuple(devs), objective, mean
        self.update()

    # la geometría, a la vista de las pruebas
    def plot_rect(self) -> QRectF:
        return QRectF(16, 24, max(10.0, self.width() - 32), max(10.0, self.height() - 24 - 34))

    def x_of(self, ms: float) -> float:
        r = self.plot_rect()
        return r.left() + (max(-self.RANGE, min(self.RANGE, ms)) + self.RANGE) / (2 * self.RANGE) * r.width()

    def y_of(self, age: int) -> float:
        """El centro de la fila del rasgueo que tiene `age` rasgueos más nuevos que él (0 = el último, abajo)."""
        r = self.plot_rect()
        rh = r.height() / self.ROWS
        return r.bottom() - rh * (age + 0.5)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.plot_rect()
        p.setPen(Qt.NoPen); p.setBrush(QColor("#17181b")); p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)
        o = self.objective
        zl, zr = self.x_of(o.low), self.x_of(o.high)
        p.setBrush(ZONE_FILL); p.drawRect(QRectF(zl, r.top(), max(1.0, zr - zl), r.height()))
        small = QFont(self.font()); small.setPointSize(9); p.setFont(small)
        for ms in range(-100, 101, 25):
            x = self.x_of(ms)
            p.setPen(QPen(QColor("#2e3036" if ms else "#d7d9de"), 2 if ms == 0 else 1))
            p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
            p.setPen(QColor(MUTED))
            p.drawText(QRectF(x - 24, r.bottom() + 4, 48, 16), Qt.AlignCenter, fmt_ms(ms, sign=ms > 0))
        bold = QFont(small); bold.setBold(True)
        p.setFont(small); p.setPen(QColor(MUTED))
        p.drawText(QRectF(r.left(), 2, 120, 18), Qt.AlignLeft | Qt.AlignVCenter, "← antes")
        p.drawText(QRectF(r.right() - 120, 2, 120, 18), Qt.AlignRight | Qt.AlignVCenter, "después →")
        p.setFont(bold); p.setPen(QColor("#ffffff"))
        p.drawText(QRectF(self.x_of(0) - 30, 2, 60, 18), Qt.AlignCenter, "pulso")
        if self.mean is not None:
            x = self.x_of(self.mean)
            p.setPen(QPen(QColor("#5aa0ff"), 2, Qt.DashLine)); p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
            p.setFont(small); p.setPen(QColor("#5aa0ff"))
            p.drawText(QRectF(x - 30, r.bottom() + 18, 60, 14), Qt.AlignCenter, "media")
        n = len(self.devs)
        for i, d in enumerate(self.devs):
            age = n - 1 - i
            col = QColor(_text_color(o.in_zone(d)))
            col.setAlphaF(0.25 + 0.75 * (i + 1) / max(1, n))
            rad = 7 if age == 0 else 5
            x, y = self.x_of(d), self.y_of(age)
            if abs(d) > self.RANGE:                                           # fuera de la escala: se pega al borde y va hueco
                p.setPen(QPen(col, 2)); p.setBrush(Qt.NoBrush)
            else:
                p.setPen(Qt.NoPen); p.setBrush(col)
            p.drawEllipse(QPointF(x, y), rad, rad)
        p.end()


class GapsView(QWidget):
    """Huecos del compás: una fila por compás (los últimos 8, el más nuevo abajo), una columna por hueco, y debajo la media de cada hueco."""

    def __init__(self):
        super().__init__()
        self.table = GapTable((), ())
        self.objective = Objective()
        self.names: list = []
        self.current = -1                                 # hueco del compás que suena ahora
        self.setMinimumHeight(220)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_data(self, table: GapTable, objective: Objective, names, current: int = -1) -> None:
        self.table, self.objective, self.names, self.current = table, objective, list(names), current
        self.update()

    LEFT, HEAD, FOOT = 46, 26, 34

    def geometry_of(self):
        n = max(1, len(self.names))
        cw = (self.width() - self.LEFT - 12) / n
        rows = max(1, len(self.table.rows))
        rh = min(30.0, (self.height() - self.HEAD - self.FOOT) / max(rows, 8))
        return cw, rh

    def cell_center(self, row: int, col: int) -> QPointF:
        cw, rh = self.geometry_of()
        return QPointF(self.LEFT + (col + 0.5) * cw, self.HEAD + (row + 0.5) * rh)

    def mean_center(self, col: int) -> QPointF:
        cw, rh = self.geometry_of()
        return QPointF(self.LEFT + (col + 0.5) * cw, self.HEAD + len(self.table.rows) * rh + 22)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen); p.setBrush(QColor("#17181b")); p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)
        if not self.names:
            return
        cw, rh = self.geometry_of()
        small = QFont(self.font()); small.setPointSize(9); p.setFont(small)
        o = self.objective
        for c, name in enumerate(self.names):
            x = self.LEFT + c * cw
            if c == self.current:
                p.setPen(Qt.NoPen); p.setBrush(QColor(255, 255, 255, 14)); p.drawRect(QRectF(x, 4, cw, self.HEAD + len(self.table.rows) * rh + 36))
            p.setPen(QColor(FG if name[:1].isdigit() else MUTED))
            p.drawText(QRectF(x, 4, cw, self.HEAD - 6), Qt.AlignCenter, name)
        for r, (bar, cells) in enumerate(self.table.rows):
            y = self.HEAD + r * rh
            p.setPen(QColor(MUTED)); p.drawText(QRectF(2, y, self.LEFT - 8, rh), Qt.AlignRight | Qt.AlignVCenter, str(bar + 1))
            for c, v in enumerate(cells):
                self._cell(p, QRectF(self.LEFT + c * cw, y, cw, rh), v, o, cw)
        y = self.HEAD + len(self.table.rows) * rh + 6
        p.setPen(QPen(QColor("#3a3c44"), 1)); p.drawLine(QPointF(self.LEFT, y), QPointF(self.width() - 12, y))
        p.setPen(QColor(MUTED)); p.drawText(QRectF(2, y + 4, self.LEFT - 8, 30), Qt.AlignRight | Qt.AlignVCenter, "media")
        for c, v in enumerate(self.table.means):
            self._cell(p, QRectF(self.LEFT + c * cw, y + 4, cw, 30), v, o, cw, mean=True)
        p.end()

    def _cell(self, p: QPainter, rect: QRectF, v, o: Objective, cw: float, mean: bool = False) -> None:
        if v is None:
            if mean:
                p.setPen(QColor("#5c606a")); p.drawText(rect, Qt.AlignCenter, "sin tocar" if cw >= 52 else "–")
            return
        col = QColor(_text_color(o.in_zone(v)))
        if cw >= 34:
            p.setPen(col)
            f = QFont(self.font()); f.setPointSize(9 if not mean else 10); f.setBold(mean); p.setFont(f)
            p.drawText(rect, Qt.AlignCenter, fmt_ms(v, sign=True, whole=True))
        else:
            p.setPen(Qt.NoPen); p.setBrush(col); p.drawEllipse(rect.center(), 4, 4)


NICE_STEPS = (1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200)


def tick_step(span: float, target: int = 8) -> float:
    """El paso «redondo» (segundos) de las marcas de tiempo para que una línea de `span` s tenga unas `target`."""
    for s in NICE_STEPS:
        if span / s <= target:
            return float(s)
    return float(NICE_STEPS[-1])


class TakeLine(QWidget):
    """La línea de toda la toma: el tiempo de izquierda a derecha y, en vertical, el desvío de cada rasgueo (arriba = después del pulso). Crece
    mientras se toca con «ahora» en el borde derecho; encima de los puntos, la mediana de cada pocos segundos (verde en zona, naranja fuera) y,
    con un plan, una raya con el BPM en cada escalón."""
    RANGE = 100.0                                        # ms a cada lado del pulso
    MIN_SPAN = 10.0                                      # mientras la toma dura menos, la línea enseña tantos segundos
    LEFT, RIGHT, TOP, BOTTOM = 52, 14, 14, 24

    def __init__(self):
        super().__init__()
        self.hits: tuple = ()
        self.objective = Objective()
        self.spans: tuple = ()
        self.now = 0.0
        self.playing = False
        self.setMinimumHeight(150)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_data(self, hits, objective: Objective, spans, now: float, playing: bool) -> None:
        self.hits, self.objective, self.spans, self.now, self.playing = tuple(hits), objective, tuple(spans), float(now), bool(playing)
        self.update()

    # la geometría, a la vista de las pruebas
    def visible_seconds(self) -> float:
        return max(self.MIN_SPAN, self.now)

    def plot_rect(self) -> QRectF:
        return QRectF(self.LEFT, self.TOP, max(10.0, self.width() - self.LEFT - self.RIGHT), max(10.0, self.height() - self.TOP - self.BOTTOM))

    def x_of(self, t: float) -> float:
        r = self.plot_rect()
        return r.left() + max(0.0, min(self.visible_seconds(), t)) / self.visible_seconds() * r.width()

    def y_of(self, ms: float) -> float:
        r = self.plot_rect()
        return r.center().y() - max(-self.RANGE, min(self.RANGE, ms)) / self.RANGE * (r.height() / 2)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.plot_rect()
        p.setPen(Qt.NoPen); p.setBrush(QColor("#17181b")); p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)
        o = self.objective
        top, bot = self.y_of(o.high), self.y_of(o.low)
        p.setBrush(ZONE_FILL); p.drawRect(QRectF(r.left(), top, r.width(), max(1.0, bot - top)))
        small = QFont(self.font()); small.setPointSize(9); p.setFont(small)
        for ms in (-100, -50, 0, 50, 100):
            y = self.y_of(ms)
            p.setPen(QPen(QColor("#d7d9de" if ms == 0 else "#2e3036"), 2 if ms == 0 else 1))
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
            p.setPen(QColor(MUTED))
            p.drawText(QRectF(0, y - 8, self.LEFT - 5, 16), Qt.AlignRight | Qt.AlignVCenter, fmt_ms(ms, sign=ms > 0))
        p.setPen(QColor(MUTED))                                                       # arriba = después del pulso, abajo = antes
        p.drawText(QRectF(0, self.y_of(100) + 7, self.LEFT - 5, 14), Qt.AlignRight | Qt.AlignVCenter, "después")
        p.drawText(QRectF(0, self.y_of(-100) - 21, self.LEFT - 5, 14), Qt.AlignRight | Qt.AlignVCenter, "antes")
        step = tick_step(self.visible_seconds())
        k = 0.0
        while k <= self.visible_seconds() + 1e-6:
            x = self.x_of(k)
            p.setPen(QPen(QColor("#26282d"), 1)); p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
            p.setPen(QColor(MUTED)); p.drawText(QRectF(x - 24, r.bottom() + 4, 48, 16), Qt.AlignCenter, fmt_clock(k))
            k += step
        last_label = -1e9
        for sp in self.spans:                                                            # con un plan: una raya con el BPM en cada escalón
            if sp.step is None or sp.start <= 0:
                continue
            x = self.x_of(sp.start)
            p.setPen(QPen(QColor(90, 160, 255, 140), 1, Qt.DashLine)); p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
        for sp in self.spans:
            if sp.step is None:
                continue
            x = self.x_of(sp.start)
            if x - last_label >= 30:
                p.setPen(QColor("#5aa0ff")); p.drawText(QRectF(x + 2, r.top() + 1, 40, 14), Qt.AlignLeft | Qt.AlignVCenter, f"{sp.bpm:g}")
                last_label = x
        for h in self.hits:
            col = QColor(_text_color(o.in_zone(h.dev_ms))); col.setAlphaF(0.6)
            p.setPen(Qt.NoPen); p.setBrush(col); p.drawEllipse(QPointF(self.x_of(h.t), self.y_of(h.dev_ms)), 2.2, 2.2)
        for centre, med, _n in medians(self.hits):
            col = QColor(_text_color(o.in_zone(med)))
            half = 2.0
            a, b = self.x_of(centre - half), self.x_of(min(centre + half, self.now if self.playing else centre + half))
            y = self.y_of(med)
            p.setPen(QPen(col, 4, Qt.SolidLine, Qt.RoundCap)); p.drawLine(QPointF(a, y), QPointF(max(a, b), y))
        if self.playing:
            x = self.x_of(self.now)
            p.setPen(QPen(QColor("#5aa0ff"), 2)); p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
            p.setPen(QColor("#5aa0ff")); p.drawText(QRectF(x - 58, r.top() + 1, 54, 14), Qt.AlignRight | Qt.AlignVCenter, "ahora")
        p.end()


class PulseScreen(QWidget):
    """La zona principal del modo: el objetivo, el último desvío en grande con sus cuentas y, debajo, la franja de desvío o los huecos del compás."""
    viewChanged = Signal(str)                             # «franja» o «huecos»

    def __init__(self):
        super().__init__()
        self.setObjectName("pulsescreen")
        self.setAttribute(Qt.WA_StyledBackground, True)                    # sin esto un QWidget propio no pinta el fondo de la hoja de estilos
        self.setStyleSheet(f"QWidget#pulsescreen{{background:{BG};}}")
        self.view_group, (self.btn_strip, self.btn_gaps), view_row = segmented(["Franja", "Huecos del compás"])
        self.btn_strip.setToolTip("Dónde cae cada rasgueo respecto al pulso, uno tras otro")
        self.btn_gaps.setToolTip("Cada hueco del compás en los últimos 8 compases: si tus «y» caen más tarde que tus pulsos")
        self.lbl_objective = QLabel("")
        self.lbl_objective.setStyleSheet(f"background:#1f3a2c;color:{GREEN};border-radius:10px;padding:3px 10px;font-weight:700;")
        self.lbl_count = QLabel(""); self.lbl_trend = QLabel(""); self.lbl_trend.setObjectName("hint")
        self.lbl_last = QLabel("—"); self.lbl_last.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_verdict = QLabel(""); self.lbl_verdict.setAlignment(Qt.AlignRight | Qt.AlignVCenter); self.lbl_verdict.setObjectName("hint")
        self._style_last(None)
        self.strip, self.gaps = DeviationStrip(), GapsView()
        self.stack = QStackedWidget(); self.stack.addWidget(self.strip); self.stack.addWidget(self.gaps)
        self.dots = BeatDots()
        self.lbl_summary = QLabel(""); self.lbl_summary.setStyleSheet(f"color:{FG};font-weight:600;")
        self.take_line = TakeLine()
        self.lbl_state = QLabel(""); self.lbl_state.setObjectName("hint"); self.lbl_state.setAlignment(Qt.AlignCenter); self.lbl_state.setWordWrap(True)
        self.lbl_take = QLabel(""); self.lbl_take.setObjectName("hint"); self.lbl_take.setAlignment(Qt.AlignCenter); self.lbl_take.setWordWrap(True)
        top = QHBoxLayout(); top.setSpacing(12); top.addLayout(view_row); top.addWidget(self.lbl_objective); top.addStretch(1)
        left = QVBoxLayout(); left.setSpacing(2); left.addWidget(self.lbl_count); left.addWidget(self.lbl_trend); left.addStretch(1)
        right = QVBoxLayout(); right.setSpacing(0); right.addWidget(self.lbl_last); right.addWidget(self.lbl_verdict)
        info = QHBoxLayout(); info.addLayout(left, 1); info.addLayout(right)
        lay = QVBoxLayout(self); lay.setContentsMargins(24, 18, 24, 12); lay.setSpacing(10)
        lay.addLayout(top); lay.addLayout(info); lay.addWidget(self.stack, 3); lay.addWidget(self.lbl_summary); lay.addWidget(self.take_line, 2)
        lay.addWidget(self.dots); lay.addWidget(self.lbl_state); lay.addWidget(self.lbl_take)
        self.view_group.idClicked.connect(lambda i: self._show_view(("franja", "huecos")[i]))
        self.set_live(None, Objective())

    def _show_view(self, name: str) -> None:
        self.stack.setCurrentIndex(0 if name == "franja" else 1)
        self.viewChanged.emit(name)

    def view(self) -> str:
        return "franja" if self.stack.currentIndex() == 0 else "huecos"

    def set_view(self, name: str) -> None:
        (self.btn_strip if name == "franja" else self.btn_gaps).setChecked(True)
        self.stack.setCurrentIndex(0 if name == "franja" else 1)

    def _style_last(self, in_zone) -> None:
        col = MUTED if in_zone is None else _text_color(in_zone)
        self.lbl_last.setStyleSheet(f"color:{col};font-size:44px;font-weight:800;")
        self.lbl_verdict.setStyleSheet(f"color:{col};font-size:13px;" + ("" if in_zone is None else "font-weight:600;"))

    def set_objective(self, o: Objective) -> None:
        self.lbl_objective.setText(o.label())

    def set_live(self, stats, objective: Objective) -> None:
        """Pone al día el último desvío, las cuentas y la franja con lo que ha pasado (`LiveStats`; None = todavía nada)."""
        self.set_objective(objective)
        if stats is None or stats.last is None:
            self.lbl_last.setText("—"); self.lbl_verdict.setText(""); self._style_last(None)
            self.lbl_count.setText("Aún no hay rasgueos"); self.lbl_trend.setText("")
            self.strip.set_data((), objective, None)
            return
        d = stats.last.dev_ms
        self.lbl_last.setText(f"{fmt_ms(d, sign=True, whole=True)} ms"); self.lbl_verdict.setText(objective.verdict(d)); self._style_last(objective.in_zone(d))
        pct = round(100 * stats.in_zone16 / stats.n16)
        self.lbl_count.setText(f"últimos {stats.n16}: {stats.in_zone16} en zona ({pct} %)")
        self.lbl_trend.setText(f"media de los {min(8, stats.n16)} últimos {fmt_ms(stats.mean8, sign=True, whole=True)} ms · dispersión {fmt_ms(stats.std16, whole=True)} ms")
        self.strip.set_data(stats.strip, objective, stats.mean8)

    def set_gaps(self, table: GapTable, objective: Objective, names, current: int = -1) -> None:
        self.gaps.set_data(table, objective, names, current)

    def set_state(self, text: str) -> None:
        self.lbl_state.setText(text)

    def set_take(self, hits, objective: Objective, spans, now: float, playing: bool, summary: str) -> None:
        """La línea de la toma con su resumen (`now`: segundos de toma; `playing`: sigue creciendo)."""
        self.take_line.set_data(hits, objective, spans, now, playing)
        self.lbl_summary.setText(summary)

    def set_take_text(self, text: str) -> None:
        """El pie de la pantalla: cómo va o cómo acabó la toma."""
        self.lbl_take.setText(text)


class PulseTransport(QFrame):
    """Franja bajo la zona principal: el botón de empezar y parar, el tiempo y lo que está pasando."""
    toggleRequested = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("strip")
        self.btn_record = QPushButton(); self.btn_record.setObjectName("round"); self.btn_record.setFixedSize(36, 36)
        self.btn_record.setIconSize(QSize(36, 36)); self.btn_record.setCursor(Qt.PointingHandCursor); self.btn_record.setFocusPolicy(Qt.NoFocus)
        self.lbl_time = QLabel("0:00"); self.lbl_time.setObjectName("mono"); self.lbl_time.setMinimumWidth(52)
        self.lbl_rec = QLabel(""); self.lbl_rec.setStyleSheet(f"color:{RED};font-weight:700;")
        self.lbl_status = QLabel(""); self.lbl_status.setObjectName("hint")
        self.lbl_bpm = QLabel(""); self.lbl_bpm.setAlignment(Qt.AlignCenter); self.lbl_bpm.setMinimumWidth(96)
        self.lbl_bpm.setStyleSheet(f"border:1px solid {ORANGE};border-radius:10px;padding:2px 10px;color:{ORANGE};font-size:12px;font-weight:700;")
        lay = QHBoxLayout(self); lay.setContentsMargins(12, 6, 12, 6); lay.setSpacing(12)
        lay.addWidget(self.btn_record); lay.addWidget(self.lbl_time); lay.addWidget(self.lbl_rec); lay.addWidget(self.lbl_status, 1)
        lay.addWidget(self.lbl_bpm)
        self.btn_record.clicked.connect(self.toggleRequested)
        self._running, self._reason = False, ""
        self.set_running(False)

    def set_running(self, running: bool) -> None:
        self._running = running
        self.btn_record.setIcon(_icon("stop" if running else "dot"))
        self.btn_record.setStyleSheet(f"QPushButton#round{{background:{RED};}}QPushButton#round:hover{{background:#ee6a63;}}" if running else "")
        self.btn_record.setAccessibleName("Parar" if running else "Empezar")
        self.lbl_rec.setText("● sonando" if running else "")
        self.lbl_bpm.setVisible(running)
        self._tip()

    def _tip(self) -> None:
        if self._running:
            self.btn_record.setToolTip("Parar (barra espaciadora)")
        else:
            self.btn_record.setToolTip("Empezar (barra espaciadora)" if self._reason == "" else self._reason)

    def set_time(self, seconds: float) -> None:
        s = int(max(0.0, seconds))
        self.lbl_time.setText(f"{s // 60}:{s % 60:02d}")

    def set_status(self, text: str) -> None:
        self.lbl_status.setText(text)

    def set_bpm(self, bpm: float) -> None:
        self.lbl_bpm.setText(f"{bpm:g} BPM".replace(".", ","))

    def set_start_enabled(self, enabled: bool, reason: str = "") -> None:
        """Sin poder empezar (sin tarjeta, sin permiso…), el botón explica por qué."""
        self._reason = "" if enabled else reason
        self.btn_record.setEnabled(enabled or self._running)
        self._tip()
