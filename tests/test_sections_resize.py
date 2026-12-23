"""Alargar o acortar una sección arrastrando un borde de su bloque en la franja (ver «Sección» en CONTEXT.md)."""
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest

from strumming.domain import loop_modes as M
from strumming.domain.models import Section
from tests.test_sections_strip import tl  # noqa: F401
from tests.test_sections_ui import bars, secs, win  # noqa: F401

EDGES = {1: 0.0, 2: 2.0, 3: 4.0, 4: 6.0, 5: 8.0}


def test_limits_stop_at_the_neighbours_and_the_video():
    assert M.resize_limits((4, 6), [(0, 2), (8, 9)], 10) == (2, 8)
    assert M.resize_limits((4, 6), [], 10) == (0.0, 10)
    assert M.resize_limits((4, 6), [(5, 7)], 10) == (0.0, 10)            # una que ya se solapaba no frena


def test_a_bar_section_jumps_between_bar_lines_and_keeps_one_bar():
    assert M.resize_bars(2, 2, M.END, 6.4, EDGES, (0, 10)) == (2, 3)
    assert M.resize_bars(2, 2, M.END, 99, EDGES, (0, 6.5)) == (2, 3)     # frenada contra el vecino
    assert M.resize_bars(2, 3, M.END, 0, EDGES, (0, 10)) == (2, 2)       # un compás como mínimo
    assert M.resize_bars(3, 4, M.START, 0.3, EDGES, (2, 10)) == (2, 4)


def test_a_section_in_seconds_follows_the_mode_and_stops_at_the_limit():
    free = lambda side, t: M.resize_seconds(2.0, 4.0, side, t, M.FREE, [], (1.0, 5.5), 0.15)
    assert free(M.END, 4.567) == (2.0, 4.567) and free(M.END, 9) == (2.0, 5.5) and free(M.START, 9) == (3.85, 4.0)
    beats = [0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
    snap = lambda side, t: M.resize_seconds(2.0, 4.0, side, t, M.BEATS, beats, (1.0, 5.5), 0.15)
    assert snap(M.END, 4.8) == (2.0, 5.0) and snap(M.END, 9) == (2.0, 5.5) and snap(M.END, 0) == (2.0, 3.0)


def drag(t, a, b, y=5):
    QTest.mousePress(t, Qt.LeftButton, Qt.NoModifier, QPoint(int(t._x(a)), y))
    QTest.mouseMove(t, QPoint(int(t._x(b)), y))
    QTest.mouseRelease(t, Qt.LeftButton, Qt.NoModifier, QPoint(int(t._x(b)), y))


def test_dragging_an_edge_reports_it_and_a_still_click_is_still_a_click(tl):
    started, ended, clicked = [], [], []
    tl.edgeDragStarted.connect(lambda i, side: started.append((i, side))); tl.edgeDragEnded.connect(lambda: ended.append(1))
    tl.sectionClicked.connect(clicked.append)
    drag(tl, 30, 40)
    drag(tl, 50, 45)
    assert started == [(0, 1), (1, 0)] and len(ended) == 2 and clicked == []
    drag(tl, 30, 30)
    drag(tl, 20, 25)                                                      # el centro no mueve nada
    assert clicked == [0, 0] and len(ended) == 2


def test_between_two_touching_blocks_the_side_of_the_mouse_decides(tl):
    tl.set_sections([(10.0, 30.0, "A", 0), (30.0, 50.0, "B", 1)])
    assert tl._edge_at(tl._x(30) - 3) == (0, 1) and tl._edge_at(tl._x(30) + 3) == (1, 0)


def test_the_cursor_shows_an_edge_can_be_dragged(tl):
    def hover(secs):
        at = QPointF(tl._x(secs), 5)
        QApplication.sendEvent(tl, QMouseEvent(QEvent.MouseMove, at, at, Qt.NoButton, Qt.NoButton, Qt.NoModifier))
    hover(30)
    assert tl.cursor().shape() == Qt.SizeHorCursor
    hover(20)
    assert tl.cursor().shape() == Qt.ArrowCursor


def test_resizing_a_bar_section_saves_it_once_and_undoes(win):
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section("Verso", 2, 3), Section("Coro", 6, 6)]
    w.sections.refresh(); w._reset_history()
    w.orig_pos = lambda: 0.5
    w.sections.begin_resize(0, M.END)
    w.sections.drag_resize(e[5] - 0.05)
    assert secs(w)[0] == ("Verso", 2, 3)                                  # hasta soltar no se toca el análisis
    assert w.jumps[-1] == round(e[5], 2)                                  # en pausa, el vídeo enseña el borde
    w.sections.drag_resize(w.duration)
    w.sections.end_resize()
    assert secs(w) == [("Verso", 2, 5), ("Coro", 6, 6)]                   # frenada contra «Coro»
    assert w.jumps[-1] == 0.5                                             # y el vídeo vuelve a donde estaba
    w.undo(); assert secs(w)[0] == ("Verso", 2, 3)


def test_the_repeating_loop_takes_the_new_edges(win):
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section("Verso", 2, 3)]
    w.sections.refresh(); w.sections.practice(0)
    w.orig_pos = lambda: e[2] + 0.1
    w.sections.begin_resize(0, M.START); w.sections.drag_resize(e[3]); w.sections.end_resize()
    assert secs(w) == [("Verso", 3, 3)]
    a, b = w.timeline.loop
    assert abs(a - e[3]) < 1e-6 and abs(b - e[4]) < 1e-6 and w.jumps[-1] == round(e[3], 2)    # quedaba fuera: al inicio
