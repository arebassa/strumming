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
