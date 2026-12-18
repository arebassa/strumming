"""Generar el vídeo recortado con ffmpeg real: duración, sincronía, nombre, cancelación y el original intacto."""
import hashlib
import subprocess
import threading
from pathlib import Path

import pytest

import strumming.bootstrap as bs
from strumming.application.errors import Cancelled


def stream_durations(path):
    res = {}
    for kind in ("v", "a"):
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", kind, "-show_entries", "stream=duration", "-of", "csv=p=0", str(path)],
                           capture_output=True, text=True, check=True).stdout.strip()
        res[kind] = float(r)
    return res


def sha(p):
    return hashlib.sha1(Path(p).read_bytes()).hexdigest()


@pytest.fixture
def clip(tone_video, tmp_path):
    v = tmp_path / "Quan.mp4"
    v.write_bytes(Path(tone_video).read_bytes())
    return v


def test_cutting_the_start_the_middle_and_the_end_gives_the_right_length_and_keeps_sync(clip):
    before = sha(clip)
    out = bs.services().trim.run(clip, [(0.5, 1.5), (2.5, 3.5)])           # 4 s: quito 0-0,5 · 1,5-2,5 · 3,5-4
    assert out == clip.with_name("Quan recortado.mp4") and out.exists() and sha(clip) == before
    d = stream_durations(out)
    assert abs(d["v"] - 2.0) < 0.12 and abs(d["a"] - 2.0) < 0.12 and abs(d["v"] - d["a"]) < 0.1
    info = bs.services().probe.info(out)
    assert (info.width, info.height) == (320, 240) and round(info.fps) == 30 and info.has_audio


def test_the_name_is_numbered_when_it_exists_and_nothing_is_left_behind(clip, tmp_path):
    t = bs.services().trim
    first = t.run(clip, [(0.0, 1.0)])
    second = t.run(clip, [(1.0, 2.0)])
    assert first.name == "Quan recortado.mp4" and second.name == "Quan recortado 2.mp4"
    assert not list(tmp_path.glob("*.part*"))


def test_progress_goes_up_to_done_and_cancel_leaves_no_files(clip, tmp_path):
    seen = []
    bs.services().trim.run(clip, [(0.0, 3.0)], progress=lambda f, m: seen.append(f))
    assert seen[0] == 0.0 and seen[-1] == 1.0 and seen == sorted(seen)
    ev = threading.Event(); ev.set()
    with pytest.raises(Cancelled):
        bs.services().trim.run(clip, [(0.0, 3.0)], cancel=ev)
    assert not list(tmp_path.glob("*.part*")) and len(list(tmp_path.glob("Quan recortado*"))) == 1


def test_nothing_to_keep_is_refused(clip):
    with pytest.raises(ValueError):
        bs.services().trim.run(clip, [(1.0, 1.1)])


def test_the_chosen_name_and_folder_are_used_and_the_original_stays_untouched(clip, tmp_path):
    other = tmp_path / "Para enviar"; other.mkdir()
    before = sha(clip)
    out = bs.services().trim.run(clip, [(0.5, 2.5)], out=other / "Toma buena")        # sin extensión: lleva la del original
    assert out == other / "Toma buena.mp4" and out.exists() and sha(clip) == before
    assert not list(tmp_path.glob("Quan recortado*")) and not list(other.glob("*.part*"))
    assert abs(stream_durations(out)["v"] - 2.0) < 0.12


def test_it_never_takes_the_place_of_the_original_nor_of_a_name_that_has_analysis(clip, tmp_path):
    t, before = bs.services().trim, sha(clip)
    with pytest.raises(ValueError, match="original"):
        t.run(clip, [(0.0, 2.0)], out=clip)
    if (tmp_path / "quan.MP4").exists():                                              # macOS no distingue mayúsculas: es el mismo fichero
        with pytest.raises(ValueError, match="original"):
            t.run(clip, [(0.0, 2.0)], out=tmp_path / "quan.MP4")
    owner = tmp_path / "Tiene análisis.mp4"
    bs.services().repository.location(owner).write_text("{}")                          # solo el análisis, sin el vídeo: el nombre ya está cogido
    with pytest.raises(ValueError, match="análisis"):
        t.run(clip, [(0.0, 2.0)], out=owner)
    assert sha(clip) == before and not owner.exists() and not list(tmp_path.glob("*.part*"))


def test_it_replaces_another_video_only_when_everything_goes_well(clip, tmp_path):
    t = bs.services().trim
    old = tmp_path / "Viejo.mp4"; old.write_bytes(b"viejo")
    ev = threading.Event(); ev.set()
    with pytest.raises(Cancelled):
        t.run(clip, [(0.0, 3.0)], cancel=ev, out=old)
    assert old.read_bytes() == b"viejo" and not list(tmp_path.glob("*.part*"))        # cancelado: el que había sigue igual
    assert t.run(clip, [(0.0, 2.0)], out=old) == old
    assert old.read_bytes() != b"viejo" and abs(stream_durations(old)["v"] - 2.0) < 0.12


def test_a_single_segment_is_saved_as_its_own_video_and_the_original_stays_untouched(clip, tmp_path):
    t, before = bs.services().trim, sha(clip)
    name = t.suggested_segment_path(clip, 0.5, 2.5)
    assert name == tmp_path / "Quan - 0.00_5-0.02_5.mp4"
    out = t.run(clip, [(0.5, 2.5)], out=name)                                          # un segmento es un solo rango conservado
    assert out == name and out.exists() and sha(clip) == before
    d = stream_durations(out)
    assert abs(d["v"] - 2.0) < 0.12 and abs(d["a"] - 2.0) < 0.12 and abs(d["v"] - d["a"]) < 0.1
    info = bs.services().probe.info(out)
    assert (info.width, info.height) == (320, 240) and round(info.fps) == 30 and info.has_audio     # mismo tamaño y fotogramas que el original
    assert not list(tmp_path.glob("*.part*")) and not list(tmp_path.glob("*recortado*"))


def test_the_segment_suggestion_skips_names_taken_by_a_video_or_by_an_analysis(clip, tmp_path):
    t = bs.services().trim
    first = tmp_path / "Quan - 0.01_0-0.03_0.mp4"
    assert t.suggested_segment_path(clip, 1.0, 3.0) == first
    first.write_bytes(b"x")                                                            # ya hay un vídeo con ese nombre
    second = tmp_path / "Quan - 0.01_0-0.03_0 2.mp4"
    assert t.suggested_segment_path(clip, 1.0, 3.0) == second
    bs.services().repository.location(second).write_text("{}")                        # y otro nombre que solo tiene análisis
    assert t.suggested_segment_path(clip, 1.0, 3.0) == tmp_path / "Quan - 0.01_0-0.03_0 3.mp4"
    with pytest.raises(ValueError, match="análisis"):                                  # las mismas reglas que el recortado
        t.run(clip, [(1.0, 3.0)], out=second)
    with pytest.raises(ValueError, match="original"):
        t.run(clip, [(1.0, 3.0)], out=clip)


def test_the_suggestion_skips_names_taken_by_a_video_or_by_an_analysis(clip, tmp_path):
    t = bs.services().trim
    assert t.suggested_path(clip) == tmp_path / "Quan recortado.mp4"
    bs.services().repository.location(tmp_path / "Quan recortado.mp4").write_text("{}")
    assert t.suggested_path(clip) == tmp_path / "Quan recortado 2.mp4"
    assert t.resolve(clip, tmp_path / "Toma") == tmp_path / "Toma.mp4" and t.output_problem(clip, tmp_path / "Toma.mp4") is None
