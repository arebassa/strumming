"""Diálogo para marcar a mano la región donde está la mano de rasgueo."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QLabel, QRubberBand, QVBoxLayout)

from ... import bootstrap


class _Canvas(QLabel):
    def __init__(self, pix: QPixmap):
        super().__init__()
        self.setPixmap(pix)
        self.setFixedSize(pix.size())
        self.band = QRubberBand(QRubberBand.Rectangle, self)
        self.origin = QPoint()
        self.rect_sel = QRect()

    def mousePressEvent(self, e):
        self.origin = e.position().toPoint()
        self.band.setGeometry(QRect(self.origin, QSize()))
        self.band.show()

    def mouseMoveEvent(self, e):
        self.band.setGeometry(QRect(self.origin, e.position().toPoint()).normalized())

    def mouseReleaseEvent(self, e):
        self.rect_sel = self.band.geometry()


class RoiDialog(QDialog):
    def __init__(self, video, at_s: float, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Marca la mano de rasgueo")
        rgb, original_w = bootstrap.services().inspector.frame_rgb(video, at_s, 960)
        self.scale = 960 / original_w
        img = QImage(rgb.data, rgb.shape[1], rgb.shape[0], rgb.strides[0], QImage.Format_RGB888).copy()
        self.canvas = _Canvas(QPixmap.fromImage(img))
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Dibuja un cuadro sobre la mano que rasguea. No hace falta que cubra todo su recorrido:\n"
                             "el programa la seguirá mientras sube y baja."))
        lay.addWidget(self.canvas)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def roi(self):
        r = self.canvas.rect_sel
        if r.width() < 20 or r.height() < 20:
            return None
        s = self.scale
        return (int(r.x() / s), int(r.y() / s), int(r.width() / s), int(r.height() / s))
