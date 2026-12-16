"""Humo de la interfaz (sin pantalla): abrir, analizar, editar y guardar."""
import os
import shutil
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from strumming.adapters import json_store as store  # noqa: E402
from strumming.domain.models import Strum  # noqa: E402
from strumming.adapters.gui.main import MainWindow  # noqa: E402


def wait(app, cond, t=60):
    t0 = time.time()
    while time.time() - t0 < t and not cond():
        app.processEvents()
        time.sleep(0.02)
    return cond()


def test_open_analyze_edit_loop(strum_video, tmp_path):
    app = QApplication.instance() or QApplication([])
    v = tmp_path / "clip.mp4"
    shutil.copy(strum_video[0], v)
    w = MainWindow(str(v))
    w.analyze(False)
    assert wait(app, lambda: w._worker is None and w.analysis is not None)
    assert store.sidecar_path(v).exists()
    assert "↑" in w.pattern.text() or "↓" in w.pattern.text()
    assert w.pattern.isVisibleTo(w)
    # corrección manual: se guarda y sobrevive a recargar
    w.timeline.strums.append(Strum(3.33, "sonoro", None, manual=True))
    w.timeline.strums.sort(key=lambda s: s.time)
    w.timeline.strumsEdited.emit()
    assert any(s.manual for s in store.load(v).strums)
    # bucle: la reproducción no pasa del final del tramo
    w.timeline.loop = (1.0, 2.0)
    w.seek_orig(1.5)
    w.player.play()
    t0, mx = time.time(), 0.0
    while time.time() - t0 < 3:
        app.processEvents()
        mx = max(mx, w.orig_pos())
        time.sleep(0.02)
    w.player.pause()
    assert mx < 2.3


def test_bar_list_and_navigation(strum_video, tmp_path):
    app = QApplication.instance() or QApplication([])
    v = tmp_path / "clip2.mp4"
    shutil.copy(strum_video[0], v)
    w = MainWindow(str(v))
    w.analyze(False)
    assert wait(app, lambda: w._worker is None and w.analysis is not None)
    assert w.bars.count() >= 3
    # una fila por compás: número e instante de inicio, sin columnas de rasgueos
    assert all(not any(c in w.bars.item(i).text() for c in "↓↑") and ":" in w.bars.item(i).text() for i in range(w.bars.count()))
    # clic en un compás: salta a su inicio, sin crear bucle
    item = w.bars.item(2)
    start, end = w._spans[item.data(Qt.UserRole)]
    w._bar_clicked(item)
    assert w.timeline.loop is None
    assert wait(app, lambda: abs(w.orig_pos() - start) < 0.4, 5)


def test_timeline_scrollbar_sync():
    app = QApplication.instance() or QApplication([])
    from strumming.domain.models import Analysis
    w = MainWindow()
    w.set_analysis(Analysis("x.mp4", 60.0, 30.0, [Strum(1.0), Strum(2.0), Strum(30.0)]))
    sb, tl = w.tl_scroll, w.timeline
    assert sb.maximum() == int((60.0 - tl.window) * 100)
    sb.setValue(2000)                       # arrastrar la barra mueve la línea de tiempo
    assert abs(tl.start - 20.0) < 1e-6 and not tl.follow
    tl.set_view_start(35.0)                 # y al revés: la barra sigue a la línea
    assert sb.value() == 3500
    tl.set_view_start(999)                  # no se pasa del final
    assert abs(tl.start - tl.max_start()) < 1e-6
    tl.follow = True
    tl.set_playhead(5.0)                    # al seguir la reproducción, la barra se actualiza
    assert sb.value() == int(tl.start * 100) and tl.start < 5.0


def test_timeline_bar_numbers_match_list(strum_video, tmp_path):
    """La barra de compás que pinta la línea de tiempo cae donde la lista dice que empieza ese compás."""
    app = QApplication.instance() or QApplication([])
    v = tmp_path / "clip3.mp4"
    shutil.copy(strum_video[0], v)
    w = MainWindow(str(v))
    w.analyze(False)
    assert wait(app, lambda: w._worker is None and w.analysis is not None)
    g, tl = w.analysis.grid, w.timeline
    spb = g.beats_per_bar * g.subdivisions
    checked = 0
    for b, (start, _end) in w._spans.items():
        if start <= 1e-9:   # compás parcial al inicio del vídeo: el inicio se recorta a 0
            continue
        k = (b + tl.gt.bar_base) * spb                      # posición 0 de ese compás
        if not (tl.gt.kmin <= k < tl.gt.kmin + len(tl.gt.ktimes)):
            continue
        line_t = float(tl.gt.ktimes[k - tl.gt.kmin])
        assert abs(line_t - start) < 0.15, (b + 1, line_t, start)
        checked += 1
    assert checked >= 3


def test_bad_region_does_not_replace_good_analysis(strum_video, tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    v = tmp_path / "clip4.mp4"
    shutil.copy(strum_video[0], v)
    w = MainWindow(str(v))
    w.analyze(False)
    assert wait(app, lambda: w._worker is None and w.analysis is not None)
    before = [s.to_dict() for s in w.analysis.strums]
    asked = []
    monkeypatch.setattr(w, "_confirm_replace", lambda msg: asked.append(msg) or False)
    w.analyze(True, roi=(0, 0, 150, 100))                 # región sin mano
    assert wait(app, lambda: w._worker is None)
    assert asked and "mano" in asked[0]
    assert [s.to_dict() for s in w.analysis.strums] == before   # se conserva el bueno
    assert "descartado" in w.status.text()


def test_block_adjustments():
    QApplication.instance() or QApplication([])
    from strumming.domain.models import Analysis, Grid, Strum, DOWN, UP, SONORO
    from strumming.adapters.gui.main import MainWindow
    w = MainWindow()
    sts = [Strum(1.0 + 0.2 * i, SONORO, DOWN if i % 2 == 0 else UP) for i in range(10)]
    w.set_analysis(Analysis("x.mov", 10.0, 30.0, sts, grid=Grid(150.0, 4, 1.0, 2)))
    sts = w.analysis.strums
    w._save = lambda *a, **k: None
    w._flip_directions()
    assert [s.direction for s in sts[:2]] == [UP, DOWN]
    t0 = sts[0].time
    w._shift_strums(0.010)
    assert abs(sts[0].time - (t0 + 0.010)) < 1e-9
    w.timeline.loop = (1.0, 1.5)
    w._flip_directions()
    assert sts[0].direction == DOWN and sts[-1].direction == DOWN  # el último queda fuera del bucle: solo invertido una vez
    f0 = w.analysis.grid.first_beat
    w._shift_bar_start(1)
    assert abs(w.analysis.grid.first_beat - (f0 + 0.2)) < 1e-6


def test_volume_recent_and_switch_video(strum_video, tone_video, tmp_path):
    from PySide6.QtCore import QSettings
    app = QApplication.instance() or QApplication([])
    v1 = tmp_path / "a.mp4"; v2 = tmp_path / "b.mp4"
    shutil.copy(strum_video[0], v1); shutil.copy(tone_video, v2)
    w = MainWindow()
    w.vol.setValue(40)
    assert abs(w.audio.volume() - 0.4) > 1e-3 and 0 < w.audio.volume() < 0.4   # escala logarítmica
    w.chk_mute.setChecked(True)
    assert w.audio.isMuted()
    w.open_video(v1); w.open_video(v2)
    assert w.video == v2 and w.analysis is None and w.bars.count() == 0
    assert w._recent()[:2] == [str(v2), str(v1)]
    w2 = MainWindow()                                  # persistencia entre sesiones
    assert w2.vol.value() == 40 and w2.chk_mute.isChecked()
    assert len(w2.menu_recent.actions()) >= 2


def test_open_while_busy_asks_and_discards(strum_video, tone_video, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    app = QApplication.instance() or QApplication([])
    v1 = tmp_path / "a.mp4"; v2 = tmp_path / "b.mp4"
    shutil.copy(strum_video[0], v1); shutil.copy(tone_video, v2)
    w = MainWindow(); w.open_video(v1)
    w.analyze(False)
    assert w._worker is not None
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.No)
    w.open_video(v2)
    assert w.video == v1 and w._worker is not None        # cancelar conserva todo
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    w.open_video(v2)
    assert w.video == v2 and w._worker is None and w.analysis is None
    assert wait(app, lambda: not w._orphans)
    assert not store.sidecar_path(v2).exists()             # el resultado abandonado no se aplica


def _hud_window(anchored=False):
    from strumming.domain.models import Analysis, Grid, Strum, DOWN, UP, SONORO
    w = MainWindow()
    w.resize(900, 700)
    sts = [Strum(1.0 + 0.25 * i, SONORO, DOWN if i % 2 == 0 else UP) for i in range(40)]
    w.set_analysis(Analysis("x.mov", 12.0, 30.0, sts, grid=Grid(120.0, 4, 1.0, 2, anchored=anchored)))
    w._save = lambda *a, **k: None
    w.set_workmode("rasgueos")                                  # (sin abrir un vídeo de verdad, la ventana arranca en «Ver»)
    w.show()
    return w


def test_visual_metronome_position_and_painting():
    app = QApplication.instance() or QApplication([])
    w = _hud_window()
    from PySide6.QtCore import QSizeF
    w.vv.video_item.setSize(QSizeF(1600, 900)); w.vv.scene().setSceneRect(w.vv.video_item.boundingRect())   # con vídeo real; sin él no se dibuja
    pos = w.timeline.position_at(1.0 + 0.5 * 5 + 0.05)          # pulso 6 desde el inicio -> compás 2, pulso 2
    assert (pos.bar, pos.beat, pos.sub) == (2, 2, 0)
    pos = w.timeline.position_at(1.0 + 0.25 + 0.01)
    assert (pos.bar, pos.beat, pos.sub) == (1, 1, 1)

    def px(widget):
        from PySide6.QtCore import QRect
        img = widget.grab().toImage()
        return {img.pixel(x, y) for x in range(0, img.width(), 7) for y in range(0, img.height(), 7)}

    w.overlay_cfg.anchor = "top-left"
    w._update_overlay(1.0 + 0.5 + 0.01)
    on = px(w.vv.viewport())
    w.chk_overlay.setChecked(False)
    off = px(w.vv.viewport())
    assert len(on) > len(off)                                  # con el HUD hay píxeles que no estaban
    w.chk_overlay.setChecked(True)
    assert w.overlay_cfg.enabled


def test_start_anchor_resets_bar_numbering_and_silences_before():
    app = QApplication.instance() or QApplication([])
    w = _hud_window()
    w.orig_pos = lambda: 1.5                                     # sin vídeo real cargado
    w._set_first()
    g = w.analysis.grid
    assert g.anchored and abs(g.first_beat - round(w.orig_pos(), 2)) < 1e-9
    f = g.first_beat
    p0 = w.timeline.position_at(f + 0.01)
    assert (p0.bar, p0.beat, p0.sub) == (1, 1, 0)                # aquí empieza el compás 1
    assert w.timeline.position_at(f - 0.3) is None               # antes de la marca no hay metrónomo
    p1 = w.timeline.position_at(f + 4 * 0.5 + 0.01)
    assert (p1.bar, p1.beat) == (2, 1)
    assert all(sl.bar >= 0 for sl in __import__("strumming.domain.grid", fromlist=["x"]).quantize(w.analysis.strums, g))
    w._unanchor()
    assert not w.analysis.grid.anchored


def test_overlay_toolbar_and_double_click():
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest
    app = QApplication.instance() or QApplication([])
    w = _hud_window()
    from PySide6.QtCore import QSizeF
    w.vv._native_size(QSizeF(1600, 900))                        # con vídeo real; sin él no hay botonera
    w.orig_pos = lambda: 2.0
    # doble clic sobre el vídeo = el compás 1 empieza aquí
    QTest.mouseDClick(w.vv.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(200, 150))
    assert w.analysis.grid.anchored and abs(w.analysis.grid.first_beat - 2.0) < 1e-9
    # botonera
    w.overlay_cfg.toolbar = "always"; w.vv.refresh_bar()
    assert w.vv.bar.isVisible()
    bar = w.vv.bar
    bar.toggles["enabled"].click()                                        # interruptor del metrónomo en la botonera
    assert not w.overlay_cfg.enabled and not w.chk_overlay.isChecked()    # y la barra superior lo refleja
    bar.toggles["enabled"].click(); assert w.overlay_cfg.enabled and w.chk_overlay.isChecked()
    for flag in ("chord_enabled", "speed_enabled", "show_section"):
        was = getattr(w.overlay_cfg, flag)
        bar.toggles[flag].click(); assert getattr(w.overlay_cfg, flag) == (not was), flag
        bar.toggles[flag].click(); assert getattr(w.overlay_cfg, flag) == was, flag
    w.chk_chords_hud.setChecked(False); assert not bar.toggles["chord_enabled"].isChecked()   # y al revés: desde arriba se refleja en la botonera
    w.chk_chords_hud.setChecked(True)
    w.set_workmode("rasgueos"); assert bar.btn_mark.isVisibleTo(bar)
    f0 = w.analysis.grid.first_beat
    w.orig_pos = lambda: f0 + 1.0
    bar.btn_mark.click()
    assert abs(w.analysis.grid.first_beat - (f0 + 1.0)) < 1e-9             # «la canción empieza aquí»
    w.set_workmode("ver"); assert not bar.btn_mark.isVisibleTo(bar)        # fuera de Rasgueos no aparece
    texts = [b.text() for b in bar.findChildren(__import__("PySide6.QtWidgets", fromlist=["x"]).QPushButton)]
    assert not any(texts), texts                                           # solo iconos: ningún emoji ni texto suelto
    w.overlay_cfg.toolbar = "never"; w.vv.refresh_bar()
    assert not w.vv.bar.isVisible()
