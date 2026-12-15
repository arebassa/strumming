"""Adaptador `AudioFiles` con soundfile: leer, mezclar, unir y medir los WAV de los stems."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

import numpy as np
import soundfile as sf


def _stereo(x: np.ndarray) -> np.ndarray:
    x = x.astype(np.float32, copy=False)
    if x.ndim == 1:
        x = x[:, None]
    return np.repeat(x, 2, axis=1) if x.shape[1] == 1 else x[:, :2]


class SoundFileAudio:
    def level_db(self, wav: Path) -> float:
        """Nivel RMS (dB) de un WAV, leído por trozos (los stems pesan decenas de MB)."""
        total, n = 0.0, 0
        with sf.SoundFile(str(wav)) as f:
            for block in f.blocks(blocksize=1 << 18, dtype="float32"):
                total += float(np.sum(block.astype(np.float64) ** 2))
                n += block.size
        return float(20 * np.log10(np.sqrt(total / max(n, 1)) + 1e-9))

    def load(self, path: Path) -> tuple[np.ndarray, int]:
        x, sr = sf.read(str(path), dtype="float32", always_2d=True)
        return _stereo(x), int(sr)

    def mix(self, gains: dict[Path, float], out: Path, start: float = 0.0, span: Optional[float] = None) -> Path:
        acc, sr = None, 44100
        for path, g in gains.items():
            if g <= 0:
                continue
            x, sr = self.load(Path(path))
            a = int(start * sr)
            x = x[a:a + int(span * sr)] if span else x[a:]
            acc = x * g if acc is None else _sum(acc, x * g)
        if acc is None:
            first = Path(next(iter(gains)))
            _, sr = self.load(first)
            acc = np.zeros((int((span or 1.0) * sr), 2), np.float32)
        sf.write(str(out), np.clip(acc, -1.0, 1.0), sr, subtype="PCM_24")
        return out

    def fit(self, wav: Path, seconds: float, out: Path) -> Path:
        x, sr = self.load(Path(wav))
        n = int(round(seconds * sr))
        y = x[:n] if len(x) >= n else np.concatenate([x, np.zeros((n - len(x), 2), np.float32)])
        sf.write(str(out), y, sr, subtype="PCM_24")
        return out

    def concat(self, parts: list[Path], out: Path) -> Path:
        chunks, sr0 = [], None
        for p in parts:
            x, sr = self.load(Path(p))
            sr0 = sr0 or sr
            chunks.append(x)
        sf.write(str(out), np.concatenate(chunks) if chunks else np.zeros((1, 2), np.float32), sr0 or 44100, subtype="PCM_24")
        return out


def _sum(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    n = max(len(a), len(b))
    out = np.zeros((n, 2), np.float32)
    out[:len(a)] += a
    out[:len(b)] += b
    return out
