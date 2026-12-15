"""Panel «Letra»: un único área de texto libre para toda la canción y «Pegar acordes». Ver «Letra» en CONTEXT.md.

Es una vista: no conoce el análisis; el controlador (`lyrics.py`) le da los datos y recibe sus señales."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QFont, QTextCursor
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QSpinBox, QVBoxLayout

from ...domain.chordpro import DEFAULT_PER_LINE, GRID, INLINE, LINE_RANGE, MODES
from .panels import Panel


class LetraPanel(Panel):
    EXPOSED = ("lyrics_text", "btn_paste_chords", "cmb_lyrics_section", "cmb_paste_mode", "spin_per_line")
    pasteRequested = Signal(int, str, int)        # índice de la sección, forma (en línea / rejilla), compases por línea
    textEdited = Signal(str)
    exportRequested = Signal()

    def __init__(self, per_line: int = DEFAULT_PER_LINE, mode: str = INLINE):
        super().__init__()
        self.cmb_lyrics_section = QComboBox(); self.cmb_lyrics_section.setToolTip("Sección de la que se pegan los acordes")
        self.cmb_paste_mode = QComboBox(); self.cmb_paste_mode.addItems(list(MODES))
        self.cmb_paste_mode.setToolTip("En línea: [C]  [G] para escribir la letra encima. Rejilla: | C | G | por compases")
        self.cmb_paste_mode.setCurrentText(mode if mode in MODES else INLINE)
        self.spin_per_line = QSpinBox(); self.spin_per_line.setRange(*LINE_RANGE); self.spin_per_line.setSuffix(" comp./línea")
        self.spin_per_line.setValue(per_line); self.spin_per_line.setToolTip("Cuántos compases lleva cada línea al pegar los acordes")
        self.btn_paste_chords = QPushButton("Pegar acordes")
        self.btn_paste_chords.setToolTip("Inserta debajo del cursor los acordes de la sección elegida; no borra nada")
        self.lyrics_text = QPlainTextEdit(); self.lyrics_text.setMinimumHeight(170)
        f = QFont("Menlo"); f.setStyleHint(QFont.Monospace); f.setPointSize(12); self.lyrics_text.setFont(f)
        self.lyrics_text.setStyleSheet("QPlainTextEdit{background:#1b1c20;color:#e3e5ea;border:1px solid #3a3c44;border-radius:6px;padding:8px;}")
        self.lyrics_text.setPlaceholderText("Escribe o pega aquí la letra de la canción, en ChordPro.")
        self.status = QLabel(""); self.status.setObjectName("hint"); self.status.setWordWrap(True)
        self.btn_export_lyrics = QPushButton("Exportar letra…")
        self.btn_export_lyrics.setToolTip("Copiar o guardar la letra en ChordPro (o los acordes compás a compás)")
        self.btn_export_lyrics.clicked.connect(self.exportRequested)
        row = QHBoxLayout(); row.setSpacing(6)
        row.addWidget(self.cmb_lyrics_section, 1); row.addWidget(self.cmb_paste_mode)
        row2 = QHBoxLayout(); row2.setSpacing(6); row2.addWidget(self.spin_per_line); row2.addWidget(self.btn_paste_chords, 1)
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(6)
        lay.addLayout(row); lay.addLayout(row2); lay.addWidget(self.lyrics_text, 1); lay.addWidget(self.status); lay.addWidget(self.btn_export_lyrics)
        self.btn_paste_chords.clicked.connect(self._paste)
        self.lyrics_text.textChanged.connect(self._edited)
        self._silent = False
        self.set_sections([])

    # ---- datos que da el controlador
    def set_sections(self, labels: list[str]) -> None:
        keep = self.cmb_lyrics_section.currentIndex()
        self.cmb_lyrics_section.blockSignals(True)
        self.cmb_lyrics_section.clear(); self.cmb_lyrics_section.addItems(labels)
        self.cmb_lyrics_section.setCurrentIndex(min(max(keep, 0), len(labels) - 1) if labels else -1)
        self.cmb_lyrics_section.blockSignals(False)

    def set_paste_enabled(self, ok: bool, why: str = "") -> None:
        for w in (self.btn_paste_chords, self.cmb_lyrics_section, self.cmb_paste_mode, self.spin_per_line):
            w.setEnabled(ok)
        self.btn_paste_chords.setToolTip("Inserta debajo del cursor los acordes de la sección elegida; no borra nada" if ok else why)
        self.status.setText("" if ok else why)

    def set_text(self, text: str) -> None:
        """Pone el texto sin avisar de que se ha editado; el cursor queda al final."""
        self._silent = True
        self.lyrics_text.setPlainText(text)
        c = self.lyrics_text.textCursor(); c.movePosition(QTextCursor.End); self.lyrics_text.setTextCursor(c)
        self._silent = False

    def text(self) -> str:
        return self.lyrics_text.toPlainText()

    def insert_block(self, block: str) -> None:
        """Inserta `block` debajo de la línea del cursor, en líneas propias; nunca sustituye la selección ni parte una línea."""
        c = self.lyrics_text.textCursor(); c.clearSelection()
        if c.position() != c.block().position() or c.block().length() > 1:       # no está en una línea vacía
            c.movePosition(QTextCursor.EndOfBlock); c.insertText("\n")
        prev = c.block().previous()
        if prev.isValid() and prev.text().strip():                                 # una línea en blanco separa un bloque de lo anterior
            c.insertText("\n")
        c.insertText(block)
        self.lyrics_text.setTextCursor(c); self.lyrics_text.setFocus()

    # ---- señales
    def _paste(self) -> None:
        i = self.cmb_lyrics_section.currentIndex()
        if i >= 0:
            self.pasteRequested.emit(i, self.cmb_paste_mode.currentText(), self.spin_per_line.value())

    def _edited(self) -> None:
        if not self._silent:
            self.textEdited.emit(self.text())
