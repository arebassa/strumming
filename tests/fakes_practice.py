"""Piezas falsas de la Práctica para las pruebas: un estirador por remuestreo (cambia el tono, pero sirve para el tiempo)."""
import numpy as np


class FakeStretcher:
    def __init__(self, latency: int = 0):
        self.latency = latency
        self.ratio = 1.0
        self.queue = np.zeros((0, 2), np.float32)
        self.pushed = 0

    def set_time_ratio(self, ratio):
        self.ratio = ratio

    def required(self):
        return 8

    def push(self, block):
        n = len(block)
        self.pushed += n
        m = max(int(round(n * self.ratio)), 1)
        x = np.linspace(0, n - 1, m)
        res = np.stack([np.interp(x, np.arange(n), block[:, c]) for c in range(2)], axis=1).astype(np.float32)
        self.queue = np.concatenate([self.queue, res])

    def available(self):
        return len(self.queue)

    def pull(self, frames):
        out, self.queue = self.queue[:frames], self.queue[frames:]
        return out

    def reset(self):
        self.queue = np.zeros((0, 2), np.float32)


def ramp_track(seconds: float, sr: int = 100) -> np.ndarray:
    """Pista cuyo valor es el instante (s): así se ve qué trozo de la canción se está sirviendo."""
    n = int(seconds * sr)
    t = (np.arange(n) / sr).astype(np.float32)
    return np.stack([t, t], axis=1)
