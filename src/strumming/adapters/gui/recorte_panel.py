"""Herramientas del modo «Recortar», en la fila del zoom bajo la línea de tiempo, junto al zoom: dividir, eliminar/restaurar el segmento elegido, guardarlo como
vídeo aparte y exportar (crear el vídeo recortado; mientras se crea, el progreso y «Cancelar» salen sobre el vídeo). Cuánto durará el resultado (`lbl_summary`) y el aviso de bloqueo (`lbl_lock`) los coloca la ventana en el pie. Sin textos explicativos: los nombres salen al pasar el ratón.

Es una vista: no conoce el vídeo ni los segmentos; la ventana (`recorte.py`) le da el estado con `show_state(...)` y recibe sus señales. El panel es el grupo
de iconos (`ZoomRow.attach_cuts` lo coloca); mostrar u ocultar el panel muestra u oculta también la duración.
Unir segmentos y quitar todos los cortes no tienen botón: están en el clic derecho de la franja, en Supr y en el menú Edición."""
from __future__ import annotations

from PySide6.QtCore import QSize, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from .widgets import icon_button

REMOVE, RESTORE = "Eliminar segmento", "Restaurar segmento"
APPLY_TIP = "Exportar el vídeo recortado: eliges cómo se llama y dónde se guarda; el original no se toca"
SAVE_TIP = "Guardar el segmento elegido como vídeo (eliges cómo se llama y dónde se guarda; los cortes no cambian)"


def _small(b):
    b.setIconSize(QSize(20, 20)); b.setFixedSize(28, 28)
    return b


class RecortePanel(QWidget):
    EXPOSED = ("btn_split", "btn_remove", "btn_save_segment", "btn_apply", "lbl_summary")
    splitRequested = Signal()
    toggleRequested = Signal()           # eliminar el segmento elegido, o restaurarlo si ya está eliminado
    saveRequested = Signal()             # guardar el segmento elegido como vídeo aparte
    applyRequested = Signal()

    def __init__(self):
        super().__init__()
        self.btn_split = _small(icon_button("scissors", "Dividir en el cursor (Ctrl+B)"))
        self.btn_remove = _small(icon_button("trash", REMOVE + " (Supr)"))
        self.btn_save_segment = _small(icon_button("save", SAVE_TIP))
        self.lbl_summary = QLabel(""); self.lbl_summary.setObjectName("muted")
        self.lbl_lock = QLabel(""); self.lbl_lock.setStyleSheet("color: #e0b341;")          # aviso del pie: por qué el resto de la app está bloqueado
        self.btn_apply = _small(icon_button("export", APPLY_TIP))
        lay = QHBoxLayout(self); lay.setContentsMargins(10, 0, 10, 0); lay.setSpacing(2)
        lay.addWidget(self.btn_split); lay.addWidget(self.btn_remove); lay.addWidget(self.btn_save_segment); lay.addSpacing(8); lay.addWidget(self.btn_apply)
        for sig, b in ((self.splitRequested, self.btn_split), (self.toggleRequested, self.btn_remove), (self.saveRequested, self.btn_save_segment),
                       (self.applyRequested, self.btn_apply)):
            b.clicked.connect(lambda _=False, sig=sig: sig.emit())
        self.setVisible(False); self.lbl_summary.setVisible(False); self.lbl_lock.setVisible(False)

    def setVisible(self, on: bool) -> None:
        super().setVisible(on)
        if hasattr(self, "lbl_summary"):
            self.lbl_summary.setVisible(on); self.lbl_lock.setVisible(on and bool(self.lbl_lock.text()))

    def exposed(self) -> dict:
        return {n: getattr(self, n) for n in self.EXPOSED}

    def show_state(self, *, summary: str, lock: str, can_split: bool, can_toggle: bool, removed: bool, can_save: bool, can_apply: bool,
                   generating: bool) -> None:
        self.lbl_summary.setText(summary); self.lbl_lock.setText(lock); self.lbl_lock.setVisible(self.isVisibleTo(self.window()) and bool(lock))
        self.btn_split.setEnabled(can_split and not generating)
        tip = (RESTORE if removed else REMOVE) + " (Supr)"
        self.btn_remove.setToolTip(tip); self.btn_remove.setAccessibleName(RESTORE if removed else REMOVE)
        self.btn_remove.setEnabled(can_toggle and not generating)
        self.btn_save_segment.setEnabled(can_save and not generating)
        self.btn_apply.setVisible(can_apply and not generating)          # el icono de exportar solo aparece cuando hay algo eliminado
