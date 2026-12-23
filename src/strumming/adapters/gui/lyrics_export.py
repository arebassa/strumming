"""Exportar la letra en ChordPro: ventana con vista previa y controlador. Ver «Letra» en CONTEXT.md."""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import QDialog, QFileDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout

from ... import bootstrap


class LyricsExportDialog(QDialog):
    """Vista previa de la letra tal cual se exportará. `text() -> texto`; `save(texto)` guarda el .cho y devuelve el nombre o None."""

    def __init__(self, title: str, text: Callable[[], str], save: Callable[[str], object], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Exportar letra")
        self._save = save
        self._text = text()
        info = QLabel(title); info.setObjectName("muted")
        head = QLabel("VISTA PREVIA (ChordPro)"); head.setObjectName("sect")
        self.preview = QPlainTextEdit(); self.preview.setReadOnly(True); self.preview.setMinimumHeight(260)
        font = QFont("Menlo"); font.setStyleHint(QFont.Monospace); font.setPointSize(13); self.preview.setFont(font)
        self.preview.setStyleSheet("QPlainTextEdit{background:#1b1c20;color:#e3e5ea;border:1px solid #3a3c44;border-radius:6px;padding:8px;}")
        self.preview.setPlainText(self._text or "No hay nada que escribir.")
        self.lbl_note = QLabel(); self.lbl_note.setObjectName("muted")
        self.btn_copy, self.btn_save, close = QPushButton("Copiar"), QPushButton("Guardar como .cho…"), QPushButton("Cerrar")
        for b in (self.btn_copy, self.btn_save):
            b.setEnabled(bool(self._text.strip()))
        self.btn_copy.clicked.connect(self.copy); self.btn_save.clicked.connect(self.save); close.clicked.connect(self.reject)
        lay = QVBoxLayout(self); lay.setContentsMargins(18, 14, 18, 14); lay.setSpacing(8)
        lay.addWidget(info); lay.addSpacing(4); lay.addWidget(head); lay.addWidget(self.preview, 1)
        bottom = QHBoxLayout(); bottom.addWidget(self.lbl_note, 1)
        for b in (self.btn_copy, self.btn_save, close):
            bottom.addWidget(b)
        lay.addLayout(bottom)
        self.resize(560, 520)

    @property
    def lyrics(self) -> str:
        """El texto exacto que se copia y se guarda ('' si no hay nada que escribir)."""
        return self._text

    def copy(self):
        QGuiApplication.clipboard().setText(self._text)
        self.lbl_note.setText("✓ Copiado al portapapeles")

    def save(self):
        name = self._save(self._text)
        if name:
            self.lbl_note.setText(f"✓ Guardado: {name}")


class LyricsExportController:
    """Une la ventana principal (canción abierta) con el caso de uso de la letra."""

    def __init__(self, win):
        self.win = win

    def refresh_action(self) -> None:
        """«Exportar letra…» se activa con una canción abierta (sin letra escrita, exporta solo la cabecera)."""
        act = self.win._acts["Exportar letra…"]
        ok = self.win.video is not None and self.win.analysis is not None
        act.setEnabled(ok)
        act.setToolTip("Copia o guarda la letra en ChordPro" if ok else "Abre un vídeo primero.")

    def default_path(self) -> Path:
        v = self.win.video
        return v.with_name(f"{v.stem} - acordes.cho")

    def open(self, parent=None) -> None:
        w = self.win
        if w.video is None or w.analysis is None:
            w.status.setText("Abre un vídeo primero.")
            return
        sheet, a = bootstrap.services().lyrics_sheet, w.analysis

        def save(text: str):
            path, _ = QFileDialog.getSaveFileName(w, "Guardar la letra en ChordPro", str(self.default_path()), "ChordPro (*.cho)")
            if not path:
                return None
            out = sheet.save(Path(path if path.lower().endswith(".cho") else path + ".cho"), text)
            w.status.setText(f"Letra guardada en {out.name}")
            return out.name
        LyricsExportDialog(w.video.name, lambda: sheet.text(a, w.video.stem), save, parent or w).exec()
