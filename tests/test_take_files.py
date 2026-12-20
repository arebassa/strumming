"""Las tomas en disco: el audio FLAC mono que se escribe mientras se toca y el guardado en la carpeta de tomas."""
import json
import os
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from strumming.adapters.take_files import TakeFiles
from strumming.application.errors import TakeSaveError
from strumming.application.takes import save_take
from strumming.domain.take import Take
from test_take_domain import plan_take

SR = 44100


def tone(seconds=2.0, sr=SR):
    t = np.arange(int(seconds * sr)) / sr
    return (0.5 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


@pytest.fixture
def store(tmp_path):
    return TakeFiles(temp_root=str(tmp_path / "tmp"))


@pytest.fixture(autouse=True)
def _tmp_root(tmp_path):
    (tmp_path / "tmp").mkdir()


def record(store, seconds=2.0, sr=SR, block=441):
    w = store.begin(sr)
    y = tone(seconds, sr)
    for i in range(0, len(y), block):
        w.write(y[i: i + block])
    w.close()
    return w, y


def temp_left(tmp_path):
    return list((tmp_path / "tmp").iterdir())


def test_the_audio_is_written_while_playing_to_a_temporary_place_as_lossless_mono(store, tmp_path):
    w = store.begin(SR)
    y = tone(1.0)
    w.write(y[:20000])
    assert w.path.exists() and w.path.parent.parent == tmp_path / "tmp"                 # sitio provisional: nada en la carpeta de tomas todavía
    w.write(y[20000:])
    w.close(); w.close()                                                                  # cerrar dos veces no pasa nada
    info = sf.info(str(w.path))
    assert (info.format, info.channels, info.samplerate, info.frames) == ("FLAC", 1, SR, len(y))
    back, _ = sf.read(str(w.path), dtype="float32")
    assert np.max(np.abs(back - y)) < 1.0 / 32768 * 1.5                                  # 16 bits: el error es de una cuantización
    with pytest.raises(ValueError):
        w.write(y[:10])


def test_saving_puts_the_audio_and_the_analysis_in_the_folder_with_the_name_and_cleans_up(store, tmp_path):
    w, y = record(store)
    take = plan_take(audio="")
    saved = save_take(store, str(tmp_path / "Tomas"), take, w)
    folder = tmp_path / "Tomas"
    assert sorted(p.name for p in folder.iterdir()) == ["Toma 2026-12-20 10.31.flac", "Toma 2026-12-20 10.31.pulso.json"]
    assert saved.name == "Toma 2026-12-20 10.31" and saved.path == str(folder / "Toma 2026-12-20 10.31.pulso.json")
    data = json.loads(Path(saved.path).read_text(encoding="utf-8"))
    assert data["audio"] == "Toma 2026-12-20 10.31.flac" and data["version"] == 1
    back = Take.from_dict(data)
    assert back is not None and back.audio == "Toma 2026-12-20 10.31.flac" and back.spans == take.spans and len(back.hits) == len(take.hits)
    assert sf.info(str(folder / data["audio"])).frames == len(y)
    assert temp_left(tmp_path) == []                                                      # el audio provisional se ha ido


def test_the_folder_is_created_when_it_does_not_exist_even_several_levels_deep(store, tmp_path):
    w, _ = record(store, 0.5)
    deep = tmp_path / "Documentos" / "Strumming" / "Tomas"
    save_take(store, str(deep), plan_take(), w)
    assert deep.is_dir() and len(list(deep.iterdir())) == 2


def test_two_takes_in_the_same_minute_do_not_overwrite_each_other(store, tmp_path):
    folder = str(tmp_path / "Tomas")
    names = []
    for _ in range(3):
        w, _ = record(store, 0.3)
        names.append(save_take(store, folder, plan_take(), w).name)
    assert names == ["Toma 2026-12-20 10.31", "Toma 2026-12-20 10.31 (2)", "Toma 2026-12-20 10.31 (3)"]
    assert len(list(Path(folder).iterdir())) == 6
    assert json.loads((Path(folder) / "Toma 2026-12-20 10.31 (3).pulso.json").read_text(encoding="utf-8"))["audio"] == "Toma 2026-12-20 10.31 (3).flac"


def test_a_take_without_audio_saves_only_the_analysis(store, tmp_path):
    saved = save_take(store, str(tmp_path / "T"), plan_take(audio="algo.flac"), None)
    assert [p.name for p in (tmp_path / "T").iterdir()] == ["Toma 2026-12-20 10.31.pulso.json"]
    assert json.loads(Path(saved.path).read_text(encoding="utf-8"))["audio"] == ""


def test_a_folder_that_cannot_be_used_says_so_and_the_take_is_not_lost_so_another_folder_works(store, tmp_path):
    w, y = record(store, 1.0)
    blocked = tmp_path / "es-un-archivo"
    blocked.write_text("no soy una carpeta")
    with pytest.raises(TakeSaveError, match="es-un-archivo"):
        save_take(store, str(blocked), plan_take(), w)
    assert blocked.read_text() == "no soy una carpeta" and w.path.exists()                # el audio provisional sigue ahí
    saved = save_take(store, str(tmp_path / "otra"), plan_take(), w)                       # y con otra carpeta se guarda entera
    assert sf.info(str(tmp_path / "otra" / "Toma 2026-12-20 10.31.flac")).frames == len(y) and os.path.exists(saved.path)
    assert temp_left(tmp_path) == []


def test_a_failure_in_the_middle_leaves_nothing_half_written_in_the_folder(store, tmp_path, monkeypatch):
    w, _ = record(store, 0.5)
    folder = tmp_path / "Tomas"
    real = os.replace
    calls = []

    def flaky(a, b):
        calls.append(b)
        if str(b).endswith(".pulso.json"):
            raise OSError(28, "No space left on device")
        return real(a, b)

    monkeypatch.setattr("strumming.adapters.take_files.os.replace", flaky)
    with pytest.raises(TakeSaveError, match="No space left"):
        save_take(store, str(folder), plan_take(), w)
    assert list(folder.iterdir()) == [] and w.path.exists()                                 # ni audio suelto, ni «.part»
    monkeypatch.setattr("strumming.adapters.take_files.os.replace", real)
    save_take(store, str(folder), plan_take(), w)
    assert len(list(folder.iterdir())) == 2


def test_discarding_removes_the_temporary_audio(store, tmp_path):
    w, _ = record(store, 0.3)
    assert len(temp_left(tmp_path)) == 1
    store.discard(w)
    assert temp_left(tmp_path) == []
    store.discard(None)                                                                     # sin audio, nada que tirar
    w2 = store.begin(SR); w2.write(tone(0.1))
    store.discard(w2)                                                                       # tampoco hace falta haberlo cerrado
    assert temp_left(tmp_path) == []


# ───────────────────────────── la carpeta es la lista (fase 6) ─────────────────────────────
from datetime import datetime  # noqa: E402

from strumming.adapters import take_files  # noqa: E402
from strumming.application.takes import list_takes, open_audio, open_take  # noqa: E402


def save_one(store, tmp_path, when=datetime(2026, 12, 20, 10, 31, 7), folder="Tomas", seconds=1.0, **kw):
    w, y = record(store, seconds)
    take = plan_take(when=when, audio="", **kw)
    saved = save_take(store, str(tmp_path / folder), take, w)
    return saved, y


def test_the_list_is_what_is_in_the_folder_newest_first_and_what_is_not_a_take_is_left_out(store, tmp_path):
    save_one(store, tmp_path, datetime(2026, 12, 18, 9, 0, 0))
    save_one(store, tmp_path, datetime(2026, 12, 20, 18, 47, 0))
    save_one(store, tmp_path, datetime(2026, 12, 19, 21, 2, 0))
    folder = tmp_path / "Tomas"
    (folder / "notas.txt").write_text("hola")
    (folder / "Rota.pulso.json").write_text("{esto no es json")
    (folder / "Lista.pulso.json").write_text("[1, 2, 3]")
    (folder / "Futura.pulso.json").write_text(json.dumps({"version": 99, "date": "2030-01-01T00:00:00"}))
    (folder / ".oculta.pulso.json").write_text("{}")
    entries = list_takes(store, str(folder))
    assert [e.name for e in entries] == ["Toma 2026-12-20 18.47", "Toma 2026-12-19 21.02", "Toma 2026-12-18 09.00"]
    assert [e.take.when.day for e in entries] == [20, 19, 18]
    assert list_takes(store, str(tmp_path / "no-existe")) == []


def test_what_moves_or_disappears_from_the_folder_disappears_from_the_list(store, tmp_path):
    a, _ = save_one(store, tmp_path, datetime(2026, 12, 18, 9, 0, 0))
    b, _ = save_one(store, tmp_path, datetime(2026, 12, 19, 9, 0, 0))
    folder = str(tmp_path / "Tomas")
    assert len(list_takes(store, folder)) == 2
    os.remove(a.path)
    assert [e.path for e in list_takes(store, folder)] == [b.path]
    Path(b.path).rename(tmp_path / "otro-sitio.pulso.json")
    assert list_takes(store, folder) == []


def test_each_take_says_whether_its_audio_is_there_gone_or_only_in_the_cloud(store, tmp_path, monkeypatch):
    saved, _ = save_one(store, tmp_path)
    folder = tmp_path / "Tomas"
    e = open_take(store, saved.path)
    assert e.audio_state == "ok" and e.audio == str(folder / "Toma 2026-12-20 10.31.flac") and e.name == "Toma 2026-12-20 10.31"
    monkeypatch.setattr(take_files, "is_dataless", lambda p: str(p).endswith(".flac"))
    assert open_take(store, saved.path).audio_state == "cloud" and open_audio(store, open_take(store, saved.path)) is None            # sin bajar no se abre
    monkeypatch.undo()
    os.remove(e.audio)
    assert open_take(store, saved.path).audio_state == "missing" and open_audio(store, open_take(store, saved.path)) is None
    d = json.loads(Path(saved.path).read_text(encoding="utf-8")); d["audio"] = ""
    Path(saved.path).write_text(json.dumps(d), encoding="utf-8")
    assert open_take(store, saved.path).audio_state == "missing" and open_take(store, str(tmp_path / "nada.pulso.json")) is None


def test_the_audio_named_by_a_file_can_only_be_one_next_to_it(store, tmp_path):
    saved, _ = save_one(store, tmp_path)
    d = json.loads(Path(saved.path).read_text(encoding="utf-8"))
    (tmp_path / "secreto.flac").write_bytes(b"x")
    d["audio"] = "../secreto.flac"
    Path(saved.path).write_text(json.dumps(d), encoding="utf-8")
    e = open_take(store, saved.path)
    assert e.audio == str(tmp_path / "Tomas" / "secreto.flac") and e.audio_state == "missing"                    # solo el nombre: nunca sale de la carpeta


def test_the_audio_is_read_in_pieces_with_silence_outside_it(store, tmp_path):
    saved, y = save_one(store, tmp_path, seconds=1.0)
    e = open_take(store, saved.path)
    r = open_audio(store, e)
    assert (r.sample_rate, r.frames) == (SR, len(y))
    q = r.read(1000, 500)
    assert q.dtype == np.float32 and len(q) == 500 and np.max(np.abs(q - y[1000:1500])) < 1e-3
    assert np.max(np.abs(r.read(len(y) - 100, 300)[:100] - y[-100:])) < 1e-3 and not r.read(len(y) - 100, 300)[100:].any()          # más allá del final: ceros
    head = r.read(-200, 500)
    assert not head[:200].any() and np.max(np.abs(head[200:] - y[:300])) < 1e-3                                  # antes del principio: ceros
    assert not r.read(len(y) + 50, 10).any() and len(r.read(0, 0)) == 0
    r.close(); r.close()
    assert not r.read(0, 10).any()


def test_an_audio_that_cannot_be_opened_is_an_oserror_not_a_crash(store, tmp_path):
    broken = tmp_path / "rota.flac"
    broken.write_bytes(b"esto no es audio")
    with pytest.raises(OSError):
        store.open_audio(str(broken))
    with pytest.raises(OSError):
        store.open_audio(str(tmp_path / "no-existe.flac"))


def test_deleting_the_audio_keeps_the_analysis_and_it_says_there_is_no_audio_now(store, tmp_path):
    saved, _ = save_one(store, tmp_path)
    folder = tmp_path / "Tomas"
    store.delete_audio(saved.path)
    assert sorted(p.name for p in folder.iterdir()) == ["Toma 2026-12-20 10.31.pulso.json"]
    e = open_take(store, saved.path)
    assert e is not None and e.take.audio == "" and e.audio_state == "missing" and len(e.take.hits) == 4 and e.take.spans
    store.delete_audio(saved.path)                                                                               # otra vez: no pasa nada
    store.delete_audio(str(folder / "no-existe.pulso.json"))


def test_deleting_the_take_removes_analysis_and_audio_and_a_second_time_is_harmless(store, tmp_path):
    saved, _ = save_one(store, tmp_path)
    keep, _ = save_one(store, tmp_path, datetime(2026, 12, 21, 9, 0, 0))
    store.delete(saved.path)
    assert sorted(p.name for p in (tmp_path / "Tomas").iterdir()) == ["Toma 2026-12-21 09.00.flac", "Toma 2026-12-21 09.00.pulso.json"]
    store.delete(saved.path)
    assert [e.path for e in list_takes(store, str(tmp_path / "Tomas"))] == [keep.path]


def test_asking_icloud_to_download_a_take_names_both_files_and_survives_a_missing_command(store, tmp_path, monkeypatch):
    saved, _ = save_one(store, tmp_path)
    calls = []
    monkeypatch.setattr(take_files.subprocess, "Popen", lambda args, **k: calls.append(args))
    store.request_download(saved.path)
    assert [c[:2] for c in calls] == [["brctl", "download"]] * 2 and [Path(c[2]).suffix for c in calls] == [".json", ".flac"]

    def missing(*a, **k):
        raise FileNotFoundError("brctl")
    monkeypatch.setattr(take_files.subprocess, "Popen", missing)
    store.request_download(saved.path)
