"""Página «Tonalidad» de «Ajustes»: la tonalidad de la canción abierta, la que propone la app y la que fija la persona.

Vista pura: enseña lo que se le da y avisa de lo que elige la persona (`keyChosen`); no toca la canción."""
from __future__ import annotations

from html import escape
from typing import Optional, Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QGridLayout, QLabel, QWidget

from ...domain.key_proposal import Proposal
from ...domain.tonality import MODE_NAMES, MODES, TONICS, Key

NO_TONIC = "—"
NO_GRADE = "—"              # el grado de un acorde que no lo tiene (sin tonalidad, o un nombre que no se lee)
CHORD_COLUMNS = 4           # los acordes y sus grados van en una tabla de tantas parejas por fila, para que un grado raro salte a la vista
LINK = "#7fb0ff"            # el color va en línea: la paleta no llega a un enlace bajo la hoja de estilos de «Ajustes»


def _link(href: str, text: str) -> str:
    return f'<a href="{href}" style="color:{LINK}">{text}</a>'          # enlaces, no botones: sin cajas con borde


def _chords_table(grades: Sequence[tuple]) -> str:
    """Los acordes con su grado en filas de `CHORD_COLUMNS` parejas, en el orden en que aparecen (de izquierda a derecha y de arriba abajo)."""
    cells = [f'<td><b>{escape(name)}</b></td><td style="color:#9aa0ad">&nbsp;→&nbsp;</td><td>{escape(grade) if grade else NO_GRADE}</td><td width="28"></td>'
             for name, grade in grades]
    rows = ["<tr>" + "".join(cells[i:i + CHORD_COLUMNS]) + "</tr>" for i in range(0, len(cells), CHORD_COLUMNS)]
    return '<table cellspacing="0" cellpadding="2">' + "".join(rows) + "</table>"


class KeyPage(QWidget):
    keyChosen = Signal(object)            # la tonalidad que eligió la persona (`Key`), o None para volver a la propuesta (o quitarla si no hay)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.cmb_tonic = QComboBox(); self.cmb_tonic.addItem(NO_TONIC, None)
        for tonic in TONICS:
            self.cmb_tonic.addItem(tonic, tonic)
        self.cmb_mode = QComboBox()
        for mode in MODES:
            self.cmb_mode.addItem(MODE_NAMES[mode], mode)
        self.lbl_state = QLabel(); self.lbl_state.setObjectName("hint"); self.lbl_state.setWordWrap(True); self.lbl_state.setTextFormat(Qt.RichText)
        self.lbl_action = QLabel(); self.lbl_action.setTextFormat(Qt.RichText); self.lbl_action.setCursor(Qt.PointingHandCursor)
        self.lbl_chords_title = QLabel("ACORDES DE LA CANCIÓN"); self.lbl_chords_title.setObjectName("sectionTitle"); self.lbl_chords_title.setIndent(0)
        self.lbl_chords_title.setContentsMargins(0, 12, 0, 0)
        self.lbl_chords = QLabel(); self.lbl_chords.setWordWrap(True); self.lbl_chords.setTextFormat(Qt.RichText)
        self.setStyleSheet("QComboBox:disabled { color: #6b6f7a; }")                 # el tema no atenúa un desplegable desactivado y aquí el modo lo está a menudo
        self._alternatives: list = []         # las que «también encajan», en el orden de los enlaces
        self._action_key: Optional[Key] = None

        form = QGridLayout(self); form.setContentsMargins(0, 0, 0, 0); form.setHorizontalSpacing(14); form.setVerticalSpacing(10)
        form.setColumnMinimumWidth(0, 170)
        title = QLabel("TONALIDAD DE LA CANCIÓN"); title.setObjectName("sectionTitle"); title.setIndent(0); title.setContentsMargins(0, 12, 0, 0)
        form.addWidget(title, 0, 0, 1, 2)
        form.addWidget(QLabel("Tónica"), 1, 0); form.addWidget(self.cmb_tonic, 1, 1, Qt.AlignLeft)
        form.addWidget(QLabel("Modo"), 2, 0); form.addWidget(self.cmb_mode, 2, 1, Qt.AlignLeft)
        form.addWidget(self.lbl_state, 3, 0, 1, 2)
        form.addWidget(self.lbl_action, 4, 0, 1, 2)
        form.addWidget(self.lbl_chords_title, 5, 0, 1, 2)
        form.addWidget(self.lbl_chords, 6, 0, 1, 2)
        form.setRowStretch(7, 1)

        self.cmb_tonic.currentIndexChanged.connect(self._chosen)
        self.cmb_mode.currentIndexChanged.connect(self._chosen)
        self.lbl_state.linkActivated.connect(lambda href: self.keyChosen.emit(self._alternatives[int(href)]))
        self.lbl_action.linkActivated.connect(lambda _href: self.keyChosen.emit(self._action_key))
        self.set_state(False, None)

    def set_state(self, has_song: bool, key: Optional[Key], proposal: Optional[Proposal] = None, grades: Sequence[tuple] = ()) -> None:
        """Lo que enseña la página: `key` = la tonalidad que fijó la persona (None si no), `proposal` = lo que propone la app (None si no puede) y
        `grades` = los acordes de la canción con su grado en la tonalidad vigente, ((nombre, grado o None), …)."""
        shown = key if key is not None else proposal.key if proposal is not None else None
        for combo in (self.cmb_tonic, self.cmb_mode):
            combo.blockSignals(True)
        self.cmb_tonic.setCurrentIndex(self.cmb_tonic.findData(shown.tonic) if shown is not None else 0)
        self.cmb_mode.setCurrentIndex(self.cmb_mode.findData(shown.mode) if shown is not None else 0)
        for combo in (self.cmb_tonic, self.cmb_mode):
            combo.blockSignals(False)
        self.cmb_tonic.setEnabled(has_song)
        self.cmb_mode.setEnabled(has_song and shown is not None)                 # el modo es de una tónica: sin ella no hay nada que cambiar

        self._alternatives = [k for k in (proposal.also_fit if proposal is not None else ()) if k != key] if has_song else []
        lines = []
        if not has_song:
            lines.append("Abre un vídeo para elegir la tonalidad de su canción.")
        elif key is not None:
            line = f"Fijada por ti: <b>{key.label()}</b>."
            if proposal is not None and proposal.key != key:
                line += f" La app propone {proposal.key.label()}."
            lines.append(line)
        elif proposal is not None:
            lines.append(f"La app propone <b>{proposal.key.label()}</b> a partir de los acordes que has nombrado.")
        else:
            lines.append("Sin tonalidad no hay grados. La app la propone cuando hay al menos dos acordes distintos con nombre; mientras tanto, puedes elegir una tónica.")
        if self._alternatives:
            lines.append("También encajan: " + " · ".join(_link(str(i), k.label()) for i, k in enumerate(self._alternatives)))
        self.lbl_state.setText("<br>".join(lines))

        if has_song and key is not None:
            self._action_key = None
            self.lbl_action.setText(_link("action", "Volver a la propuesta" if proposal is not None else "Quitar la tonalidad"))
        elif has_song and proposal is not None:
            self._action_key = proposal.key
            self.lbl_action.setText(_link("action", f"Fijar {proposal.key.label()}"))
        else:
            self._action_key = None
            self.lbl_action.setText("")
        self.lbl_action.setVisible(bool(self.lbl_action.text()))

        self.lbl_chords_title.setVisible(has_song); self.lbl_chords.setVisible(has_song)
        self.lbl_chords.setText(_chords_table(grades) if has_song and grades else "Aún no hay acordes con nombre.")

    def _chosen(self, _index: int) -> None:
        tonic = self.cmb_tonic.currentData()
        self.keyChosen.emit(None if tonic is None else Key(tonic, self.cmb_mode.currentData()))
