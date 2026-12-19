"""La sesión del modo «Pulso»: abre la tarjeta de audio, hace sonar el metrónomo y, cuando hay guitarra, la oye.

No sabe de pantallas ni de librerías de audio: recibe el puerto `DuplexAudio`. La llamada de audio (`_on_block`) corre en un hilo del
sistema y no puede esperar: solo copia y mezcla. El análisis y la escritura a disco van en otros hilos (ver más abajo)."""
from __future__ import annotations

import queue
import threading
from dataclasses import dataclass, field
from typing import List, Optional

import numpy as np

from ..domain.click import ClickSettings
from ..domain.metronome import FAST_SLOT_S, ClickVoices, MetronomeLine, render_click
from ..domain.onsets import DetectorParams, OnsetDetector
from ..domain.pulse import Hit, assign
from .errors import AudioError
from .ports import DuplexAudio, DuplexStream

LEAD_S = 0.1            # el metrónomo empieza un instante después de pedirlo: el primer clic sale entero, no a medias
SILENCE_HINT_S = 3.0    # tanto silencio digital seguido en la entrada hace sospechar del permiso del micrófono o de la conexión
MAX_QUEUE_S = 10.0      # lo más que puede ir atrasado el análisis antes de tirar bloques (no debería pasar nunca)


@dataclass
class Track:
    """Lo que se oye durante una toma: el detector y los rasgueos que ha ido encontrando (los escribe el hilo de análisis)."""
    detector: OnsetDetector
    hits: List[Hit] = field(default_factory=list)


@dataclass
class _Run:
    """Lo que la llamada de audio lee en cada bloque: se cambia entero (una asignación), nunca a trozos."""
    line: MetronomeLine
    settings: ClickSettings
    origin: int                     # muestra de la corriente en la que empieza la línea
    track: Optional[Track] = None   # con guitarra, lo que se oye (se conserva al cambiar la línea)


class PulseSession:
    def __init__(self, audio: DuplexAudio, params: Optional[DetectorParams] = None, threaded: bool = True):
        """`threaded=False` deja el análisis para `drain()` (las pruebas, que controlan cuándo pasa el audio)."""
        self.audio = audio
        self.params = params or DetectorParams()
        self.threaded = threaded
        self.track: Optional[Track] = None            # la de la toma en marcha o la última
        self.dropped = 0                              # bloques que el análisis no pudo recibir (debe ser siempre 0)
        self.analysis_errors = 0                      # veces que falló el análisis de un bloque (se sigue con el siguiente)
        self._q: "queue.SimpleQueue" = queue.SimpleQueue()
        self._wake = threading.Event()
        self._pump = threading.Lock()
        self._worker: Optional[threading.Thread] = None
        self._closing = False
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
        if self.threaded and self._worker is None:
            self._closing = False
            self._worker = threading.Thread(target=self._work, name="pulse-analysis", daemon=True)
            self._worker.start()

    def close(self) -> None:
        self._run = None
        s, self.stream = self.stream, None
        if s is not None:
            s.stop()
            s.close()
        w, self._worker = self._worker, None
        if w is not None:
            self._closing = True
            self._wake.set()
            w.join(timeout=2.0)
        self._drop_pending()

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
        track = None
        if self.has_input:
            track = Track(OnsetDetector(self.sr, self.params, refractory_s=line.fastest_slot() / 2))
        self.track = track
        self._run = _Run(line, settings.fitted(m.beats, m.subs), self.frames + int(LEAD_S * self.sr), track)

    def stop(self) -> Optional[_Run]:
        """Para el metrónomo (la corriente sigue abierta). Devuelve lo que sonaba. Lo que ya había entrado se analiza antes de volver."""
        run, self._run = self._run, None
        self.drain()
        return run

    def set_line(self, line: MetronomeLine) -> None:
        """Cambia la línea que suena (el futuro: la anterior y la nueva coinciden hasta donde ya sonó)."""
        run = self._run
        if run is not None:
            if run.track is not None:
                run.track.detector.set_refractory(line.fastest_slot() / 2)
            self._run = _Run(line, run.settings, run.origin, run.track)

    @property
    def too_fast(self) -> bool:
        """La cuadrícula que suena tiene huecos tan cortos que los ataques no se pueden distinguir."""
        run = self._run
        return run is not None and run.line.fastest_slot() < FAST_SLOT_S

    @property
    def hits(self) -> List[Hit]:
        """Una copia de los rasgueos de la toma (en marcha o la última), en orden."""
        t = self.track
        return list(t.hits) if t is not None else []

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
            if run is not None and run.track is not None:                    # el análisis va en otro hilo: aquí solo se copia el bloque
                if self._q.qsize() * frames < MAX_QUEUE_S * self.sr:
                    self._q.put((run, start, np.array(guitar, dtype=np.float32)))
                    self._wake.set()
                else:
                    self.dropped += 1
        if glitch:
            self.glitches += 1
        self.frames = start + frames
        return out

    # ------------------------------------------------------------------ el análisis (fuera de la llamada de audio)
    def drain(self) -> None:
        """Analiza ahora todo lo que ha entrado y aún no se ha mirado (el hilo de análisis hace lo mismo, de uno en uno)."""
        with self._pump:
            while True:
                try:
                    run, start, block = self._q.get_nowait()
                except queue.Empty:
                    return
                track = run.track
                for pos in track.detector.process(block, start):
                    hit = assign(run.line, (pos - run.origin) / self.sr, self.round_trip, frame=pos)
                    if hit is not None:
                        track.hits.append(hit)

    def _drop_pending(self) -> None:
        while True:
            try:
                self._q.get_nowait()
            except queue.Empty:
                return

    def _work(self) -> None:
        while not self._closing:
            self._wake.wait(0.05)
            self._wake.clear()
            try:
                self.drain()
            except Exception:                                                  # un fallo del análisis no tumba el audio: se sigue con lo siguiente
                self.analysis_errors += 1
