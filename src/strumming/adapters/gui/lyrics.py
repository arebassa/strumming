"""Controlador de la letra: une el panel «Letra» con la canción abierta y con el caso de uso de la letra."""
from __future__ import annotations

from PySide6.QtCore import QObject, QTimer

from ... import bootstrap
from .letra_panel import LetraPanel
from .lyrics_window import LyricsWindow


class LyricsController(QObject):
    SAVE_DELAY_MS = 700

    def __init__(self, win):
        super().__init__(win)
        self.win, self.panel = win, win.letra_panel
        # la «Ventana de la letra» es otra vista: mismo texto (el mismo documento, así que no hay nada que sincronizar) y los mismos ajustes
        other = LetraPanel(self.panel.spin_per_line.value(), self.panel.cmb_paste_mode.currentText())
        document = self.panel.lyrics_text.document()
        document.setParent(self)                                     # que no dependa de cuál de los dos editores se destruya antes
        other.lyrics_text.setDocument(document)
        self.window = LyricsWindow(other, win.settings)
        self.panels = (self.panel, other)
        self.panel.textEdited.connect(self.edited)                   # solo uno: el documento es común y avisaría dos veces
        for p, mate, parent in ((self.panel, other, win), (other, self.panel, self.window)):
            p.pasteRequested.connect(lambda i, mode, n, p=p: self.paste(i, mode, n, p))
            p.exportRequested.connect(lambda parent=parent: win.lyrics_export.open(parent))
            p.spin_per_line.valueChanged.connect(lambda v, mate=mate: (win.settings.setValue("letra/per_line", v), mate.spin_per_line.setValue(v)))
            p.cmb_paste_mode.currentTextChanged.connect(lambda m, mate=mate: (win.settings.setValue("letra/mode", m), mate.cmb_paste_mode.setCurrentText(m)))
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
        w.btn_lyrics.setEnabled(w.video is not None)
        self.window.setWindowTitle(f"Letra — {self.title()}" if w.video else "Letra")
        for p in self.panels:
            p.lyrics_text.setReadOnly(a is None)                     # sin análisis no hay dónde guardarlo
        if a is None:
            for p in self.panels:
                p.set_sections([])
                p.set_paste_enabled(False, "Analiza el vídeo primero." if w.video else "Abre un vídeo primero.")      # con vídeo abierto, lo que falta es el análisis
            return
        labels = [f"{s.name} · {s.first}-{s.last}" if s.first != s.last else f"{s.name} · {s.first}"
                  for s in self.sheet.ordered_sections(a)]
        ok, why = self.sheet.can_paste(a)
        for p in self.panels:
            p.set_sections(labels or ["Toda la canción"])              # sin secciones, se pegan los acordes de toda la canción
            p.set_paste_enabled(ok, why)

    def paste(self, index: int, mode: str, per_line: int, panel: LetraPanel) -> None:
        a = self.win.analysis
        if a is None:
            return
        panel.insert_block(self.sheet.block(a, index, per_line, mode))

    def edited(self, text: str) -> None:
        a = self.win.analysis
        if a is None:
            return
        a.lyrics = text
        self._timer.start()

    def _flush(self) -> None:
        self.win._save("letra", record=False)
