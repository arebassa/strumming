"""Exportar la letra (ChordPro) o el cifrado de acordes: ventana con vista previa y controlador. Ver «Letra» y «Cifrado» en CONTEXT.md."""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton,
                               QVBoxLayout, QWidget)

from ... import bootstrap
from ...domain.cifrado import DEFAULT_PER_LINE, LINE_CHOICES, CifradoOptions
from .widgets import chip, segmented


class ChordSheetDialog(QDialog):
    """Vista previa del cifrado o del ChordPro. `render(opciones) -> texto` del cifrado; `chordpro() -> texto` de la letra;
    `save(texto, extensión)` guarda el archivo («txt» o «cho») y devuelve el nombre o None."""

    def __init__(self, title: str, sections: list[tuple[str, str]], render: Callable[[CifradoOptions], str],
                 save: Callable[[str, str], object], settings, parent=None, chordpro: Optional[Callable[[], str]] = None,
                 cifrado_ok: bool = True):
        super().__init__(parent)
        self.setWindowTitle("Exportar letra")
        self._render, self._save, self.settings, self._chordpro = render, save, settings, chordpro
        info = QLabel(title); info.setObjectName("muted")

        def block(text):
            lb = QLabel(text.upper()); lb.setObjectName("sect"); return lb

        self.fmt_group, (self.btn_chordpro, self.btn_cifrado), fmt_row = segmented(["ChordPro", "Cifrado"])
        self.btn_cifrado.setToolTip("Los acordes compás a compás: | G | C | F | G C |")
        self.btn_chordpro.setToolTip("La letra de la canción en ChordPro, tal cual está escrita en el panel «Letra»")
        self.btn_cifrado.setEnabled(cifrado_ok); self.btn_chordpro.setEnabled(chordpro is not None)
        want = settings.value("cifrado/format", "chordpro")
        if (want == "cifrado" and cifrado_ok) or chordpro is None:
            self.btn_cifrado.setChecked(True)               # ChordPro es el formato por defecto; el cifrado, la alternativa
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
        self.fmt_group.idToggled.connect(self.update_text)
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
        lay.addSpacing(4); lay.addWidget(block("Formato")); lay.addLayout(fmt_row)
        self.opts = QWidget(); ol = QVBoxLayout(self.opts); ol.setContentsMargins(0, 0, 0, 0); ol.setSpacing(8)
        if sections:
            ol.addWidget(block("Qué secciones")); ol.addWidget(grid_w)
        ol.addWidget(block("Cifrado"))
        row = QHBoxLayout(); row.addWidget(self.cmb_per); row.addWidget(self.chk_beats); row.addStretch(1); ol.addLayout(row)
        lay.addWidget(self.opts)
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
    def is_chordpro(self) -> bool:
        return self.btn_chordpro.isChecked()

    @property
    def cifrado(self) -> str:
        """El texto de la vista previa ('' si no hay nada que escribir)."""
        return self._text

    def update_text(self, *_):
        self.opts.setVisible(not self.is_chordpro)
        if self.is_chordpro:
            self._text = self._chordpro() if self._chordpro else ""
            self.text.setPlainText(self._text or "No hay nada que escribir.")
        else:
            self._text = self._render(self.options())
            self.text.setPlainText(self._text or ("Marca al menos una sección." if self.chips else "No hay nada que escribir."))
        self.settings.setValue("cifrado/format", "chordpro" if self.is_chordpro else "cifrado")
        self.btn_copy.setEnabled(bool(self._text)); self.btn_save.setEnabled(bool(self._text))
        self.lbl_note.setText("")
        self.settings.setValue("cifrado/per_line", self.cmb_per.currentData())
        self.settings.setValue("cifrado/show_beats", self.chk_beats.isChecked())

    def copy(self):
        QGuiApplication.clipboard().setText(self._text)
        self.lbl_note.setText("✓ Copiado al portapapeles")

    def save(self):
        name = self._save(self._text, "cho" if self.is_chordpro else "txt")
        if name:
            self.lbl_note.setText(f"✓ Guardado: {name}")


class ChordSheetController:
    """Une la ventana principal (canción abierta) con el caso de uso del cifrado."""

    def __init__(self, win):
        self.win = win

    def refresh_action(self) -> None:
        """Activa o desactiva «Exportar letra…» según haya letra o se pueda escribir el cifrado; el motivo, en el tooltip."""
        act = self.win._acts["Exportar letra…"]
        a = self.win.analysis if self.win.video else None
        ok, why = bootstrap.services().chord_sheet.can_write(a)
        has_lyrics = bool(a and a.lyrics.strip())
        act.setEnabled(ok or has_lyrics)
        act.setToolTip("Exporta la letra en ChordPro, o los acordes compás a compás (| G | C | F | G C |)" if (ok or has_lyrics) else why)

    def default_path(self, ext: str = "txt") -> Path:
        v = self.win.video
        return v.with_name(f"{v.stem} - acordes.{ext}")

    def open(self) -> None:
        w = self.win
        sheet = bootstrap.services().chord_sheet
        ok, why = sheet.can_write(w.analysis if w.video else None)
        if not ok and not (w.analysis and w.analysis.lyrics.strip()):
            w.status.setText(why)
            return
        a = w.analysis
        info = f"{w.video.name}" + (f" · {a.grid.beats_per_bar} pulsos por compás" if a.grid else "")

        def save(text: str, ext: str):
            what = "la letra en ChordPro" if ext == "cho" else "el cifrado de acordes"
            filt = "ChordPro (*.cho)" if ext == "cho" else "Texto (*.txt)"
            path, _ = QFileDialog.getSaveFileName(w, f"Guardar {what}", str(self.default_path(ext)), filt)
            if not path:
                return None
            out = sheet.save(Path(path if path.lower().endswith("." + ext) else path + "." + ext), text)
            w.status.setText(f"Guardado en {out.name}")
            return out.name
        dlg = ChordSheetDialog(info, sheet.sections(a), lambda opts: sheet.render(a, opts), save, w.settings, w,
                               chordpro=lambda: sheet.chordpro(a, w.video.stem), cifrado_ok=ok)
        dlg.exec()
