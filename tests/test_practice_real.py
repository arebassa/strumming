"""Pruebas con las librerías de verdad (Rubber Band, y Demucs si se pide). Se saltan solas si no están."""
import os
import subprocess
from pathlib import Path

import numpy as np
import pytest

from strumming.adapters import rubberband_live
from strumming.application.live_player import LivePlayer

needs_rb = pytest.mark.skipif(not rubberband_live.available(), reason="falta la librería de Rubber Band")
SR = 44100


def sine(freq, seconds):
    t = np.arange(int(seconds * SR)) / SR
    x = (0.5 * np.sin(2 * np.pi * freq * t)).astype(np.float32)
    return np.stack([x, x], axis=1)


def freq_of(x):
    x = x[:, 0] * np.hanning(len(x))
    return np.abs(np.fft.rfft(x)).argmax() * SR / len(x)


@needs_rb
def test_real_stretcher_keeps_pitch_and_slows_down_while_changing_speed():
    p = LivePlayer(rubberband_live.RubberBandStream(SR, 2), {"guitar": sine(440, 12)}, SR)
    p.set_gains({"guitar": 1.0}); p.set_speed(0.6); p.play()
    blocks = [p.render(512) for _ in range(int(3 * SR / 512))]
    y = np.concatenate(blocks)
    assert abs(freq_of(y[SR // 2:]) - 440) < 8                       # el tono no baja (a 0,6 sin conservarlo daría 264 Hz)
    assert abs(p.position - 3 * 0.6) < 0.15                          # tres segundos reales = 1,8 s de canción
    p.set_speed(0.8)
    for _ in range(int(2 * SR / 512)):
        p.render(512)
    assert abs(p.position - (1.8 + 1.6)) < 0.2                       # el cambio de velocidad se aplica sin parar el audio
    assert p.latency_s < 0.1


@needs_rb
def test_real_stretcher_loops_and_clicks():
    p = LivePlayer(rubberband_live.RubberBandStream(SR, 2), {"guitar": sine(330, 12)}, SR,
                   click_wave=lambda s: np.ones(100, np.float32))
    p.set_gains({"guitar": 0.0, "click": 1.0}); p.set_clicks([(5.5, "a", 100)])
    p.set_loop((5.0, 7.0)); p.seek(5.0); p.play()
    for _ in range(int(5 * SR / 512)):
        p.render(512)
    assert p.wraps == 2 and 5.0 <= p.position <= 7.0


@pytest.mark.skipif(not os.environ.get("STRUMMING_TEST_STEMS"), reason="STRUMMING_TEST_STEMS=<intérprete con demucs> para probar la separación real")
def test_real_separation(tmp_path, monkeypatch):
    from strumming.adapters.demucs_stems import DemucsStems
    monkeypatch.setenv("STRUMMING_STEMS_PYTHON", os.environ["STRUMMING_TEST_STEMS"])
    video = tmp_path / "tono.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=220:duration=6", "-ac", "2", "-ar", "44100", str(video)], check=True)
    d = DemucsStems(lambda p: -20.0, cache_dir=tmp_path / "cache")
    assert d.installed()
    seen = []
    out = d.separate(video, video, lambda m, f: seen.append(f))
    assert out.tracks and set(out.tracks) <= {"bass", "drums", "guitar", "other", "piano", "vocals"} and max(seen) == 1.0
    assert all(p.exists() for p in out.tracks.values()) and set(out.present) <= set(out.tracks)    # solo se guardan los que suenan (más de -80 dB)
    assert d.cached(video) is not None
