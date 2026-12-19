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
