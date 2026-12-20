"""Detección de ataques (rasgueos) en directo: marca el instante en que EMPIEZA a sonar cada uno, no su punto más fuerte.

Es propia (y no la de `librosa`) porque tiene que ser causal, trabajar por bloques sin ver el futuro más que unos milisegundos y marcar el
comienzo del ataque con una precisión de pocos milisegundos; la de `librosa` mira en pasos de 6 ms y necesita la señal entera.

Cómo funciona: un filtro paso alto (los ataques de la púa son ruido de banda ancha y lo que suena de una cuerda ya pulsada vive en graves), la
energía de los próximos ~1,5 ms frente a la de los 40 ms anteriores (en decibelios), un umbral de subida y un suelo absoluto (el zumbido no
cuenta), un tiempo de reposo entre ataques y, al final, un ajuste fino que busca la primera muestra del ataque dentro de la ventana donde saltó.
Solo usa numpy: el dominio no depende de scipy."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import List, Optional

import numpy as np


@dataclass(frozen=True)
class DetectorParams:
    """Lo que se ajusta con la guitarra de verdad (fase 4 del PRD 0020). Los valores de partida salen de rasgueos sintéticos."""
    highpass_hz: float = 1500.0       # por debajo de esto, lo que suena de las cuerdas ya pulsadas
    forward_s: float = 0.0015         # ventana corta tras el instante
    back_s: float = 0.040             # ventana larga antes del instante
    gap_s: float = 0.001              # hueco entre las dos ventanas
    rise_db: float = 7.0              # cuánto tiene que subir la energía de golpe para contar como ataque (con 9 dB se pierden las subidas tras una bajada que aún suena; con 6 se parte un rasgueo lento en dos)
    floor: float = 0.0015             # amplitud eficaz mínima (en la banda alta) de un ataque: por debajo es zumbido o ruido de fondo
    refractory_s: float = 0.060       # tiempo de reposo: dos ataques más juntos cuentan como uno
    bias_s: float = 0.0               # lo que se resta a lo marcado (calibrado con rasgueos sintéticos y con la guitarra)
    attack_fraction: float = 0.25     # el ataque empieza donde la señal filtrada llega a esta fracción de su máximo en la ventana


def _highpass_taps(cutoff_hz: float, sr: int, half: int) -> np.ndarray:
    """Filtro paso alto de fase lineal (sinc con ventana de Kaiser) de 2·half+1 coeficientes."""
    n = np.arange(-half, half + 1)
    fc = min(cutoff_hz, 0.45 * sr) / sr
    low = 2 * fc * np.sinc(2 * fc * n) * np.kaiser(2 * half + 1, 5.0)
    low /= low.sum()
    hp = -low
    hp[half] += 1.0
    return hp


class OnsetDetector:
    """Recibe la guitarra bloque a bloque (consecutivos) y va dando las muestras en las que empieza cada ataque.

    Un ataque se conoce unos 3–4 ms después de que empiece (lo que mira al futuro); `process` lo devuelve en cuanto lo sabe."""

    def __init__(self, sr: int, params: Optional[DetectorParams] = None, refractory_s: Optional[float] = None):
        self.sr = int(sr)
        self.params = params or DetectorParams()
        self.refractory_s = self.params.refractory_s if refractory_s is None else min(self.params.refractory_s, float(refractory_s))
        p = self.params
        self._h = max(2, int(round(0.001 * self.sr)))                       # medio filtro: ~1 ms
        self._taps = _highpass_taps(p.highpass_hz, self.sr, self._h)
        self._A = max(1, int(round(p.forward_s * self.sr)))
        self._B = max(1, int(round(p.back_s * self.sr)))
        self._G = int(round(p.gap_s * self.sr))
        self._bias = int(round(p.bias_s * self.sr))
        self._keep = self._B + self._G + self._h + 16                       # lo que hay que conservar antes de lo pendiente
        self._ratio = 10.0 ** (p.rise_db / 10.0)
        self._floor2 = p.floor * p.floor
        self.reset()

    def reset(self) -> None:
        self._raw = np.zeros(0)
        self._raw0 = 0                      # índice absoluto de `_raw[0]`
        self._next = 0                      # primera posición cuyo veredicto falta
        self._prev_above = False
        self._last = -10 ** 12              # último ataque aceptado (índice absoluto)
        self._warm = 0                      # hasta aquí no hay historia suficiente: lo que suena al abrir no es un ataque
        self._started = False

    def set_refractory(self, seconds: float) -> None:
        self.refractory_s = min(self.params.refractory_s, float(seconds))

    def process(self, block: np.ndarray, start: int) -> List[int]:
        """`block` empieza en la muestra absoluta `start` y continúa donde acabó el anterior. Devuelve las muestras (absolutas) en las que
        empezó cada ataque que ya se puede asegurar, en orden."""
        block = np.asarray(block, dtype=np.float64)
        if block.size == 0:
            return []
        if not self._started:
            self._raw0 = self._next = int(start)
            self._warm = int(start) + self._B + self._G
            self._raw = block.copy()
            self._started = True
        else:
            end = self._raw0 + len(self._raw)
            if start > end:                                                  # faltó un trozo: se rellena con silencio
                gap = int(start - end)
                if gap > self.sr:                                            # demasiado: se empieza de nuevo
                    self.reset()
                    return self.process(block, start)
                block = np.concatenate([np.zeros(gap), block])
            elif start < end:
                block = block[int(end - start):]
            self._raw = np.concatenate([self._raw, block])
        A, B, G, h = self._A, self._B, self._G, self._h
        end_abs = self._raw0 + len(self._raw)
        last = end_abs - 2 * A - h                                           # hasta aquí se puede decidir (falta futuro para lo demás)
        out: List[int] = []
        if last > self._next:
            y = np.convolve(self._raw, self._taps, mode="same")
            p = y * y
            c = np.concatenate([[0.0], np.cumsum(p)])
            idx = np.arange(self._next, last) - self._raw0
            fwd = (c[idx + A] - c[idx]) / A
            bwd = (c[np.maximum(idx - G, 0)] - c[np.maximum(idx - G - B, 0)]) / B
            above = (fwd > self._floor2) & (fwd > bwd * self._ratio) & (idx + self._raw0 >= self._warm)
            starts = np.flatnonzero(above & ~np.concatenate([[self._prev_above], above[:-1]]))
            refractory = int(round(self.refractory_s * self.sr))
            for s in starts:
                n0 = int(idx[s])
                seg = np.abs(y[n0: n0 + 2 * A])
                m = n0 + int(np.argmax(seg >= self.params.attack_fraction * seg.max()))
                pos = self._raw0 + m - self._bias
                if pos - self._last >= refractory:
                    out.append(pos)
                    self._last = pos
            self._prev_above = bool(above[-1])
            self._next = last
        drop = self._next - self._keep - self._raw0                          # lo de antes que ya no hace falta
        if drop > 0:
            self._raw = self._raw[drop:]
            self._raw0 += drop
        return out
