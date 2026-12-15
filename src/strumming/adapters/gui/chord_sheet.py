"""Exportar los acordes como cifrado: ventana con vista previa y controlador. Ver «Cifrado» en CONTEXT.md."""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton,
                               QVBoxLayout, QWidget)

from ... import bootstrap
from ...domain.cifrado import DEFAULT_PER_LINE, LINE_CHOICES, CifradoOptions
from .widgets import chip


class ChordSheetDialog(QDialog):
    """Vista previa del cifrado con sus opciones. `render(opciones) -> texto`; `save(texto)` guarda el .txt y devuelve el nombre o None."""

    def __init__(self, title: str, sections: list[tuple[str, str]], render: Callable[[CifradoOptions], str],
                 save: Callable[[str], object], settings, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Exportar acordes")
        self._render, self._save, self.settings = render, save, settings
        info = QLabel(title); info.setObjectName("muted")

        def block(text):
            lb = QLabel(text.upper()); lb.setObjectName("sect"); return lb

        self.chips: list[QPushButton] = []
        grid_w = QWidget(); g = QGridLayout(grid_w); g.setContentsMargins(0, 0, 0, 0); g.setSpacing(6)
        for i, (text, _name) in enumerate(sections):
            c = chip(text, True, "Márcala para incluirla en el cifrado")
            c.toggled.connect(self.update_text)
            self.chips.append(c); g.addWidget(c, i // 3, i % 3)
        g.setColumnStretch(3, 1)
        self.cmb_per = QComboBox()
        for n in LINE_CHOICES:
            self.cmb_per.addItem(f"{n} compases por línea", n)
        want = settings.value("cifrado/per_line", DEFAULT_PER_LINE, type=int)
        self.cmb_per.setCurrentIndex(max(0, self.cmb_per.findData(want)))
        self.chk_beats = chip("Indicar el pulso del cambio", settings.value("cifrado/show_beats", False, type=bool),
                              "Un hueco por pulso en los compases con varios acordes: «G . C .»")
        self.cmb_per.currentIndexChanged.connect(self.update_text)
        self.chk_beats.toggled.connect(self.update_text)
        self.text = QPlainTextEdit(); self.text.setReadOnly(True); self.text.setMinimumHeight(260)
        font = QFont("Menlo"); font.setStyleHint(QFont.Monospace); font.setPointSize(13); self.text.setFont(font)
        self.text.setStyleSheet("QPlainTextEdit{background:#1b1c20;color:#e3e5ea;border:1px solid #3a3c44;border-radius:6px;padding:8px;}")
        self.lbl_note = QLabel(); self.lbl_note.setObjectName("muted")
        self.btn_copy, self.btn_save, close = QPushButton("Copiar"), QPushButton("Guardar como .txt…"), QPushButton("Cerrar")
        self.btn_copy.clicked.connect(self.copy)
        self.btn_save.clicked.connect(self.save)
        close.clicked.connect(self.reject)
        lay = QVBoxLayout(self); lay.setContentsMargins(18, 14, 18, 14); lay.setSpacing(8)
        lay.addWidget(info)
        if sections:
            lay.addSpacing(4); lay.addWidget(block("Qué secciones")); lay.addWidget(grid_w)
        lay.addSpacing(4); lay.addWidget(block("Formato"))
        row = QHBoxLayout(); row.addWidget(self.cmb_per); row.addWidget(self.chk_beats); row.addStretch(1); lay.addLayout(row)
        lay.addSpacing(4); lay.addWidget(block("Vista previa")); lay.addWidget(self.text, 1)
        bottom = QHBoxLayout(); bottom.addWidget(self.lbl_note, 1)
        for b in (self.btn_copy, self.btn_save, close):
            bottom.addWidget(b)
        lay.addLayout(bottom)
        self.resize(560, 620)
        self.update_text()

    def options(self) -> CifradoOptions:
        every = len(self.chips)
        chosen = {i for i, c in enumerate(self.chips) if c.isChecked()}
        return CifradoOptions(per_line=self.cmb_per.currentData() or DEFAULT_PER_LINE, show_beats=self.chk_beats.isChecked(),
                              chosen=None if (not every or len(chosen) == every) else chosen)

    @property
    def cifrado(self) -> str:
        """El texto de la vista previa ('' si no hay nada que escribir)."""
        return self._text

    def update_text(self, *_):
        self._text = self._render(self.options())
        self.text.setPlainText(self._text or ("Marca al menos una sección." if self.chips else "No hay nada que escribir."))
        self.btn_copy.setEnabled(bool(self._text)); self.btn_save.setEnabled(bool(self._text))
        self.lbl_note.setText("")
        self.settings.setValue("cifrado/per_line", self.cmb_per.currentData())
        self.settings.setValue("cifrado/show_beats", self.chk_beats.isChecked())

    def copy(self):
        QGuiApplication.clipboard().setText(self._text)
        self.lbl_note.setText("✓ Copiado al portapapeles")

    def save(self):
        name = self._save(self._text)
        if name:
            self.lbl_note.setText(f"✓ Guardado: {name}")


class ChordSheetController:
    """Une la ventana principal (canción abierta) con el caso de uso del cifrado."""

    def __init__(self, win):
        self.win = win

    def refresh_action(self) -> None:
        """Activa o desactiva «Exportar acordes…» según haya cuadrícula y acordes con nombre; el motivo, en el tooltip."""
        act = self.win._acts["Exportar acordes…"]
        ok, why = bootstrap.services().chord_sheet.can_write(self.win.analysis if self.win.video else None)
        act.setEnabled(ok)
        act.setToolTip("Escribe los acordes compás a compás: | G | C | F | G C |" if ok else why)

    def default_path(self) -> Path:
        v = self.win.video
        return v.with_name(f"{v.stem} - acordes.txt")

    def open(self) -> None:
        w = self.win
        sheet = bootstrap.services().chord_sheet
        ok, why = sheet.can_write(w.analysis if w.video else None)
        if not ok:
            w.status.setText(why)
            return
        a = w.analysis
        info = f"{w.video.name} · {a.grid.beats_per_bar} pulsos por compás"

        def save(text: str):
            path, _ = QFileDialog.getSaveFileName(w, "Guardar el cifrado de acordes", str(self.default_path()), "Texto (*.txt)")
            if not path:
                return None
            out = sheet.save(Path(path if path.lower().endswith(".txt") else path + ".txt"), text)
            w.status.setText(f"Cifrado guardado en {out.name}")
            return out.name
        dlg = ChordSheetDialog(info, sheet.sections(a), lambda opts: sheet.render(a, opts), save, w.settings, w)
        dlg.exec()
