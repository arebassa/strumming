"""Página «Tonalidad» de «Ajustes»: la tónica y el modo de la canción abierta.

Vista pura: enseña la tonalidad que se le da y avisa de la que elige la persona (`keyChosen`); no toca la canción."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QGridLayout, QLabel, QWidget

from ...domain.tonality import MODE_NAMES, MODES, TONICS, Key

NO_TONIC = "—"


class KeyPage(QWidget):
    keyChosen = Signal(object)            # la tonalidad que eligió la persona (`Key`), o None si la quitó

    def __init__(self, parent=None):
        super().__init__(parent)
        self.cmb_tonic = QComboBox(); self.cmb_tonic.addItem(NO_TONIC, None)
        for tonic in TONICS:
            self.cmb_tonic.addItem(tonic, tonic)
        self.cmb_mode = QComboBox()
        for mode in MODES:
            self.cmb_mode.addItem(MODE_NAMES[mode], mode)
        self.lbl_state = QLabel(); self.lbl_state.setObjectName("hint"); self.lbl_state.setWordWrap(True)
        self.lbl_clear = QLabel('<a href="clear" style="color:#7fb0ff">Quitar la tonalidad</a>')       # un enlace, no un botón con borde; el color va en línea porque la paleta no llega bajo la hoja de estilos
        self.lbl_clear.setTextFormat(Qt.RichText); self.lbl_clear.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet("QComboBox:disabled { color: #6b6f7a; }")                 # el tema no atenúa un desplegable desactivado y aquí el modo lo está a menudo

        form = QGridLayout(self); form.setContentsMargins(0, 0, 0, 0); form.setHorizontalSpacing(14); form.setVerticalSpacing(10)
        form.setColumnMinimumWidth(0, 170)
        title = QLabel("TONALIDAD DE LA CANCIÓN"); title.setObjectName("sectionTitle"); title.setIndent(0); title.setContentsMargins(0, 12, 0, 0)
        form.addWidget(title, 0, 0, 1, 2)
        form.addWidget(QLabel("Tónica"), 1, 0); form.addWidget(self.cmb_tonic, 1, 1, Qt.AlignLeft)
        form.addWidget(QLabel("Modo"), 2, 0); form.addWidget(self.cmb_mode, 2, 1, Qt.AlignLeft)
        form.addWidget(self.lbl_state, 3, 0, 1, 2)
        form.addWidget(self.lbl_clear, 4, 0, 1, 2)
        form.setRowStretch(5, 1)

        self.cmb_tonic.currentIndexChanged.connect(self._chosen)
        self.cmb_mode.currentIndexChanged.connect(self._chosen)
        self.lbl_clear.linkActivated.connect(lambda _href: self.keyChosen.emit(None))
        self.set_state(False, None)

    def set_state(self, has_song: bool, key: Optional[Key]) -> None:
        """Lo que enseña la página: la tonalidad `key` de la canción abierta (`has_song` = hay una canción abierta)."""
        for combo in (self.cmb_tonic, self.cmb_mode):
            combo.blockSignals(True)
        self.cmb_tonic.setCurrentIndex(self.cmb_tonic.findData(key.tonic) if key is not None else 0)
        self.cmb_mode.setCurrentIndex(self.cmb_mode.findData(key.mode) if key is not None else 0)
        for combo in (self.cmb_tonic, self.cmb_mode):
            combo.blockSignals(False)
        self.cmb_tonic.setEnabled(has_song)
        self.cmb_mode.setEnabled(has_song and key is not None)                 # el modo es de una tónica: sin ella no hay nada que cambiar
        self.lbl_clear.setVisible(has_song and key is not None)
        if not has_song:
            self.lbl_state.setText("Abre un vídeo para elegir la tonalidad de su canción.")
        elif key is None:
            self.lbl_state.setText("Sin tonalidad no hay grados: el cuadro de acordes no los puede escribir. Elige una tónica.")
        else:
            self.lbl_state.setText(f"Los grados de los acordes se cuentan respecto a {key.label()}.")

    def _chosen(self, _index: int) -> None:
        tonic = self.cmb_tonic.currentData()
        self.keyChosen.emit(None if tonic is None else Key(tonic, self.cmb_mode.currentData()))
