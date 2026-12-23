"""«strumming export» (PRD 0023): desde fuera, con un vídeo sintético."""
import dataclasses
import hashlib
import json
import os
import shutil

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import QSettings  # noqa: E402

from strumming import bootstrap  # noqa: E402
from strumming.adapters.cli import main  # noqa: E402
from strumming.adapters.gui.overlay import OverlayConfig  # noqa: E402
from strumming.domain.models import Analysis, Chord, Grid, Strum  # noqa: E402


@pytest.fixture
def song(tone_video, tmp_path):
    video = tmp_path / "cancion.mp4"
    shutil.copy(tone_video, video)
    a = Analysis(str(video), 4.0, 30.0, [Strum(i * 0.25, "sonoro", "down" if i % 2 == 0 else "up") for i in range(16)], Grid(120.0, 4, 0.0, 2))
    a.chords = [Chord(0.0, "C"), Chord(2.02, "G")]
    bootstrap.services().repository.save(a, video)
    return video


def export(video, out, *extra):
    return main(["export", str(video), "--output", str(out), "--quality", "fast", *extra])


def sidecar(video):
    return bootstrap.services().repository.location(video)


def test_a_fragment_at_a_speed_with_its_metadata_and_nothing_else_changes(song, tmp_path):
    before = sidecar(song).read_bytes()
    out = tmp_path / "f.mp4"
    assert export(song, out, "--speed", "0.6", "--start", "1", "--end", "3", "--metadata", "--click") == 0
    data = json.loads((tmp_path / "f.export.json").read_text())
    assert data["result"] == "ok" and data["frames"] == 100 and (data["width"], data["height"]) == (320, 240)
    assert data["duration"] == pytest.approx(2 / 0.6, abs=0.15) and bootstrap.services().probe.info(out).has_audio
    assert data["overlay"]["chord_enabled"] and data["overlay"]["enabled"]
    assert sidecar(song).read_bytes() == before                                  # ni el imán guarda
    assert not QSettings().contains("overlay/enabled") and not QSettings().contains("quality")
    assert not (tmp_path / "f.part.mp4").exists()


def test_flags_and_config_change_only_that_export_and_the_metadata_reproduces_it(song, tmp_path):
    cfg = tmp_path / "prueba.json"
    cfg.write_text(json.dumps({"chord_size": 150, "chord_bar": True}))
    assert export(song, tmp_path / "a.mp4", "--end", "1", "--config", str(cfg), "--no-metronome", "--metadata") == 0
    first = json.loads((tmp_path / "a.export.json").read_text())["overlay"]
    assert first["chord_size"] == 150 and first["chord_bar"] and not first["enabled"]
    assert export(song, tmp_path / "b.mp4", "--end", "1", "--config", str(tmp_path / "a.export.json"), "--metadata") == 0
    assert json.loads((tmp_path / "b.export.json").read_text())["overlay"] == first
    assert OverlayConfig.load(QSettings()).chord_size == 100


def test_the_same_effective_settings_as_the_window(song, tmp_path):
    OverlayConfig(chord_next=True, chord_color="#ff0000").save(QSettings())
    a = bootstrap.services().repository.load(song)
    a.overlay = {"chord": {"x": 0.25}}
    bootstrap.services().repository.save(a, song)
    assert export(song, tmp_path / "a.mp4", "--end", "1", "--metadata") == 0
    used = json.loads((tmp_path / "a.export.json").read_text())["overlay"]
    window = OverlayConfig.load(QSettings()); window.bind(a.overlay)
    assert used == {f.name: getattr(window, f.name) for f in dataclasses.fields(window)}


@pytest.mark.parametrize("extra,message", [(("--speed", "9"), "--speed"), (("--start", "3", "--end", "2"), "vacío"), (("--analysis", "no.json"), "No hay análisis")])
def test_failures_say_why_and_leave_no_video(song, tmp_path, capsys, extra, message):
    assert export(song, tmp_path / "x.mp4", *extra) == 1
    assert message in capsys.readouterr().err and not list(tmp_path.glob("x*.mp4"))


def test_it_never_overwrites_without_force_nor_the_input(song, tmp_path):
    out = tmp_path / "x.mp4"; out.write_bytes(b"mio")
    assert export(song, out, "--end", "1", "--metadata") == 1 and out.read_bytes() == b"mio" and not (tmp_path / "x.export.json").exists()
    assert export(song, out, "--end", "1", "--force") == 0 and out.stat().st_size > 1000
    original = song.read_bytes()
    assert export(song, song, "--force") == 1 and song.read_bytes() == original


def test_a_broken_config_and_an_interruption(song, tmp_path, monkeypatch):
    cfg = tmp_path / "c.json"; cfg.write_text('{"chord_sise": 1}')
    assert export(song, tmp_path / "x.mp4", "--config", str(cfg), "--metadata") == 1
    assert "chord_sise" in json.loads((tmp_path / "x.export.json").read_text())["error"]
    from strumming.application.errors import Cancelled
    from strumming.adapters.gui import headless_export

    def interrupted(*_a, **_k):
        raise Cancelled()
    monkeypatch.setattr(headless_export, "render_export", interrupted)
    assert export(song, tmp_path / "y.mp4") == 130 and not (tmp_path / "y.mp4").exists()


def test_bad_options_end_with_code_2(song):
    with pytest.raises(SystemExit) as e:
        main(["export", str(song)])
    assert e.value.code == 2


def test_the_metadata_says_what_the_export_really_used(song, tmp_path):
    original = sidecar(song).read_bytes()
    assert export(song, tmp_path / "a.mp4", "--end", "1", "--metadata") == 0
    data = json.loads((tmp_path / "a.export.json").read_text())
    assert data["git_dirty"] in (True, False) and data["commit"]
    assert data["analysis_sha256"] == hashlib.sha256(original).hexdigest() and data["snap_chords"] is True
    assert data["chords"] == [{"time": 0.0, "name": "C"}, {"time": 2.0, "name": "G"}]      # con el imán, el de 2,02 va al pulso
    g = data["grid"]
    assert (g["bpm"], g["beats_per_bar"], g["subdivisions"], g["song_start"]) == (120.0, 4, 2, 0.0)
    beats = [t for j, t in enumerate(g["times"]) if (g["kmin"] + j) % g["subdivisions"] == 0]
    assert any(abs(t - 2.0) < 1e-6 for t in beats) and g["times"] == sorted(g["times"])
    QSettings().setValue("snap_chords", False)
    assert export(song, tmp_path / "b.mp4", "--end", "1", "--metadata") == 0
    data = json.loads((tmp_path / "b.export.json").read_text())
    assert data["snap_chords"] is False and data["chords"][1]["time"] == 2.02
    assert sidecar(song).read_bytes() == original


def test_the_metadata_says_how_many_bars_were_visible(song, tmp_path):
    out, cfg = tmp_path / "tres.mp4", tmp_path / "tres.json"
    cfg.write_text('{"chord_bar": true, "chord_bars": 3}')
    assert export(song, out, "--config", str(cfg), "--metadata", "--start", "1", "--end", "3") == 0
    record = json.loads((tmp_path / "tres.export.json").read_text())
    assert record["overlay"]["chord_bars"] == 3 and record["overlay"]["chord_bar"] is True
