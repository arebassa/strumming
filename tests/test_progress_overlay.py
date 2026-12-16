"""Progreso de las tareas largas sobre el vídeo (PRD 0014): la vista, el retraso, bloqueante o píldora y cancelar (sin pantalla)."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import time

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from strumming.adapters.gui.main import MainWindow
from strumming.adapters.gui.progress_overlay import ProgressOverlay


def pump(seconds=0.05):
    end = time.time() + seconds
    while time.time() < end:
        QApplication.processEvents(); time.sleep(0.005)


@pytest.fixture
def win(tmp_path):
    QApplication.instance() or QApplication([])
    w = MainWindow(); w.resize(1100, 800); w.show()
    v = tmp_path / "v.mp4"; v.write_bytes(b"x"); w.video = v
    yield w
    w.close()


def test_the_ring_shows_the_real_percent_and_spins_without_a_number_until_there_is_data():
    QApplication.instance() or QApplication([])
    host = QWidget(); host.resize(600, 400); host.show()
    ov = ProgressOverlay(host)
    ov.show_task("Analizando", True)
    assert ov.percent_text() == "" and ov.isVisibleTo(host)                  # sin dato: gira sin número
    ov.set_progress("Fotograma 10 de 100", 0.1)
    assert ov.percent_text() == "10 %" and ov.phase == "Fotograma 10 de 100"
    ov.set_progress("", 1.7); assert ov.percent_text() == "100 %"            # nunca pasa del 100
    ov.hide_task(); assert not ov.isVisibleTo(host) and not ov._spin.isActive()


def test_blocking_covers_the_whole_video_and_the_pill_only_its_corner():
    QApplication.instance() or QApplication([])
    host = QWidget(); host.resize(600, 400); host.show()
    ov = ProgressOverlay(host)
    ov.show_task("Recortando", True)
    assert ov.geometry() == host.rect() and ov.btn_cancel.isVisibleTo(ov) and not ov.btn_cancel_small.isVisibleTo(ov)
    ov.show_task("Analizando", False)
    g = ov.geometry()
    assert g.width() < 300 and g.height() < 80 and g.right() > host.width() - 30 and g.top() < 30     # arriba a la derecha
    assert ov.btn_cancel_small.isVisibleTo(ov) and not ov.btn_cancel.isVisibleTo(ov)


def test_cancel_buttons_emit_the_signal():
    QApplication.instance() or QApplication([])
    host = QWidget(); host.resize(600, 400); host.show()
    ov = ProgressOverlay(host); asked = []
    ov.cancelRequested.connect(lambda: asked.append(1))
    ov.show_task("a", True); ov.btn_cancel.click()
    ov.show_task("b", False); ov.btn_cancel_small.click()
    assert asked == [1, 1]


def test_a_quick_task_shows_nothing_and_a_long_one_shows_the_overlay(win, monkeypatch):
    t = win.tasks
    monkeypatch.setattr(t, "DELAY_MS", 120)
    t.begin("Rápida", True); pump(0.02); t.end(); pump(0.2)
    assert not t.overlay.isVisibleTo(win.vv.viewport())                      # terminó antes del retraso: no parpadea
    t.begin("Larga", False); t.progress("Fase", 0.4); pump(0.3)
    assert t.overlay.isVisibleTo(win.vv.viewport()) and t.overlay.percent_text() == "40 %"
    t.end(); assert not t.overlay.isVisibleTo(win.vv.viewport())


def test_a_blocking_task_pauses_the_video_and_keeps_it_paused(win, monkeypatch):
    t = win.tasks
    monkeypatch.setattr(t, "DELAY_MS", 0)
    calls = []
    monkeypatch.setattr(win.player, "pause", lambda: calls.append("pause"))
    t.begin("Renderizando", True); assert calls == ["pause"]                 # se pausa al empezar
    t._keep_paused(QMediaPlayer.PlayingState); assert calls == ["pause", "pause"]      # y si alguien le da al play, vuelve a pausa
    t.end(); calls.clear()
    t.begin("Analizando", False); t._keep_paused(QMediaPlayer.PlayingState)
    assert calls == []                                                       # la píldora no toca la reproducción


def test_the_blocking_layer_eats_the_clicks_on_the_video_but_the_pill_does_not(win, monkeypatch):
    t = win.tasks; clicks = []
    win.vv.clicked.connect(lambda: clicks.append(1))
    monkeypatch.setattr(t, "DELAY_MS", 0)
    vp = win.vv.viewport()
    t.begin("Renderizando", True); pump(0.05)
    QTest.mouseClick(t.overlay, Qt.LeftButton, Qt.NoModifier, QPoint(50, 50)); pump()
    assert clicks == []                                                      # el clic no llega al vídeo
    t.end()
    t.begin("Analizando", False); pump(0.05)
    assert t.overlay.width() < vp.width() // 2                               # la píldora no cubre el vídeo: el resto recibe los clics
    t.end()


def test_cancel_in_the_overlay_calls_the_task_cancel_and_the_report_says_what_is_running(win, monkeypatch):
    from strumming.adapters.gui import diagnostics
    t = win.tasks; cancelled = []
    monkeypatch.setattr(t, "DELAY_MS", 0)
    t.begin("Exportando", False, cancel=lambda: cancelled.append(1)); t.progress("Fotograma 3", 0.25); pump(0.05)
    t.overlay.btn_cancel_small.click()
    assert cancelled == [1]
    info = diagnostics.collect(win)["tarea_larga"]
    assert info["en_marcha"] and info["tarea"] == "Exportando" and info["fracción"] == 0.25 and not info["bloqueante"]
    t.end()
    assert not diagnostics.collect(win)["tarea_larga"]["en_marcha"]


def test_idle_ends_the_task_even_when_it_failed(win):
    win._busy("Algo…", "Tarea", blocking=True)
    assert win.tasks.active and not win.progress.isVisibleTo(win)            # con título, la barra antigua no se usa
    win._idle()
    assert not win.tasks.active


def test_analysis_shows_the_pill_keeps_the_video_usable_and_cancel_really_stops_it(win, monkeypatch):
    import threading
    from strumming import bootstrap
    monkeypatch.setattr(win.tasks, "DELAY_MS", 0)
    started, stopped = threading.Event(), threading.Event()
    kept = win.analysis                                                      # lo que había antes (nada): no debe cambiar

    def slow_analysis(video, roi=None, progress=None, quality=None):
        progress("Detectando rasgueos", 0.2); started.set()
        try:
            while True:
                time.sleep(0.01); progress("Detectando rasgueos", 0.3)      # el trabajo avisa de su avance: ahí se entera de la cancelación
        finally:
            stopped.set()
    monkeypatch.setattr(bootstrap.services().analyze, "run", slow_analysis)
    paused = []
    monkeypatch.setattr(win.player, "pause", lambda: paused.append(1))
    win.analyze(False)
    started.wait(5)
    end = time.time() + 3
    while not (win.tasks.overlay.isVisibleTo(win.vv.viewport()) and win.tasks.overlay.fraction) and time.time() < end:
        QApplication.processEvents(); time.sleep(0.01)
    ov = win.tasks.overlay
    assert not ov.blocking and ov.percent_text() in ("20 %", "30 %") and paused == []         # píldora: no se pausa el vídeo
    assert not win.progress.isVisibleTo(win)
    ov.btn_cancel_small.click()
    assert stopped.wait(5)                                                   # el cálculo se detuvo de verdad
    assert win._worker is None and not win.tasks.active and "cancelado" in win.status.text() and win.analysis is kept
    end = time.time() + 5
    while win._orphans and time.time() < end:
        QApplication.processEvents(); time.sleep(0.02)
    assert not win._orphans
