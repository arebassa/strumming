"""Extracción de audio y detección de ataques (rasgueos sonoros)."""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

import librosa
import numpy as np

SR = 22050
HOP = 128


def load_audio(video: str | Path) -> np.ndarray:
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "a.wav"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vn",
                        "-ac", "1", "-ar", str(SR), str(wav)], check=True)
        y, _ = librosa.load(wav, sr=SR, mono=True)
    return y


def onset_envelope(y: np.ndarray) -> np.ndarray:
    return librosa.onset.onset_strength(y=y, sr=SR, hop_length=HOP, aggregate=np.median)


def detect_onsets(y: np.ndarray, delta: float = 0.25, wait_s: float = 0.06) -> np.ndarray:
    """Instantes (s) de los ataques del audio."""
    env = onset_envelope(y)
    frames = librosa.onset.onset_detect(
        onset_envelope=env, sr=SR, hop_length=HOP, backtrack=False,
        delta=delta, wait=max(1, int(wait_s * SR / HOP)))
    return librosa.frames_to_time(frames, sr=SR, hop_length=HOP)
