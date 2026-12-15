"""Adaptadores con librosa: extracción del audio, ataques (puerto `AudioAnalyzer`) y tempo (puerto `TempoEstimator`).

El audio se extrae con ffmpeg; librosa solo lo analiza."""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from typing import Optional

import librosa
import numpy as np

from ..domain.models import Grid, Strum

SR = 22050
HOP = 128


class LibrosaAudio:
    """Implementa `AudioAnalyzer`."""

    def load(self, video: str | Path) -> np.ndarray:
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "a.wav"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vn",
                            "-ac", "1", "-ar", str(SR), str(wav)], check=True)
            y, _ = librosa.load(wav, sr=SR, mono=True)
        return y

    def onset_envelope(self, y: np.ndarray) -> np.ndarray:
        return librosa.onset.onset_strength(y=y, sr=SR, hop_length=HOP, aggregate=np.median)

    def envelope_times(self, env: np.ndarray) -> np.ndarray:
        return np.arange(len(env)) * HOP / SR

    def detect_onsets(self, y: np.ndarray, delta: float = 0.25, wait_s: float = 0.06) -> np.ndarray:
        """Instantes (s) de los ataques del audio."""
        env = self.onset_envelope(y)
        frames = librosa.onset.onset_detect(
            onset_envelope=env, sr=SR, hop_length=HOP, backtrack=False,
            delta=delta, wait=max(1, int(wait_s * SR / HOP)))
        return librosa.frames_to_time(frames, sr=SR, hop_length=HOP)


class LibrosaTempo:
    """Implementa `TempoEstimator` con `librosa.beat.beat_track` sobre el audio (compás 4/4 y corcheas).

    Sin audio disponible usa `fallback` (por defecto, el método de los rasgueos)."""
    name = "librosa"
    label = "librosa (beat_track sobre el audio)"
    tip = "Tempo del audio con librosa; compás 4/4 y corcheas. Útil para comparar con el método de los rasgueos."

    def __init__(self, audio: Optional[LibrosaAudio] = None, fallback=None):
        self.audio = audio or LibrosaAudio()
        self.fallback = fallback

    def estimate(self, strums: list[Strum], video=None, y: Optional[np.ndarray] = None) -> Optional[Grid]:
        if y is None and video is not None:
            y = self.audio.load(video)
        if y is None:
            return self.fallback.estimate(strums) if self.fallback else None
        tempo, beats = librosa.beat.beat_track(y=y, sr=SR, hop_length=HOP, units="time")
        bpm = float(np.atleast_1d(tempo)[0])
        if bpm <= 0 or len(beats) == 0:
            return self.fallback.estimate(strums) if self.fallback else None
        while bpm > 160:                       # misma ventana que el método de los rasgueos: el usuario ajusta la octava si hace falta
            bpm /= 2
        while bpm < 60:
            bpm *= 2
        return Grid(bpm=round(bpm, 2), beats_per_bar=4, first_beat=float(beats[0]), subdivisions=2)
