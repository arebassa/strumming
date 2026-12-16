"""Barra de herramientas del modo «Recortar», encima de la línea de tiempo: dividir, eliminar o restaurar el segmento elegido, cuánto durará el
resultado y «Crear vídeo». Sin textos explicativos: los nombres salen al pasar el ratón.

Es una vista: no conoce el vídeo ni los segmentos; la ventana (`recorte.py`) le da el estado con `show_state(...)` y recibe sus señales.
Unir segmentos y quitar todos los cortes no tienen botón: están en el clic derecho de la franja, en Supr y en el menú Edición."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton

from .widgets import icon_button

REMOVE, RESTORE = "Eliminar segmento", "Restaurar segmento"


class RecortePanel(QFrame):
    EXPOSED = ("btn_split", "btn_remove", "btn_apply", "btn_cancel", "lbl_summary")
    splitRequested = Signal()
    toggleRequested = Signal()           # eliminar el segmento elegido, o restaurarlo si ya está eliminado
    applyRequested = Signal()
    cancelRequested = Signal()

    def __init__(self):
        super().__init__()
        self.btn_split = icon_button("scissors", "Dividir en el cursor (Ctrl+B)")
        self.btn_remove = icon_button("trash", REMOVE + " (Supr)")
        self.lbl_summary = QLabel(""); self.lbl_summary.setObjectName("muted")
        self.btn_apply = QPushButton("Crear vídeo"); self.btn_apply.setDefault(True)
        self.btn_cancel = QPushButton("Cancelar"); self.btn_cancel.setVisible(False)
        for sig, b in ((self.splitRequested, self.btn_split), (self.toggleRequested, self.btn_remove), (self.applyRequested, self.btn_apply),
                       (self.cancelRequested, self.btn_cancel)):
            b.clicked.connect(lambda _=False, sig=sig: sig.emit())
        lay = QHBoxLayout(self); lay.setContentsMargins(10, 4, 10, 4); lay.setSpacing(6)
        lay.addWidget(self.btn_split); lay.addWidget(self.btn_remove); lay.addStretch(1)
        lay.addWidget(self.lbl_summary); lay.addWidget(self.btn_apply); lay.addWidget(self.btn_cancel)

    def exposed(self) -> dict:
        return {n: getattr(self, n) for n in self.EXPOSED}

    def show_state(self, *, summary: str, can_split: bool, can_toggle: bool, removed: bool, can_apply: bool, generating: bool) -> None:
        self.lbl_summary.setText(summary)
        self.btn_split.setEnabled(can_split and not generating)
        tip = (RESTORE if removed else REMOVE) + " (Supr)"
        self.btn_remove.setToolTip(tip); self.btn_remove.setAccessibleName(RESTORE if removed else REMOVE)
        self.btn_remove.setEnabled(can_toggle and not generating)
        self.btn_apply.setVisible(can_apply and not generating)          # «Crear vídeo» solo aparece cuando hay algo eliminado
        self.btn_cancel.setVisible(generating)
