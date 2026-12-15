"""El seguimiento de la mano lee los fotogramas con ffmpeg (mucho más rápido) y da lo mismo que con OpenCV."""
import numpy as np
import pytest

from strumming.adapters import opencv_hand as hand
from strumming.domain.strokes import strokes_from_track


def _size(video):
    W, H, fps, n = hand._video_size(video)
    return (hand.WORK_W, int(H / (W / hand.WORK_W)))


def test_ffmpeg_and_opencv_read_the_same_frames(strum_video):
    strum_video = strum_video[0]
    size = _size(strum_video)
    a = list(hand.frames(strum_video, size, decoder="opencv"))
    b = list(hand.frames(strum_video, size, decoder="ffmpeg"))
    assert abs(len(a) - len(b)) <= 1 and len(b) > 30
    n = min(len(a), len(b))
    diff = np.mean([np.abs(a[i].astype(int) - b[i].astype(int)).mean() for i in range(0, n, 10)])
    assert diff < 12                                                  # mismo contenido (los colores pueden variar algo)
    assert b[0].shape == (size[1], size[0], 3)


def test_falls_back_to_opencv_when_ffmpeg_fails(strum_video, monkeypatch):
    strum_video = strum_video[0]
    def boom(*a, **k):
        raise OSError("sin ffmpeg")
        yield
    monkeypatch.setattr(hand, "_frames_ffmpeg", boom)
    hand._FFMPEG_OK.clear()
    got = list(hand.frames(strum_video, _size(strum_video)))          # auto
    assert len(got) > 30
    hand._FFMPEG_OK.clear()


def test_tracking_gives_the_same_strokes_with_either_reader(strum_video):
    strum_video = strum_video[0]
    roi = hand.auto_roi(strum_video)
    t_cv = hand.track_hand(strum_video, roi=roi)                  # por defecto: OpenCV (referencia)
    t_ff = hand.track_hand(strum_video, roi=roi, decoder="auto")
    assert abs(len(t_cv.times) - len(t_ff.times)) <= 1
    s_cv, s_ff = strokes_from_track(t_cv), strokes_from_track(t_ff)
    assert len(s_cv) > 10 and abs(len(s_cv) - len(s_ff)) <= max(2, len(s_cv) // 10)
    # cada rasgueo de uno tiene su pareja en el otro, con la misma dirección
    tb = np.array([s.time for s in s_ff])
    ok = 0
    for s in s_cv:
        j = int(np.abs(tb - s.time).argmin())
        ok += abs(tb[j] - s.time) <= 0.05 and s_ff[j].direction == s.direction
    assert ok / len(s_cv) >= 0.9


def test_progress_is_reported_and_reaches_the_end(strum_video):
    strum_video = strum_video[0]
    seen = []
    hand.track_hand(strum_video, roi=hand.auto_roi(strum_video), progress=seen.append)
    assert seen == sorted(seen) and all(0 <= p <= 1 for p in seen)
