"""Piezas pequeñas de interfaz que comparten los paneles y la ventana."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel, QLayout, QPushButton, QSizePolicy, QToolButton, QVBoxLayout)

from . import icons
from .theme import _ICON_CSS


def icon_button(icon: str, tip: str, checkable: bool = False) -> QToolButton:
    """Botón compacto de solo icono, con la explicación en el tooltip (y como nombre accesible).

    `icon` es el nombre de un icono vectorial (icons.KINDS); si no lo es, se usa como texto (＋, 🗑…)."""
    b = QToolButton(); b.setCheckable(checkable)
    b.setToolTip(tip); b.setAccessibleName(tip.split(" (")[0]); b.setAutoRaise(False); b.setCursor(Qt.PointingHandCursor)
    b.setFocusPolicy(Qt.NoFocus)
    if icon in icons.KINDS:
        # los de dos estados: apagado gris, encendido blanco (más el resaltado suave del tema: fondo tenue y línea azul debajo)
        b.setIcon(icons.icon(icon, "#7d818b", 22, on_color="#ffffff") if checkable else icons.icon(icon))
        b.setIconSize(QSize(20, 20)); b.setProperty("proto", "ic")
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


_PILL = ("QPushButton{background:#2a2c31;border:1px solid #3a3c44;color:#e3e5ea;padding:6px 14px;%s}"
         "QPushButton:checked{background:#2b4a85;border-color:#3b78f0;color:white;}"
         "QPushButton:hover:!checked:enabled{background:#383b43;}"
         "QPushButton:disabled{background:#202125;border-color:#2c2e34;color:#6b6e76;}")


def chip(text: str, checked: bool = False, tip: str = "") -> QPushButton:
    """Etiqueta que se activa o desactiva: la forma de TODAS las opciones de sí/no (nunca casillas mezcladas con botones)."""
    b = QPushButton(text); b.setCheckable(True); b.setChecked(checked); b.setCursor(Qt.PointingHandCursor)
    b.setFocusPolicy(Qt.NoFocus); b.setStyleSheet(_PILL % "border-radius:14px;")
    if tip:
        b.setToolTip(tip)
    return b


def segmented(texts: list[str], compact: bool = False, stretch: bool = True) -> tuple[QButtonGroup, list[QPushButton], QHBoxLayout]:
    """Selector de una opción entre varias, con los botones pegados: la forma de TODAS las elecciones excluyentes.

    `compact`: botones más bajos y estrechos, para una fila de herramientas (la del zoom). `stretch`: que sobre espacio a la derecha del último
    botón (en un panel de opciones); sin él, el selector mide justo lo que sus botones."""
    group = QButtonGroup(); group.setExclusive(True)
    row = QHBoxLayout(); row.setSpacing(0)
    buttons = []
    pad = "padding:4px 10px;" if compact else ""
    for i, t in enumerate(texts):
        b = QPushButton(t); b.setCheckable(True); b.setCursor(Qt.PointingHandCursor); b.setFocusPolicy(Qt.NoFocus)
        left, right = i == 0, i == len(texts) - 1
        extra = ("border-top-left-radius:7px;border-bottom-left-radius:7px;" if left else "") + \
                ("border-top-right-radius:7px;border-bottom-right-radius:7px;" if right else "") + ("" if left else "border-left:none;")
        b.setStyleSheet(_PILL % (pad + "border-radius:0;" + extra))
        group.addButton(b, i); row.addWidget(b); buttons.append(b)
    buttons[0].setChecked(True)
    if stretch:
        row.addStretch(1)
    return group, buttons, row
