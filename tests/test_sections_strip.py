"""La franja de las secciones de la línea de tiempo: aspecto de la del recorte, elegir, clic derecho y doble clic (PRD 0017)."""
import pytest
from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QHelpEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QToolTip

from strumming.adapters.gui.timeline import CUT_H, SEC_H, Timeline
from strumming.domain.cuts import CutList


@pytest.fixture()
def tl():
    QApplication.instance() or QApplication([])
    t = Timeline(); t.resize(1000, 200); t.set_data(100.0, [], None); t.view.start, t.view.window = 0.0, 100.0
    t.set_sections([(10.0, 30.0, "Intro", 0), (50.0, 70.0, "Verso", 1)])
    return t


def click(t, secs, y, button=Qt.LeftButton, mods=Qt.NoModifier):
    QTest.mouseClick(t, button, mods, QPoint(int(t._x(secs)), y))


def test_the_strip_is_there_with_sections_and_always_when_asked_for():
    QApplication.instance() or QApplication([])
    t = Timeline(); t.resize(1000, 200); t.set_data(100.0, [], None)
    assert t._top() == 0 and not t._in_sec_strip(5)                           # sin secciones, nada reservado
    t.set_sections_always(True)
    assert t._top() == SEC_H and t._in_sec_strip(5) and not t._in_sec_strip(SEC_H + 1)
    t.grab()                                                                   # vacía también se dibuja
    t.set_sections_always(False); t.set_sections([(1.0, 2.0, "A", 0)])
    assert t._top() == SEC_H                                                   # con secciones sale sola
    assert SEC_H == CUT_H                                                      # y es tan alta como la del recorte


def test_clicking_a_block_chooses_it_and_a_gap_moves_the_playhead(tl):
    clicked, seeks = [], []
    tl.sectionClicked.connect(clicked.append); tl.seekRequested.connect(seeks.append)
    click(tl, 20, 5)                                                           # dentro de «Intro»
    assert clicked == [0] and seeks == []                                      # elegir no mueve la línea (lo decide quien escuche)
    click(tl, 60, 5)
    assert clicked == [0, 1]
    click(tl, 40, 5)                                                           # el hueco entre las dos
    assert clicked == [0, 1, -1] and [round(s) for s in seeks] == [40]         # un hueco: la línea va ahí, como en cualquier otro sitio
    click(tl, 20, SEC_H + 30)                                                  # por debajo de la franja ya no es de la franja
    assert clicked == [0, 1, -1]


def test_right_click_asks_for_the_menu_of_the_block_under_the_mouse(tl):
    asked = []
    tl.sectionMenuRequested.connect(lambda i, pos: asked.append(i))
    click(tl, 60, 5, Qt.RightButton)
    assert asked == [1]
    click(tl, 40, 5, Qt.RightButton)                                           # en un hueco no hay menú
    assert asked == [1]


def test_double_click_in_the_strip_repeats_the_section_and_never_adds_a_strum(tl):
    activated = []
    tl.sectionActivated.connect(activated.append)
    assert tl.edit_strums
    QTest.mouseDClick(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(tl._x(60)), 5))
    assert activated == [1] and tl.strums == []                                # en la franja no se añade un rasgueo
    QTest.mouseDClick(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(tl._x(40)), 5))
    assert activated == [1] and tl.strums == []                                # ni en un hueco de la franja
    QTest.mouseDClick(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(tl._x(40)), SEC_H + 40))
    assert len(tl.strums) == 1                                                 # por debajo, el doble clic de siempre (modo Rasgueos)


def test_shift_drag_from_the_strip_still_makes_a_free_loop(tl):
    loops = []
    tl.loopChanged.connect(loops.append)
    QTest.mousePress(tl, Qt.LeftButton, Qt.ShiftModifier, QPoint(int(tl._x(20)), 5))
    QTest.mouseMove(tl, QPoint(int(tl._x(45)), 5))
    QTest.mouseRelease(tl, Qt.LeftButton, Qt.ShiftModifier, QPoint(int(tl._x(45)), 5))
    assert len(loops) == 1 and loops[0] is not None and round(loops[0][0]) == 20 and round(loops[0][1]) == 45


def test_with_the_cut_strip_above_the_sections_strip_sits_below_it(tl):
    tl.set_cuts(CutList(100.0))
    clicked = []
    tl.sectionClicked.connect(clicked.append)
    click(tl, 20, CUT_H + 5)                                                   # la franja de secciones queda justo debajo de la del recorte
    assert clicked == [0]
    click(tl, 20, 5)                                                           # y encima sigue mandando el recorte
    assert clicked == [0] and tl.cut_sel == ("seg", 0)


def test_hovering_a_block_explains_it_and_a_gap_says_nothing(tl, monkeypatch):
    shown = []
    monkeypatch.setattr(QToolTip, "showText", lambda pos, text, *a: shown.append(text))
    tl.event(QHelpEvent(QEvent.ToolTip, QPoint(int(tl._x(20)), 5), QPoint(0, 0)))
    assert shown and shown[0].startswith("Intro\n") and "clic derecho" in shown[0]
    shown.clear()
    tl.event(QHelpEvent(QEvent.ToolTip, QPoint(int(tl._x(40)), 5), QPoint(0, 0)))
    assert not shown


def test_the_chosen_block_and_a_half_marked_loop_are_drawn(tl):
    tl.set_chosen_section(1); tl.set_pending(35.0); tl.set_playhead(41.0)
    assert tl.sec_sel == 1 and tl.pending == 35.0
    tl.grab()                                                                  # se dibujan sin errores (también con la línea de reproducción antes del inicio)
    tl.set_playhead(30.0); tl.grab()
    tl.set_chosen_section(-1); tl.set_pending(None)
    assert tl.sec_sel == -1 and tl.pending is None
    tl.grab()


def test_an_empty_strip_in_practice_explains_what_it_is_for():
    QApplication.instance() or QApplication([])
    t = Timeline(); t.resize(1000, 200); t.set_data(100.0, [], None); t.view.start, t.view.window = 0.0, 100.0
    t.set_sections_always(True)
    with_hint = t.grab().toImage().copy(0, 0, 1000, SEC_H)
    hint, t.EMPTY_STRIP_HINT = t.EMPTY_STRIP_HINT, ""
    without = t.grab().toImage().copy(0, 0, 1000, SEC_H)
    t.EMPTY_STRIP_HINT = hint
    assert with_hint != without                                                # la pista se dibuja en la franja vacía…
    t.set_pending(10.0); t.set_playhead(20.0)
    assert t.grab().toImage().copy(0, 0, 1000, SEC_H) != with_hint             # …y cede el sitio al bloque «Marcando…» en cuanto hay un inicio marcado
    t.set_pending(None)
    t.set_sections([(10.0, 30.0, "Intro", 0)])
    t.EMPTY_STRIP_HINT = ""
    quiet = t.grab().toImage().copy(0, 0, 1000, SEC_H)
    t.EMPTY_STRIP_HINT = hint
    assert t.grab().toImage().copy(0, 0, 1000, SEC_H) == quiet                 # con secciones no hay pista


def test_a_section_without_a_place_is_not_drawn():
    """Una sección de compases sin cuadrícula no tiene dónde ponerse: llega a la franja sin ancho y no deja ni una raya."""
    QApplication.instance() or QApplication([])
    t = Timeline(); t.resize(600, 160); t.set_data(60.0, [], None); t.view.start, t.view.window = 0.0, 60.0
    t.set_sections([(0.0, 0.0, "Sin sitio", 0)])
    img = t.grab().toImage()
    bg = img.pixelColor(300, 6)
    assert all(img.pixelColor(x, y) == bg for x in range(0, 6) for y in range(1, 20)), "se dibujó algo en la franja"
    t.set_sections([(0.0, 20.0, "Con sitio", 0)])
    assert any(t.grab().toImage().pixelColor(x, 10) != bg for x in range(1, 40))      # y una con sitio sí
