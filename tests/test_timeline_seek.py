"""Línea de tiempo de un vídeo sin análisis: la duración llega del reproductor, y un clic o un arrastre llevan la línea de reproducción donde se pulsa."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from strumming.adapters.gui.main import MainWindow


def window_without_analysis(tmp_path, seconds=16.0):
    QApplication.instance() or QApplication([])
    w = MainWindow(); w.resize(1000, 800)
    v = tmp_path / "v.mp4"; v.write_bytes(b"x"); w.video = v
    w.player.duration = lambda: int(seconds * 1000)          # lo que dice el reproductor cuando el vídeo termina de cargar
    w._on_duration(int(seconds * 1000))
    w.show()
    return w


def mouse(tl, typ, t, buttons=Qt.LeftButton):
    x = tl._x(t)
    button = Qt.NoButton if typ == QEvent.MouseMove else Qt.LeftButton
    QApplication.sendEvent(tl, QMouseEvent(typ, QPointF(x, 60), QPointF(x, 60), button, buttons, Qt.NoModifier))


def test_the_timeline_knows_the_duration_of_a_video_without_analysis(tmp_path):
    w = window_without_analysis(tmp_path)
    assert w.analysis is None and w.timeline.duration == pytest.approx(16.0)
    assert w.tl_scroll.maximum() > 0                          # la barra de desplazamiento también se entera: hay más vídeo que ventana
    w.close()


def test_click_on_the_timeline_of_an_unanalysed_video_seeks_where_it_was_pressed(tmp_path):
    w = window_without_analysis(tmp_path)
    tl = w.timeline
    seeks = []
    tl.seekRequested.connect(seeks.append)
    mouse(tl, QEvent.MouseButtonPress, 3.0)
    mouse(tl, QEvent.MouseButtonRelease, 3.0, Qt.NoButton)
    assert seeks == [pytest.approx(3.0, abs=0.05)]            # antes saltaba siempre al segundo 0
    w.close()


def test_dragging_the_playhead_of_an_unanalysed_video_follows_the_mouse_both_ways(tmp_path):
    w = window_without_analysis(tmp_path)
    tl = w.timeline
    seeks = []
    tl.seekRequested.connect(seeks.append)
    mouse(tl, QEvent.MouseButtonPress, 2.0)
    mouse(tl, QEvent.MouseMove, 5.0)
    mouse(tl, QEvent.MouseMove, 1.0)
    mouse(tl, QEvent.MouseButtonRelease, 1.0, Qt.NoButton)
    assert seeks == [pytest.approx(t, abs=0.05) for t in (2.0, 5.0, 1.0)]
    w.close()


def test_the_zoom_can_reach_the_whole_video_when_there_is_no_analysis(tmp_path):
    w = window_without_analysis(tmp_path)
    w.timeline.zoom_fit()
    assert w.timeline.window == pytest.approx(16.0)           # antes no pasaba de 3 s: la línea creía que el vídeo no duraba nada
    w.close()


def test_reopening_the_same_unanalysed_video_keeps_its_duration(tmp_path):
    w = window_without_analysis(tmp_path)
    w.open_video(w.video)                                     # con el mismo vídeo el reproductor no vuelve a avisar de la duración
    assert w.analysis is None and w.timeline.duration == pytest.approx(16.0)
    w.close()


def test_a_slowed_render_without_analysis_keeps_the_duration_of_the_original(tmp_path):
    w = window_without_analysis(tmp_path)
    w.media_speed = 0.5                                       # el archivo cargado es el ralentizado: dura el doble
    w.player.duration = lambda: 32000
    w._on_duration(32000)
    assert w.duration == pytest.approx(16.0) and w.timeline.duration == pytest.approx(16.0)
    w.close()
