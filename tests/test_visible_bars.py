"""Ver los compases que vienen (PRD 0027): filas en vertical y la secuencia de reproducción."""
import dataclasses

import pytest
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

from strumming.adapters.gui import chord_overlay as co
from strumming.adapters.gui.overlay import OverlayConfig
from strumming.application import export_plan
from strumming.domain.chord_reading import chord_info
from strumming.domain.gridtime import GridTime
from strumming.domain.models import Analysis, Chord, Grid
from strumming.domain.playback_sequence import Sequence
from tests.test_practice_ui import make

SIZE = (1280, 720)


@pytest.fixture(autouse=True)
def _qt_app():
    return QApplication.instance() or QApplication([])


def song(marks=((0.0, "C"), (2.0, "F"), (3.0, "D"), (4.0, "G"), (6.0, "Am")), duration=10.0):
    """120 bpm en 4/4: cada compás dura 2 s; hay 5 compases completos."""
    a = Analysis("v.mp4", duration, 30.0, [], grid=Grid(120.0, 4, 0.0, 2, anchored=True), chords=[Chord(t, n) for t, n in marks])
    return a, GridTime([], a.grid, duration)


def names(row):
    return None if row is None else [i.label for i in row.items if i.cell >= 0]


def cfg(**k):
    c = OverlayConfig()
    c.chord_bar = True
    for key, value in k.items():
        setattr(c, key, value)
    return c


def render(c, info):
    img = QImage(*SIZE, QImage.Format_ARGB32); img.fill(QColor("#404040"))
    p = QPainter(img); co.paint_chord_overlay(p, QRectF(0, 0, *SIZE), c, info); p.end()
    return img


def test_the_bars_that_come_follow_the_playing_one_and_end_empty():
    a, gt = song()
    info = chord_info(a, gt, 0.5, bars=3)
    assert [names(r) for r in (info.row, *info.upcoming)] == [["C"], ["F", "D"], ["G"]]
    assert any(i.active for i in info.row.items) and not any(i.active for r in info.upcoming for i in r.items)
    info = chord_info(a, gt, 8.5, bars=3)                       # el último compás
    assert names(info.row) == ["Am"] and info.upcoming == (None, None)


def test_one_bar_is_what_there_was():
    a, gt = song()
    assert chord_info(a, gt, 2.5).upcoming == () and chord_info(a, gt, 2.5).row == chord_info(a, gt, 2.5, bars=1).row


@pytest.mark.parametrize("joined", [True, False])
def test_adding_bars_grows_downwards_and_moves_neither_the_group_nor_the_first_bar(joined):
    a, gt = song()
    info = chord_info(a, gt, 0.5, bars=4)
    lays = [co.layout(cfg(chord_bars=n, chord_row_joined=joined, chord_row_x=0.5, chord_row_y=0.4, chord_x=0.4, chord_y=0.2),
                      info.song, *SIZE) for n in (1, 2, 3, 4)]
    one = lays[0].rects["row"]
    for lay in lays[1:]:
        r = lay.rects["row"]
        assert (r.x, r.y, r.w) == pytest.approx((one.x, one.y, one.w)) and lay.rects["current"] == lays[0].rects["current"]
    heights = [lay.rects["row"].h for lay in lays]
    assert heights == sorted(heights) and len(set(heights)) == 4


def test_the_empty_bars_keep_their_room():
    a, gt = song()
    c = cfg(chord_bars=4)
    first, last = co.layout(c, chord_info(a, gt, 0.5, 4).song, *SIZE), co.layout(c, chord_info(a, gt, 8.5, 4).song, *SIZE)
    assert first.rects["row"] == last.rects["row"]
    r = last.rects["row"]
    assert render(c, chord_info(a, gt, 8.5, 4)).pixelColor(int(r.cx), int(r.bottom - 4)) != QColor("#404040")      # el fondo llega abajo


def test_a_bar_without_names_is_still_drawn_when_more_bars_show():
    a, gt = song(marks=((0.0, "C"), (8.0, "G")))
    info = chord_info(a, gt, 0.5, bars=2)
    assert info.upcoming[0] is not None


def test_the_setting_is_global_and_per_song():
    c = cfg()
    c.bind({"chord": {"bars": 3}})
    assert c.chord_bars == 3 and c.own_blocks() == ("row",)
    c.restore_block("row")
    assert c.chord_bars == 1


# ───────────────────────── la secuencia de reproducción

def seq(*spans, circular=False):
    return Sequence(tuple(spans), circular)


def see(t, sequence, at=0, bars=3, **kw):
    a, gt = song(**kw)
    info = chord_info(a, gt, t, bars, sequence, at)
    return [names(r) for r in (info.row, *info.upcoming)], info


def test_in_a_loop_the_rows_the_next_chord_and_the_beats_go_round():
    loop = seq((2.0, 6.0), circular=True)                       # compases 2 y 3: F D | G
    rows, info = see(4.5, loop)
    assert rows == [["G"], ["F", "D"], ["G"]]
    assert (info.next_label, info.next_beats) == ("F", "3")     # y no «Am», que es lo que sigue en la canción


def test_a_loop_shorter_than_the_visible_bars_repeats_it():
    rows, info = see(2.5, seq((2.0, 4.0), circular=True), bars=4)
    assert rows == [["F", "D"]] * 4


def test_one_chord_in_the_loop_announces_nothing():
    _rows, info = see(4.5, seq((4.0, 6.0), circular=True))
    assert info.next_label is None and info.next_in is None


def test_a_loop_that_cuts_bars_only_shows_what_is_heard():
    rows, info = see(3.2, seq((3.0, 5.0), circular=True), bars=2)       # de la mitad del compás 2 a la mitad del 3
    assert info.row.audible == (2, 4) and names(info.row) == ["D"]
    assert info.upcoming[0].audible == (0, 2) and names(info.upcoming[0]) == ["G"]
    cells = {i.label: i.cell for i in info.row.items if i.cell >= 0}
    assert cells == {"D": 2}                                             # en su sitio, no en el pulso 1


def test_entering_the_loop_again_flashes_only_if_the_chord_changes():
    _r, info = see(2.1, seq((2.0, 6.0), circular=True))                  # de G a F
    assert info.changed and info.since == pytest.approx(0.1)
    _r, info = see(5.1, seq((5.0, 6.0), circular=True))                  # una vuelta dentro del G: de G a G
    assert info.since == pytest.approx(1.1)                              # cuenta desde su marca, no desde la vuelta: sin destello


def test_the_room_for_the_beats_left_covers_what_the_loop_can_count():
    a, gt = song(marks=((0.0, "C"), (0.5, "G"), (1.0, "C")))
    info = chord_info(a, gt, 1.5, 1, seq((0.0, 10.0), circular=True))
    assert info.next_beats in {n for _t, n in info.song.beats}


def test_playing_and_looping_in_the_window(tmp_path):
    w, _ = make(tmp_path)
    w.analysis.chords = [Chord(1.0, "C"), Chord(3.0, "F"), Chord(5.0, "G"), Chord(7.0, "Am")]
    w.overlay_cfg.chord_bar, w.overlay_cfg.chord_bars = True, 3
    assert w._playback_sequence(3.5) is None
    w.timeline.loop = (3.0, 7.0)
    assert w._playback_sequence(3.5) == Sequence(((3.0, 7.0),), True) and w._playback_sequence(8.0) is None
    assert w._overlay_state(5.5)[1].next_label == "F"
    w.timeline.loop = None
    assert w._overlay_state(5.5)[1].next_label == "Am"
    w.repeat_all = True
    assert w._overlay_state(7.5)[1].next_label == "C"
    w.close()


# ───────────────────────── la exportación

def test_a_fragment_announces_nothing_after_its_end():
    a, gt = song()
    fragment = export_plan.export_sequence([(2.0, 6.0)], 10.0)
    info = chord_info(a, gt, 4.5, 3, fragment)
    assert info.next_label is None and [names(r) for r in (info.row, *info.upcoming)] == [["G"], None, None]
    assert export_plan.export_sequence([(0.0, None)], 10.0) is None                   # el vídeo entero es la canción, como en pantalla


def test_chosen_sections_follow_each_other():
    a, gt = song()
    two = export_plan.export_sequence([(0.0, 2.0), (6.0, 8.0)], 10.0)
    info = chord_info(a, gt, 0.5, 2, two)
    assert info.next_label == "Am" and names(info.upcoming[0]) == ["Am"]


def test_each_lap_announces_the_next_and_only_the_last_one_ends():
    a, gt = song()

    def states_of(pct, sequence, at):
        return [chord_info(a, gt, t, 2, sequence, at) for t in (4.5, 5.5)]           # G | (vuelta)

    parts = export_plan.lap_parts([(60, 2.0, 6.0, 3), (80, 2.0, 6.0, 2)], states_of)
    assert [(p[0], p[3]) for p in parts] == [(60, 3), (80, 1), (80, 1)]              # las del primer escalón son iguales: se juntan
    assert parts[0][4][1].next_label == "F" and parts[-1][4][1].next_label is None
