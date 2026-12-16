"""Diálogo «Exportar paquete»: un `.zip` con el análisis y las versiones anteriores; el vídeo solo si se marca."""
from __future__ import annotations

from typing import Callable

from PySide6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from . import finder


class PackageExportDialog(QDialog):
    """`size(incluir_vídeo) -> bytes` (antes de comprimir)."""

    def __init__(self, name: str, size: Callable[[bool], int], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Exportar paquete")
        self._size = size
        t = QLabel(f"<b>Paquete de «{name}»</b>")
        q = QLabel("Un archivo .zip con el análisis (acordes, secciones, letra) y sus versiones anteriores, para guardarlo o llevarlo a otro Mac.")
        q.setWordWrap(True); q.setObjectName("muted")
        self.chk_video = QCheckBox("Incluir el vídeo")
        self.lbl_size = QLabel(); self.lbl_size.setObjectName("muted")
        self.btn_cancel, self.btn_save = QPushButton("Cancelar"), QPushButton("Guardar…")
        self.btn_save.setDefault(True)
        bottom = QHBoxLayout(); bottom.addStretch(); bottom.addWidget(self.btn_cancel); bottom.addWidget(self.btn_save)
        lay = QVBoxLayout(self); lay.setContentsMargins(20, 16, 20, 16); lay.setSpacing(8)
        for w in (t, q, self.chk_video, self.lbl_size):
            lay.addWidget(w)
        lay.addSpacing(8); lay.addLayout(bottom)
        self.chk_video.toggled.connect(self._refresh)
        self.btn_cancel.clicked.connect(self.reject); self.btn_save.clicked.connect(self.accept)
        self.setMinimumWidth(460)
        self._refresh()

    @property
    def include_video(self) -> bool:
        return self.chk_video.isChecked()

    def _refresh(self) -> None:
        self.lbl_size.setText(f"Tamaño: hasta {finder.size_text(self._size(self.include_video))} (el .zip pesará algo menos)")
