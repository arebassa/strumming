"""Motores intercambiables: estirado del audio y método de tempo (se eligen por nombre, con valor por defecto)."""
import subprocess
from pathlib import Path

import numpy as np
import pytest

from strumming import engines
from strumming.domain.models import Grid, Strum


@pytest.fixture(autouse=True)
def _defaults():
    yield
    for k in (engines.STRETCH, engines.TEMPO):
        engines.select(k, None)
    engines._REGISTRY[engines.STRETCH].pop("fake", None)
    engines._REGISTRY[engines.TEMPO].pop("fake", None)


def test_defaults_choices_and_unknown_names_fall_back():
    assert engines.selected(engines.STRETCH) == "rubberband" and engines.selected(engines.TEMPO) == "strokes"
    assert {e.name for e in engines.choices(engines.STRETCH)} >= {"rubberband", "ffmpeg-atempo"}
    assert {e.name for e in engines.choices(engines.TEMPO)} >= {"strokes", "librosa"}
    assert engines.select(engines.STRETCH, "ffmpeg-atempo") == "ffmpeg-atempo"
    assert engines.select(engines.STRETCH, "no-existe") == "rubberband"
    assert engines.select(engines.TEMPO, None) == "strokes"


def test_a_new_stretch_engine_is_used_by_slow_audio_without_touching_anything_else(tmp_path, monkeypatch):
    from strumming import slowdown
    calls = []
    engines.register(engines.STRETCH, "fake", "Falso", lambda i, o, s: calls.append((i.name, o.name, s)) or o.write_bytes(b"x"))
    engines.select(engines.STRETCH, "fake")
    monkeypatch.setattr(slowdown.subprocess, "run", lambda *a, **k: None)           # no se ejecuta ffmpeg
    out = slowdown.slow_audio(tmp_path / "v.mp4", 0.5, tmp_path)
    assert calls == [("a.wav", "a_slow.wav", 0.5)] and out.name == "a_slow.wav"


def test_cache_key_depends_on_the_stretch_engine_only_when_it_is_not_the_default(tmp_path):
    from strumming import slowdown
    v = tmp_path / "v.mp4"; v.write_bytes(b"1234")
    base = slowdown._cache_key(v, 0.5)
    assert slowdown._cache_key(v, 0.5) == base
    engines.select(engines.STRETCH, "ffmpeg-atempo")
    assert slowdown._cache_key(v, 0.5) != base
    engines.select(engines.STRETCH, "rubberband")
    assert slowdown._cache_key(v, 0.5) == base                                   # la caché de siempre sigue valiendo


def test_atempo_chain_stays_in_the_range_ffmpeg_accepts():
    for speed in (0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.3, 4.0):
        parts = [float(p.split("=")[1]) for p in engines.atempo_chain(speed).split(",")]
        assert all(0.5 <= p <= 2.0 for p in parts) and abs(np.prod(parts) - speed) < 1e-4


def test_ffmpeg_atempo_engine_really_stretches_a_wav(tmp_path):
    import soundfile as sf
    src, dst = tmp_path / "in.wav", tmp_path / "out.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=2", str(src)], check=True)
    engines.select(engines.STRETCH, "ffmpeg-atempo")
    engines.stretch_audio(src, dst, 0.5)
    assert abs(sf.info(str(dst)).duration - 4.0) < 0.1


def test_tempo_methods_are_selected_by_name_and_fall_back_without_audio():
    strums = [Strum(0.5 * i) for i in range(16)]
    g = engines.estimate_grid(strums)
    from strumming.domain.grid import estimate_grid
    assert g is not None and g == estimate_grid(strums)                           # método por defecto: los rasgueos
    engines.register(engines.TEMPO, "fake", "Falso", lambda s, v=None, y=None: Grid(bpm=77.0))
    engines.select(engines.TEMPO, "fake")
    assert engines.estimate_grid(strums).bpm == 77.0
    engines.select(engines.TEMPO, "librosa")
    assert engines.estimate_grid(strums).bpm == g.bpm                             # sin audio, librosa usa el método de los rasgueos


def test_librosa_tempo_finds_the_beat_of_a_click_track():
    import librosa
    from strumming import audio
    bpm = 100.0
    times = np.arange(0.5, 14.0, 60.0 / bpm)
    y = librosa.clicks(times=times, sr=audio.SR, length=int(15 * audio.SR))
    g = engines._from_librosa([], y=y)
    assert abs(g.bpm - bpm) < 3 and g.subdivisions == 2 and g.beats_per_bar == 4
    assert abs(g.first_beat - 0.5) < 0.1


def test_cli_exposes_the_engine_choices(capsys):
    from strumming import cli
    with pytest.raises(SystemExit):
        cli.main(["analyze", "x.mp4", "--tempo", "inventado"])
    assert "invalid choice" in capsys.readouterr().err
