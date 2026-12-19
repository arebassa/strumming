"""La tonalidad fijada de la canción (PRD 0019, fase 2): se guarda, sobrevive a reanalizar y a las versiones, y se deshace."""
import json

import pytest

from strumming.adapters import json_store
from strumming.adapters.json_store import JsonSongRepository
from strumming.application.edit_history import EditHistory
from strumming.application.song_service import SongService
from strumming.domain.merge import merge_keep_manual
from strumming.domain.models import DOWN, SONORO, Analysis, Chord, Grid, Strum
from strumming.domain.tonality import Key


class FixedTempo:
    name = "fixed"

    def estimate(self, strums, video=None, y=None):
        return Grid(bpm=90.0, beats_per_bar=4, first_beat=0.0, subdivisions=2)


def _saved(tmp_path, monkeypatch, **kw):
    monkeypatch.setenv("STRUMMING_BACKUP_DIR", str(tmp_path / "bk"))
    v = tmp_path / "v.mp4"; v.write_bytes(b"x")
    json_store.save(Analysis(str(v), 10.0, 30.0, **kw), v)
    return v


def _raw(v):
    return json.loads(json_store.sidecar_path(v).read_text())


def test_a_fixed_key_is_saved_and_read_back(tmp_path, monkeypatch):
    v = _saved(tmp_path, monkeypatch, key=Key("F#", "aeolian"))
    assert _raw(v)["key"] == {"tonic": "F♯", "mode": "aeolian"}
    assert json_store.load(v).key == Key("F♯", "aeolian")


def test_a_song_without_a_fixed_key_has_none_and_an_old_file_opens_the_same(tmp_path, monkeypatch):
    v = _saved(tmp_path, monkeypatch)
    assert _raw(v)["key"] is None and json_store.load(v).key is None
    d = _raw(v); d.pop("key")
    json_store.sidecar_path(v).write_text(json.dumps(d))                      # fichero de una versión anterior: sin el campo
    assert json_store.load(v).key is None


@pytest.mark.parametrize("bad", [{"tonic": "H", "mode": "ionian"}, {"tonic": "G", "mode": "major"}, {"tonic": "G"}, "G mayor", [], 7])
def test_a_saved_key_that_does_not_make_sense_is_ignored_instead_of_breaking_the_file(tmp_path, monkeypatch, bad):
    v = _saved(tmp_path, monkeypatch, key=Key("G", "ionian"))
    d = _raw(v); d["key"] = bad
    json_store.sidecar_path(v).write_text(json.dumps(d))
    a = json_store.load(v)
    assert a is not None and a.key is None and a.duration == 10.0


def test_the_key_goes_with_the_previous_versions_of_the_song(tmp_path, monkeypatch):
    """Las versiones anteriores son copias completas del archivo de la canción: la tonalidad viaja en ellas."""
    v = _saved(tmp_path, monkeypatch, key=Key("D", "dorian"))
    a = json_store.load(v)
    a.key = Key("A", "aeolian")
    json_store.save(a, v)
    backups = JsonSongRepository().backups(v)
    assert backups
    assert any(json.loads(p.read_text()).get("key") == {"tonic": "D", "mode": "dorian"} for p in backups)


def test_reanalysing_keeps_the_fixed_key():
    old = Analysis("v", 10.0, 30.0, key=Key("G", "mixolydian"))
    new = merge_keep_manual(Analysis("v", 10.0, 30.0, strums=[Strum(1.0)]), old)
    assert new.key == Key("G", "mixolydian")
    assert merge_keep_manual(Analysis("v", 10.0, 30.0), Analysis("v", 10.0, 30.0)).key is None


@pytest.mark.parametrize("keep_manual", [True, False])
def test_reanalysing_through_the_song_service_keeps_the_fixed_key_and_saves_it(tmp_path, monkeypatch, keep_manual):
    monkeypatch.setenv("STRUMMING_BACKUP_DIR", str(tmp_path / "bk"))
    v = tmp_path / "s.mp4"; v.write_bytes(b"x")
    svc = SongService(JsonSongRepository(), FixedTempo())
    old = Analysis(str(v), 10.0, 30.0, [Strum(1.0, SONORO, DOWN)], grid=Grid(100.0, 4, 1.0, 2), chords=[Chord(1.0, "Am")], key=Key("A", "aeolian"))
    svc.save(old, v)
    new = Analysis(str(v), 10.0, 30.0, [Strum(2.0, SONORO, DOWN)], grid=Grid(80.0, 4, 2.0, 2))
    out = svc.integrate(new, v, old, keep_manual=keep_manual)
    assert out.key == Key("A", "aeolian") and svc.repository.load(v).key == Key("A", "aeolian")


def test_undo_and_redo_bring_the_key_back():
    h = EditHistory()
    a = Analysis("v", 10.0, 0.0)
    h.reset(a)
    a.key = Key("A", "aeolian")
    assert h.record(a, "fijar la tonalidad")
    a.key = Key("C", "ionian")
    assert h.record(a, "fijar la tonalidad")
    a.key = None
    assert h.record(a, "volver a la propuesta")
    assert h.undo(a) == "volver a la propuesta" and a.key == Key("C", "ionian")
    assert h.undo(a) == "fijar la tonalidad" and a.key == Key("A", "aeolian")
    assert h.undo(a) == "fijar la tonalidad" and a.key is None
    assert h.redo(a) and a.key == Key("A", "aeolian")
    assert h.redo(a) and h.redo(a) and a.key is None


def test_changing_only_the_key_counts_as_an_edit():
    h = EditHistory()
    a = Analysis("v", 10.0, 0.0)
    h.reset(a)
    assert not h.record(a, "nada")
    a.key = Key("E", "phrygian")
    assert h.record(a, "fijar la tonalidad")
