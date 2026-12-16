"""Panel «Recortar»: dividir el vídeo, eliminar o restaurar segmentos, quitar una división y aplicar los recortes.

Es una vista: no conoce el vídeo ni los segmentos; la ventana (`recorte.py`) le da el estado con `show(...)` y recibe sus señales."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout

from .panels import Panel
from .widgets import hbox


class RecortePanel(Panel):
    EXPOSED = ("btn_split", "btn_remove", "btn_restore", "btn_join", "btn_join_prev", "btn_join_next", "btn_apply", "btn_discard", "btn_cancel", "lbl_selection", "lbl_summary", "hint")
    splitRequested = Signal()
    removeRequested = Signal()
    restoreRequested = Signal()
    joinRequested = Signal()
    joinPrevRequested = Signal()
    joinNextRequested = Signal()
    applyRequested = Signal()
    discardRequested = Signal()
    cancelRequested = Signal()

    def __init__(self):
        super().__init__()
        self.btn_split = QPushButton("✂ Dividir aquí")
        self.btn_split.setToolTip("Divide el vídeo donde está el cursor de reproducción (Ctrl+B)")
        self.btn_remove = QPushButton("Eliminar segmento"); self.btn_remove.setToolTip("Marca el segmento elegido como eliminado (Supr)")
        self.btn_restore = QPushButton("Restaurar"); self.btn_restore.setToolTip("Recupera el segmento eliminado que has elegido")
        self.btn_join_prev = QPushButton("◀ Unir con el anterior"); self.btn_join_prev.setToolTip("Quita la división del inicio de este segmento y lo une con el anterior")
        self.btn_join_next = QPushButton("Unir con el siguiente ▶"); self.btn_join_next.setToolTip("Quita la división del final de este segmento y lo une con el siguiente")
        self.btn_join = QPushButton("Quitar división"); self.btn_join.setToolTip("Vuelve a unir los dos segmentos que separa la división elegida (Supr)")
        self.lbl_selection = QLabel(""); self.lbl_selection.setWordWrap(True)
        self.lbl_summary = QLabel(""); self.lbl_summary.setWordWrap(True)
        self.hint = QLabel(""); self.hint.setObjectName("hint"); self.hint.setWordWrap(True)
        self.btn_apply = QPushButton("Aplicar recortes"); self.btn_apply.setToolTip("Genera un vídeo nuevo con lo que queda; el original no se toca")
        self.btn_discard = QPushButton("Descartar recortes"); self.btn_discard.setToolTip("Vuelve al vídeo entero")
        self.btn_cancel = QPushButton("Cancelar"); self.btn_cancel.setVisible(False)
        for sig, b in ((self.splitRequested, self.btn_split), (self.removeRequested, self.btn_remove), (self.restoreRequested, self.btn_restore),
                       (self.joinRequested, self.btn_join), (self.joinPrevRequested, self.btn_join_prev), (self.joinNextRequested, self.btn_join_next), (self.applyRequested, self.btn_apply), (self.discardRequested, self.btn_discard),
                       (self.cancelRequested, self.btn_cancel)):
            b.clicked.connect(sig)
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(8)
        intro = QLabel("Divide el vídeo en el cursor y elimina los segmentos que sobran. Al aplicar se genera un vídeo nuevo; el original no se toca. "
                 "Para volver a unir dos segmentos, elige uno y pulsa «Unir con…», o pulsa la línea de división y «Quitar división».")
        intro.setObjectName("hint"); intro.setWordWrap(True)
        lay.addWidget(intro)
        lay.addLayout(hbox(self.btn_split))
        lay.addWidget(self.lbl_selection)
        lay.addLayout(hbox(self.btn_remove, self.btn_restore))
        lay.addLayout(hbox(self.btn_join_prev, self.btn_join_next))
        lay.addLayout(hbox(self.btn_join))
        lay.addWidget(self.hint)
        lay.addWidget(self.lbl_summary)
        lay.addLayout(hbox(self.btn_apply, self.btn_discard, self.btn_cancel))

    def show_state(self, *, selection: str, summary: str, hint: str, can_split: bool, can_remove: bool, can_restore: bool,
                   can_join: bool, can_apply: bool, can_discard: bool, generating: bool, join_reason: str = "",
                   can_join_prev: bool = False, can_join_next: bool = False) -> None:
        self.lbl_selection.setText(selection); self.lbl_summary.setText(summary); self.hint.setText(hint)
        self.btn_split.setEnabled(can_split and not generating)
        self.btn_remove.setEnabled(can_remove and not generating); self.btn_restore.setEnabled(can_restore and not generating)
        self.btn_join.setEnabled(can_join and not generating)
        self.btn_join_prev.setEnabled(can_join_prev and not generating); self.btn_join_next.setEnabled(can_join_next and not generating)
        self.btn_join.setToolTip(join_reason or "Vuelve a unir los dos segmentos que separa la división elegida (Supr)")
        self.btn_apply.setEnabled(can_apply and not generating); self.btn_discard.setEnabled(can_discard and not generating)
        self.btn_apply.setVisible(not generating); self.btn_discard.setVisible(not generating); self.btn_cancel.setVisible(generating)
