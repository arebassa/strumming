"""Ver los compases que vienen (PRD 0027): filas en vertical y la secuencia de reproducción."""
import dataclasses

import pytest
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

from strumming.adapters.gui import chord_overlay as co
from strumming.adapters.gui.overlay import OverlayConfig
from strumming.domain.chord_reading import chord_info
from strumming.domain.gridtime import GridTime
from strumming.domain.models import Analysis, Chord, Grid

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
