"""Tareas largas en hilos para no bloquear la interfaz."""
from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from ...domain.quality import DEFAULT


class _Cancelled(Exception):
    """Se lanza desde el aviso de progreso para detener el análisis en el siguiente paso."""


class AnalyzeWorker(QThread):
    progress = Signal(str, float)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, video, roi=None, parent=None, quality=None):
        super().__init__(parent)
        self.video, self.roi = video, roi
        self.quality = quality or DEFAULT
        self._cancelled = False

    def cancel(self):
        """Detiene el análisis en cuanto avisa de su progreso (cada pocos fotogramas); no emite ningún resultado."""
        self._cancelled = True

    def run(self):
        def say(m, f):
            if self._cancelled:
                raise _Cancelled()
            self.progress.emit(m, f)
        try:
            from ... import bootstrap
            out = bootstrap.services().analyze.run(self.video, roi=self.roi, progress=say, quality=self.quality)
            if not self._cancelled:
                self.done.emit(out)
        except _Cancelled:
            pass
        except Exception as e:  # se muestra al usuario
            if not self._cancelled:
                self.failed.emit(str(e))


class SlowWorker(QThread):
    progress = Signal(str)
    done = Signal(str, float)
    failed = Signal(str)

    def __init__(self, video, speed, parent=None, quality=None):
        super().__init__(parent)
        self.video, self.speed = video, speed
        self.quality = quality or DEFAULT

    def run(self):
        try:
            from ... import bootstrap
            out = bootstrap.services().slow_video.run(self.video, self.speed, progress=self.progress.emit, quality=self.quality)
            self.done.emit(str(out), self.speed)
        except Exception as e:
            self.failed.emit(str(e))
