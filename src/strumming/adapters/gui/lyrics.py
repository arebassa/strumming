"""Controlador de la letra: une el panel «Letra» con la canción abierta y con el caso de uso de la letra."""
from __future__ import annotations

from PySide6.QtCore import QObject, QTimer

from ... import bootstrap


class LyricsController(QObject):
    SAVE_DELAY_MS = 700

    def __init__(self, win):
        super().__init__(win)
        self.win, self.panel = win, win.letra_panel
        p = self.panel
        p.pasteRequested.connect(self.paste)
        p.textEdited.connect(self.edited)
        p.exportRequested.connect(win.lyrics_export.open)
        p.spin_per_line.valueChanged.connect(lambda v: win.settings.setValue("letra/per_line", v))
        p.cmb_paste_mode.currentTextChanged.connect(lambda m: win.settings.setValue("letra/mode", m))
        self._timer = QTimer(self); self._timer.setSingleShot(True); self._timer.setInterval(self.SAVE_DELAY_MS)
        self._timer.timeout.connect(self._flush)

    @property
    def sheet(self):
        return bootstrap.services().lyrics_sheet

    def title(self) -> str:
        return self.win.video.stem if self.win.video else ""

    def load(self) -> None:
        """Al abrir o recargar la canción: el texto de la letra (o la cabecera, si no hay) y el resto del panel."""
        a = self.win.analysis if self.win.video else None
        self.refresh()
        if a is not None:
            self.panel.set_text(a.lyrics if a.lyrics.strip() else self.sheet.header(a, self.title()))
        else:
            self.panel.set_text("")

    def refresh(self) -> None:
        """Vuelve a leer las secciones y si se pueden pegar acordes; no toca el texto que hay escrito."""
        w = self.win
        a = w.analysis if w.video else None
        if a is None:
            self.panel.set_sections([])
            self.panel.set_paste_enabled(False, "Analiza el vídeo primero." if w.video else "Abre un vídeo primero.")      # con vídeo abierto, lo que falta es el análisis
            return
        labels = [f"{s.name} · {s.first}-{s.last}" if s.first != s.last else f"{s.name} · {s.first}"
                  for s in self.sheet.ordered_sections(a)]
        self.panel.set_sections(labels or ["Toda la canción"])         # sin secciones, se pegan los acordes de toda la canción
        ok, why = self.sheet.can_paste(a)
        self.panel.set_paste_enabled(ok, why)

    def paste(self, index: int, mode: str, per_line: int) -> None:
        a = self.win.analysis
        if a is None:
            return
        self.panel.insert_block(self.sheet.block(a, index, per_line, mode))

    def edited(self, text: str) -> None:
        a = self.win.analysis
        if a is None:
            return
        a.lyrics = text
        self._timer.start()

    def _flush(self) -> None:
        self.win._save("letra", record=False)
