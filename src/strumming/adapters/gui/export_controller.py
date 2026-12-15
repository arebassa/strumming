"""Exportar el vídeo con la superposición: diálogo, cálculo de la capa de cada fotograma y tarea en segundo plano."""
from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import QDialog, QFileDialog, QMessageBox

from ... import bootstrap
from ...domain.timecodes import frame_times
from .exporter import ExportDialog, ExportWorker
from .overlay import SpeedInfo


class ExportController:
    """Se apoya en la ventana (`win`) para el vídeo, el análisis, los ajustes y el estado «ocupado»."""

    def __init__(self, win):
        self.win = win

    def ask_and_start(self):
        if not self.win.video:
            self.win.status.setText("Abre un vídeo primero.")
            return
        if self.win._worker:
            self.win.status.setText("Hay una tarea en curso: espera a que termine.")
            return
        a = self.win.analysis
        dlg = ExportDialog(self.win.video, self.win.speed.value(), self.win.timeline.loop, self.win.overlay_cfg,
                           bool(a and a.grid), bool(a and a.chords), self.win.settings, self.win,
                           spans=self.win._spans, current=self.win.orig_pos(), has_click=bool(a and a.grid))
        if dlg.exec() != QDialog.Accepted:
            return
        self.win.settings.setValue("export_height", dlg.max_height if dlg.max_height else "")
        pct = int(round(dlg.speed * 100))
        tramo = f" - {dlg.label}" if dlg.label else ""
        default = self.win.video.with_name(f"{self.win.video.stem}{tramo} - práctica {pct}%.mp4")
        path, _ = QFileDialog.getSaveFileName(self.win, "Exportar vídeo con la superposición", str(default), "Vídeo MP4 (*.mp4)")
        if not path:
            return
        self.win._set_quality(dlg.quality)
        self.start(Path(path if path.lower().endswith(".mp4") else path + ".mp4"), dlg.speed, dlg.start, dlg.end,
                          dlg.max_height, dlg.metro, dlg.chords, dlg.next_chord, dlg.click, dlg.speed_label)

    def start(self, out: Path, speed: float, start: float, end, max_height, metro: bool, chords: bool, nxt=None,
                     click: bool = False, speed_label: Optional[bool] = None):
        """Calcula la capa de cada fotograma en el hilo principal y lanza la exportación en segundo plano."""
        info = bootstrap.services().probe.info(self.win.video)
        times = frame_times(info, speed, start, end)
        cfg = dataclasses.replace(self.win.overlay_cfg, enabled=metro, chord_enabled=chords, chord_next=nxt if nxt is not None else self.win.overlay_cfg.chord_next,
                                  speed_enabled=self.win.overlay_cfg.speed_enabled if speed_label is None else speed_label)
        states = [self.win._overlay_state(t) for t in times]
        if not chords:
            states = [(p, None) for p, _c in states]
        g = self.win.analysis.grid if self.win.analysis else None
        self.win._busy("Exportando…")
        self.win.btn_cancel_export.setVisible(True)
        w = ExportWorker(self.win.video, out, speed, start, end, max_height, cfg, states,
                         g.beats_per_bar if g else 4, g.subdivisions if g else 1,
                         click=self.win._click_events(start, end) if click else None,
                         speed_info=SpeedInfo(speed) if cfg.speed_enabled else None, quality=self.win.quality)
        w.progress.connect(lambda f, m: (self.win.status.setText("Exportando: " + m), self.win.progress.setValue(int(f * 100))))
        w.done.connect(self._done)
        w.failed.connect(self._failed)
        w.cancelled.connect(self._cancelled)
        self.win._worker = w
        w.start()

    def cancel(self):
        if isinstance(self.win._worker, ExportWorker):
            self.win._worker.cancel()
            self.win.status.setText("Cancelando la exportación…")

    def _finished_ui(self):
        self.win.btn_cancel_export.setVisible(False)
        self.win._idle()

    def _done(self, path: str):
        self._finished_ui()
        self.win.status.setText(f"Exportado: {path}")
        box = QMessageBox(self.win)
        box.setWindowTitle("Strumming"); box.setText(f"Vídeo exportado:\n{path}")
        show = box.addButton("Mostrar en el Finder", QMessageBox.ActionRole); box.addButton(QMessageBox.Ok)
        box.exec()
        if box.clickedButton() is show:
            bootstrap.services().desktop.reveal(Path(path))

    def _failed(self, msg: str):
        self._finished_ui()
        self.win.status.setText("Error al exportar")
        QMessageBox.warning(self.win, "Strumming", msg)

    def _cancelled(self):
        self._finished_ui()
        self.win.status.setText("Exportación cancelada.")
