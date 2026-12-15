"""Dibuja el icono de la app (rasgueo ↓↑ sobre los pulsos del compás) y genera Strumming.icns con `iconutil`.

Uso: python packaging/make_icon.py [carpeta_de_salida]   (por defecto, packaging/build)"""
import os
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QApplication

BLUE, PURPLE = QColor("#6aa8ff"), QColor("#b07cff")


def arrow(p: QPainter, cx: float, top: float, bottom: float, down: bool, color: QColor, w: float = 74, head: float = 130):
    """Flecha gruesa de puntas redondeadas: palo vertical y cabeza en «V»."""
    pen = QPen(color, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen); p.setBrush(Qt.NoBrush)
    tip, tail = (bottom, top) if down else (top, bottom)
    p.drawLine(QPointF(cx, tail), QPointF(cx, tip))
    s = -1 if down else 1
    path = QPainterPath(QPointF(cx - head, tip + s * head)); path.lineTo(cx, tip); path.lineTo(cx + head, tip + s * head)
    p.drawPath(path)


def draw(size: int = 1024) -> QImage:
    img = QImage(size, size, QImage.Format_ARGB32_Premultiplied); img.fill(0)
    p = QPainter(img); p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    p.scale(size / 1024, size / 1024)
    body = QRectF(100, 100, 824, 824)                                # el cuadro estándar de macOS deja ~10 % de margen
    # sombra suave
    for i, a in enumerate((10, 14, 18, 22)):
        p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0, a))
        p.drawRoundedRect(body.adjusted(-6 + i * 3, 10 + i * 2, 6 - i * 3, 22 - i * 3), 185, 185)
    g = QLinearGradient(0, body.top(), 0, body.bottom()); g.setColorAt(0, QColor("#3a3d52")); g.setColorAt(1, QColor("#16171c"))
    p.setBrush(QBrush(g)); p.setPen(QPen(QColor(255, 255, 255, 28), 3)); p.drawRoundedRect(body, 185, 185)
    glow = QRadialGradient(QPointF(512, 470), 380); glow.setColorAt(0, QColor(130, 110, 255, 70)); glow.setColorAt(1, QColor(130, 110, 255, 0))
    p.setPen(Qt.NoPen); p.setBrush(QBrush(glow)); p.drawRoundedRect(body, 185, 185)
    arrow(p, 392, 250, 640, True, BLUE)
    arrow(p, 632, 250, 640, False, PURPLE)
    # cuatro pulsos del compás; el primero, marcado
    for i in range(4):
        x = 332 + i * 120
        p.setPen(Qt.NoPen); p.setBrush(QColor("#ffffff") if i == 0 else QColor(255, 255, 255, 70))
        r = 30 if i == 0 else 22
        p.drawEllipse(QPointF(x, 770), r, r)
    p.end()
    return img


def main(out: Path):
    QApplication.instance() or QApplication([])
    out.mkdir(parents=True, exist_ok=True)
    iconset = out / "Strumming.iconset"; iconset.mkdir(exist_ok=True)
    for base in (16, 32, 128, 256, 512):
        draw(base).save(str(iconset / f"icon_{base}x{base}.png"))
        draw(base * 2).save(str(iconset / f"icon_{base}x{base}@2x.png"))
    draw(1024).save(str(out / "icon_1024.png"))
    subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(out / "Strumming.icns")], check=True)
    print(out / "Strumming.icns")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "build")
