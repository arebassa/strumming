"""Ventana «Ajustes» (el engranaje de la barra superior): una sola ventana con las pestañas «Superposición» y «Clic».

Es una vista pura: recibe los dos diálogos ya construidos y los muestra como pestañas (sin su botón «Cerrar» propio, la ventana tiene el suyo).
No es la ventana de «Preferencias…» (⌘,), que guarda lo de toda la aplicación (la carpeta de proyectos)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QPushButton, QTabWidget, QVBoxLayout

TABS = ("superposicion", "clic")


class SettingsWindow(QDialog):
    def __init__(self, overlay: QDialog, click: QDialog, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Ajustes")
        self.tabs = QTabWidget(); self.tabs.setDocumentMode(True)
        for key, dlg, label in (("superposicion", overlay, "Superposición"), ("clic", click, "Clic")):
            dlg.setWindowFlags(Qt.Widget)                # un diálogo dentro de una pestaña deja de ser una ventana
            dlg.btn_close.hide()
            self.tabs.addTab(dlg, label)
        self.btn_close = QPushButton("Cerrar"); self.btn_close.setDefault(True); self.btn_close.clicked.connect(self.accept)
        foot = QHBoxLayout(); foot.setContentsMargins(16, 0, 16, 12); foot.addStretch(1); foot.addWidget(self.btn_close)
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 8, 0, 0); lay.setSpacing(4)
        lay.addWidget(self.tabs, 1); lay.addLayout(foot)

    def show_tab(self, key: str) -> None:
        self.tabs.setCurrentIndex(TABS.index(key) if key in TABS else 0)
