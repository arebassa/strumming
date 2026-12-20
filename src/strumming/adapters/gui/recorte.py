"""Recorte en la ventana: dividir el vídeo en el cursor, eliminar o restaurar segmentos, quitar divisiones, bloquear el resto de la app
mientras haya recortes sin aplicar, generar el vídeo recortado y guardar un segmento suelto como vídeo aparte. Ver «Recorte» en CONTEXT.md y el PRD 0013.

Las reglas (mínimo de segmento, unir, rangos que se conservan, deshacer) están en `domain/cuts.py`; aquí solo se conectan con la ventana, la
línea de tiempo y el panel. Las preguntas (`confirm_discard`, `choose_output`) se pueden sustituir en las pruebas."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtWidgets import QFileDialog, QMenu, QMessageBox

from ... import bootstrap
from ...domain.cuts import CONTAINERS, CutList, container_of
from .modes import DEFAULT_MODE
from .recorte_panel import REMOVE, RESTORE
from .workers import TrimWorker

BLOCKED = "Hay recortes sin aplicar: aplícalos o descártalos antes de trabajar con este vídeo."
LOCK_NOTICE = "Para continuar, exporta el vídeo recortado o restaura los segmentos eliminados (menú Edición)"
LOCKED_TIP = "Bloqueado: hay recortes sin aplicar (en Recortar: exporta el vídeo recortado o usa Edición → «Quitar todos los cortes»)."
SAVE_SEGMENT = "Guardar segmento como…"                      # clic derecho sobre un segmento
NO_SEGMENT = "Elige un segmento en la franja de arriba de la línea de tiempo."
SAVING = "Guardando el segmento…"


class CutsController(QObject):
    def __init__(self, win):
        super().__init__(win)
        self.win, self.panel = win, win.recorte_panel
        self.cuts: Optional[CutList] = None
        self.worker: Optional[TrimWorker] = None
        self._source: Optional[Path] = None      # el vídeo que se exporta, y si tenía análisis (lo dice el mensaje del final)
        self._source_analysed = False
        p = self.panel
        p.splitRequested.connect(self.split); p.toggleRequested.connect(self.toggle); p.saveRequested.connect(self.save_segment); p.applyRequested.connect(self.apply)

    # ------------------------------------------------------------------ estado
    @property
    def pending(self) -> bool:
        return self.cuts is not None and self.cuts.pending

    @property
    def active(self) -> bool:
        return self.win.workmode == "recortar"

    def _selection(self):
        return self.win.timeline.cut_sel

    def ensure(self) -> bool:
        """Prepara la lista de segmentos del vídeo abierto (necesita su duración). False si aún no hay vídeo con duración."""
        w = self.win
        dur = w.duration
        if w.video is None or dur <= 0:
            return False
        fresh = self.cuts is None or abs(self.cuts.duration - dur) > 0.5
        if fresh:
            self.cuts = CutList(dur)
        w._sync_timeline_duration()                              # sin análisis la línea de tiempo no conoce la duración
        if w.timeline.cuts is not self.cuts:
            w.timeline.set_cuts(self.cuts)
        if fresh:
            w.timeline.zoom_fit()                                # que se vea el vídeo entero para dividirlo
        return True

    def enter(self) -> None:
        self.ensure()
        self.refresh()

    def leave(self) -> None:
        """Al salir del modo (solo es posible sin recortes pendientes) la franja se quita y las divisiones sueltas se olvidan."""
        self.cuts = None
        self.win.timeline.set_cuts(None)
        self.refresh()

    def on_duration(self) -> None:
        if self.active and self.cuts is None:
            self.enter()

    def reset(self) -> None:
        """Otro vídeo (o el recortado ya hecho): fuera todos los cortes, sin preguntar."""
        self.worker = None                       # una tarea abandonada al abrir el otro vídeo (`_abandon_worker`) ya no cuenta: si no, los iconos quedarían desactivados
        self.cuts = None
        self.win.timeline.set_cuts(None)
        self.refresh()
        if self.active:
            self.ensure()
            self.refresh()

    def confirm_discard(self) -> bool:
        """¿Seguir adelante con una acción que pierde los cortes (salir, abrir otro vídeo)? Sin segmentos eliminados no pregunta."""
        if not self.pending:
            return True
        r = QMessageBox.question(self.win, "Strumming", "Hay recortes sin aplicar. Si continúas se perderán.\n\n¿Continuar de todos modos?",
                                 QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        return r == QMessageBox.Yes

    def _filter(self) -> str:
        """Los contenedores que admite el recortado, con el del original el primero (el panel de macOS usa el primero con un nombre sin extensión)."""
        first = container_of(self.win.video).lower()
        return "Vídeo (" + " ".join("*" + e for e in (first, *[c for c in CONTAINERS if c != first])) + ")"

    def choose_output(self, start: Optional[Path] = None, caption: str = "Exportar el vídeo recortado") -> Optional[Path]:
        """El panel «Guardar como…» del vídeo nuevo: empieza en la carpeta del original con `start` (por defecto «<vídeo> recortado.<ext>»). Si lo elegido no vale
        (el original, un nombre que ya tiene análisis) lo dice y vuelve a preguntar. None si se cancela. Se puede sustituir en las pruebas."""
        w, trim = self.win, bootstrap.services().trim
        start = trim.suggested_path(w.video) if start is None else start
        while True:
            path, _ = QFileDialog.getSaveFileName(w, caption, str(start), self._filter())
            if not path:
                return None
            out = trim.resolve(w.video, Path(path))
            problem = trim.output_problem(w.video, out)
            if problem is None:
                return out
            QMessageBox.warning(w, "Strumming", problem)
            start = out

    JUMP_EPS = 0.02          # s: el salto cae un poco dentro del segmento conservado (el reproductor redondea a milisegundos)

    def preview(self, t: float) -> bool:
        """Al reproducir, los segmentos eliminados se saltan para oír y ver cómo queda el resultado. True si ha intervenido (saltar o parar)."""
        c = self.cuts
        if c is None or not c.pending or self.win.player.playbackState() != QMediaPlayer.PlayingState:
            return False
        target = c.jump_from(t)
        if target is None:
            return False
        if target >= c.duration - 1e-6:                  # lo que queda hasta el final está eliminado: el resultado terminó
            self.win.player.pause()
            self.win.seek_orig(c.first_kept_start() + self.JUMP_EPS)
        else:
            self.win.seek_orig(target + self.JUMP_EPS)
        return True

    # ------------------------------------------------------------------ órdenes
    def _say(self, text: str) -> None:
        self.win.status.setText(text)

    def _fail(self) -> None:
        self._say(self.cuts.message)

    def split(self) -> None:
        if not self.ensure():
            self._say("Abre un vídeo primero.")
            return
        t = self.win.orig_pos()
        if self.cuts.split(t):
            i = self.cuts.index_at(t)
            self.win.timeline.select_cut(("seg", i))
            self._say(f"Dividido en {self.win._fmt(t)}.")
        else:
            self._fail()
        self.refresh()

    def toggle(self) -> None:
        """El botón del panel: elimina el segmento elegido o, si ya está eliminado, lo restaura."""
        sel = self._selection()
        if self.cuts is None or sel is None or sel[0] != "seg":
            return
        self.restore() if self.cuts.segments[sel[1]].removed else self.remove()

    def build_menu(self) -> Optional[QMenu]:
        """El menú del clic derecho para lo elegido en la franja (None si no hay nada elegido). Unir está aquí y no en el panel."""
        c, sel = self.cuts, self._selection()
        if c is None or sel is None:
            return None
        m = QMenu(self.win)
        def add(text, slot, why=""):
            act = m.addAction(text)
            act.triggered.connect(slot)
            if why:
                act.setEnabled(False); act.setToolTip(why)
            return act
        if sel[0] == "div":
            add("Quitar división (unir los dos segmentos)", self.join, c.can_join(sel[1]) or "")
            return m
        i = sel[1]
        add(RESTORE if c.segments[i].removed else REMOVE, self.toggle)
        add(SAVE_SEGMENT, self.save_segment)
        m.addSeparator()
        add("Unir con el anterior", lambda: self.join_neighbour(-1), (c.can_join(i - 1) if i > 0 else "Es el primer segmento.") or "")
        add("Unir con el siguiente", lambda: self.join_neighbour(1), (c.can_join(i) if i < len(c.segments) - 1 else "Es el último segmento.") or "")
        return m

    @staticmethod
    def run_menu(menu: QMenu, pos) -> None:
        """Enseña el menú y espera a que se elija algo (las pruebas lo sustituyen: un menú de verdad bloquea)."""
        menu.exec(pos)

    def show_menu(self, pos) -> None:
        m = self.build_menu()
        if m is not None:
            self.run_menu(m, pos)

    def remove(self) -> None:
        sel = self._selection()
        if self.cuts is None or sel is None or sel[0] != "seg":
            return
        if self.cuts.set_removed(sel[1], True):
            self._say("Segmento eliminado (puedes restaurarlo).")
        else:
            self._fail()
        self.refresh()

    def restore(self) -> None:
        sel = self._selection()
        if self.cuts is None or sel is None or sel[0] != "seg":
            return
        if self.cuts.set_removed(sel[1], False):
            self._say("Segmento restaurado.")
        else:
            self._fail()
        self.refresh()

    def join(self) -> None:
        sel = self._selection()
        if self.cuts is None or sel is None or sel[0] != "div":
            return
        if self.cuts.join(sel[1]):
            self.win.timeline.select_cut(("seg", sel[1]))
            self._say("División quitada: los dos segmentos vuelven a ser uno.")
        else:
            self._fail()
        self.refresh()

    def join_neighbour(self, direction: int) -> None:
        """«Unir con el anterior / el siguiente»: quita la división que une el segmento elegido con su vecino."""
        sel = self._selection()
        if self.cuts is None or sel is None or sel[0] != "seg":
            return
        d = sel[1] - 1 if direction < 0 else sel[1]
        if self.cuts.join(d):
            self.win.timeline.select_cut(("seg", d))
            self._say("Segmentos unidos.")
        else:
            self._fail()
        self.refresh()

    def delete_key(self) -> None:
        """Supr: elimina el segmento elegido o quita la división elegida."""
        sel = self._selection()
        if self.cuts is None or sel is None:
            self._say("Elige un segmento o una división en la franja de arriba de la línea de tiempo.")
        elif sel[0] == "div":
            self.join()
        elif self.cuts.segments[sel[1]].removed:
            self._say("Ese segmento ya está eliminado (usa «Restaurar»).")
        else:
            self.remove()

    def undo(self) -> None:
        label = self.cuts.undo() if self.cuts else None
        if label is not None:
            self.win.timeline.select_cut(None)
            self._say(f"Deshecho: {label}")
        self.refresh()

    def redo(self) -> None:
        label = self.cuts.redo() if self.cuts else None
        if label is not None:
            self.win.timeline.select_cut(None)
            self._say(f"Rehecho: {label}")
        self.refresh()

    def discard(self) -> None:
        if self.cuts is not None:
            self.cuts.reset()
            self.win.timeline.select_cut(None)
            self._say("Recortes descartados: vuelves al vídeo entero.")
        self.refresh()

    # ------------------------------------------------------------------ pantalla
    def refresh(self) -> None:
        """Pone al día el panel, el bloqueo del resto de la app y los botones de deshacer."""
        w, c = self.win, self.cuts
        sel = self._selection()
        generating = self.worker is not None
        seg_sel = c is not None and sel is not None and sel[0] == "seg" and sel[1] < len(c.segments)
        div_sel = c is not None and sel is not None and sel[0] == "div" and sel[1] < len(c.segments) - 1
        removed = bool(seg_sel and c.segments[sel[1]].removed)
        if c is None:
            summary = ""
        elif c.pending:
            summary = f"Quedan {w._fmt(c.kept_duration())} de {w._fmt(c.duration)}"
        else:
            summary = w._fmt(c.duration)
        lock = LOCK_NOTICE if c is not None and c.pending else ""
        self.panel.show_state(summary=summary, lock=lock, can_split=c is not None, can_toggle=seg_sel, removed=removed, can_save=bool(seg_sel),
                              can_apply=c is not None and c.can_apply(), generating=generating)
        self.apply_lock()
        w._update_history_buttons()

    def apply_lock(self) -> None:
        """Sin vídeo todos los modos y exportar están desactivados; con recortes sin aplicar, solo se puede recortar (la ventana lo vuelve a comprobar en `set_workmode`)."""
        w, locked, empty = self.win, self.pending, self.win.video is None
        usable = lambda key: (not locked) if key == "pulso" else (not empty and (key == "recortar" or not locked))      # «Pulso» no necesita vídeo
        for key, btn in w.mode_buttons.items():
            btn.setEnabled(usable(key))
        for key, act in w.mode_actions.items():
            act.setEnabled(usable(key))
        for act in (w._acts["Exportar vídeo con la superposición…"],):
            act.setEnabled(not empty and not locked)
        w.btn_export.setEnabled(not empty and not locked)
        if locked:
            w.btn_export.setToolTip(LOCKED_TIP)
        if hasattr(w, "speed_menu"):
            w._update_speed_ui()                                # con recortes sin aplicar la pastilla de velocidad no se despliega
        if hasattr(w, "pulse"):
            w.pulse.apply_running_lock()                        # y, encima, lo que bloquea una toma del modo «Pulso» en marcha

    # ------------------------------------------------------------------ guardar un segmento
    def save_segment(self) -> None:
        """Guarda el segmento elegido como vídeo aparte (icono, clic derecho o menú Edición), con el nombre y en la carpeta que se elijan. No cambia los cortes
        ni de vídeo: la app se queda donde estaba para poder guardar otro segmento a continuación."""
        w, c, sel = self.win, self.cuts, self._selection()
        if c is None or sel is None or sel[0] != "seg" or sel[1] >= len(c.segments):
            self._say(NO_SEGMENT)
            return
        if self.worker is not None or w.video is None or w._worker is not None:
            return
        seg = c.segments[sel[1]]
        out = self.choose_output(bootstrap.services().trim.suggested_segment_path(w.video, seg.start, seg.end), "Guardar el segmento como vídeo")
        if out is None:
            return
        worker = TrimWorker(w.video, [(seg.start, seg.end)], bootstrap.services(), out=out)
        worker.progress.connect(lambda _m, f: (w.status.setText(SAVING), w.tasks.progress(SAVING, f)))
        worker.done.connect(self._segment_saved)
        worker.failed.connect(self._apply_failed)
        w._busy(SAVING, "Guardando el segmento", cancel=self.cancel)
        w._worker = self.worker = worker
        self.refresh()
        worker.start()

    def _segment_saved(self, path) -> None:
        self._finish_worker()
        self.refresh()
        self._say(f"Guardado: {Path(path).name}")

    # ------------------------------------------------------------------ aplicar
    def apply(self) -> None:
        w, c = self.win, self.cuts
        if c is None or not c.can_apply() or self.worker is not None or w.video is None or w._worker is not None:
            return
        out = self.choose_output()
        if out is None:
            return
        self._source = w.video                                  # para el mensaje del final: al abrir el recortado, `w.video` ya es otro
        self._source_analysed = w.analysis is not None or bootstrap.services().projects.has_sidecar(w.video)
        worker = TrimWorker(w.video, c.kept(), bootstrap.services(), out=out)
        worker.progress.connect(lambda m, f: (w.status.setText(m), w.tasks.progress(m, f)))
        worker.done.connect(self._applied)
        worker.failed.connect(self._apply_failed)
        w._busy("Generando el vídeo recortado…", "Creando el vídeo recortado", cancel=self.cancel)
        w._worker = self.worker = worker
        self.refresh()
        worker.start()

    def _finish_worker(self) -> None:
        self.worker = None
        self.win._idle()

    def _apply_failed(self, msg: str) -> None:
        self.worker = None
        self.win._failed(msg)
        self.refresh()

    def _applied(self, path) -> None:
        w = self.win
        self._finish_worker()
        self.cuts = None
        w.timeline.set_cuts(None)
        w.set_workmode(DEFAULT_MODE)                          # sin cortes pendientes: ya se puede trabajar; el vídeo nuevo empieza de cero
        w.projects.request_open(path)
        note = f" · empieza sin análisis; el de «{self._source.name}» no se toca" if self._source_analysed and self._source else ""
        w.status.setText(f"Vídeo recortado: {path.name}{note}")

    def cancel(self) -> None:
        w, worker = self.win, self.worker
        if worker is None:
            return
        worker.cancel()
        for sig in (worker.done, worker.failed, worker.progress):
            try:
                sig.disconnect()
            except (RuntimeError, TypeError):
                pass
        w._orphans.append(worker)
        worker.finished.connect(lambda wk=worker: w._orphans.remove(wk) if wk in w._orphans else None)
        self._finish_worker()
        self._say("Generación cancelada.")
        self.refresh()
