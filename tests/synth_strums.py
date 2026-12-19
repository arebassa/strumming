"""Rasgueos sintéticos con el instante verdadero conocido, para probar el detector de ataques (el modelo del guion de precisión de la fase 4):
seis cuerdas Karplus-Strong repartidas en unos milisegundos, con el «chasquido» de la púa, bajadas y subidas alternas y ruido de fondo."""
from __future__ import annotations

import functools

import numpy as np

STRINGS = [82.4, 110.0, 146.8, 196.0, 246.9, 329.6]


def _lfilter_ks(x: np.ndarray, n: int, decay: float = 0.996) -> np.ndarray:
    """Karplus-Strong: y[k] = x[k] + 0,5·decay·(y[k−n] + y[k−n−1]); por bloques de n muestras, que dependen solo del anterior."""
    c = 0.5 * decay
    y = np.zeros(len(x) + 2 * n + 2)
    y[: len(x)] = x
    for s in range(n + 1, len(x), n):
        e = min(s + n, len(x))
        y[s:e] += c * (y[s - n: e - n] + y[s - n - 1: e - n - 1])
    return y[: len(x)]


def pluck(freq: float, dur: float, sr: int, rng, decay: float = 0.996) -> np.ndarray:
    n = int(round(sr / freq)); total = int(sr * dur)
    x = np.zeros(total); x[:n] = rng.uniform(-1, 1, n)
    return _lfilter_ks(x, n, decay)


def attack_noise(sr: int, rng, ms: float = 18.0, tau_ms: float = 5.0) -> np.ndarray:
    """El «chasquido» de la púa sobre la cuerda: ruido de banda ancha que se apaga en unos milisegundos."""
    n = int(sr * ms / 1000); t = np.arange(n) / sr
    x = rng.normal(0, 1, n) * np.exp(-t / (tau_ms / 1000))
    return x / np.max(np.abs(x))


def strum(delay_s: float, up: bool, sr: int, rng, dur: float = 0.6, decay: float = 0.996) -> np.ndarray:
    order = STRINGS[::-1] if up else STRINGS
    out = np.zeros(int(sr * (dur + delay_s * 6)) + 10)
    for i, f in enumerate(order):
        s = pluck(f, dur, sr, rng, decay) * rng.uniform(0.75, 1.0)
        k = attack_noise(sr, rng) * rng.uniform(0.35, 0.6) * np.max(np.abs(s))
        s[: len(k)] += k
        o = int(round(sr * delay_s * i))
        out[o: o + len(s)] += s
    return out / np.max(np.abs(out)) * (0.55 if up else 0.9)


@functools.lru_cache(maxsize=32)
def make(n: int, sr: int = 48000, delay_s: float = 0.006, noise_db: float = -55.0, seed: int = 11, interval: float = 0.55,
         gain: float = 0.5, jitter: float = 0.04, lead_s: float = 1.0, decay: float = 0.996):
    """`n` rasgueos (bajada, subida, bajada…), uno cada `interval` s con ±`jitter`; devuelve (señal, instantes verdaderos en muestras)."""
    rng = np.random.default_rng(seed)
    total = int(sr * (lead_s + n * interval + 1.5))
    y = np.zeros(total); truth = []
    for k in range(n):
        t0 = lead_s + k * interval + rng.uniform(-jitter, jitter)
        s = strum(delay_s, k % 2 == 1, sr, rng, decay=decay)
        o = int(round(t0 * sr)); y[o: o + len(s)] += s[: total - o]
        truth.append(o)
    y *= gain
    y += rng.normal(0, 10 ** (noise_db / 20), total)
    return y.astype(np.float32), np.array(truth)
