"""Ventana «Preferencias…» (Cmd+,): lo de toda la aplicación; por ahora, la carpeta donde se guardan los proyectos. (Los «Ajustes» del engranaje son otra ventana: superposición y clic.)"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtWidgets import QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout

from . import finder


class SettingsDialog(QDialog):
    """`get_root() -> carpeta actual`; `set_root(carpeta)` la guarda. No crea la carpeta: se crea con el primer proyecto."""

    def __init__(self, get_root: Callable[[], Path], set_root: Callable[[Path], object], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Preferencias")
        self._get, self._set = get_root, set_root
        head = QLabel("CARPETA DE PROYECTOS"); head.setObjectName("sect")
        self.edit = QLineEdit(); self.edit.setReadOnly(True)
        self.btn_change, self.btn_finder = QPushButton("Cambiar…"), QPushButton("Mostrar en Finder")
        note = QLabel("Cada canción tiene aquí su carpeta, con el vídeo y su análisis. Se crea con el primer proyecto."); note.setObjectName("muted")
        note.setWordWrap(True)
        close = QPushButton("Cerrar"); close.setDefault(True)
        row = QHBoxLayout(); row.addWidget(self.edit, 1); row.addWidget(self.btn_change); row.addWidget(self.btn_finder)
        bottom = QHBoxLayout(); bottom.addStretch(); bottom.addWidget(close)
        lay = QVBoxLayout(self); lay.setContentsMargins(20, 16, 20, 16); lay.setSpacing(8)
        lay.addWidget(head); lay.addLayout(row); lay.addWidget(note); lay.addSpacing(8); lay.addLayout(bottom)
        self.btn_change.clicked.connect(self.change); self.btn_finder.clicked.connect(self.show_in_finder); close.clicked.connect(self.accept)
        self.setMinimumWidth(560)
        self.refresh()

    def refresh(self) -> None:
        root = self._get()
        self.edit.setText(finder.pretty(root)); self.edit.setToolTip(str(root))
        self.btn_finder.setEnabled(root.is_dir())
        self.btn_finder.setToolTip("" if root.is_dir() else "La carpeta aún no existe: se crea con el primer proyecto.")

    def change(self) -> None:
        start = self._get()
        while not start.is_dir() and start != start.parent:
            start = start.parent
        path = QFileDialog.getExistingDirectory(self, "Carpeta de proyectos", str(start))
        if path:
            self._set(Path(path))
            self.refresh()

    def show_in_finder(self) -> None:
        finder.show_folder(self._get())
