"""Progreso de las tareas largas sobre el vídeo (PRD 0014): un anillo que gira con el porcentaje real, el nombre de la tarea, la fase y «Cancelar».

Es una vista: solo dibuja lo que se le da (`show_task`, `set_progress`) y avisa con `cancelRequested`. Dos formas:
- **bloqueante** (la tarea cambia el vídeo con el que se trabaja): capa oscura sobre todo el vídeo, anillo grande en el centro; come los clics.
- **píldora** (el vídeo sigue disponible): un recuadro en la esquina de arriba a la derecha; el resto del vídeo recibe los clics.
Quién decide cuándo se enseña (con retraso, solo si la tarea dura) es `TaskProgress` en `tasks.py`."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QPushButton, QWidget

from .widgets import icon_button

ACCENT = QColor("#3d8bff")
TRACK = QColor(255, 255, 255, 40)
TEXT = QColor("#f1f2f5")
MUTED = QColor("#aeb2bc")
RING_BIG, RING_SMALL = 96, 30
PILL_W, PILL_H, PILL_MARGIN = 250, 50, 12


class ProgressOverlay(QWidget):
    cancelRequested = Signal()

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.blocking = False
        self.title = ""; self.phase = ""
        self.fraction: Optional[float] = None       # None: aún no hay dato (el anillo gira sin número)
        self._angle = 0
        self.btn_cancel = QPushButton("Cancelar", self); self.btn_cancel.setCursor(Qt.PointingHandCursor)
        self.btn_cancel.clicked.connect(lambda _=False: self.cancelRequested.emit())
        self.btn_cancel_small = icon_button("cancel", "Cancelar", checkable=False); self.btn_cancel_small.setParent(self)
        self.btn_cancel_small.clicked.connect(lambda _=False: self.cancelRequested.emit())
        self._spin = QTimer(self); self._spin.setInterval(40); self._spin.timeout.connect(self._tick)
        self.setAttribute(Qt.WA_NoMousePropagation, True)
        self.hide()

    # ------------------------------------------------------------------ estado
    def show_task(self, title: str, blocking: bool, phase: str = "", fraction: Optional[float] = None) -> None:
        self.title, self.blocking, self.phase, self.fraction = title, blocking, phase, fraction
        self.btn_cancel.setVisible(blocking); self.btn_cancel_small.setVisible(not blocking)
        self.setToolTip("" if blocking else f"{title}: {phase}" if phase else title)
        self.relayout(); self.show(); self.raise_(); self._spin.start(); self.update()

    def set_progress(self, phase: str, fraction: Optional[float]) -> None:
        self.phase = phase
        self.fraction = None if fraction is None else max(0.0, min(1.0, fraction))
        if not self.blocking:
            self.setToolTip(f"{self.title}: {phase}" if phase else self.title)
        self.update()

    def hide_task(self) -> None:
        self._spin.stop(); self.hide()

    def percent_text(self) -> str:
        return "" if self.fraction is None else f"{int(self.fraction * 100)} %"

    def _tick(self) -> None:
        self._angle = (self._angle + 9) % 360
        self.update()

    # ------------------------------------------------------------------ colocación
    def relayout(self) -> None:
        """Bloqueante: cubre todo el vídeo. Píldora: solo su recuadro (el resto del vídeo sigue recibiendo los clics)."""
        host = self.parentWidget()
        if host is None:
            return
        if self.blocking:
            self.setGeometry(host.rect())
            self.btn_cancel.adjustSize()
            self.btn_cancel.move((self.width() - self.btn_cancel.width()) // 2, self._card_center_y() + RING_BIG // 2 + 70)
        else:
            self.setGeometry(max(host.width() - PILL_W - PILL_MARGIN, 0), PILL_MARGIN, PILL_W, PILL_H)
            self.btn_cancel_small.setFixedSize(28, 28); self.btn_cancel_small.move(PILL_W - 36, (PILL_H - 28) // 2)

    def _card_center_y(self) -> int:
        return self.height() // 2 - 30

    # ------------------------------------------------------------------ dibujo
    def _ring(self, p: QPainter, rect: QRectF, width: float) -> None:
        pen = QPen(TRACK, width); pen.setCapStyle(Qt.RoundCap); p.setPen(pen); p.drawEllipse(rect)
        pen = QPen(ACCENT, width); pen.setCapStyle(Qt.RoundCap); p.setPen(pen)
        if self.fraction is None:
            p.drawArc(rect, -self._angle * 16, -100 * 16)                          # un arco que gira
        else:
            p.drawArc(rect, 90 * 16, -int(self.fraction * 360 * 16))               # desde arriba, en el sentido del reloj

    def paintEvent(self, _e) -> None:
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        if self.blocking:
            p.fillRect(self.rect(), QColor(0, 0, 0, 175))
            cx, cy = self.width() / 2, self._card_center_y()
            self._ring(p, QRectF(cx - RING_BIG / 2, cy - RING_BIG / 2, RING_BIG, RING_BIG), 7)
            f = QFont(self.font()); f.setPointSize(f.pointSize() + 8); f.setBold(True); p.setFont(f); p.setPen(TEXT)
            p.drawText(QRectF(cx - RING_BIG / 2, cy - RING_BIG / 2, RING_BIG, RING_BIG), Qt.AlignCenter, self.percent_text())
            f = QFont(self.font()); f.setPointSize(f.pointSize() + 3); f.setBold(True); p.setFont(f)
            top = cy + RING_BIG / 2 + 14
            p.drawText(QRectF(0, top, self.width(), 24), Qt.AlignCenter, self.title)
            f = QFont(self.font()); p.setFont(f); p.setPen(MUTED)
            p.drawText(QRectF(20, top + 26, self.width() - 40, 22), Qt.AlignCenter, p.fontMetrics().elidedText(self.phase, Qt.ElideRight, self.width() - 40))
        else:
            p.setPen(Qt.NoPen); p.setBrush(QColor(20, 21, 25, 220)); p.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 12, 12)
            self._ring(p, QRectF(12, (PILL_H - RING_SMALL) / 2 + 2, RING_SMALL - 4, RING_SMALL - 4), 3.5)
            f = QFont(self.font()); f.setBold(True); p.setFont(f); p.setPen(TEXT)
            p.drawText(QRectF(52, 6, PILL_W - 96, 20), Qt.AlignLeft | Qt.AlignVCenter,
                       p.fontMetrics().elidedText(self.title, Qt.ElideRight, PILL_W - 96))
            f = QFont(self.font()); f.setPointSize(max(f.pointSize() - 1, 8)); f.setBold(False); p.setFont(f); p.setPen(MUTED)
            line = (self.percent_text() + (" · " if self.percent_text() and self.phase else "") + self.phase).strip()
            p.drawText(QRectF(52, 26, PILL_W - 96, 18), Qt.AlignLeft | Qt.AlignVCenter, p.fontMetrics().elidedText(line, Qt.ElideRight, PILL_W - 96))
        p.end()

    # ------------------------------------------------------------------ ratón: la capa bloqueante se come los clics; la píldora, los suyos
    def mousePressEvent(self, e) -> None:
        e.accept()

    def mouseReleaseEvent(self, e) -> None:
        e.accept()

    def mouseDoubleClickEvent(self, e) -> None:
        e.accept()

    def wheelEvent(self, e) -> None:
        e.accept()
