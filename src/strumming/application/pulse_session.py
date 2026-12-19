"""La sesión del modo «Pulso»: abre la tarjeta de audio, hace sonar el metrónomo y, cuando hay guitarra, la oye.

No sabe de pantallas ni de librerías de audio: recibe el puerto `DuplexAudio`. La llamada de audio (`_on_block`) corre en un hilo del
sistema y no puede esperar: solo copia y mezcla. El análisis y la escritura a disco van en otros hilos (ver más abajo)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np

from ..domain.click import ClickSettings
from ..domain.metronome import ClickVoices, MetronomeLine, render_click
from .errors import AudioError
from .ports import DuplexAudio, DuplexStream

LEAD_S = 0.1            # el metrónomo empieza un instante después de pedirlo: el primer clic sale entero, no a medias
SILENCE_HINT_S = 3.0    # tanto silencio digital seguido en la entrada hace sospechar del permiso del micrófono o de la conexión


@dataclass
class _Run:
    """Lo que la llamada de audio lee en cada bloque: se cambia entero (una asignación), nunca a trozos."""
    line: MetronomeLine
    settings: ClickSettings
    origin: int                     # muestra de la corriente en la que empieza la línea


class PulseSession:
    def __init__(self, audio: DuplexAudio):
        self.audio = audio
        self.stream: Optional[DuplexStream] = None
        self.card: Optional[str] = None
        self.in_channel: Optional[int] = None
        self.sr = 0
        self.latency = 0.0               # s: ida y vuelta que declara la tarjeta
        self.frames = 0                  # muestras que ha procesado ya la llamada de audio (el reloj de todo)
        self.glitches = 0                # cortes que avisó el sistema
        self.correction = 0.0            # s: lo que la persona suma (o resta) a la latencia que declara la tarjeta
        self._peak = 0.0                 # pico de la guitarra desde la última lectura (lo escribe la llamada de audio, lo lee la ventana)
        self._silent = 0                 # muestras seguidas de silencio digital en la entrada
        self._run: Optional[_Run] = None
        self._voices: Optional[ClickVoices] = None

    # ------------------------------------------------------------------ la tarjeta
    @property
    def is_open(self) -> bool:
        return self.stream is not None

    @property
    def has_input(self) -> bool:
        return self.in_channel is not None

    @property
    def alive(self) -> bool:
        """La corriente está abierta y sigue viva (False si la tarjeta se desconectó o el sistema la paró)."""
        s = self.stream
        return s is not None and bool(getattr(s, "active", True))

    @property
    def round_trip(self) -> float:
        """s: la latencia de ida y vuelta que se aplica a lo que entra (la que declara la tarjeta más la corrección)."""
        return self.latency + self.correction

    def take_peak(self) -> float:
        """El pico (0–1) de la guitarra desde la última vez que se preguntó."""
        p, self._peak = self._peak, 0.0
        return p

    @property
    def silent_s(self) -> float:
        """Segundos seguidos que lleva la entrada en silencio digital (todo ceros); 0 si no hay guitarra conectada."""
        return self._silent / self.sr if (self.has_input and self.sr > 0) else 0.0

    def open(self, card: Optional[str] = None, in_channel: Optional[int] = None) -> None:
        """Abre la corriente en `card` (None = la salida por defecto, sin guitarra). `AudioError` si no se puede."""
        self.close()
        self._voices = None
        stream = self.audio.open(card, in_channel, self._on_block)
        self.card, self.in_channel = card, in_channel
        self.sr, self.latency = int(stream.sample_rate), float(stream.latency)
        self.frames, self._peak, self._silent = 0, 0.0, 0
        self._voices = ClickVoices(self.sr)
        try:
            stream.start()
        except AudioError:
            stream.close()
            raise
        self.stream = stream

    def close(self) -> None:
        self._run = None
        s, self.stream = self.stream, None
        if s is not None:
            s.stop()
            s.close()

    # ------------------------------------------------------------------ el metrónomo
    @property
    def running(self) -> bool:
        return self._run is not None

    @property
    def line(self) -> Optional[MetronomeLine]:
        return self._run.line if self._run else None

    @property
    def settings(self) -> Optional[ClickSettings]:
        return self._run.settings if self._run else None

    @property
    def origin(self) -> Optional[int]:
        """Muestra de la corriente en la que empieza la línea del metrónomo (None si no suena)."""
        return self._run.origin if self._run else None

    def start(self, line: MetronomeLine, settings: ClickSettings) -> None:
        """Empieza a sonar `line` (un instante después de ahora). La tarjeta tiene que estar abierta."""
        if self.stream is None:
            raise AudioError("La tarjeta de audio no está abierta.")
        m = line.meter
        self._run = _Run(line, settings.fitted(m.beats, m.subs), self.frames + int(LEAD_S * self.sr))

    def stop(self) -> Optional[_Run]:
        """Para el metrónomo (la corriente sigue abierta). Devuelve lo que sonaba."""
        run, self._run = self._run, None
        return run

    def set_line(self, line: MetronomeLine) -> None:
        """Cambia la línea que suena (el futuro: la anterior y la nueva coinciden hasta donde ya sonó)."""
        run = self._run
        if run is not None:
            self._run = _Run(line, run.settings, run.origin)

    def elapsed(self) -> float:
        """Segundos de la línea que lleva procesados la llamada de audio (negativo hasta que empieza; 0 si no suena)."""
        run = self._run
        if run is None or self.sr <= 0:
            return 0.0
        return (self.frames - run.origin) / self.sr

    # ------------------------------------------------------------------ la llamada de audio
    def _on_block(self, guitar: Optional[np.ndarray], frames: int, glitch: bool) -> np.ndarray:
        start = self.frames
        out = np.zeros(frames, dtype=np.float32)
        run = self._run
        if run is not None:
            a = start - run.origin                             # muestra de la línea que corresponde al principio del bloque
            skip = max(0, -a)                                  # lo que queda antes de que empiece la línea es silencio
            if skip < frames:
                out[skip:] = render_click(run.line, run.settings, self._voices, a + skip, frames - skip)
        if guitar is not None and len(guitar):
            p = float(np.max(np.abs(guitar)))
            if p > self._peak:
                self._peak = p
            self._silent = self._silent + frames if p == 0.0 else 0
        if glitch:
            self.glitches += 1
        self.frames = start + frames
        return out
