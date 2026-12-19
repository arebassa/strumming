"""El modo de los bucles (Libre, Pulsos o Compases): dónde caen los extremos de un bucle nuevo y cómo se guarda (PRD 0017, fase 5).

La ventana de prueba (`win`) tiene cuadrícula: pulsos cada 0,5 s de 0 a 20 s y compases de 2 s que empiezan en 1, 3, 5… Parte del modo Compases;
cada prueba elige el suyo."""
import json

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QLabel

from strumming import bootstrap
from strumming.adapters.gui.main import MainWindow
from strumming.adapters.gui import icons
from strumming.domain import loop_modes as M
from strumming.domain.models import Section
from tests.test_sections_mark import mark_at, no_grid, spans, unanalysed
from tests.test_sections_ui import bars, loop, secs, win  # noqa: F401  (`win` es un fixture)

BEATS = [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0]
EDGES = {1: 1.0, 2: 3.0, 3: 5.0, 4: 7.0}


def choose(w, mode):
    """La persona pulsa el botón de ese modo del selector."""
    w.loop_mode_panel.buttons[mode].click()


def with_grid(w, grid):
    """Lo contrario de `no_grid`: le devuelve al vídeo su cuadrícula."""
    w.analysis.grid = grid
    w.timeline.grid = grid
    w.timeline.refresh(); w._update_pattern()


def saved_sections(w):
    return json.loads(bootstrap.services().repository.location(w.video).read_text())["sections"]


# ---------- las reglas (dominio) ----------
def test_the_three_modes_have_a_name_and_a_tip_and_the_one_to_start_with_is_free():
    assert M.MODES == (M.FREE, M.BEATS, M.BARS) and M.DEFAULT == M.FREE
    assert [M.LABELS[m] for m in M.MODES] == ["Libre", "Pulsos", "Compases"]
    assert all(M.TIPS[m] for m in M.MODES) and M.NO_GRID_TIP


def test_a_stored_value_that_is_not_a_mode_gives_the_one_to_start_with():
    assert [M.parse(m) for m in M.MODES] == list(M.MODES)
    for junk in (None, "", "compases", "Bars", 3, ["bars"]):
        assert M.parse(junk) == M.FREE


def test_without_a_grid_only_free_is_applied():
    assert [M.effective(m, False) for m in M.MODES] == [M.FREE] * 3
    assert [M.effective(m, True) for m in M.MODES] == list(M.MODES)


def test_the_nearest_beat_is_the_earlier_one_on_a_tie_and_the_ends_catch_what_is_beyond_them():
    assert M.nearest_beat(1.2, BEATS) == 1.0 and M.nearest_beat(1.3, BEATS) == 1.5
    assert M.nearest_beat(1.25, BEATS) == 1.0                                   # a igual distancia, el anterior
    assert M.nearest_beat(-5.0, BEATS) == 0.0 and M.nearest_beat(99.0, BEATS) == 3.0
    assert M.nearest_beat(1.2, [3.0, 1.0, 0.0]) == 1.0                          # los pulsos no tienen que venir ordenados
    assert M.nearest_beat(1.2, []) is None


def test_each_end_sticks_to_its_nearest_beat_whatever_the_order_of_the_marks():
    assert M.snap_to_beats(0.6, 2.4, BEATS) == (0.5, 2.5)
    assert M.snap_to_beats(2.4, 0.6, BEATS) == (0.5, 2.5)


def test_two_marks_on_the_same_beat_make_that_beat_and_at_the_last_beat_the_one_before_it():
    assert M.snap_to_beats(1.1, 1.2, BEATS) == (1.0, 1.5)
    assert M.snap_to_beats(0.0, 0.0, BEATS) == (0.0, 0.5)
    assert M.snap_to_beats(3.0, 3.0, BEATS) == (2.5, 3.0)                       # el último pulso no tiene siguiente


def test_snapping_to_beats_needs_at_least_two_beats():
    assert M.snap_to_beats(1.0, 2.0, []) is None and M.snap_to_beats(1.0, 2.0, [1.0]) is None
    assert M.snap_to_beats(0.0, 9.0, [1.0, 1.5]) == (1.0, 1.5)


def test_each_mode_places_a_loop_its_own_way_and_with_nothing_to_stick_to_it_stays_put():
    assert M.snap_loop(M.FREE, 4.4, 1.3, EDGES, BEATS) == (1.3, 4.4)                # libre: sin redondear, y en orden
    assert M.snap_loop(M.BEATS, 1.3, 2.4, EDGES, BEATS) == (1.5, 2.5)
    assert M.snap_loop(M.BARS, 1.3, 4.9, EDGES, BEATS) == (1.0, 5.0)                # compases 1–2: de la raya 1 a la 3
    assert M.snap_loop(M.BARS, 1.3, 1.4, EDGES, BEATS) == (1.0, 3.0)                # dos marcas en un compás: ese compás
    assert M.snap_loop(M.BEATS, 1.3, 2.4, EDGES, []) == (1.3, 2.4)
    assert M.snap_loop(M.BARS, 1.3, 2.4, {}, BEATS) == (1.3, 2.4)


# ---------- el selector y el menú ----------
def test_a_new_window_starts_free_and_remembers_the_mode_that_was_chosen():
    QApplication.instance() or QApplication([])
    w = MainWindow()
    assert w.sections.choice == M.FREE and w.loop_mode_panel.buttons[M.FREE].isChecked()
    w.sections.set_mode(M.BEATS)
    w.close()
    again = MainWindow()                                                        # otra vez la aplicación: sigue siendo Pulsos (sin vídeo no se ve, pero se recuerda)
    assert again.sections.choice == M.BEATS and again.settings.value("loop_mode") == "beats"
    again.close()
    again.settings.setValue("loop_mode", "algo raro")
    third = MainWindow()
    assert third.sections.choice == M.FREE                                      # lo que no es un modo no rompe nada
    third.close()


def test_the_selector_sits_in_the_zoom_row_next_to_the_loop_zoom_and_is_there_in_every_mode(win):
    w = win
    p = w.loop_mode_panel
    assert w.zoom_row.isAncestorOf(p)
    lay = w.zoom_row.layout()
    assert lay.indexOf(p) == lay.indexOf(w.zoom_row.btn_loop) + 1               # justo tras «Ajustar la vista al bucle»
    for mode in ("ver", "rasgueos", "practica", "recortar"):
        w.set_workmode(mode)
        assert p.isVisibleTo(w), mode                                           # Mayús+arrastrar vale en todos
    w._set_timeline(False)
    assert not p.isVisibleTo(w)                                                 # con la línea de tiempo oculta se oculta con ella


def test_the_selector_is_three_icons_without_text_behind_a_line_that_groups_them_with_the_loop_tools(win):
    w = win
    p = w.loop_mode_panel
    assert [b.text() for b in p.buttons.values()] == ["", "", ""]               # solo iconos: el nombre y lo que hace salen en el tooltip
    assert all(b.isCheckable() and not b.icon().isNull() for b in p.buttons.values())
    for mode, kind in ((M.FREE, "loop_free"), (M.BEATS, "loop_beats"), (M.BARS, "loop_bars")):
        want = icons.icon(kind, "#7d818b", 22, on_color="#ffffff").pixmap(20, 20, QIcon.Normal, QIcon.Off).toImage()
        assert p.buttons[mode].icon().pixmap(20, 20, QIcon.Normal, QIcon.Off).toImage() == want        # cada botón lleva el icono de su modo
    assert [b.accessibleName() for b in p.buttons.values()] == [f"Modo de los bucles: {M.LABELS[m]}" for m in M.MODES]
    assert [b.toolTip() for b in p.buttons.values()] == [M.TIPS[m] for m in M.MODES]
    assert p.findChildren(QLabel) == []                                         # y sin etiqueta de texto
    inner = p.layout()
    items = [inner.itemAt(i).widget() for i in range(inner.count()) if inner.itemAt(i).widget() is not None]
    assert items == [p.separator, *p.buttons.values()] and p.separator.objectName() == "vsep"      # la raya, y tras ella los tres modos
    row = w.zoom_row.layout()
    assert row.indexOf(w.zoom_row.btn_loop) < row.indexOf(p) < row.indexOf(w.bucle_panel)           # zoom | raya y modos | marcar y papelera


def test_a_selector_nobody_has_told_anything_yet_shows_free_chosen_and_the_three_usable():
    from strumming.adapters.gui.loop_mode_panel import LoopModePanel
    QApplication.instance() or QApplication([])
    p = LoopModePanel()                                                         # sola, antes de que la ventana le diga si hay cuadrícula
    assert [b.isChecked() for b in p.buttons.values()] == [True, False, False]
    assert all(b.isEnabled() for b in p.buttons.values())


def test_the_mode_icons_each_draw_something_of_their_own_and_the_chosen_one_is_drawn_apart():
    QApplication.instance() or QApplication([])
    seen = []
    for kind in ("loop_free", "loop_beats", "loop_bars"):
        assert kind in icons.KINDS
        ic = icons.icon(kind, "#7d818b", 22, on_color="#ffffff")             # como los pinta `icon_button(..., checkable=True)`
        off = ic.pixmap(20, 20, QIcon.Normal, QIcon.Off).toImage()
        on = ic.pixmap(20, 20, QIcon.Normal, QIcon.On).toImage()
        assert any(off.pixelColor(x, y).alpha() for x in range(off.width()) for y in range(off.height()))   # un nombre mal escrito da un icono vacío
        assert off != on                                                      # el elegido se dibuja en blanco
        seen.append(off)
    assert seen[0] != seen[1] and seen[1] != seen[2] and seen[0] != seen[2]  # y cada modo, el suyo


def test_the_buttons_choose_the_mode_and_the_menu_follows(win):
    w = win
    p = w.loop_mode_panel
    for mode in (M.BEATS, M.BARS, M.FREE):
        choose(w, mode)
        assert w.sections.choice == mode and w.settings.value("loop_mode") == mode
        assert [b.isChecked() for b in p.buttons.values()] == [m == mode for m in M.MODES]
        assert {m: a.isChecked() for m, a in w.loop_mode_actions.items()} == {m: m == mode for m in M.MODES}


def test_the_menu_entries_choose_the_mode_and_the_selector_follows(win):
    w = win
    play = next(a for a in w.menuBar().actions() if a.text() == "Reproducción").menu()
    sub = next(a for a in play.actions() if a.text() == "Modo de los bucles").menu()
    assert [a.text() for a in sub.actions()] == ["Libre", "Pulsos", "Compases"] and all(a.isCheckable() for a in sub.actions())
    w.loop_mode_actions[M.BEATS].trigger()
    assert w.sections.choice == M.BEATS and w.loop_mode_panel.buttons[M.BEATS].isChecked()
    w.loop_mode_actions[M.BARS].trigger()
    assert w.sections.choice == M.BARS and w.loop_mode_panel.buttons[M.BARS].isChecked() and not w.loop_mode_actions[M.BEATS].isChecked()
    assert w.settings.value("loop_mode") == "bars"


def test_without_a_grid_only_free_can_be_chosen_and_the_choice_comes_back_with_the_grid(win):
    w = win
    p = w.loop_mode_panel
    choose(w, M.BARS)
    grid = w.analysis.grid
    no_grid(w)
    assert w.sections.choice == M.BARS and w.sections.mode == M.FREE            # se guarda la elección; lo que se aplica es Libre
    assert p.buttons[M.FREE].isChecked() and p.buttons[M.FREE].isEnabled()
    assert not p.buttons[M.BEATS].isEnabled() and not p.buttons[M.BARS].isEnabled()
    assert "no tiene compases" in p.buttons[M.BARS].toolTip() and "no tiene compases" in p.buttons[M.BEATS].toolTip()
    assert w.loop_mode_actions[M.FREE].isChecked() and not w.loop_mode_actions[M.BARS].isEnabled() and not w.loop_mode_actions[M.BEATS].isEnabled()
    assert w.settings.value("loop_mode") == "bars"                              # y no se pierde
    with_grid(w, grid)
    assert w.sections.mode == M.BARS and p.buttons[M.BARS].isChecked() and p.buttons[M.BARS].isEnabled() and p.buttons[M.BEATS].isEnabled()
    assert "compases" in p.buttons[M.BARS].toolTip().lower() and "no tiene" not in p.buttons[M.BARS].toolTip()


def test_a_video_that_was_never_analysed_is_always_free_whatever_was_chosen(win, tmp_path):
    w = win
    choose(w, M.BARS)
    unanalysed(w, tmp_path)
    p = w.loop_mode_panel
    assert w.sections.choice == M.BARS and w.sections.mode == M.FREE and p.buttons[M.FREE].isChecked()
    assert not p.buttons[M.BARS].isEnabled() and not p.buttons[M.BEATS].isEnabled()
    mark_at(w, 3.2); mark_at(w, 6.9)
    assert spans(w) == [("Bucle 1", 3.2, 6.9)]                                  # en segundos, donde se marcó


# ---------- «Marcar bucle» (B) ----------
def test_in_free_mode_the_marks_land_where_the_playhead_is_even_with_a_grid_and_the_loop_is_saved_in_seconds(win):
    w = win
    choose(w, M.FREE)
    w._reset_history()
    mark_at(w, 2.2)
    assert w.timeline.pending == 2.2 and "empieza en 0:02.2" in w.status.text()
    mark_at(w, 5.3)
    assert spans(w) == [("Bucle 1", 2.2, 5.3)] and secs(w) == [("Bucle 1", 0, 0)]
    assert w.timeline.loop == (2.2, 5.3) and w.sections.chosen is w.analysis.sections[0]
    assert saved_sections(w) == [{"name": "Bucle 1", "first": 0, "last": 0, "start": 2.2, "end": 5.3}]
    w.undo(); assert w.analysis.sections == []


def test_in_beats_mode_the_marks_stick_to_the_nearest_beat_and_the_loop_is_saved_in_seconds(win):
    w = win
    choose(w, M.BEATS)
    mark_at(w, 2.2)
    assert w.timeline.pending == 2.0                                            # el pulso más cercano a 2,2 s es el de 2,0
    assert "empieza en 0:02.0" in w.status.text() and "pulso más cercano" in w.status.text()
    mark_at(w, 5.3)                                                             # y el de 5,3 s es el de 5,5
    assert spans(w) == [("Bucle 1", 2.0, 5.5)] and secs(w) == [("Bucle 1", 0, 0)]
    assert w.timeline.loop == (2.0, 5.5) and w.jumps[-1] == 2.0
    assert saved_sections(w) == [{"name": "Bucle 1", "first": 0, "last": 0, "start": 2.0, "end": 5.5}]
    assert "0:02.0–0:05.5" in w.status.text()


def test_in_beats_mode_two_marks_on_one_beat_make_a_one_beat_loop_and_the_marks_work_in_any_order(win):
    w = win
    choose(w, M.BEATS)
    mark_at(w, 4.1); mark_at(w, 4.2)                                            # los dos en el pulso de 4,0: ese pulso, hasta el siguiente
    assert spans(w)[-1] == ("Bucle 1", 4.0, 4.5)
    mark_at(w, 8.4); mark_at(w, 7.1)                                            # primero el final y luego el inicio
    assert spans(w)[-1] == ("Bucle 2", 7.0, 8.5)


def test_in_bars_mode_the_marks_stick_to_the_bar_lines_and_the_loop_is_saved_as_bars(win):
    w = win
    e, n = bars(w)
    choose(w, M.BARS)
    mark_at(w, e[3] + 0.2)
    assert w.timeline.pending == e[3] and "empieza en el compás 3" in w.status.text()
    mark_at(w, e[5] - 0.1)
    assert secs(w) == [("Bucle 1", 3, 4)] and spans(w) == []
    assert saved_sections(w) == [{"name": "Bucle 1", "first": 3, "last": 4}]


def test_the_mark_button_says_where_the_start_will_go_according_to_the_mode(win):
    w = win
    tip = w.bucle_panel.btn_mark.toolTip
    choose(w, M.FREE); assert "donde está la línea de reproducción" in tip()
    choose(w, M.BEATS); assert "pulso más cercano" in tip()
    choose(w, M.BARS); assert "compás más cercano" in tip()
    mark_at(w, 3.0)
    assert "final" in tip() and "guardarlo" in tip()                            # a medias, el botón dice lo del final en cualquier modo


def test_changing_the_mode_with_the_start_marked_keeps_the_start_and_the_end_follows_the_new_mode(win):
    w = win
    e, n = bars(w)
    choose(w, M.FREE)
    mark_at(w, 2.2)
    assert w.timeline.pending == 2.2
    choose(w, M.BARS); assert w.timeline.pending == e[2]                        # la raya de compás más cercana a 2,2 s es la de 3,0
    choose(w, M.BEATS); assert w.timeline.pending == 2.0
    choose(w, M.FREE); assert w.timeline.pending == 2.2                         # el instante marcado no se perdió
    choose(w, M.BARS)
    mark_at(w, 6.1)                                                             # el final lo recoge el modo de ese momento
    assert secs(w) == [("Bucle 1", 2, 3)] and w.timeline.pending is None


def test_a_loop_that_crosses_a_section_in_bars_is_refused_in_every_mode(win):
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section("Verso", 2, 2)]                              # de 3,0 a 5,0 s
    w.sections.refresh()
    for mode, a, b in ((M.FREE, 4.0, 6.0), (M.BEATS, 4.1, 6.1), (M.BARS, 3.9, 6.1)):          # en Compases, de la raya de 3,0 a la de 7,0: los compases 2–3
        choose(w, mode)
        w.status.setText("")
        mark_at(w, a); mark_at(w, b)
        assert "No se creó" in w.status.text() and "«Verso»" in w.status.text(), mode
    assert secs(w) == [("Verso", 2, 2)] and w.timeline.pending is None


# ---------- Mayús+arrastrar ----------
def drag(w, a, b):
    """Mayús+arrastrar en la línea de tiempo de `a` a `b` segundos; devuelve el bucle que se ve justo antes de soltar."""
    tl = w.timeline
    y = tl.height() // 2
    QTest.mousePress(tl, Qt.LeftButton, Qt.ShiftModifier, QPoint(int(tl._x(a)), y))
    QTest.mouseMove(tl, QPoint(int(tl._x(b)), y))
    seen = tl.loop
    QTest.mouseRelease(tl, Qt.LeftButton, Qt.ShiftModifier, QPoint(int(tl._x(b)), y))
    return seen


def close(loop_, a, b, tol=0.06):
    return loop_ is not None and abs(loop_[0] - a) < tol and abs(loop_[1] - b) < tol


def test_shift_drag_in_free_mode_goes_where_the_mouse_goes(win):
    w = win
    choose(w, M.FREE)
    seen = drag(w, 2.2, 5.3)
    assert close(seen, 2.2, 5.3) and close(w.timeline.loop, 2.2, 5.3)


def test_shift_drag_in_beats_mode_sticks_to_the_beats_while_dragging_and_after_letting_go(win):
    w = win
    choose(w, M.BEATS)
    seen = drag(w, 2.2, 5.3)
    assert close(seen, 2.0, 5.5, 1e-6) and close(w.timeline.loop, 2.0, 5.5, 1e-6)      # ya se veía pegado antes de soltar
    assert "pegado a los pulsos" in w.sections_panel.hint.text() and "0:02.0 a 0:05.5" in w.sections_panel.hint.text()


def test_shift_drag_in_bars_mode_sticks_to_the_bar_lines(win):
    w = win
    e, n = bars(w)
    choose(w, M.BARS)
    seen = drag(w, 2.2, 5.3)                                                    # el inicio a la raya de 3,0 y el final a la de 5,0
    assert close(seen, e[2], e[3], 1e-6) and close(w.timeline.loop, e[2], e[3], 1e-6)
    assert "compás 2" in w.sections_panel.hint.text()


def test_a_shift_click_or_a_tiny_drag_makes_no_loop_in_any_mode(win):
    w = win
    loops = []
    w.timeline.loopChanged.connect(loops.append)
    for mode in M.MODES:
        choose(w, mode)
        drag(w, 4.2, 4.25)                                                      # unos píxeles: pegado a un pulso o a un compás sería ya un bucle, y no lo es
        assert w.timeline.loop is None, mode
    assert loops == [None, None, None]


def test_the_save_button_saves_the_loop_the_way_the_mode_in_force_says(win):
    w = win
    e, n = bars(w)
    p = w.sections_panel
    loop(w, 2.2, 5.3)                                                           # un bucle a mano, sin pegar
    choose(w, M.FREE)
    assert "0:02.2 a 0:05.3" in p.hint.text() and "(en segundos)" in p.hint.text()
    w.names.append("Libre"); p.btn_save_section.click()
    assert spans(w) == [("Libre", 2.2, 5.3)]
    loop(w, 6.2, 8.3)
    choose(w, M.BEATS)
    assert "0:06.0 a 0:08.5" in p.hint.text() and "pegado a los pulsos" in p.hint.text()
    w.names.append("Pulsos"); p.btn_save_section.click()
    assert spans(w)[-1] == ("Pulsos", 6.0, 8.5)
    loop(w, 11.3, 14.6)
    choose(w, M.BARS)
    assert "compases 6–7" in p.hint.text()
    w.names.append("Compases"); p.btn_save_section.click()
    assert [s for s in secs(w) if s[1]] == [("Compases", 6, 7)] and len(spans(w)) == 2


def test_the_mode_only_rules_new_loops_and_what_is_saved_keeps_its_kind(win):
    w = win
    w.analysis.sections = [Section("Verso", 2, 2), Section.in_seconds("Solo", 9.0, 10.5)]
    w.sections.refresh()
    before = [(s.name, s.first, s.last, s.start, s.end) for s in w.analysis.sections]
    for mode in (M.BEATS, M.BARS, M.FREE, M.BEATS):
        choose(w, mode)
        assert [(s.name, s.first, s.last, s.start, s.end) for s in w.analysis.sections] == before         # cambiar de modo no toca lo guardado


def test_sections_made_in_different_modes_share_the_strip_in_time_order(win):
    w = win
    e, n = bars(w)
    choose(w, M.BARS); mark_at(w, e[4]); mark_at(w, e[5])                       # compás 4: de 7,0 a 9,0 s
    choose(w, M.BEATS); mark_at(w, 3.1); mark_at(w, 4.4)                        # de 3,0 a 4,5 s
    choose(w, M.FREE); mark_at(w, 10.2); mark_at(w, 12.9)                       # de 10,2 a 12,9 s
    assert [s.name for s in w.sections.sections] == ["Bucle 2", "Bucle 1", "Bucle 3"]
    assert [round(x[0], 2) for x in w.timeline.sections] == [3.0, 7.0, 10.2]
    t = w.sections_panel.sections_table
    assert t.headerItem().text(1) == "Tramo" and [t.topLevelItem(i).text(1) for i in range(3)] == ["0:03.0–0:04.5", "4", "0:10.2–0:12.9"]


def test_a_value_that_is_not_a_mode_is_not_taken_for_one(win):
    w = win
    choose(w, M.BARS)
    w.sections.set_mode("basura")
    assert w.sections.choice == M.FREE and w.settings.value("loop_mode") == "free"      # lo que no es un modo da el de entrada


def test_a_loop_in_beats_mode_never_ends_beyond_the_video(win):
    w = win                                                                     # el vídeo dura 20 s, pero la cuadrícula sigue un compás más allá
    choose(w, M.BEATS)
    mark_at(w, 19.9); mark_at(w, 19.95)                                         # los dos en el último pulso (20,0): el bucle es el pulso que lo precede
    assert spans(w) == [("Bucle 1", 19.5, 20.0)]


def test_a_shift_click_without_moving_makes_no_loop_even_right_after_a_long_drag(win):
    w = win
    choose(w, M.BEATS)
    drag(w, 2.2, 5.3)
    assert w.timeline.loop is not None
    w._clear_loop()
    tl = w.timeline
    y = tl.height() // 2
    QTest.mousePress(tl, Qt.LeftButton, Qt.ShiftModifier, QPoint(int(tl._x(8.0)), y))
    QTest.mouseRelease(tl, Qt.LeftButton, Qt.ShiftModifier, QPoint(int(tl._x(8.0)), y))
    assert tl.loop is None                                                      # lo que arrastró el bucle anterior no cuenta para este clic
