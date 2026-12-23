"""Aspecto de la aplicación: hoja de estilos y los dos iconos pequeños que necesita (casilla marcada y flechas)."""
from __future__ import annotations

import tempfile
from pathlib import Path

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor

_ICON_CSS = ("QToolButton{font-size:17px;padding:3px 7px;border-radius:6px;border:1px solid transparent;}"
             "QToolButton:hover{background:rgba(128,128,128,40);}"
             "QToolButton:checked{background:#2d7dff;color:white;}")


APP_QSS = """
* { color: #d7d9de; }
QMainWindow, QDialog, QWidget#lyricsWindow { background: #1b1c1f; }
QToolTip { background: #2e3036; color: #eceef2; border: 1px solid #44474f; padding: 4px 6px; }
QMenu { background: #2e3036; color: #eceef2; border: 1px solid #44474f; border-radius: 6px; padding: 4px; }
QMenu::item { padding: 6px 18px; border-radius: 4px; }
QMenu::item:selected { background: #2b4a85; color: #ffffff; }
QMenu::item:disabled { color: #7d818b; }
QMenu::separator { height: 1px; background: #44474f; margin: 4px 6px; }
QFrame#topbar { background: #232428; border-bottom: 1px solid #0e0e10; }
QFrame#section { background: #232428; border: 1px solid #2f3138; border-radius: 8px; }
QLabel#sectionTitle { color: #8d919b; font-size: 11px; font-weight: 600; letter-spacing: 1px; }
QLabel#hint { color: #9a9ea8; }
QPushButton#disclosure { background: transparent; border: none; color: #8d919b; font-weight: 600; text-align: left; padding: 4px 0; }
QPushButton#disclosure:hover { color: #eceef2; }
QLabel#nowchord { font-size: 44px; font-weight: 700; color: #ffffff; }
QScrollArea { background: transparent; border: none; }
QWidget#inspector { background: #1b1c1f; }
QPushButton { background: #2e3036; border: 1px solid #3a3c44; border-radius: 5px; padding: 5px 11px; }
QWidget#inspector QPushButton { padding: 4px 6px; }
QToolButton#pico, QToolButton#picomark { color: #eceef2; font-weight: 600; }
QToolButton#pico::menu-indicator { image: none; width: 0; }
QToolButton#pico { background: #2a2c31; border: 1px solid #3a3c44; border-radius: 8px; padding: 8px; }
QToolButton#pico:hover { background: #383b43; }
QToolButton#pico:checked { background: #2b4a85; border-color: #3b78f0; }
QToolButton#picomark { background: #7b3fc4; border: none; border-radius: 8px; padding: 8px; }
QToolButton#picomark:hover { background: #9255de; }
QToolButton#picomark:pressed { background: #5a2a96; }
QToolButton#segbtn { background: #2a2c31; border: 1px solid #3a3c44; border-radius: 7px; padding: 6px; }
QToolButton#segbtn:hover { background: #383b43; }
QToolButton#segbtn:pressed { background: #25272c; }
QToolButton#segbtn:disabled { background: #202125; border-color: #2c2e34; }
QFrame#listfoot { background: #1e2024; border: 1px solid #2f3138; border-top: none; border-bottom-left-radius: 6px; border-bottom-right-radius: 6px; }
QLabel#listsummary { color: #8d919b; font-size: 12px; }
QLabel#phelp { color: #9a9ea8; font-size: 12px; }
QPushButton:hover { background: #383b43; }
QPushButton:pressed { background: #25272c; }
QPushButton:disabled { color: #5d6068; border-color: #2f3138; }
QPushButton#tab { background: transparent; border: none; border-bottom: 2px solid transparent; border-radius: 0;
                  padding: 14px 13px 12px 13px; color: #9a9ea8; font-weight: 500; }
QPushButton#tab:hover { color: #ffffff; }
QPushButton#tab:checked { color: #ffffff; border-bottom: 2px solid #3b78f0; }
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox { background: #17181b; border: 1px solid #3a3c44; border-radius: 5px; padding: 4px 8px; }
QComboBox { combobox-popup: 0; }
QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: center right; width: 26px; border: none; background: transparent; }
QComboBox::down-arrow { image: url(@DOWN@); width: 16px; height: 16px; }
QSpinBox, QDoubleSpinBox { padding-right: 22px; }
QSpinBox::up-button, QDoubleSpinBox::up-button { subcontrol-origin: border; subcontrol-position: top right; width: 20px; border: none; background: transparent; }
QSpinBox::down-button, QDoubleSpinBox::down-button { subcontrol-origin: border; subcontrol-position: bottom right; width: 20px; border: none; background: transparent; }
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow { image: url(@UP@); width: 14px; height: 14px; }
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow { image: url(@DOWN@); width: 14px; height: 14px; }
QSpinBox::up-button:hover, QSpinBox::down-button:hover, QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover { background: #33353b; }
QComboBox QAbstractItemView { background: #232428; border: 1px solid #3a3c44; border-radius: 6px; padding: 4px; outline: none;
                              selection-background-color: #2b4a85; selection-color: #ffffff; }
QComboBox QAbstractItemView::item { min-height: 26px; padding: 2px 8px; border-radius: 4px; }
QTreeWidget, QListWidget { background: #17181b; border: 1px solid #2f3138; border-radius: 6px; alternate-background-color: #1c1d21; outline: none; }
QListWidget::item, QTreeWidget::item { padding: 2px 4px; }
QHeaderView::section { background: #1b1c1f; color: #8d919b; border: none; border-bottom: 1px solid #2f3138; padding: 4px 6px; font-weight: 600; font-size: 11px; }
QListWidget::item:selected, QTreeWidget::item:selected { background: #2b4a85; color: #ffffff; }
QSlider::groove:horizontal { height: 3px; background: #3a3c44; border-radius: 1px; }
QSlider::sub-page:horizontal { background: #3b78f0; border-radius: 1px; }
QSlider::handle:horizontal { width: 12px; height: 12px; margin: -5px 0; border-radius: 6px; background: #d7d9de; }
QProgressBar { background: #17181b; border: 1px solid #3a3c44; border-radius: 4px; text-align: center; height: 14px; }
QProgressBar::chunk { background: #3b78f0; border-radius: 3px; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: #3a3c44; border-radius: 5px; min-height: 24px; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 0; }
QScrollBar::handle:horizontal { background: #3a3c44; border-radius: 5px; min-width: 24px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QSplitter::handle { background: #0e0e10; }
QToolButton[proto="ic"] { background: transparent; border: none; border-bottom: 2px solid transparent; border-radius: 6px; padding: 6px 6px 4px 6px; }
QToolButton[proto="ic"]:hover { background: #33353b; }
QToolButton[proto="ic"]:checked { background: rgba(255,255,255,18); border-bottom: 2px solid #3b78f0; border-bottom-left-radius: 0; border-bottom-right-radius: 0; }
QTabWidget::pane { border: none; }
QTabBar::tab { background: #232428; color: #8d919b; border: 1px solid #2f3138; border-bottom: none; padding: 6px 16px; margin-right: 2px; border-top-left-radius: 6px; border-top-right-radius: 6px; }
QTabBar::tab:selected { background: #2b4a85; color: #ffffff; }
QTabBar::tab:hover:!selected { background: #2e3036; }
QToolButton#speedpill { background: #2a2c31; border: 1px solid #3a3c44; border-radius: 10px; padding: 2px 10px; color: #8d919b; font-size: 12px; font-weight: 700; }
QToolButton#speedpill[slow="true"] { background: #3a2d10; border-color: #f0a020; color: #f0a020; }
QToolButton#speedpill[popupMode="2"] { padding-right: 20px; }
QToolButton#speedpill::menu-indicator { subcontrol-origin: padding; subcontrol-position: center right; right: 7px; width: 8px; height: 8px; }
QToolButton#skip { background: #2a2c31; border: 1px solid #3a3c44; border-radius: 6px; padding: 3px 4px 3px 6px; color: #d7d9de; font-size: 12px; }
QToolButton#skip:hover { background: #383b43; }
QToolButton#skip { padding: 3px 16px 3px 8px; }
QToolButton#skip::menu-button { border: none; background: transparent; width: 16px; subcontrol-origin: padding; subcontrol-position: center right; }
QToolButton#skip::menu-arrow { width: 8px; height: 8px; }
QToolButton#skip:pressed { background: #25272c; }
QPushButton#round { background: #3b78f0; border: none; border-radius: 18px; padding: 0; }
QPushButton#round:hover { background: #5a8ff5; }
QPushButton#round:disabled { background: #34363d; }
QFrame#strip { background: #202125; border-top: 1px solid #0e0e10; border-bottom: 1px solid #0e0e10; }
QFrame#vsep { background: #3a3c44; max-width: 1px; min-width: 1px; }
QLabel#mono { font-family: Menlo; font-size: 12px; color: #8fb4ff; }
QCheckBox { spacing: 8px; }
QCheckBox::indicator { width: 16px; height: 16px; border: 1px solid #4a4d57; border-radius: 4px; background: #17181b; }
QCheckBox::indicator:hover { border-color: #3b78f0; }
QCheckBox::indicator:checked { background: #3b78f0; border-color: #3b78f0; image: url(@CHECK@); }
QToolButton[nudge="true"] { background: #2a2c31; border: 1px solid #3a3c44; border-radius: 3px; color: #d7d9de; padding: 0; font-size: 12px; font-weight: 700; }
QToolButton[nudge="true"]:hover { background: #383b43; border-color: #3b78f0; }
QToolButton[nudge="true"]:pressed { background: #2b4a85; }
QRadioButton { spacing: 8px; }
QRadioButton::indicator { width: 16px; height: 16px; border: 1px solid #5a5e69; border-radius: 9px; background: #17181b; }
QRadioButton::indicator:hover { border-color: #3b78f0; }
QRadioButton::indicator:checked { border-color: #3b78f0; background: qradialgradient(cx:.5, cy:.5, radius:.5, fx:.5, fy:.5,
    stop:0 #ffffff, stop:0.42 #ffffff, stop:0.5 #3b78f0, stop:1 #3b78f0); }
QRadioButton::indicator:disabled { border-color: #34363d; background: #1b1c1f; }
QRadioButton:disabled { color: #6b6f7a; }
QLabel#muted { color: #8d919b; }
QLabel#sect { color: #8d919b; font-size: 11px; font-weight: 700; }
"""


def _check_icon() -> str:
    """Marca de verificación blanca para las casillas (se dibuja una vez y se guarda en el directorio temporal)."""
    from PySide6.QtGui import QPainter, QPen, QPixmap
    path = Path(tempfile.gettempdir()) / "strumming_check.png"
    if not path.exists():
        pm = QPixmap(16, 16); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("white"), 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolyline([QPoint(4, 8), QPoint(7, 11), QPoint(12, 5)]); p.end()
        pm.save(str(path))
    return path.as_posix()


def _chevron(up: bool) -> str:
    """Flecha pequeña (⌃ / ⌄) para desplegables y casillas numéricas; se dibuja una vez en el directorio temporal."""
    from PySide6.QtGui import QPainter, QPen, QPixmap
    path = Path(tempfile.gettempdir()) / f"strumming_chevron_{'up' if up else 'down'}.png"
    if not path.exists():
        pm = QPixmap(16, 16); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#9a9ea8"), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        y0, y1 = (10, 6) if up else (6, 10)
        p.drawPolyline([QPoint(4, y0), QPoint(8, y1), QPoint(12, y0)]); p.end()
        pm.save(str(path))
    return path.as_posix()


def stylesheet() -> str:
    return APP_QSS.replace("@CHECK@", _check_icon()).replace("@UP@", _chevron(True)).replace("@DOWN@", _chevron(False))
