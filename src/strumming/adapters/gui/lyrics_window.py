"""«Ventana de la letra» (ver CONTEXT.md): el panel «Letra» en una ventana aparte, para tenerlo delante desde cualquier modo.

No tiene ventana madre a propósito: es una ventana como otra cualquiera y puede quedar detrás de la principal (la cierra esta al cerrarse).
Las teclas de la principal (reproducir, saltar…) no llegan aquí."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QVBoxLayout, QWidget

from .letra_panel import LetraPanel
from .theme import stylesheet


class LyricsWindow(QWidget):
    def __init__(self, panel: LetraPanel, settings):
        super().__init__(None, Qt.Window)
        self.panel, self.settings = panel, settings
        self.setObjectName("lyricsWindow")
        self.setStyleSheet(stylesheet())
        self.setAttribute(Qt.WA_StyledBackground)
        self.resize(460, 640)
        self._placed = False
        lay = QVBoxLayout(self); lay.setContentsMargins(12, 12, 12, 12); lay.addWidget(panel)

    def bring_up(self) -> None:
        """La abre o, si ya estaba abierta (quizá detrás de otra), la trae al frente."""
        if not self._placed:
            self._placed = True
            geometry = self.settings.value("letra/window")
            if geometry is not None:
                self.restoreGeometry(geometry)
        if self.isMinimized():
            self.showNormal()
        self.show(); self.raise_(); self.activateWindow()

    def hideEvent(self, e):
        if self._placed and not self.isMinimized():
            self.settings.setValue("letra/window", self.saveGeometry())
        super().hideEvent(e)
