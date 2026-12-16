"""Panel «Recortar»: dividir el vídeo, eliminar o restaurar el segmento elegido y aplicar los recortes.

Es una vista: no conoce el vídeo ni los segmentos; la ventana (`recorte.py`) le da el estado con `show_state(...)` y recibe sus señales.
Unir segmentos no tiene botón: se hace con el clic derecho sobre la franja o con Supr sobre una división."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout

from .panels import Panel
from .widgets import hbox

REMOVE, RESTORE = "Eliminar segmento", "Restaurar segmento"


class RecortePanel(Panel):
    EXPOSED = ("btn_split", "btn_remove", "btn_apply", "btn_discard", "btn_cancel", "lbl_selection", "lbl_summary", "hint")
    splitRequested = Signal()
    toggleRequested = Signal()           # eliminar el segmento elegido, o restaurarlo si ya está eliminado
    applyRequested = Signal()
    discardRequested = Signal()
    cancelRequested = Signal()

    def __init__(self):
        super().__init__()
        self.btn_split = QPushButton("✂ Dividir aquí")
        self.btn_split.setToolTip("Divide el vídeo donde está el cursor de reproducción (Ctrl+B)")
        self.btn_remove = QPushButton(REMOVE); self.btn_remove.setToolTip("Elimina el segmento elegido; se puede restaurar (Supr)")
        self.lbl_selection = QLabel(""); self.lbl_selection.setWordWrap(True)
        self.lbl_summary = QLabel(""); self.lbl_summary.setWordWrap(True)
        self.hint = QLabel(""); self.hint.setObjectName("hint"); self.hint.setWordWrap(True)
        self.btn_apply = QPushButton("Crear vídeo recortado"); self.btn_apply.setToolTip("Genera un vídeo nuevo con lo que queda (sin los segmentos eliminados); el original no se toca")
        self.btn_discard = QPushButton("Volver al vídeo entero"); self.btn_discard.setToolTip("Deshace todos los cortes (divisiones y segmentos eliminados) sin generar nada")
        self.btn_cancel = QPushButton("Cancelar"); self.btn_cancel.setVisible(False)
        for sig, b in ((self.splitRequested, self.btn_split), (self.toggleRequested, self.btn_remove), (self.applyRequested, self.btn_apply),
                       (self.discardRequested, self.btn_discard), (self.cancelRequested, self.btn_cancel)):
            b.clicked.connect(sig)
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(8)
        intro = QLabel("Divide el vídeo en el cursor y elimina lo que sobra. Clic derecho sobre un segmento o una división de la franja azul: más opciones (unir…).")
        intro.setObjectName("hint"); intro.setWordWrap(True)
        lay.addWidget(intro)
        lay.addLayout(hbox(self.btn_split, self.btn_remove, stretch=None))
        lay.addWidget(self.lbl_selection)
        lay.addWidget(self.lbl_summary)
        lay.addLayout(hbox(self.btn_apply, self.btn_discard, self.btn_cancel))
        lay.addWidget(self.hint)

    def show_state(self, *, selection: str, summary: str, hint: str, can_split: bool, can_toggle: bool, removed: bool,
                   can_apply: bool, can_discard: bool, generating: bool) -> None:
        self.lbl_selection.setText(selection); self.lbl_summary.setText(summary); self.hint.setText(hint)
        self.btn_split.setEnabled(can_split and not generating)
        self.btn_remove.setText(RESTORE if removed else REMOVE)
        self.btn_remove.setToolTip("Recupera el segmento eliminado" if removed else "Elimina el segmento elegido; se puede restaurar (Supr)")
        self.btn_remove.setEnabled(can_toggle and not generating)
        self.btn_apply.setEnabled(can_apply and not generating); self.btn_discard.setEnabled(can_discard and not generating)
        self.btn_apply.setVisible(not generating); self.btn_discard.setVisible(not generating); self.btn_cancel.setVisible(generating)
