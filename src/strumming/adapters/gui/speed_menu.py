"""La pastilla de velocidad como desplegable (PRD 0005): el original y las velocidades que el vídeo ya tiene en la caché.

Elegir una la aplica al momento, sin «Aplicar velocidad»: carga ese archivo en el mismo punto de la canción y sigue sonando si sonaba. La lista
se lee de la caché cada vez que se abre el menú (ver «Velocidad en caché» en CONTEXT.md). La última entrada, «Otra velocidad…», lleva a Ralentizar,
que es donde se renderiza una velocidad nueva.

Solo se despliega cuando puede cambiar la velocidad (`available`); en cualquier otro caso la pastilla es, como antes, un enlace a Ralentizar."""
from __future__ import annotations

from PySide6.QtCore import QObject
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtWidgets import QMenu, QToolButton

from ... import bootstrap
from ...domain import speeds
from .overlay import speed_pct
from .panels import MODE_QUALITY

OTHER = "Otra velocidad…"
BUSY = "Hay una tarea en curso: espera a que acabe para cambiar la velocidad."


class SpeedMenu(QObject):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.pill = win.speed_pill
        self.menu = QMenu(self.pill)
        self.menu.aboutToShow.connect(self._fill)
        self.dropdown = False                    # ¿la pastilla despliega el menú ahora, o lleva a Ralentizar?

    # ------------------------------------------------------------------ cuándo
    def available(self) -> bool:
        """¿Puede cambiarse ahora la velocidad desde la pastilla? Hace falta un vídeo y el modo Calidad (en Rápido no hay archivos que cargar),
        y que nada lo impida: Práctica (su audio propio manda), una tarea larga o recortes sin aplicar (que bloquean todo menos Recortar)."""
        w = self.win
        return (w.video is not None and w.mode.currentIndex() == MODE_QUALITY and not w.practice.active
                and not w.tasks.active and w._worker is None and not w.cutter.pending)

    def sync(self) -> bool:
        """Pone la pastilla como desplegable o como enlace, según `available()`; devuelve si es un desplegable. Barato: se llama a cada refresco."""
        on = self.available()
        if on != self.dropdown:
            self.dropdown = on
            self.pill.setMenu(self.menu if on else None)
            self.pill.setPopupMode(QToolButton.InstantPopup if on else QToolButton.DelayedPopup)
            self.pill.style().unpolish(self.pill); self.pill.style().polish(self.pill)       # el estilo (hueco para la flecha) depende del modo
        return on

    def pill_clicked(self) -> None:
        """Clic en la pastilla como enlace: a Ralentizar. Como desplegable se abre el menú solo (y «Otra velocidad…» lleva a Ralentizar)."""
        if not self.dropdown:
            self.win.set_workmode("ralentizar")

    # ------------------------------------------------------------------ el menú
    def _fill(self) -> None:
        """Se abre el menú: las velocidades que hay ahora en la caché (con la calidad elegida), la que suena marcada, y «Otra velocidad…»."""
        w = self.win
        self.menu.clear()
        playing = speeds.pct(w.media_speed)
        for v in speeds.choices(bootstrap.services().slow_video.cached_speeds(w.video, w.quality), w.media_speed):
            act = self.menu.addAction(speed_pct(v))
            act.setCheckable(True); act.setChecked(speeds.pct(v) == playing)
            act.triggered.connect(lambda _checked=False, v=v: self.choose(v))
        self.menu.addSeparator()
        self.menu.addAction(OTHER).triggered.connect(lambda _checked=False: w.set_workmode("ralentizar"))

    def choose(self, speed: float) -> None:
        """Aplica al momento una velocidad de la lista, en el mismo punto de la canción: sigue sonando si sonaba y, si estaba en pausa, queda en pausa."""
        w = self.win
        if not self.available():                              # empezó una tarea con el menú abierto
            w.status.setText(BUSY)
            return
        if speeds.pct(speed) == speeds.pct(w.media_speed):
            return
        if speeds.pct(speed) == speeds.pct(speeds.ORIGINAL):
            path = w.video                                    # el original no se renderiza
        else:
            path = bootstrap.services().slow_video.cached(w.video, speed, quality=w.quality)
            if path is None:                                  # alguien vació la caché con el menú abierto
                w.status.setText(f"El {speed_pct(speed)} ya no está en la caché: renderízalo en Ralentizar.")
                return
        playing = w.player.playbackState() == QMediaPlayer.PlayingState
        w.speed.setValue(speeds.pct(speed))                   # la casilla de Ralentizar sigue a la elegida: no queda ninguna velocidad «pendiente»
        w._load_speed(path, speed, play=playing)
