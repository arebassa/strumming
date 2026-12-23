"""Exportar el vídeo con la superposición: diálogo, cálculo de la capa de cada fotograma y tarea en segundo plano."""
from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import QDialog, QFileDialog, QMessageBox

from ... import bootstrap
from ...application import export_plan
from ...domain.timecodes import frame_times
from ...domain.sections import describe
from .exporter import ExportDialog, ExportWorker, PiecesExportWorker
from .overlay import SpeedInfo, export_config, next_flags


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
        sel = self.win.practice.export_selection()
        dlg = ExportDialog(self.win.video, self.win.speed.value(), self.win.timeline.loop, self.win.overlay_cfg,
                           bool(a and a.grid), bool(a and a.chords), self.win.settings, self.win,
                           spans=self.win._spans, current=self.win.orig_pos(), has_click=bool(a and a.grid),
                           stems_summary=sel[1] if sel else None, ramp_plan=self.win.practice_panel.plan(),
                           sections=self._section_choices(), edit_plan=lambda: self.win.set_workmode("practica"),
                           overlay_settings=lambda: (self.win.open_overlay_settings_modal(), dlg.sync_overlay(self.win.overlay_cfg)),
                           overlay_warnings=self.win.overlay_warnings,
                           zoom=self.win.vv.zoom)
        if dlg.exec() != QDialog.Accepted:
            return
        self.win.settings.setValue("export_height", dlg.preferred_height if dlg.preferred_height else "")
        if sel:
            self.win.settings.setValue("export_stems", dlg.use_stems)
        stem_mix = sel[0] if (sel and dlg.use_stems) else None
        pct = int(round(dlg.speed * 100))
        tramo = f" - {dlg.label}" if dlg.label else ""
        if dlg.ramp:
            sp = dlg.ramp_plan.steps()
            default = self.win.video.with_name(f"{self.win.video.stem}{tramo} - subida {sp[0]}-{sp[-1]}%.mp4")
        else:
            default = self.win.video.with_name(f"{self.win.video.stem}{tramo} - práctica {pct}%.mp4")
        path, _ = QFileDialog.getSaveFileName(self.win, "Exportar vídeo con la superposición", str(default), "Vídeo MP4 (*.mp4)")
        if not path:
            return
        self.win._set_quality(dlg.quality)
        out = Path(path if path.lower().endswith(".mp4") else path + ".mp4")
        if dlg.ramp or dlg.is_multi:
            self.start_pieces(out, dlg.pieces, dlg.ramp_plan if dlg.ramp else None, dlg.speed, dlg.max_height, dlg.metro, dlg.chords,
                              dlg.next_chord, dlg.click, dlg.speed_label, stem_mix, dlg.show_section, zoom=dlg.zoom)
            return
        self.start(out, dlg.speed, dlg.start, dlg.end, dlg.max_height, dlg.metro, dlg.chords, dlg.next_chord, dlg.click, dlg.speed_label,
                   stem_mix, dlg.show_section, zoom=dlg.zoom)

    def _section_choices(self) -> list:
        """Las secciones para el diálogo: (texto del desplegable, inicio, fin, nombre para el archivo; con los compases si el nombre se repite)."""
        sc = self.win.sections
        secs = sc.sections
        names = [s.name for s in secs]
        out = []
        for s in secs:
            if s.timed:
                file_name = s.name if names.count(s.name) == 1 else f"{s.name} {s.start:.0f}-{s.end:.0f} s"
            else:
                rng = f"{s.first}-{s.last}" if s.first != s.last else str(s.first)
                file_name = s.name if names.count(s.name) == 1 else f"{s.name} compases {rng}"
            out.append((f"{s.name} · {describe(s)}", sc.start_of(s), sc.end_of(s), file_name))
        return out

    def start(self, out: Path, speed: float, start: float, end, max_height, metro: bool, chords: bool, nxt=None,
                     click: bool = False, speed_label: Optional[bool] = None, stem_mix: Optional[dict] = None,
              show_section: Optional[bool] = None, zoom=None):
        """Calcula la capa de cada fotograma en el hilo principal y lanza la exportación en segundo plano."""
        info = bootstrap.services().probe.info(self.win.video)
        times = frame_times(info, speed, start, end)
        cfg = export_config(self.win.overlay_cfg, metro=metro, chords=chords, nxt=nxt, speed_label=speed_label, section=show_section)
        sequence = export_plan.export_sequence([(start, end)], info.duration)
        states = [self._state(cfg, t, sequence) for t in times]
        if not chords:
            states = [(p, None) for p, _c in states]
        g = self.win.analysis.grid if self.win.analysis else None
        self.win._busy("Exportando…", "Exportando el vídeo", cancel=self.cancel)
        w = ExportWorker(self.win.video, out, speed, start, end, max_height, cfg, states,
                         g.beats_per_bar if g else 4, g.subdivisions if g else 1, bootstrap.services(),
                         click=self.win._click_events(start, end) if click else None,
                         speed_info=SpeedInfo(speed) if cfg.speed_enabled else None, quality=self.win.quality, stem_mix=stem_mix, zoom=zoom)
        self._launch(w)

    def start_pieces(self, out: Path, pieces: list, plan, speed: float, max_height, metro: bool, chords: bool, nxt=None,
                     click: bool = False, speed_label: Optional[bool] = None, stem_mix: Optional[dict] = None,
                     show_section: Optional[bool] = None, zoom=None):
        """Un solo vídeo con varias partes seguidas: cada tramo de `pieces` [(inicio, fin, nombre)] y, si hay `plan`, cada escalón de la
        subida (con sus vueltas). La capa de cada parte se calcula aquí (hilo principal) y el resto, en segundo plano."""
        w = self.win
        info = bootstrap.services().probe.info(w.video)
        cfg = dataclasses.replace(w.overlay_cfg, enabled=metro, chord_enabled=chords, **next_flags(w.overlay_cfg, nxt),
                                  speed_enabled=True if plan else (w.overlay_cfg.speed_enabled if speed_label is None else speed_label),
                                  show_section=w.overlay_cfg.show_section if show_section is None else show_section)
        speeds = plan.steps() if plan else [int(round(speed * 100))]
        laps = plan.laps if plan else 1
        def states_of(key, sequence, at):
            a, b, _name, _i, pct = key
            states = [self._state(cfg, t, sequence, at) for t in frame_times(info, pct / 100, a, b)]
            return states if chords else [(p, None) for p, _c in states]

        spans = [((a, b, name, i, pct), a, b, laps) for a, b, name in pieces for i, pct in enumerate(speeds)]
        parts = []
        for (a, b, name, i, pct), _a, _b, times_, states in export_plan.lap_parts(spans, states_of):
            note = f"escalón {i + 1}/{len(speeds)}" if plan else None
            label = " · ".join(x for x in (name if len(pieces) > 1 else "", f"Escalón {i + 1} de {len(speeds)} ({pct} %)" if plan else "") if x)
            parts.append((a, b, pct, times_, states, SpeedInfo(pct / 100, None, note), label))
        g = w.analysis.grid if w.analysis else None
        w._busy("Exportando…", "Exportando el vídeo", cancel=self.cancel)
        events = w._click_events(min(p[0] for p in pieces), max(p[1] for p in pieces)) if click else None
        worker = PiecesExportWorker(w.video, out, parts, max_height, cfg, g.beats_per_bar if g else 4, g.subdivisions if g else 1,
                                    bootstrap.services(), click=events, stem_mix=stem_mix, quality=w.quality, zoom=zoom)
        self._launch(worker)

    def _state(self, cfg, t: float, sequence, at: int = 0):
        """Lo que se dibuja en `t` de un vídeo exportado: como en pantalla, pero siguiendo lo que ese vídeo contiene."""
        w = self.win
        return export_plan.overlay_state(w.analysis, w.timeline.gt, t, cfg.chord_bars if cfg.chord_bar else 1, sequence, at)

    def _launch(self, w):
        w.progress.connect(lambda f, m: (self.win.status.setText("Exportando: " + m), self.win.tasks.progress(m, f)))
        w.done.connect(self._done)
        w.failed.connect(self._failed)
        w.cancelled.connect(self._cancelled)
        self.win._worker = w
        w.start()

    def cancel(self):
        if isinstance(self.win._worker, (ExportWorker, PiecesExportWorker)):
            self.win._worker.cancel()
            self.win.status.setText("Cancelando la exportación…")

    def _finished_ui(self):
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
