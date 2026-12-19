"""Línea temporal del metrónomo del modo «Pulso» (ver CONTEXT.md: Pulso, Clic, Escalón, Hueco del compás).

Es pura (sin sonido ni pantalla): da, para un compás, unos tramos de tempo y unos ajustes del clic, el instante exacto de cada
hueco y el audio del clic de cualquier trozo. No hay reloj de ventana de por medio, así que no se desvía ni da saltos: el hueco
`k` cae donde dicen las cuentas, sea cual sea la carga del ordenador.

Los huecos se numeran desde el primer pulso de la toma (hueco 0); los de la cuenta atrás, si la hay, tienen número negativo
(un compás entero antes del primero). El tiempo de la línea empieza en 0 con el primer hueco de todos (el de la cuenta atrás,
si la hay)."""
from __future__ import annotations

import math
from bisect import bisect_right
from dataclasses import dataclass
from typing import Iterator, Optional, Sequence

import numpy as np

from .click import SILENCE, SOUNDS, ClickSettings, synth

MIN_BPM, MAX_BPM = 30.0, 300.0
BEATS_RANGE, SUBS_RANGE = (1, 12), (1, 4)         # los mismos que el panel de la cuadrícula del vídeo
PLAN_BARS_RANGE, PLAN_STEP_RANGE = (1, 99), (1, 100)
FAST_SLOT_S = 0.060                               # huecos más cortos que esto: los ataques de la guitarra no se distinguen


def clamp_bpm(bpm: float) -> float:
    return min(MAX_BPM, max(MIN_BPM, round(float(bpm), 1)))


def _clamp(v, lo, hi) -> int:
    return max(lo, min(hi, int(v)))


@dataclass(frozen=True)
class Meter:
    """El compás: pulsos por compás y subdivisiones por pulso."""
    beats: int = 4
    subs: int = 2

    def __post_init__(self):
        object.__setattr__(self, "beats", _clamp(self.beats, *BEATS_RANGE))
        object.__setattr__(self, "subs", _clamp(self.subs, *SUBS_RANGE))

    @property
    def per_bar(self) -> int:
        return self.beats * self.subs


@dataclass(frozen=True)
class Segment:
    """Un tramo seguido del mismo tempo: `bars` compases (None = hasta que se pare). `step` es el escalón del plan al que
    pertenece (None si no hay plan)."""
    bpm: float
    bars: Optional[int] = None
    step: Optional[int] = None


@dataclass
class Plan:
    """Plan de subida: de `start` a `end` BPM de `step` en `step`, cada escalón `bars` compases (la idea del plan de la Práctica,
    pero en BPM y compases). Si `end` es menor que `start`, el tempo baja."""
    start: int = 60
    end: int = 100
    step: int = 5
    bars: int = 8

    def __post_init__(self):
        self.start = _clamp(self.start, int(MIN_BPM), int(MAX_BPM))
        self.end = _clamp(self.end, int(MIN_BPM), int(MAX_BPM))
        self.step = _clamp(self.step, *PLAN_STEP_RANGE)
        self.bars = _clamp(self.bars, *PLAN_BARS_RANGE)

    def steps(self) -> list[int]:
        """Los tempos de cada escalón, en orden. Si el salto no cae justo en el final, el último escalón es el final."""
        lo, hi = sorted((self.start, self.end))
        out = list(range(lo, hi + 1, self.step))
        if out[-1] != hi:
            out.append(hi)
        return out if self.start <= self.end else out[::-1]

    def segments(self, from_step: int = 0) -> list[Segment]:
        """Los tramos del metrónomo desde el escalón `from_step`; el último dura hasta que se pare."""
        bpms = self.steps()
        last = len(bpms) - 1
        return [Segment(float(b), None if i == last else self.bars, i) for i, b in enumerate(bpms) if i >= from_step]

    def seconds(self, beats: int) -> float:
        """Lo que dura el plan entero (todos los escalones, sin contar lo que se siga tocando al final)."""
        return sum(self.bars * beats * 60.0 / b for b in self.steps())

    def describe(self, beats: int) -> str:
        """«9 escalones: 60 → 100 BPM · 3,7 min en 4/4»."""
        steps = self.steps()
        n = len(steps)
        total = self.seconds(beats)
        dur = f"{total / 60:.1f}".replace(".", ",") + " min" if total >= 60 else f"{round(total)} s"
        return f"{n} {'escalones' if n != 1 else 'escalón'}: {steps[0]} → {steps[-1]} BPM · {dur} en {beats}/4"

    def to_dict(self) -> dict:
        return {"start": self.start, "end": self.end, "step": self.step, "bars": self.bars}

    @staticmethod
    def from_dict(d) -> "Plan":
        try:
            return Plan(d.get("start", 60), d.get("end", 100), d.get("step", 5), d.get("bars", 8))
        except (AttributeError, TypeError, ValueError):
            return Plan()


class MetronomeLine:
    """Dónde cae cada hueco del compás en el tiempo. Inmutable: para cambiar el futuro se hace otra con `with_future`."""

    def __init__(self, meter: Meter, segments: Sequence[Segment], count_in: bool = False):
        if not segments:
            raise ValueError("Hace falta al menos un tramo.")
        for s in segments[:-1]:
            if s.bars is None or s.bars < 1:
                raise ValueError("Solo el último tramo puede durar hasta que se pare.")
        self.meter = meter
        self.segments = [Segment(clamp_bpm(s.bpm), s.bars, s.step) for s in segments]
        self.count_in = bool(count_in)
        pb = meter.per_bar
        self._dur = [60.0 / (s.bpm * meter.subs) for s in self.segments]          # lo que dura un hueco en cada tramo
        self.lead = pb * self._dur[0] if self.count_in else 0.0                   # lo que dura la cuenta atrás (s)
        self._k0, self._t0 = [], []                                               # primer hueco de cada tramo y su instante
        k, t = 0, self.lead
        for s, d in zip(self.segments, self._dur):
            self._k0.append(k); self._t0.append(t)
            if s.bars is not None:
                k += s.bars * pb
                t += s.bars * pb * d

    # ------------------------------------------------------------------ huecos y tiempo
    @property
    def first_slot(self) -> int:
        """El primer hueco que suena: el primero de la cuenta atrás o, sin ella, el primer pulso de la toma."""
        return -self.meter.per_bar if self.count_in else 0

    def slot_time(self, k: int) -> float:
        """Instante (s desde el principio de la línea) en que cae el hueco `k`."""
        if k < 0:
            return self.lead + k * self._dur[0]
        i = bisect_right(self._k0, k) - 1
        return self._t0[i] + (k - self._k0[i]) * self._dur[i]

    def slot_at(self, t: float) -> float:
        """Hueco (con decimales) que corresponde al instante `t`: es el inverso de `slot_time`."""
        if t < self.lead:
            return (t - self.lead) / self._dur[0]
        i = bisect_right(self._t0, t) - 1
        return self._k0[i] + (t - self._t0[i]) / self._dur[i]

    def nearest_slot(self, t: float) -> int:
        """El hueco cuyo instante está más cerca de `t` (suene o no): con tempos distintos a cada lado, el más cercano en tiempo."""
        k = math.floor(self.slot_at(t))
        lo, hi = max(k, self.first_slot), max(k + 1, self.first_slot)
        return lo if abs(t - self.slot_time(lo)) <= abs(self.slot_time(hi) - t) else hi

    def slots_between(self, t0: float, t1: float) -> Iterator[tuple[int, float]]:
        """Los huecos (número, instante) que caen en [t0, t1)."""
        k = max(self.first_slot, math.ceil(self.slot_at(max(t0, 0.0)) - 1e-9))
        while True:
            t = self.slot_time(k)
            if t >= t1:
                return
            if t >= t0 - 1e-12:
                yield k, t
            k += 1

    def bar_line_after(self, t: float) -> int:
        """El primer hueco de un compás (el «uno») que cae en `t` o después, dentro de la toma (nunca en la cuenta atrás)."""
        pb = self.meter.per_bar
        k = max(0, math.ceil(self.slot_at(max(t, 0.0)) - 1e-9))
        return -(-k // pb) * pb

    def in_bar(self, k: int) -> int:
        """Posición del hueco dentro del compás (0 = el primer pulso, sin subdivisión)."""
        return k % self.meter.per_bar

    def slot_seconds(self, k: int) -> float:
        """Lo que dura el hueco `k` (hasta el siguiente)."""
        return self.slot_time(k + 1) - self.slot_time(k)

    # ------------------------------------------------------------------ tramos y escalones
    def segment_index(self, k: int) -> int:
        """Qué tramo contiene el hueco `k` (la cuenta atrás cuenta en el primero)."""
        return 0 if k < 0 else bisect_right(self._k0, k) - 1

    def step_at(self, k: int) -> Optional[int]:
        """Escalón del plan al que pertenece el hueco `k` (None sin plan)."""
        return self.segments[self.segment_index(k)].step

    def bpm_at(self, k: int) -> float:
        return self.segments[self.segment_index(k)].bpm

    def bar_in_segment(self, k: int) -> int:
        """Número (desde 1) del compás del tramo al que pertenece el hueco `k`."""
        i = self.segment_index(k)
        return (max(k, 0) - self._k0[i]) // self.meter.per_bar + 1

    def spans(self, end_s: float) -> list[dict]:
        """Los tramos hasta el instante `end_s`: [{step, bpm, first, start, end, bars}], con `start` y `end` en s desde el primer
        pulso de la toma (sin la cuenta atrás) y `bars` los compases (con decimales) que alcanzaron a sonar."""
        pb = self.meter.per_bar
        out = []
        for i, s in enumerate(self.segments):
            t_start = self._t0[i]
            t_end = self._t0[i + 1] if i + 1 < len(self.segments) else float("inf")
            t_end = min(t_end, end_s + self.lead)
            if t_end <= t_start + 1e-9:
                break
            bars = (t_end - t_start) / (pb * self._dur[i])
            out.append({"step": s.step, "bpm": s.bpm, "first": self._k0[i], "start": t_start - self.lead,
                        "end": t_end - self.lead, "bars": bars})
        return out

    def with_future(self, c: int, segments: Sequence[Segment]) -> "MetronomeLine":
        """Otra línea igual hasta el compás que empieza en el hueco `c` y, desde él, con `segments`. Lo anterior no cambia."""
        pb = self.meter.per_bar
        if c <= 0 or c % pb:
            raise ValueError("El cambio tiene que ser en la línea de un compás de la toma.")
        kept = []
        for seg, k0 in zip(self.segments, self._k0):
            if k0 >= c:
                break
            end = None if seg.bars is None else k0 + seg.bars * pb
            kept.append(seg if end is not None and end <= c else Segment(seg.bpm, (c - k0) // pb, seg.step))
        return MetronomeLine(self.meter, kept + list(segments), self.count_in)

    def fastest_slot(self) -> float:
        """El hueco más corto de la línea (s): decide si los ataques se pueden distinguir."""
        return min(self._dur)


# ───────────────────────────── el audio del clic ─────────────────────────────
class ClickVoices:
    """Los sonidos del clic ya sintetizados a la frecuencia de la tarjeta de audio."""

    def __init__(self, sr: int):
        self.sr = int(sr)
        self._waves = {name: synth(name, self.sr) for name in SOUNDS}
        self.max_len = max(len(w) for w in self._waves.values())

    def wave(self, name: str) -> np.ndarray:
        return self._waves.get(name, self._waves[SILENCE])


def render_click(line: MetronomeLine, settings: ClickSettings, voices: ClickVoices, a: int, n: int) -> np.ndarray:
    """Audio mono (float32, -1..1) de las muestras [a, a+n) de la línea (la muestra 0 es el principio de la línea).

    Cada hueco suena con el sonido y el volumen de su casilla en el compás; los sonidos que empezaron en un bloque anterior y siguen
    sonando se continúan, así que cortar el audio por donde se quiera da el mismo resultado."""
    out = np.zeros(max(int(n), 0), dtype=np.float32)
    if len(out) == 0:
        return out
    sr = voices.sr
    for k, t in line.slots_between((a - voices.max_len) / sr, (a + n) / sr):
        cell = settings.cell(k)
        if cell.sound == SILENCE or cell.volume <= 0:
            continue
        w = voices.wave(cell.sound)
        s = int(round(t * sr))                              # muestra en que empieza este clic
        lo, hi = max(s, a), min(s + len(w), a + n)
        if hi > lo:
            out[lo - a:hi - a] += w[lo - s:hi - s] * (cell.volume / 100.0)
    return np.clip(out, -1.0, 1.0)
