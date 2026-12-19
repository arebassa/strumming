"""Lo que se ve en el modo «Pulso» fuera del panel de opciones: la zona principal (en la fase 1, el metrónomo visual), la franja de
transporte con el botón de empezar y parar y, en las fases siguientes, la franja de desvío, los huecos del compás y la línea de la toma.

Son vistas: se rellenan con `set_*` y avisan con señales; no conocen la sesión de audio."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from .click_dialog import sub_name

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
        self.setMinimumHeight(96)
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
        cy = self.height() * 0.42
        f = QFont(self.font()); f.setPointSize(11); p.setFont(f)
        for i in range(n):
            b, s = divmod(i, self.subs)
            on = i == self.current
            r = 15 if s == 0 else 8
            cx = (i + 0.5) * cw
            p.setPen(QPen(QColor("#3a3c44"), 1))
            p.setBrush(QColor(ORANGE if self.counting else BLUE) if on else QColor("#2a2c31" if s == 0 else "#222328"))
            p.drawEllipse(QPointF(cx, cy), r, r)
            p.setPen(QColor(FG if s == 0 else MUTED))
            p.drawText(QRectF(cx - cw / 2, cy + 22, cw, 20), Qt.AlignCenter, sub_name(self.subs, s, b + 1))


class PulseScreen(QWidget):
    """La zona principal del modo: en la fase 1, el tempo en grande y el metrónomo visual."""

    def __init__(self):
        super().__init__()
        self.setObjectName("pulsescreen")
        self.setAttribute(Qt.WA_StyledBackground, True)                    # sin esto un QWidget propio no pinta el fondo de la hoja de estilos
        self.setStyleSheet(f"QWidget#pulsescreen{{background:{BG};}}")
        self.lbl_bpm = QLabel("80"); self.lbl_bpm.setObjectName("nowchord"); self.lbl_bpm.setAlignment(Qt.AlignCenter)
        self.lbl_meter = QLabel(""); self.lbl_meter.setObjectName("hint"); self.lbl_meter.setAlignment(Qt.AlignCenter)
        self.dots = BeatDots()
        self.lbl_state = QLabel(""); self.lbl_state.setObjectName("hint"); self.lbl_state.setAlignment(Qt.AlignCenter); self.lbl_state.setWordWrap(True)
        lay = QVBoxLayout(self); lay.setContentsMargins(28, 24, 28, 24); lay.setSpacing(8)
        lay.addStretch(2); lay.addWidget(self.lbl_bpm); lay.addWidget(self.lbl_meter); lay.addSpacing(18); lay.addWidget(self.dots)
        lay.addSpacing(10); lay.addWidget(self.lbl_state); lay.addStretch(3)

    def set_tempo(self, bpm: float, beats: int, subs: int) -> None:
        self.lbl_bpm.setText(f"{bpm:g}".replace(".", ","))
        self.lbl_meter.setText(f"BPM · {beats} {'pulso' if beats == 1 else 'pulsos'} por compás · {subs} {'subdivisión' if subs == 1 else 'subdivisiones'} por pulso")

    def set_state(self, text: str) -> None:
        self.lbl_state.setText(text)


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
