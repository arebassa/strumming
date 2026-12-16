"""Progreso de las tareas largas sobre el vídeo (PRD 0014): la vista, el retraso, el bloqueo del vídeo y cancelar (sin pantalla)."""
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
    ov.show_task("Analizando")
    assert ov.percent_text() == "" and ov.isVisibleTo(host)                  # sin dato: gira sin número
    ov.set_progress("Fotograma 10 de 100", 0.1)
    assert ov.percent_text() == "10 %" and ov.phase == "Fotograma 10 de 100"
    ov.set_progress("", 1.7); assert ov.percent_text() == "100 %"            # nunca pasa del 100
    ov.hide_task(); assert not ov.isVisibleTo(host) and not ov._spin.isActive()


def test_the_overlay_covers_the_whole_video_with_a_single_cancel_button():
    QApplication.instance() or QApplication([])
    host = QWidget(); host.resize(600, 400); host.show()
    ov = ProgressOverlay(host); asked = []
    ov.cancelRequested.connect(lambda: asked.append(1))
    ov.show_task("Recortando")
    assert ov.geometry() == host.rect() and ov.btn_cancel.isVisibleTo(ov)
    ov.btn_cancel.click()
    assert asked == [1]
    host.resize(800, 500); ov.relayout(); assert ov.geometry() == host.rect()             # sigue al tamaño del vídeo


def test_a_quick_task_shows_nothing_and_a_long_one_shows_the_overlay(win, monkeypatch):
    t = win.tasks
    monkeypatch.setattr(t, "DELAY_MS", 120)
    t.begin("Rápida"); pump(0.02); t.end(); pump(0.2)
    assert not t.overlay.isVisibleTo(win.vv.viewport())                      # terminó antes del retraso: no parpadea
    t.begin("Larga"); t.progress("Fase", 0.4); pump(0.3)
    assert t.overlay.isVisibleTo(win.vv.viewport()) and t.overlay.percent_text() == "40 %"
    t.end(); assert not t.overlay.isVisibleTo(win.vv.viewport())


def test_every_task_pauses_the_video_and_keeps_it_paused(win, monkeypatch):
    t = win.tasks
    monkeypatch.setattr(t, "DELAY_MS", 0)
    calls = []
    monkeypatch.setattr(win.player, "pause", lambda: calls.append("pause"))
    t.begin("Analizando"); assert calls == ["pause"]                         # se pausa al empezar
    t._keep_paused(QMediaPlayer.PlayingState); assert calls == ["pause", "pause"]      # y si alguien le da al play, vuelve a pausa
    t.end(); calls.clear()
    t._keep_paused(QMediaPlayer.PlayingState)
    assert calls == []                                                       # sin tarea, la reproducción es libre


def test_the_overlay_eats_the_clicks_on_the_video(win, monkeypatch):
    t = win.tasks; clicks = []
    win.vv.clicked.connect(lambda: clicks.append(1))
    monkeypatch.setattr(t, "DELAY_MS", 0)
    t.begin("Exportando"); pump(0.05)
    assert t.overlay.geometry() == win.vv.viewport().rect()                  # cubre todo el vídeo
    QTest.mouseClick(t.overlay, Qt.LeftButton, Qt.NoModifier, QPoint(50, 50)); pump()
    assert clicks == []                                                      # el clic no llega al vídeo
    t.end()


def test_cancel_in_the_overlay_calls_the_task_cancel_and_the_report_says_what_is_running(win, monkeypatch):
    from strumming.adapters.gui import diagnostics
    t = win.tasks; cancelled = []
    monkeypatch.setattr(t, "DELAY_MS", 0)
    t.begin("Exportando", cancel=lambda: cancelled.append(1)); t.progress("Fotograma 3", 0.25); pump(0.05)
    t.overlay.btn_cancel.click()
    assert cancelled == [1]
    info = diagnostics.collect(win)["tarea_larga"]
    assert info["en_marcha"] and info["tarea"] == "Exportando" and info["fracción"] == 0.25
    t.end()
    assert not diagnostics.collect(win)["tarea_larga"]["en_marcha"]


def test_idle_ends_the_task_even_when_it_failed(win):
    win._busy("Algo…", "Tarea")
    assert win.tasks.active
    win._idle()
    assert not win.tasks.active


def test_analysis_shows_the_overlay_and_cancel_really_stops_it(win, monkeypatch):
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
    assert ov.percent_text() in ("20 %", "30 %") and paused                   # el mismo overlay que las demás tareas; el vídeo se pausa
    ov.btn_cancel.click()
    assert stopped.wait(5)                                                   # el cálculo se detuvo de verdad
    assert win._worker is None and not win.tasks.active and "cancelado" in win.status.text() and win.analysis is kept
    end = time.time() + 5
    while win._orphans and time.time() < end:
        QApplication.processEvents(); time.sleep(0.02)
    assert not win._orphans


def test_no_task_title_or_phase_names_the_internal_tools(tone_video, tmp_path):
    """Nada de «Rubber Band», «ffmpeg»… en los textos que se ven: ni en las fases de las tareas ni en las etiquetas de los motores."""
    import re
    from strumming import bootstrap
    from strumming.adapters.gui import menus
    phases = []
    bootstrap.services().slow_video.run(tone_video, 0.5, cache_dir=tmp_path, progress=phases.append)
    for kind in (bootstrap.STRETCH, bootstrap.TEMPO):
        for eng in bootstrap.choices(kind):
            phases += [eng.label, eng.tip]
    bad = re.compile(r"rubber|ffmpeg|atempo|librosa|demucs|pytorch|opencv|brew", re.I)
    assert [p for p in phases if bad.search(p)] == []
