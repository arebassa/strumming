"""Piezas pequeñas de interfaz que comparten los paneles y la ventana."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLayout, QSizePolicy, QToolButton, QVBoxLayout

from . import icons
from .theme import _ICON_CSS


def icon_button(icon: str, tip: str, checkable: bool = False) -> QToolButton:
    """Botón compacto de solo icono, con la explicación en el tooltip (y como nombre accesible).

    `icon` es el nombre de un icono vectorial (icons.KINDS); si no lo es, se usa como texto (＋, 🗑…)."""
    b = QToolButton(); b.setCheckable(checkable)
    b.setToolTip(tip); b.setAccessibleName(tip.split(" (")[0]); b.setAutoRaise(False); b.setCursor(Qt.PointingHandCursor)
    b.setFocusPolicy(Qt.NoFocus)
    if icon in icons.KINDS:
        b.setIcon(icons.icon(icon)); b.setIconSize(QSize(20, 20)); b.setProperty("proto", "ic")
    else:
        b.setText(icon); b.setStyleSheet(_ICON_CSS)
    return b


def tool_button(kind: str, tip: str, obj: str = "pico", checkable: bool = False, color=None) -> QToolButton:
    """Botón de herramienta con icono vectorial (los de «Marcar cambios» y los de la lista de tramos)."""
    t = QToolButton(); t.setObjectName(obj); t.setIcon(icons.icon(kind, color or icons.FG)); t.setIconSize(QSize(20, 20))
    t.setToolTip(tip); t.setAccessibleName(tip.split(" (")[0]); t.setCheckable(checkable)
    t.setCursor(Qt.PointingHandCursor); t.setFocusPolicy(Qt.NoFocus)
    return t


def section(title: str, content) -> QFrame:
    """Sección del panel de opciones: título en mayúsculas y contenido (un widget o un layout)."""
    f = QFrame(); f.setObjectName("section")
    v = QVBoxLayout(f); v.setContentsMargins(12, 8, 12, 10); v.setSpacing(6)
    if title:
        h = QLabel(title.upper()); h.setObjectName("sectionTitle"); v.addWidget(h)
    v.addLayout(content) if isinstance(content, QLayout) else v.addWidget(content)
    return f


def hbox(*widgets, stretch=None) -> QHBoxLayout:
    l = QHBoxLayout(); l.setSpacing(6)
    for i, w in enumerate(widgets):
        l.addWidget(w, 1 if stretch == i else 0)
    return l


def shrinkable(*ws, minw: int = 40) -> None:
    """Los controles de una fila comparten el ancho del panel en vez de imponer el de su texto."""
    for w in ws:
        w.setMinimumWidth(minw); w.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
