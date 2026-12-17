"""Tareas largas en hilos para no bloquear la interfaz."""
from __future__ import annotations

import threading

from PySide6.QtCore import QThread, Signal

from ...domain.quality import DEFAULT


class _Cancelled(Exception):
    """Se lanza desde el aviso de progreso para detener el análisis en el siguiente paso."""


class AnalyzeWorker(QThread):
    progress = Signal(str, float)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, video, services, roi=None, parent=None, quality=None):
        super().__init__(parent)
        self.video, self.services, self.roi = video, services, roi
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
            out = self.services.analyze.run(self.video, roi=self.roi, progress=say, quality=self.quality)
            if not self._cancelled:
                self.done.emit(out)
        except _Cancelled:
            pass
        except Exception as e:  # se muestra al usuario
            if not self._cancelled:
                self.failed.emit(str(e))


class SlowWorker(QThread):
    progress = Signal(str, float)            # fase y avance real (0 a 1; -1 mientras no hay dato)
    done = Signal(str, float)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, video, speed, services, parent=None, quality=None):
        super().__init__(parent)
        self.video, self.speed, self.services = video, speed, services
        self.quality = quality or DEFAULT
        self._cancel = threading.Event()
        self._phase = ""; self._fraction = -1.0

    def cancel(self):
        self._cancel.set()

    def _say(self, phase: str) -> None:
        self._phase = phase
        self.progress.emit(phase, self._fraction)           # cambiar de fase no pierde el avance

    def _on_fraction(self, f: float) -> None:
        self._fraction = f
        self.progress.emit(self._phase, f)

    def run(self):
        from ...application.errors import Cancelled
        try:
            out = self.services.slow_video.run(self.video, self.speed, progress=self._say, quality=self.quality, cancel=self._cancel,
                                               on_fraction=self._on_fraction)
            if not self._cancel.is_set():
                self.done.emit(str(out), self.speed)
        except Cancelled:
            self.cancelled.emit()
        except Exception as e:
            if not self._cancel.is_set():
                self.failed.emit(str(e))


class StemsWorker(QThread):
    """Separa la canción en stems (y, si falta, instala antes las dependencias)."""
    progress = Signal(str, float)
    done = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, video, install: bool, services, parent=None):
        super().__init__(parent)
        self.video, self.install, self.services = video, install, services
        self._cancel = threading.Event()

    def cancel(self):
        self._cancel.set()

    def run(self):
        from ...application.errors import Cancelled
        try:
            sv = self.services
            if self.install and not sv.stem_installer.installed():
                sv.stem_installer.install(lambda m, f: self.progress.emit(m, f * 0.3), self._cancel)
            out = sv.stems.run(self.video, lambda m, f: self.progress.emit(m, (0.3 + 0.7 * f) if self.install else f), self._cancel)
            self.done.emit(out)
        except Cancelled:
            self.cancelled.emit()
        except Exception as e:
            self.failed.emit(str(e))


class TrimWorker(QThread):
    """Genera el vídeo recortado (ver `application/trim_video.py`)."""
    progress = Signal(str, float)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, video, kept, services, out=None, parent=None):
        super().__init__(parent)
        self.video, self.kept, self.services, self.out = video, kept, services, out
        self._cancel = threading.Event()

    def cancel(self):
        self._cancel.set()

    def run(self):
        from ...application.errors import Cancelled
        try:
            out = self.services.trim.run(self.video, self.kept, progress=lambda f, m: self.progress.emit(m, f), cancel=self._cancel, out=self.out)
            if not self._cancel.is_set():
                self.done.emit(out)
        except Cancelled:
            pass
        except Exception as e:
            if not self._cancel.is_set():
                self.failed.emit(str(e))


class PackageWorker(QThread):
    """Exportar o importar un paquete en segundo plano: `job(progress, cancel)` hace el trabajo y devuelve su resultado."""
    progress = Signal(str, float)
    done = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, job, phase: str, parent=None):
        super().__init__(parent)
        self.job, self.phase = job, phase
        self._cancel = threading.Event()

    def cancel(self):
        self._cancel.set()

    def run(self):
        from ...application.errors import Cancelled
        try:
            out = self.job(lambda f: self.progress.emit(self.phase, f), self._cancel)
            if self._cancel.is_set():
                self.cancelled.emit()
            else:
                self.done.emit(out)
        except Cancelled:
            self.cancelled.emit()
        except Exception as e:
            self.failed.emit(str(e))
