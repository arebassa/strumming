"""El zoom del vídeo en la ventana: se conserva al cambiar la velocidad, se quita al abrir otro vídeo y no se guarda."""
import json
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from strumming.domain.video_zoom import MAX_ZOOM, STEP, WHOLE, Zoom

from test_menus_layout import all_actions, make_window, menus
from test_text_keys import focus, lyrics
from test_video_zoom_view import drag, feed, inside

ZONE = Zoom(0.25, 0.5, 0.25)


def test_the_zoom_stays_while_the_speed_changes_and_goes_when_another_video_opens(tmp_path):
    w = make_window(tmp_path)
    assert w.vv.zoom == WHOLE
    w.vv.set_zoom(ZONE)
    w._load_speed(w.video, 0.5)                                   # el mismo vídeo a otra velocidad (otro archivo ralentizado)
    w._load_speed(w.video, 1.0)
    w.set_media(w.video, 1500)
    assert w.vv.zoom == ZONE
    other = tmp_path / "otro.mp4"; other.write_bytes(b"x")
    w.open_video(other)
    assert w.vv.zoom == WHOLE
    w.close()


def test_opening_the_same_video_again_also_starts_without_zoom(tmp_path):
    w = make_window(tmp_path)
    w.vv.set_zoom(ZONE)
    w.open_video(w.video)                                         # «Nuevo» sobre el mismo vídeo: empieza de cero
    assert w.vv.zoom == WHOLE
    w.close()


def test_the_zoom_is_not_saved_in_the_analysis_nor_in_the_history(tmp_path):
    w = make_window(tmp_path)
    saved = lambda: json.dumps(w.analysis.to_dict(), default=str, sort_keys=True)
    before = (len(w.history.undo_stack), len(w.history.redo_stack), saved())
    w.vv.set_zoom(ZONE)
    w.vv.set_zoom(ZONE.zoom_in())
    w.vv.reset_zoom()
    assert (len(w.history.undo_stack), len(w.history.redo_stack), saved()) == before
    assert '"zoom"' not in before[2].lower()                       # ni como campo del archivo del análisis
    w.close()


# ───────────────────────────── teclas y menú ─────────────────────────────
@pytest.fixture
def win(tmp_path):
    w = make_window(tmp_path)
    yield w
    w.close()


def acts(w):
    return {a.text(): a for a in all_actions(w)}


def test_the_visualization_menu_has_the_video_zoom_with_its_keys(win):
    a = acts(win)
    assert [s.toString() for s in a["Acercar el vídeo"].shortcuts()][:2] == ["+", "="]
    assert a["Alejar el vídeo"].shortcut().toString() == "-" and a["Ver el vídeo entero"].shortcut().toString() == "0"
    names = [x.text() for x in menus(win)["Visualización"].actions()]
    assert {"Acercar el vídeo", "Alejar el vídeo", "Ver el vídeo entero"} <= set(names)
    assert a["Acercar la línea de tiempo"].shortcut().toString() == "Ctrl+=" and a["Alejar la línea de tiempo"].shortcut().toString() == "Ctrl+-"
    assert a["Ver todo el vídeo en la línea de tiempo"].shortcut().toString() == "Ctrl+0"      # el de la línea de tiempo sigue siendo otro


@pytest.mark.parametrize("key,mods", [(Qt.Key_Plus, Qt.NoModifier), (Qt.Key_Equal, Qt.NoModifier), (Qt.Key_Plus, Qt.ShiftModifier)],
                         ids=["más", "igual", "más con mayús (teclado inglés)"])
def test_plus_and_equals_zoom_in_one_step_around_the_centre(win, key, mods):
    target = focus(win, win.btn_play)
    QTest.keyClick(target, key, mods)
    z = win.vv.zoom
    assert z.f == pytest.approx(1 / STEP) and (z.x + z.f / 2, z.y + z.f / 2) == pytest.approx((.5, .5))
    QTest.keyClick(target, key, mods)
    assert win.vv.zoom.f == pytest.approx(1 / STEP ** 2)


def test_minus_zooms_out_and_zero_shows_the_whole_video(win):
    target = focus(win, win.btn_play)
    win.vv.set_zoom(Zoom(.25, .25, .5))
    QTest.keyClick(target, Qt.Key_Minus)
    assert win.vv.zoom.f == pytest.approx(.75)
    win.vv.set_zoom(Zoom(.25, .25, .5))
    QTest.keyClick(target, Qt.Key_0)
    assert win.vv.zoom == WHOLE
    QTest.keyClick(target, Qt.Key_Minus); QTest.keyClick(target, Qt.Key_0)         # sin zoom no pasa nada
    assert win.vv.zoom == WHOLE


@pytest.mark.parametrize("key,char", [(Qt.Key_Plus, "+"), (Qt.Key_Equal, "="), (Qt.Key_Minus, "-"), (Qt.Key_0, "0")], ids=["+", "=", "-", "0"])
def test_the_zoom_keys_are_typed_in_text_fields_and_do_not_zoom(win, key, char):
    win.vv.set_zoom(Zoom(.25, .25, .5))
    ed = lyrics(win, "")
    QTest.keyClick(ed, key)
    assert ed.toPlainText() == char and win.vv.zoom == Zoom(.25, .25, .5)
    win.set_workmode("nombrar")
    line = focus(win, win.name_edit)
    line.clear(); QTest.keyClick(line, key)
    assert line.text() == char and win.vv.zoom == Zoom(.25, .25, .5)


def test_the_timeline_zoom_keys_do_not_touch_the_video_zoom(win):
    target = focus(win, win.btn_play)
    before = win.timeline.view.window
    QTest.keyClick(target, Qt.Key_Equal, Qt.ControlModifier)
    assert win.timeline.view.window != before and win.vv.zoom == WHOLE


def test_the_entries_follow_the_state_of_the_zoom(win):
    a = acts(win)
    assert a["Acercar el vídeo"].isEnabled() and not a["Alejar el vídeo"].isEnabled() and not a["Ver el vídeo entero"].isEnabled()
    win.vv.zoom_in()
    assert all(a[n].isEnabled() for n in ("Acercar el vídeo", "Alejar el vídeo", "Ver el vídeo entero"))
    for _ in range(12):
        win.vv.zoom_in()
    assert win.vv.zoom.factor == pytest.approx(MAX_ZOOM)
    assert not a["Acercar el vídeo"].isEnabled() and a["Alejar el vídeo"].isEnabled()
    a["Ver el vídeo entero"].trigger()
    assert win.vv.zoom == WHOLE and a["Acercar el vídeo"].isEnabled() and not a["Alejar el vídeo"].isEnabled() and not a["Ver el vídeo entero"].isEnabled()
    a["Acercar el vídeo"].trigger(); a["Acercar el vídeo"].trigger(); a["Alejar el vídeo"].trigger()
    assert win.vv.zoom.f == pytest.approx(1 / STEP)


def test_the_entries_are_in_step_when_the_zoom_changes_from_anywhere(win):
    a = acts(win)
    win.vv.set_zoom(Zoom(0, 0, .125))                                # p. ej. al elegir una zona con el ratón
    assert not a["Acercar el vídeo"].isEnabled() and a["Alejar el vídeo"].isEnabled()
    win.vv.reset_zoom()
    assert a["Acercar el vídeo"].isEnabled() and not a["Alejar el vídeo"].isEnabled()


def test_the_keys_of_the_video_zoom_are_shown_in_the_shortcut_help_and_the_tooltips(win):
    from strumming.adapters.gui.shortcuts import keycaps, key_text
    from test_menus_layout import _rows
    assert keycaps("+") == ["+"] and keycaps("Shift++") == ["⇧", "+"] and keycaps("Ctrl++") == ["⌘", "+"] and keycaps("-") == ["-"] and keycaps("0") == ["0"]
    assert key_text("+") == "+"
    win._show_shortcuts()
    rows = _rows(win._shortcuts_dlg)
    assert rows["Acercar el vídeo"] == "+" and rows["Alejar el vídeo"] == "-" and rows["Ver el vídeo entero"] == "0"
    assert rows["Acercar la línea de tiempo"] == "⌘="                           # el otro zoom, aparte


# ───────────────────────────── la botonera y la lupa desde la ventana ─────────────────────────────
def test_the_bar_buttons_show_their_keys_in_the_tooltips(win):
    bar = win.vv.bar
    assert bar.btn_in.toolTip().endswith("(+)") and bar.btn_out.toolTip().endswith("(-)") and bar.btn_all.toolTip().endswith("(0)")
    assert "Acercar" in bar.btn_in.toolTip() and "Alejar" in bar.btn_out.toolTip() and "entero" in bar.btn_all.toolTip()
    assert "⇧" in bar.btn_pick.toolTip() and "zona" in bar.btn_pick.toolTip()


def test_the_menu_entry_arms_and_disarms_the_magnifier(win):
    feed(win.vv)
    entry = acts(win)["Elegir la zona del zoom"]
    entry.trigger()
    assert win.vv.picking and win.vv.bar.btn_pick.isChecked() and "Esc" in win.status.text()
    entry.trigger()
    assert not win.vv.picking and not win.vv.bar.btn_pick.isChecked()


def test_without_a_video_on_screen_the_menu_entry_only_says_so(win):
    win.status.setText("Otro mensaje")
    acts(win)["Elegir la zona del zoom"].trigger()
    assert not win.vv.picking and win.status.text() == "Abre un vídeo primero."


def test_the_hint_of_the_magnifier_goes_away_when_it_is_switched_off_unless_something_else_was_said(win):
    feed(win.vv)
    entry = acts(win)["Elegir la zona del zoom"]
    win.status.setText("Listo")
    entry.trigger()
    assert "Esc" in win.status.text()
    entry.trigger()
    assert win.status.text() == "Listo"                                    # la pista se quita y vuelve lo que había
    entry.trigger()
    win.status.setText("Guardado")                                         # si mientras tanto la barra dijo otra cosa, se respeta
    win.vv.set_picking(False)
    assert win.status.text() == "Guardado"


def test_the_window_takes_escape_only_when_it_cancels_the_magnifier(win):
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QKeyEvent

    def esc() -> bool:
        ev = QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier)
        win.keyPressEvent(ev)
        return ev.isAccepted()
    feed(win.vv)
    assert esc() is False
    win.vv.set_picking(True)
    assert esc() is True and not win.vv.picking


def test_escape_cancels_the_magnifier_wherever_the_focus_is(win):
    feed(win.vv)
    target = focus(win, win.btn_play)
    win.vv.set_picking(True)
    QTest.keyClick(target, Qt.Key_Escape)
    assert not win.vv.picking and not win.vv.bar.btn_pick.isChecked()


def test_opening_another_video_switches_the_magnifier_off(win, tmp_path):
    feed(win.vv)
    win.vv.set_picking(True)
    other = tmp_path / "otro.mp4"; other.write_bytes(b"x")
    win.open_video(other)
    assert not win.vv.picking


def test_the_shortcut_help_explains_the_mouse_gestures_of_the_video_zoom(win):
    from test_menus_layout import _rows
    win._show_shortcuts()
    d = win._shortcuts_dlg
    rows = _rows(d)
    assert "Elegir la zona del zoom del vídeo" in rows and "Mover el zoom del vídeo" in rows
    assert "⇧" in rows["Elegir la zona del zoom del vídeo"] and "lupa" in rows["Elegir la zona del zoom del vídeo"]
    move = rows["Mover el zoom del vídeo"]
    assert "arrastrar" in move and "⌥" in move and "Marcar acordes" in move and "rueda" in move            # arrastrar (con ⌥ en «Marcar acordes») o la rueda
    assert "Zoom de la línea de tiempo" in rows                                                             # el de la línea de tiempo sigue ahí
    for q in ("zoom", "lupa"):
        d.search.setText(q)
        found = _rows(d)
        assert "Elegir la zona del zoom del vídeo" in found and ("Mover el zoom del vídeo" in found or q == "lupa")
    d.search.setText("+")
    assert "Acercar el vídeo" in _rows(d)
    d.search.setText("")


def test_the_diagnostic_report_says_how_the_video_is_zoomed(win):
    from strumming.adapters.gui import diagnostics
    win.vv.set_zoom(Zoom(.25, .5, .25))
    ui = diagnostics._ui(win)
    assert ui["vídeo"]["zoom"] == {"x": .25, "y": .5, "lado": .25, "aumento": 4.0, "lupa_armada": False}


# ───────────────────────────── arrastrar para mover la zona ─────────────────────────────
BIG = Zoom(.25, .25, .5)


def test_the_view_is_told_in_which_modes_a_plain_drag_moves_the_zone(win):
    for mode, expected in (("marcar", False), ("rasgueos", True), ("marcar", False), ("nombrar", True), ("ver", True), ("ralentizar", True)):
        win.set_workmode(mode)
        assert win.vv.drag_moves_zone is expected, mode


def test_in_mark_chords_pressing_still_marks_at_once_and_only_alt_moves_the_zone(win):
    feed(win.vv)
    win.set_workmode("marcar")
    win.vv.set_zoom(BIG)
    marks = lambda: len(win.analysis.chords)
    n = marks()
    drag(win.vv, inside(win.vv, .5, .5), inside(win.vv, .7, .5), mods=Qt.NoModifier)
    assert win.vv.zoom == BIG and marks() == n + 1                                  # pulsar marcó el acorde, al pulsar, y arrastrar no movió nada
    win.orig_pos = lambda: 6.0                                                      # otro instante: si volviera a marcar, se vería
    drag(win.vv, inside(win.vv, .5, .5), inside(win.vv, .7, .5), mods=Qt.AltModifier)
    assert win.vv.zoom.x == pytest.approx(.15, abs=.01) and marks() == n + 1        # ⌥ + arrastrar mueve la zona y no marca
    QTest.mouseClick(win.vv.viewport(), Qt.LeftButton, Qt.AltModifier, inside(win.vv, .5, .5))
    assert marks() == n + 1                                                         # ni ⌥ + clic sin arrastrar
    QTest.mouseClick(win.vv.viewport(), Qt.LeftButton, Qt.NoModifier, inside(win.vv, .5, .5))
    assert marks() == n + 2                                                         # y pulsar a secas sigue marcando


@pytest.mark.parametrize("mode", ["ver", "ralentizar", "rasgueos", "nombrar"])
def test_in_the_other_modes_a_plain_drag_moves_the_zone_and_marks_nothing(win, mode):
    feed(win.vv)
    win.set_workmode(mode)
    win.vv.set_zoom(BIG)
    chords = [(c.time, c.name) for c in win.analysis.chords]
    drag(win.vv, inside(win.vv, .5, .5), inside(win.vv, .7, .4), mods=Qt.NoModifier)
    assert win.vv.zoom.x == pytest.approx(.15, abs=.01) and win.vv.zoom.y == pytest.approx(.30, abs=.01)
    assert [(c.time, c.name) for c in win.analysis.chords] == chords
    drag(win.vv, inside(win.vv, .5, .5), inside(win.vv, .6, .5), mods=Qt.AltModifier)           # ⌥ también vale
    assert win.vv.zoom.x == pytest.approx(.10, abs=.01)


def test_in_rasgueos_a_double_click_still_sets_the_start_of_the_song_with_zoom(win):
    feed(win.vv)
    win.set_workmode("rasgueos")
    win.vv.set_zoom(BIG)
    win.analysis.grid.anchored = False
    QTest.mouseDClick(win.vv.viewport(), Qt.LeftButton, Qt.NoModifier, inside(win.vv, .5, .5))
    assert win.analysis.grid.anchored and win.vv.zoom == BIG
