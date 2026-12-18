"""Herramientas de los bucles en la Práctica, en la fila del zoom bajo la línea de tiempo, junto al zoom: «Marcar bucle» (dos clics: el primero marca
el inicio y el segundo el final y guarda el bucle como una sección) y la papelera (borra el bucle elegido, o descarta un inicio marcado a medias).
Sin textos explicativos: los nombres salen al pasar el ratón.

Es una vista: no conoce las secciones ni el reproductor; la ventana (`sections.py`) le da el estado con `show_state(...)` y recibe sus señales.
El panel es el grupo de iconos (`ZoomRow.attach_loops` lo coloca); solo se ve en la Práctica."""
from __future__ import annotations

from PySide6.QtCore import QSize, Signal
from PySide6.QtWidgets import QHBoxLayout, QWidget

from . import icons
from .widgets import icon_button

MARK_START_TIP = "Marcar el inicio del bucle, en el compás más cercano (B)"
MARK_END_TIP = "Marcar el final del bucle y guardarlo como sección (B)"
WAITING_COLOR = "#f0a020"                 # el ámbar del bucle: el botón espera el segundo clic


def _small(b):
    b.setIconSize(QSize(20, 20)); b.setFixedSize(28, 28)
    return b


class BuclePanel(QWidget):
    EXPOSED = ("btn_mark", "btn_delete")
    markRequested = Signal()             # «Marcar bucle»: el primer clic marca el inicio y el segundo, el final
    deleteRequested = Signal()           # la papelera

    def __init__(self):
        super().__init__()
        self.btn_mark = _small(icon_button("loop_in", MARK_START_TIP))
        self.btn_delete = _small(icon_button("trash", "Borrar el bucle elegido"))
        self.btn_mark.setEnabled(False); self.btn_delete.setEnabled(False)          # hasta que la ventana diga lo contrario (sin vídeo no hay nada que marcar)
        lay = QHBoxLayout(self); lay.setContentsMargins(10, 0, 10, 0); lay.setSpacing(2)
        lay.addWidget(self.btn_mark); lay.addWidget(self.btn_delete)
        self.btn_mark.clicked.connect(lambda _=False: self.markRequested.emit())
        self.btn_delete.clicked.connect(lambda _=False: self.deleteRequested.emit())
        self.setVisible(False)

    def exposed(self) -> dict:
        return {n: getattr(self, n) for n in self.EXPOSED}

    def show_state(self, *, pending: bool, can_mark: bool, why: str, can_delete: bool, delete_tip: str) -> None:
        """`pending`: ya hay un inicio marcado (el siguiente clic marca el final). `why`: por qué no se puede marcar, si no se puede."""
        tip = (MARK_END_TIP if pending else MARK_START_TIP) if can_mark else why
        self.btn_mark.setEnabled(can_mark)
        self.btn_mark.setToolTip(tip); self.btn_mark.setAccessibleName("Marcar el final del bucle" if pending else "Marcar el inicio del bucle")
        self.btn_mark.setIcon(icons.icon("loop_out", WAITING_COLOR) if pending else icons.icon("loop_in"))
        self.btn_delete.setEnabled(can_delete)
        self.btn_delete.setToolTip(delete_tip); self.btn_delete.setAccessibleName(delete_tip.split(" (")[0])
