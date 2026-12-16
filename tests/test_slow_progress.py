"""Render lento con progreso real y cancelación (ffmpeg real, PRD 0014): el avance crece hasta 1; cancelar para y no deja nada a medias."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import threading
import time

import pytest
from PySide6.QtWidgets import QApplication

from strumming import bootstrap
from strumming.application.errors import Cancelled
from strumming.adapters.gui.main import MainWindow


def test_progress_grows_to_one_with_real_ffmpeg(tone_video, tmp_path):
    seen, phases = [], []
    out = bootstrap.services().slow_video.run(tone_video, 0.5, cache_dir=tmp_path, progress=phases.append, on_fraction=seen.append)
    assert out.exists()
    assert seen[0] == 0.0 and seen[-1] == 1.0 and all(0.0 <= f <= 1.0 for f in seen)
    assert seen == sorted(seen)                                              # nunca retrocede
    assert any(0.0 < f < 0.95 for f in seen)                                 # hay avance real intermedio
    assert any("Uniendo" in p for p in phases)


def test_cancel_stops_and_leaves_no_cache_or_temp_files(tone_video, tmp_path):
    cancel = threading.Event(); cancel.set()                                 # ya cancelado al empezar
    with pytest.raises(Cancelled):
        bootstrap.services().slow_video.run(tone_video, 0.25, cache_dir=tmp_path, cancel=cancel)
    assert list(tmp_path.iterdir()) == []                                    # ni caché ni restos


def test_cancel_in_the_middle_of_the_encode(tone_video, tmp_path):
    cancel = threading.Event()
    def on_fraction(f):
        if f > 0.05:
            cancel.set()
    with pytest.raises(Cancelled):
        bootstrap.services().slow_video.run(tone_video, 0.25, cache_dir=tmp_path, cancel=cancel, on_fraction=on_fraction)
    assert list(tmp_path.iterdir()) == []


def test_the_window_renders_with_the_blocking_overlay_and_cancel_frees_it(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    w = MainWindow(); w.resize(1100, 800); w.show()
    v = tmp_path / "v.mp4"; v.write_bytes(b"x"); w.video = v
    monkeypatch.setattr(w.tasks, "DELAY_MS", 0)
    started = threading.Event()

    def slow(video, speed, cache_dir=None, progress=None, quality=None, on_fraction=None, cancel=None):
        on_fraction(0.3); progress("Ralentizando vídeo…"); started.set()
        while not cancel.is_set():
            time.sleep(0.01)
        raise Cancelled()
    monkeypatch.setattr(bootstrap.services().slow_video, "run", slow)
    w.speed.setValue(60)
    w.apply_speed()
    started.wait(5)
    end = time.time() + 3
    while not (w.tasks.overlay.isVisibleTo(w.vv.viewport()) and w.tasks.overlay.fraction == 0.3) and time.time() < end:
        QApplication.processEvents(); time.sleep(0.01)
    ov = w.tasks.overlay
    assert ov.blocking and ov.percent_text() == "30 %" and "Renderizando a 60 %" in ov.title
    assert not w.progress.isVisibleTo(w)                                     # la barra indeterminada del panel ya no se usa
    ov.btn_cancel.click()
    assert w._worker is None and not w.tasks.active and "cancelado" in w.status.text()
    end = time.time() + 5
    while w._orphans and time.time() < end:
        QApplication.processEvents(); time.sleep(0.02)
    assert not w._orphans
    w.close()
