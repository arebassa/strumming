"""Progreso de las tareas largas sobre el vídeo (PRD 0014): capa oscura que cubre el vídeo con un anillo que gira con el porcentaje real, el nombre de la
tarea, la fase y «Cancelar». Es igual para todas las tareas (analizar, renderizar a otra velocidad, recortar, exportar, preparar el audio, paquetes) y,
mientras está, el vídeo no se puede usar.

Es una vista: solo dibuja lo que se le da (`show_task`, `set_progress`) y avisa con `cancelRequested`. Quién decide cuándo se enseña (con retraso, solo si la
tarea dura) es `TaskProgress` en `tasks.py`."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QPushButton, QWidget

ACCENT = QColor("#3d8bff")
TRACK = QColor(255, 255, 255, 40)
TEXT = QColor("#f1f2f5")
MUTED = QColor("#aeb2bc")
RING = 96


class ProgressOverlay(QWidget):
    cancelRequested = Signal()

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.title = ""; self.phase = ""
        self.fraction: Optional[float] = None       # None: aún no hay dato (el anillo gira sin número)
        self._angle = 0
        self.btn_cancel = QPushButton("Cancelar", self); self.btn_cancel.setCursor(Qt.PointingHandCursor)
        self.btn_cancel.clicked.connect(lambda _=False: self.cancelRequested.emit())
        self._spin = QTimer(self); self._spin.setInterval(40); self._spin.timeout.connect(self._tick)
        self.hide()

    # ------------------------------------------------------------------ estado
    def show_task(self, title: str, phase: str = "", fraction: Optional[float] = None) -> None:
        self.title, self.phase, self.fraction = title, phase, fraction
        self.relayout(); self.show(); self.raise_(); self._spin.start(); self.update()

    def set_progress(self, phase: str, fraction: Optional[float]) -> None:
        self.phase = phase
        self.fraction = None if fraction is None else max(0.0, min(1.0, fraction))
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
        """Cubre todo el vídeo, con el botón «Cancelar» bajo el texto."""
        host = self.parentWidget()
        if host is None:
            return
        self.setGeometry(host.rect())
        self.btn_cancel.adjustSize()
        self.btn_cancel.move((self.width() - self.btn_cancel.width()) // 2, self._center_y() + RING // 2 + 70)

    def _center_y(self) -> int:
        return self.height() // 2 - 30

    # ------------------------------------------------------------------ dibujo
    def paintEvent(self, _e) -> None:
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(0, 0, 0, 175))
        cx, cy = self.width() / 2, self._center_y()
        rect = QRectF(cx - RING / 2, cy - RING / 2, RING, RING)
        pen = QPen(TRACK, 7); pen.setCapStyle(Qt.RoundCap); p.setPen(pen); p.drawEllipse(rect)
        pen = QPen(ACCENT, 7); pen.setCapStyle(Qt.RoundCap); p.setPen(pen)
        if self.fraction is None:
            p.drawArc(rect, -self._angle * 16, -100 * 16)                          # un arco que gira
        else:
            p.drawArc(rect, 90 * 16, -int(self.fraction * 360 * 16))               # desde arriba, en el sentido del reloj
        f = QFont(self.font()); f.setPointSize(f.pointSize() + 8); f.setBold(True); p.setFont(f); p.setPen(TEXT)
        p.drawText(rect, Qt.AlignCenter, self.percent_text())
        f = QFont(self.font()); f.setPointSize(f.pointSize() + 3); f.setBold(True); p.setFont(f)
        top = cy + RING / 2 + 14
        p.drawText(QRectF(0, top, self.width(), 24), Qt.AlignCenter, self.title)
        p.setFont(QFont(self.font())); p.setPen(MUTED)
        p.drawText(QRectF(20, top + 26, self.width() - 40, 22), Qt.AlignCenter, p.fontMetrics().elidedText(self.phase, Qt.ElideRight, self.width() - 40))
        p.end()

    # ------------------------------------------------------------------ ratón: la capa se come los clics (el vídeo no se puede usar mientras dura la tarea)
    def mousePressEvent(self, e) -> None:
        e.accept()

    def mouseReleaseEvent(self, e) -> None:
        e.accept()

    def mouseDoubleClickEvent(self, e) -> None:
        e.accept()

    def wheelEvent(self, e) -> None:
        e.accept()
