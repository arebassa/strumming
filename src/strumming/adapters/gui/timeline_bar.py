"""Piezas que rodean la línea de tiempo: el asa para cambiarle la altura y la fila de zoom."""
from __future__ import annotations

import math

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSlider, QWidget

from .widgets import icon_button

DEFAULT_HEIGHT = 196
MIN_HEIGHT = 120


class ResizeGrip(QWidget):
    """Zona de 6 px sobre la línea de tiempo: arrastrar cambia su altura, doble clic la devuelve a la de por defecto.

    No se dibuja nada hasta pasar el ratón por encima (una línea azul); el cursor es el mismo de doble flecha que el del divisor
    entre el vídeo y el panel de opciones."""
    resized = Signal(int)       # altura pedida (px), mientras se arrastra
    released = Signal()         # se soltó: momento de guardarla
    reset = Signal()

    def __init__(self):
        super().__init__()
        self.setFixedHeight(6); self.setCursor(Qt.SplitVCursor); self.setMouseTracking(True)
        self.setToolTip("Arrastra para cambiar la altura de la línea de tiempo · doble clic: altura por defecto")
        self._y = None; self._h = 0; self._hover = False; self.current_height = lambda: DEFAULT_HEIGHT

    def enterEvent(self, e):
        self._hover = True; self.update()

    def leaveEvent(self, e):
        self._hover = False; self.update()

    def paintEvent(self, _):
        if self._hover or self._y is not None:
            p = QPainter(self); p.fillRect(QRectF(0, 2, self.width(), 2), QColor("#4d83e6"))

    def mousePressEvent(self, e):
        self._y, self._h = e.globalPosition().y(), self.current_height()

    def mouseMoveEvent(self, e):
        if self._y is not None:
            self.resized.emit(int(round(self._h + (self._y - e.globalPosition().y()))))

    def mouseReleaseEvent(self, e):
        self._y = None; self.update(); self.released.emit()

    def mouseDoubleClickEvent(self, e):
        self.reset.emit()


class ZoomRow(QFrame):
    """Deslizador de zoom + botones (con icono) para ver todo el vídeo y para acercar al bucle, a la izquierda de la barra de desplazamiento (que se le pasa ya creada)."""

    def __init__(self, timeline, scrollbar):
        super().__init__()
        self.timeline = timeline; self._syncing = False
        lay = QHBoxLayout(self); lay.setContentsMargins(8, 0, 8, 2); lay.setSpacing(4); self._lay = lay
        self.slider = QSlider(Qt.Horizontal); self.slider.setFixedWidth(120); self.slider.setRange(0, 100)
        self.slider.valueChanged.connect(self._slide)
        self.btn_fit = self._button("zoom_fit", "Ver todo el vídeo", timeline.zoom_fit)
        self.btn_loop = self._button("zoom_loop", "Ajustar la vista al bucle", timeline.zoom_to_loop)
        lay.addWidget(QLabel("Zoom")); lay.addWidget(self.slider); lay.addWidget(self.btn_fit); lay.addWidget(self.btn_loop)
        lay.addWidget(scrollbar, 1)
        self.slider.setToolTip("Zoom de la línea de tiempo (derecha: más cerca)")
        timeline.viewChanged.connect(self.sync)
        self.sync()

    def attach_cuts(self, panel) -> None:
        """Pone las herramientas de «Recortar» en esta fila: dividir/eliminar antes del zoom y el resultado (duración + exportar) tras la barra de desplazamiento."""
        self._lay.insertWidget(0, panel)
        self._lay.addWidget(panel.result)

    @staticmethod
    def _button(kind, tip, slot):
        b = icon_button(kind, tip); b.setIconSize(QSize(20, 20)); b.setFixedSize(28, 28)
        b.clicked.connect(lambda _=False: slot())
        return b

    def _span(self):
        tl = self.timeline
        return math.log(tl.MIN_WINDOW), math.log(max(tl.duration, 3.0))

    def _slide(self, v):
        if self._syncing:
            return
        lo, hi = self._span()
        self.timeline.zoom_by(math.exp(hi - (hi - lo) * v / 100.0) / self.timeline.window)     # derecha = más zoom

    def sync(self):
        tl = self.timeline; lo, hi = self._span()
        v = 0 if hi <= lo else int(round(100 * (hi - math.log(max(tl.window, tl.MIN_WINDOW))) / (hi - lo)))
        self._syncing = True; self.slider.setValue(max(0, min(100, v))); self._syncing = False
