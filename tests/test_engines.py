"""Adaptadores intercambiables (estirado del audio y tempo) y raíz de composición: se eligen por nombre, con valor por defecto."""
import subprocess

import numpy as np
import pytest

from strumming import bootstrap
from strumming.adapters.ffmpeg_atempo import atempo_chain
from strumming.adapters.librosa_audio import LibrosaTempo
from strumming.domain.models import Grid, Strum


@pytest.fixture(autouse=True)
def _defaults():
    yield
    for k in (bootstrap.STRETCH, bootstrap.TEMPO):
        bootstrap.select(k, None)
    bootstrap.REGISTRY[bootstrap.STRETCH].pop("fake", None)
    bootstrap.REGISTRY[bootstrap.TEMPO].pop("fake", None)


class FakeStretcher:
    name, label, tip = "fake", "Falso", ""

    def __init__(self):
        self.calls = []

    def stretch(self, wav_in, wav_out, speed):
        self.calls.append((wav_in.name, wav_out.name, speed)); wav_out.write_bytes(b"x")


class FakeMedia:
    def extract_audio(self, video, wav, **k):
        wav.write_bytes(b"w")


def test_defaults_choices_and_unknown_names_fall_back():
    assert bootstrap.selected(bootstrap.STRETCH) == "rubberband" and bootstrap.selected(bootstrap.TEMPO) == "strokes"
    assert {e.name for e in bootstrap.choices(bootstrap.STRETCH)} >= {"rubberband", "ffmpeg-atempo"}
    assert {e.name for e in bootstrap.choices(bootstrap.TEMPO)} >= {"strokes", "librosa"}
    assert bootstrap.select(bootstrap.STRETCH, "ffmpeg-atempo") == "ffmpeg-atempo"
    assert bootstrap.select(bootstrap.STRETCH, "no-existe") == "rubberband"
    assert bootstrap.select(bootstrap.TEMPO, None) == "strokes"


def test_services_follow_the_selected_adapters():
    s0 = bootstrap.services()
    assert s0.stretcher.name == "rubberband" and s0.tempo.name == "strokes" and bootstrap.services() is s0
    bootstrap.select(bootstrap.STRETCH, "ffmpeg-atempo")
    s1 = bootstrap.services()
    assert s1 is not s0 and s1.stretcher.name == "ffmpeg-atempo" and s1.slow_video.stretcher.name == "ffmpeg-atempo"
    assert s1.export_video.stretcher.name == "ffmpeg-atempo"


def test_a_new_stretcher_is_used_by_slow_audio_without_touching_anything_else(tmp_path):
    from strumming.application.slow_video import SlowVideo
    fake = FakeStretcher()
    sv = SlowVideo(probe=None, media=FakeMedia(), stretcher=fake, default_stretcher="rubberband")
    out = sv.slow_audio(tmp_path / "v.mp4", 0.5, tmp_path)
    assert fake.calls == [("a.wav", "a_slow.wav", 0.5)] and out.name == "a_slow.wav"


def test_cache_key_depends_on_the_stretcher_only_when_it_is_not_the_default(tmp_path):
    from strumming.application.slow_video import SlowVideo
    v = tmp_path / "v.mp4"; v.write_bytes(b"1234")
    mk = lambda name: SlowVideo(None, None, type("S", (), {"name": name})(), "rubberband")
    base = mk("rubberband").cache_key(v, 0.5)
    assert mk("rubberband").cache_key(v, 0.5) == base                              # la caché de siempre sigue valiendo
    assert mk("ffmpeg-atempo").cache_key(v, 0.5) != base


def test_atempo_chain_stays_in_the_range_ffmpeg_accepts():
    for speed in (0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.3, 4.0):
        parts = [float(p.split("=")[1]) for p in atempo_chain(speed).split(",")]
        assert all(0.5 <= p <= 2.0 for p in parts) and abs(np.prod(parts) - speed) < 1e-4


def test_ffmpeg_atempo_adapter_really_stretches_a_wav(tmp_path):
    import soundfile as sf
    src, dst = tmp_path / "in.wav", tmp_path / "out.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=2", str(src)], check=True)
    bootstrap.REGISTRY[bootstrap.STRETCH]["ffmpeg-atempo"].stretch(src, dst, 0.5)
    assert abs(sf.info(str(dst)).duration - 4.0) < 0.1


def test_tempo_adapters_are_selected_by_name_and_librosa_falls_back_without_audio():
    from strumming.domain.grid import estimate_grid
    strums = [Strum(0.5 * i) for i in range(16)]
    g = bootstrap.services().tempo.estimate(strums)
    assert g is not None and g == estimate_grid(strums)                           # método por defecto: los rasgueos

    class Fake:
        name, label, tip = "fake", "Falso", ""
        def estimate(self, strums, video=None, y=None):
            return Grid(bpm=77.0)
    bootstrap.REGISTRY[bootstrap.TEMPO]["fake"] = Fake()
    bootstrap.select(bootstrap.TEMPO, "fake")
    assert bootstrap.services().tempo.estimate(strums).bpm == 77.0
    bootstrap.select(bootstrap.TEMPO, "librosa")
    assert bootstrap.services().tempo.estimate(strums).bpm == g.bpm               # sin audio, librosa usa el método de los rasgueos


def test_librosa_tempo_finds_the_beat_of_a_click_track():
    import librosa
    from strumming.adapters.librosa_audio import SR
    bpm = 100.0
    times = np.arange(0.5, 14.0, 60.0 / bpm)
    y = librosa.clicks(times=times, sr=SR, length=int(15 * SR))
    g = LibrosaTempo().estimate([], y=y)
    assert abs(g.bpm - bpm) < 3 and g.subdivisions == 2 and g.beats_per_bar == 4
    assert abs(g.first_beat - 0.5) < 0.1


def test_cli_exposes_the_adapter_choices(capsys):
    from strumming.adapters import cli
    with pytest.raises(SystemExit):
        cli.main(["analyze", "x.mp4", "--tempo", "inventado"])
    assert "invalid choice" in capsys.readouterr().err
