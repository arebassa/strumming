"""Las tareas largas de la ventana (PRD 0014): cuándo se enseña el progreso sobre el vídeo y qué se bloquea mientras dura.

`begin` se llama al empezar una tarea y `end` al acabar (por `MainWindow._idle`, también si falla o se cancela). El overlay solo se enseña si la tarea dura más de `DELAY_MS`,
para que las tareas rápidas no parpadeen. Mientras dura se pausa el vídeo y se impide reproducirlo (también con la barra espaciadora)."""
from __future__ import annotations

from typing import Callable, Optional

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtMultimedia import QMediaPlayer

from .progress_overlay import ProgressOverlay


class TaskProgress(QObject):
    DELAY_MS = 400
    changed = Signal()                  # empieza o acaba una tarea: lo que depende de que no haya ninguna (la pastilla de velocidad) se pone al día

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.overlay = ProgressOverlay(win.vv.viewport())
        self.overlay.cancelRequested.connect(self._cancel)
        self.title = ""; self.active = False
        self.phase = ""; self.fraction: Optional[float] = None
        self._cancel_fn: Optional[Callable[[], None]] = None
        self._delay = QTimer(self); self._delay.setSingleShot(True); self._delay.timeout.connect(self._show)
        win.player.playbackStateChanged.connect(self._keep_paused)
        win.vv.resized.connect(self.overlay.relayout)

    # ------------------------------------------------------------------ ciclo de la tarea
    def begin(self, title: str, cancel: Optional[Callable[[], None]] = None) -> None:
        self.end()
        self.title, self.active = title, True
        self.phase, self.fraction, self._cancel_fn = "", None, cancel
        self.win.player.pause()
        self._delay.start(self.DELAY_MS)
        self.changed.emit()

    def progress(self, phase: str, fraction: Optional[float]) -> None:
        if not self.active:
            return
        self.phase, self.fraction = phase, fraction
        self.overlay.set_progress(phase, fraction)

    def end(self) -> None:
        was_active = self.active
        self._delay.stop(); self.active = False; self._cancel_fn = None
        self.overlay.hide_task()
        if was_active:
            self.changed.emit()

    # ------------------------------------------------------------------ internos
    def _show(self) -> None:
        if self.active:
            self.overlay.show_task(self.title, self.phase, self.fraction)

    def _cancel(self) -> None:
        if self._cancel_fn is not None:
            self._cancel_fn()

    def _keep_paused(self, state) -> None:
        """Mientras hay una tarea en marcha el vídeo no se puede reproducir (ni con la barra espaciadora)."""
        if self.active and state == QMediaPlayer.PlayingState:
            self.win.player.pause()

    def info(self) -> dict:
        """Para el informe de depuración."""
        return {"en_marcha": self.active, "tarea": self.title if self.active else "",
                "visible": self.overlay.isVisibleTo(self.win), "fracción": self.fraction, "fase": self.phase}
