"""Motor de la Práctica: reproduce una mezcla de stems estirada en vivo, con velocidad variable, bucle y clic.

No sabe de altavoces ni de librerías: recibe un `StreamStretcher` (puerto) y se le piden bloques con `render(n)`, que quien
tiene la salida de sonido llama una y otra vez. Todo el estado está protegido por un cerrojo (el audio se pide desde otro hilo)."""
from __future__ import annotations

import bisect
import threading
from typing import Callable, Optional

import numpy as np

from ..domain import click as clickmod
from .ports import StreamStretcher, StreamStretcherFactory

MIN_SPEED, MAX_SPEED = 0.1, 2.0
COUNT_IN_GAIN = 0.8


class LivePlayer:
    def __init__(self, stretcher: StreamStretcher, tracks: dict[str, np.ndarray], sr: int = 44100,
                 click_wave: Optional[Callable[[str], np.ndarray]] = None):
        if not tracks:
            raise ValueError("Hace falta al menos un stem.")
        self.st, self.tracks, self.sr = stretcher, tracks, sr
        self.n = max(len(t) for t in tracks.values())
        self._click_wave = click_wave
        self._waves: dict[str, np.ndarray] = {}
        self._lock = threading.RLock()
        self.speed = 1.0
        self.playing = False
        self.ended = False
        self.loop: Optional[tuple[float, float]] = None
        self.wraps = 0                      # vueltas de bucle completadas (para la subida progresiva)
        self._wrapped = False               # ya se dio la vuelta desde el último salto (para la posición oída)
        self.ipos = 0                       # por dónde se lee la entrada (muestras)
        self.pos = 0.0                      # posición de la fuente (s) correspondiente a lo que se acaba de entregar
        self._target: dict[str, float] = {k: 0.0 for k in tracks}
        self._cur: dict[str, float] = {k: 0.0 for k in tracks}
        self.click_gain = 0.0
        self._events: list = []             # (instante, sonido, volumen %) ordenados
        self._times: list[float] = []
        self._active: list = []             # clics sonando: [onda, muestras ya entregadas, ganancia]
        self._pre: Optional[dict] = None    # cuenta atrás en curso
        self.st.set_time_ratio(1.0)

    # ------------------------------------------------------------------ estado
    @property
    def duration(self) -> float:
        return self.n / self.sr

    @property
    def counting(self) -> bool:
        """¿Está sonando la cuenta atrás (la canción aún no ha empezado)?"""
        return self._pre is not None

    @property
    def latency_s(self) -> float:
        return self.st.latency / self.sr

    @property
    def position(self) -> float:
        """Instante de la canción (s) que se está oyendo ahora, descontado el retraso del estirador."""
        with self._lock:
            return self._heard(self.pos)

    def _heard(self, pos: float) -> float:
        t = pos - self.latency_s * self.speed
        if self.loop and t < self.loop[0] and self._wrapped:
            t += self.loop[1] - self.loop[0]
        return min(max(t, 0.0), self.duration)

    def set_gains(self, gains: dict[str, float]) -> None:
        with self._lock:
            for k in self.tracks:
                self._target[k] = max(0.0, min(1.0, float(gains.get(k, 0.0))))
            self.click_gain = max(0.0, min(1.0, float(gains.get("click", 0.0))))

    def set_speed(self, speed: float) -> None:
        with self._lock:
            self.speed = max(MIN_SPEED, min(MAX_SPEED, float(speed)))
            self.st.set_time_ratio(1.0 / self.speed)

    def set_loop(self, loop: Optional[tuple[float, float]]) -> None:
        with self._lock:
            self.loop = (float(loop[0]), float(loop[1])) if loop and loop[1] - loop[0] > 0.05 else None

    def set_clicks(self, events: list) -> None:
        """Disparos del clic [(instante de la canción, sonido, volumen %)]."""
        with self._lock:
            self._events = sorted(events, key=lambda e: e[0])
            self._times = [e[0] for e in self._events]

    def play(self) -> None:
        with self._lock:
            if self.ended:
                self._seek(0.0)
            self.playing = True

    def pause(self) -> None:
        with self._lock:
            self.playing = False
            self._pre = None

    def seek(self, t: float) -> None:
        with self._lock:
            self._seek(t)

    def _seek(self, t: float) -> None:
        t = min(max(float(t), 0.0), self.duration)
        self.ipos, self.pos, self.ended = int(t * self.sr), t, False
        self._wrapped = False
        self.st.reset()
        self._active.clear()
        self._pre = None

    def count_in(self, clicks: list, total_s: float) -> None:
        """Antes de seguir, suenan estos clics [(retraso en s, sonido, volumen %)] y pasan `total_s` segundos."""
        with self._lock:
            frames = [(int(d * self.sr), s, v) for d, s, v in clicks]
            self._pre = {"left": int(total_s * self.sr), "clicks": sorted(frames, key=lambda c: c[0]), "done": 0}

    # ------------------------------------------------------------------ entrada
    def _read(self, n: int) -> np.ndarray:
        out = np.zeros((n, 2), np.float32)
        filled = 0
        while filled < n:
            a_f, b_f = (int(self.loop[0] * self.sr), int(self.loop[1] * self.sr)) if self.loop else (0, self.n)
            if self.loop and (self.ipos >= b_f or self.ipos < 0):
                self.ipos = a_f
            take = min(n - filled, b_f - self.ipos)
            if take <= 0:
                break                                           # final de la canción: el resto es silencio
            for name, tr in self.tracks.items():
                g1, g0 = self._target[name], self._cur[name]
                if g1 == 0.0 and g0 == 0.0:
                    continue
                seg = tr[self.ipos:self.ipos + take]
                if len(seg) == 0:
                    continue
                ramp = np.linspace(g0, g1, len(seg), dtype=np.float32)[:, None] if g0 != g1 else g1
                out[filled:filled + len(seg)] += seg * ramp
            for name in self.tracks:
                self._cur[name] = self._target[name]
            self.ipos += take
            filled += take
        return out

    # ------------------------------------------------------------------ salida
    def render(self, frames: int) -> np.ndarray:
        """Siguiente bloque de salida (frames×2, float32)."""
        with self._lock:
            out = np.zeros((frames, 2), np.float32)
            start = self._render_count_in(out) if self._pre else 0
            if self.playing and self._pre is None and start < frames:
                self._render_stream(out, start, frames - start)
            return out

    def _wave(self, sound: str) -> Optional[np.ndarray]:
        if self._click_wave is None:
            return None
        w = self._waves.get(sound)
        if w is None:
            w = self._waves[sound] = np.asarray(self._click_wave(sound), np.float32)
        return w

    def _add_click(self, out: np.ndarray, offset: int, wave: np.ndarray, gain: float) -> None:
        if offset >= len(out):
            return
        k = min(len(wave), len(out) - offset)
        out[offset:offset + k] += (wave[:k] * gain)[:, None]
        if k < len(wave):
            self._active.append([wave, k, gain])

    def _mix_active(self, out: np.ndarray) -> None:
        keep = []
        for item in self._active:
            wave, used, gain = item
            k = min(len(wave) - used, len(out))
            out[:k] += (wave[used:used + k] * gain)[:, None]
            item[1] = used + k
            if item[1] < len(wave):
                keep.append(item)
        self._active = keep

    def _render_count_in(self, out: np.ndarray) -> int:
        """Rellena la cuenta atrás; devuelve cuántas muestras del bloque ocupó (el resto es ya la canción)."""
        pre, frames = self._pre, len(out)
        self._mix_active(out)
        used = min(pre["left"], frames)
        lo, hi = pre["done"], pre["done"] + used
        for f, sound, vol in pre["clicks"]:
            w = self._wave(sound)
            if w is not None and lo <= f < hi:
                self._add_click(out, f - lo, w, (vol / 100) * COUNT_IN_GAIN)
        pre["done"], pre["left"] = hi, pre["left"] - used
        if pre["left"] <= 0:
            self._pre = None
        return used

    def _render_stream(self, out: np.ndarray, start: int, need: int) -> None:
        got = 0
        chunk = np.zeros((need, 2), np.float32)
        while got < need:
            a = self.st.available()
            if a <= 0:
                self.st.push(self._read(max(self.st.required(), 64)))
                continue
            k = min(a, need - got)
            chunk[got:got + k] = self.st.pull(k)
            got += k
        out[start:start + need] += chunk
        self._clicks_into(out, start, need)
        self._advance(need)

    def _advance(self, frames: int) -> None:
        self.pos += frames * self.speed / self.sr
        if self.loop:
            a, b = self.loop
            while self.pos >= b:
                self.pos -= b - a
                self.wraps += 1
                self._wrapped = True
        elif self.pos >= self.duration + self.latency_s * self.speed:
            self.ended, self.playing = True, False
            self.pos = self.duration

    def _clicks_into(self, out: np.ndarray, start: int, need: int) -> None:
        if self._active:
            self._mix_active(out[start:start + need])
        if not self._events or self.click_gain <= 0 or self._click_wave is None:
            return
        q0 = self.pos - self.latency_s * self.speed
        q1 = q0 + need * self.speed / self.sr
        spans, done_s = [], 0.0
        if self.loop:
            a, b = self.loop
            length = b - a
            if q0 < a:
                q0, q1 = q0 + length, q1 + length
            if q1 <= b:
                spans = [(q0, q1)]
            else:
                spans = [(q0, b), (a, q1 - length)]
        else:
            spans = [(q0, q1)]
        for s0, s1 in spans:
            i = bisect.bisect_left(self._times, s0)
            while i < len(self._times) and self._times[i] < s1:
                t, sound, vol = self._events[i]
                off = int(round((done_s + (t - s0)) / self.speed * self.sr))
                w = self._wave(sound)
                if w is not None and 0 <= off < need:
                    self._add_click(out[start:start + need], off, w, (vol / 100) * self.click_gain)
                i += 1
            done_s += s1 - s0


class LivePlayers:
    """Crea el motor de la Práctica para unos stems ya cargados, con el estirador en vivo que se le dé."""

    def __init__(self, stretchers: StreamStretcherFactory):
        self.stretchers = stretchers

    def available(self) -> bool:
        return self.stretchers.available()

    def create(self, tracks: dict[str, np.ndarray], sample_rate: int = clickmod.SR) -> LivePlayer:
        return LivePlayer(self.stretchers.create(sample_rate, 2), tracks, sample_rate, click_wave=clickmod.synth)
