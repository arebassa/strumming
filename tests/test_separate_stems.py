import json
from pathlib import Path

import pytest

from strumming.adapters.demucs_stems import MODEL, DemucsStems
from strumming.application.errors import StemsUnavailable
from strumming.application.separate_stems import SeparateStems
from strumming.domain.practice import StemSet


class FakeMedia:
    def __init__(self):
        self.extracted = []

    def extract_audio(self, video, wav, **kw):
        self.extracted.append((video, kw))
        Path(wav).write_bytes(b"x")


class FakeSeparator:
    def __init__(self, ok=True, hit=None):
        self.ok, self.hit, self.calls = ok, hit, 0

    def available(self):
        return self.ok

    def cached(self, video):
        return self.hit

    def separate(self, video, wav, progress, cancel=None):
        self.calls += 1
        progress("x", 0.5)
        return StemSet(Path("/s"), {"guitar": Path("/s/guitar.wav")}, {"guitar": -20.0, "drums": -85.0})


def test_cached_stems_are_reused_without_separating():
    hit = StemSet(Path("/c"), {}, {"guitar": -20.0})
    sep = FakeSeparator(hit=hit)
    media = FakeMedia()
    assert SeparateStems(media, sep, object()).run("v.mov") is hit
    assert sep.calls == 0 and not media.extracted


def test_separates_the_first_audio_stream_and_reports_progress():
    sep, media, seen = FakeSeparator(), FakeMedia(), []
    out = SeparateStems(media, sep, object()).run("v.mov", lambda m, f: seen.append(f))
    assert sep.calls == 1 and media.extracted[0][1] == {"first_stream": True}
    assert out.present == ["guitar"] and seen[0] == 0.0 and 0.5 in seen


def test_without_dependencies_it_asks_for_installation():
    with pytest.raises(StemsUnavailable):
        SeparateStems(FakeMedia(), FakeSeparator(ok=False), object()).run("v.mov")


def test_demucs_cache_roundtrip_and_invalidation(tmp_path):
    video = tmp_path / "song.mov"; video.write_bytes(b"abc")
    d = DemucsStems(lambda p: -20.0, cache_dir=tmp_path / "cache")
    assert d.cached(video) is None
    folder = d.folder(video); folder.mkdir(parents=True)
    for n in ("guitar", "vocals"):
        (folder / f"{n}.wav").write_bytes(b"w")
    (folder / "stems.json").write_text(json.dumps({"model": MODEL, "keep_db": -80.0, "levels": {"guitar": -19.5, "vocals": -25.0}}))
    hit = d.cached(video)
    assert hit and hit.present == ["guitar", "vocals"] and hit.tracks["guitar"].name == "guitar.wav"
    video.write_bytes(b"abcd")                                   # otro vídeo (cambia el tamaño) = otra caché
    assert d.cached(video) is None
    video.write_bytes(b"abc")
    (folder / "guitar.wav").unlink()                             # falta un archivo = no vale
    assert d.cached(video) is None
    (folder / "guitar.wav").write_bytes(b"w")
    (folder / "stems.json").write_text(json.dumps({"model": MODEL, "levels": {"guitar": -19.5}}))
    assert d.cached(video) is None                               # guardada con otro umbral de descarte (antes -60) = se vuelve a separar
    (folder / "stems.json").write_text(json.dumps({"model": "otro", "keep_db": -80.0, "levels": {"guitar": -19.5}}))
    assert d.cached(video) is None                               # otro modelo = no vale


def test_demucs_not_installed_by_default(tmp_path, monkeypatch):
    monkeypatch.setenv("STRUMMING_STEMS_PYTHON", str(tmp_path / "no-existe"))
    d = DemucsStems(lambda p: -20.0, cache_dir=tmp_path)
    assert not d.installed() and not d.available()
    assert "MB" in d.size_hint()
