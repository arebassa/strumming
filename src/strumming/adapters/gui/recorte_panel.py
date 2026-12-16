"""Herramientas del modo «Recortar», en la fila del zoom bajo la línea de tiempo: a la izquierda dividir y eliminar/restaurar el segmento elegido; a la
derecha cuánto durará el resultado y el icono de exportar (crear el vídeo recortado). Sin textos explicativos: los nombres salen al pasar el ratón.

Es una vista: no conoce el vídeo ni los segmentos; la ventana (`recorte.py`) le da el estado con `show_state(...)` y recibe sus señales. El panel es el grupo
de la izquierda y `result` el de la derecha (`ZoomRow.attach_cuts` los coloca); mostrar u ocultar el panel muestra u oculta los dos.
Unir segmentos y quitar todos los cortes no tienen botón: están en el clic derecho de la franja, en Supr y en el menú Edición."""
from __future__ import annotations

from PySide6.QtCore import QSize, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from .widgets import icon_button

REMOVE, RESTORE = "Eliminar segmento", "Restaurar segmento"
APPLY_TIP = "Exportar el vídeo recortado: crea un vídeo nuevo con lo que queda; el original no se toca"


def _small(b):
    b.setIconSize(QSize(20, 20)); b.setFixedSize(28, 28)
    return b


class RecortePanel(QWidget):
    EXPOSED = ("btn_split", "btn_remove", "btn_apply", "btn_cancel", "lbl_summary")
    splitRequested = Signal()
    toggleRequested = Signal()           # eliminar el segmento elegido, o restaurarlo si ya está eliminado
    applyRequested = Signal()
    cancelRequested = Signal()

    def __init__(self):
        super().__init__()
        self.btn_split = _small(icon_button("scissors", "Dividir en el cursor (Ctrl+B)"))
        self.btn_remove = _small(icon_button("trash", REMOVE + " (Supr)"))
        lay = QHBoxLayout(self); lay.setContentsMargins(0, 0, 8, 0); lay.setSpacing(2)
        lay.addWidget(self.btn_split); lay.addWidget(self.btn_remove)
        self.result = QWidget()
        self.lbl_summary = QLabel(""); self.lbl_summary.setObjectName("muted")
        self.btn_apply = _small(icon_button("export", APPLY_TIP))
        self.btn_cancel = QPushButton("Cancelar"); self.btn_cancel.setVisible(False)
        rl = QHBoxLayout(self.result); rl.setContentsMargins(8, 0, 0, 0); rl.setSpacing(6)
        rl.addWidget(self.lbl_summary); rl.addWidget(self.btn_apply); rl.addWidget(self.btn_cancel)
        for sig, b in ((self.splitRequested, self.btn_split), (self.toggleRequested, self.btn_remove), (self.applyRequested, self.btn_apply),
                       (self.cancelRequested, self.btn_cancel)):
            b.clicked.connect(lambda _=False, sig=sig: sig.emit())
        self.setVisible(False); self.result.setVisible(False)

    def setVisible(self, on: bool) -> None:
        super().setVisible(on)
        if hasattr(self, "result"):
            self.result.setVisible(on)

    def exposed(self) -> dict:
        return {n: getattr(self, n) for n in self.EXPOSED}

    def show_state(self, *, summary: str, can_split: bool, can_toggle: bool, removed: bool, can_apply: bool, generating: bool) -> None:
        self.lbl_summary.setText(summary)
        self.btn_split.setEnabled(can_split and not generating)
        tip = (RESTORE if removed else REMOVE) + " (Supr)"
        self.btn_remove.setToolTip(tip); self.btn_remove.setAccessibleName(RESTORE if removed else REMOVE)
        self.btn_remove.setEnabled(can_toggle and not generating)
        self.btn_apply.setVisible(can_apply and not generating)          # el icono de exportar solo aparece cuando hay algo eliminado
        self.btn_cancel.setVisible(generating)
