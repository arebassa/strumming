"""Los tres niveles de calidad/velocidad: «Máxima calidad» = comportamiento original (y por defecto)."""
import subprocess

_run = subprocess.run

import cv2
import pytest

from strumming.domain import quality as Q
from strumming.analyzer import analyze
from strumming.export import export_video
from strumming.slowdown import _cache_key, slow_video


def _frames(path):
    cap = cv2.VideoCapture(str(path)); n = 0
    while cap.read()[0]:
        n += 1
    return n


def test_default_is_maximum_quality_and_invalid_falls_back():
    assert Q.DEFAULT == Q.MAX
    assert Q.normalize("raro") == Q.MAX and Q.normalize(None) == Q.MAX and Q.normalize("fast") == Q.FAST
    assert [Q.export_preset(l) for l in Q.LEVELS] == ["medium", "faster", "veryfast"]
    assert Q.slow_duplicates_frames(Q.MAX) and not Q.slow_duplicates_frames(Q.BALANCED)
    assert Q.track_decoder(Q.MAX) == "opencv" and Q.track_decoder(Q.BALANCED) == "auto"
    assert Q.roi_decoder(Q.BALANCED) == "opencv" and Q.roi_decoder(Q.FAST) == "auto"


def test_slow_max_repeats_frames_but_other_levels_do_not(tone_video, tmp_path):
    src = int(cv2.VideoCapture(str(tone_video)).get(cv2.CAP_PROP_FRAME_COUNT))
    mx = slow_video(tone_video, 0.5, cache_dir=tmp_path / "c", quality=Q.MAX)
    bal = slow_video(tone_video, 0.5, cache_dir=tmp_path / "c", quality=Q.BALANCED)
    fast = slow_video(tone_video, 0.5, cache_dir=tmp_path / "c", quality=Q.FAST)
    assert len({mx, bal, fast}) == 3                                  # cada nivel tiene su propio archivo en la caché
    assert abs(_frames(mx) - 2 * src) <= 2                            # fps constante: el doble de fotogramas
    assert abs(_frames(bal) - src) <= 1 and abs(_frames(fast) - src) <= 1


def test_max_quality_cache_key_is_the_historic_one(tone_video):
    from pathlib import Path
    v = Path(tone_video)
    assert _cache_key(v, 0.5) == _cache_key(v, 0.5, Q.MAX)           # la caché ya hecha sigue valiendo
    assert _cache_key(v, 0.5, Q.BALANCED) != _cache_key(v, 0.5, Q.MAX)


@pytest.mark.parametrize("level", Q.LEVELS)
def test_export_works_at_every_level(tone_video, tmp_path, level, monkeypatch):
    import strumming.export as EX
    seen = []
    real = subprocess.Popen
    monkeypatch.setattr(EX.subprocess, "Popen", lambda cmd, *a, **k: (seen.append(list(cmd)), real(cmd, *a, **k))[1])
    monkeypatch.setattr(EX.subprocess, "run", lambda cmd, *a, **k: (seen.append(list(cmd)), subprocess.run.__wrapped__(cmd, *a, **k) if hasattr(subprocess.run, "__wrapped__") else _run(cmd, *a, **k))[1])
    out = export_video(tone_video, tmp_path / f"{level}.mp4", start=0.0, end=2.0, quality=level)
    assert out.exists() and _frames(out) >= 50
    cmd = next(c for c in seen if "-preset" in c)
    assert cmd[cmd.index("-preset") + 1] == Q.export_preset(level)
    assert cmd[cmd.index("-crf") + 1] == "18"                          # la calidad (CRF) no cambia entre niveles


@pytest.mark.parametrize("level", Q.LEVELS)
def test_analysis_finds_the_strokes_at_every_level(strum_video, level):
    video, truth = strum_video
    a = analyze(video, quality=level)
    ok = sum(min(abs(s.time - t) for s in a.strums) < 0.12 for t, _d, _k in truth)
    assert ok >= 0.85 * len(truth)


def test_menu_selector_is_persisted_and_feeds_the_workers(tmp_path):
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication
    from strumming.ui.main import MainWindow
    QApplication.instance() or QApplication([])
    w = MainWindow()
    assert w.quality == Q.MAX and w.quality_actions[Q.MAX].isChecked()          # por defecto: máxima calidad
    assert [a.text() for a in w.quality_actions.values()] == [Q.LABELS[l] for l in Q.LEVELS]
    w.quality_actions[Q.FAST].trigger()
    assert w.quality == Q.FAST and QSettings().value("quality") == Q.FAST
    assert MainWindow().quality == Q.FAST                                       # y se recuerda al reabrir


def test_export_dialog_offers_the_levels_and_remembers_the_choice(tone_video):
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication
    from strumming.ui.exporter import ExportDialog
    from strumming.ui.overlay import OverlayConfig
    QApplication.instance() or QApplication([])
    st = QSettings()
    d = ExportDialog(tone_video, 100, None, OverlayConfig(), False, False, st)
    assert d.quality == Q.MAX and d.cmb_quality.count() == 3
    st.setValue("quality", Q.BALANCED)
    assert ExportDialog(tone_video, 100, None, OverlayConfig(), False, False, st).quality == Q.BALANCED
