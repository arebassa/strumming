"""La lógica de la línea de tiempo vive en el dominio y se prueba sin ventana ni Qt."""
import pytest

from strumming.domain import chords as chordlib
from strumming.domain.chord_reading import chord_info, song_start
from strumming.domain.gridtime import GridTime
from strumming.domain.models import DOWN, SONORO, Analysis, Chord, Grid, Strum
from strumming.domain.viewport import Viewport


def _song(chords=()):
    g = Grid(bpm=120.0, beats_per_bar=4, first_beat=2.0, subdivisions=2, anchored=True)
    strums = [Strum(2.0 + 0.25 * i, SONORO, DOWN) for i in range(40)]
    return Analysis("v.mp4", 20.0, 30.0, strums, grid=g, chords=list(chords), start=2.0), GridTime(strums, g, 20.0)


def test_gridtime_without_grid_is_empty_and_safe():
    gt = GridTime([], None, 10.0)
    assert not gt.ready and gt.position_at(1.0) is None and gt.beat_times() is None and gt.snap(1.3) == 1.3
    assert gt.bar_extent(1.0) is None


def test_gridtime_snaps_to_beats_not_subdivisions_and_finds_the_bar():
    a, gt = _song()
    assert gt.ready and gt.snap(2.2) == pytest.approx(2.0) and gt.snap(2.3) == pytest.approx(2.5)
    t0, t1 = gt.bar_extent(3.0)
    assert t0 == pytest.approx(2.0) and t1 == pytest.approx(4.0)               # 4 pulsos a 120 bpm = 2 s
    assert gt.bar_extent(0.5) is None                                          # antes del compás 1


def test_viewport_follows_zooms_and_clamps():
    v = Viewport(); v.duration = 60.0; v.window = 8.0
    assert v.follow_playhead(20.0) and v.start == pytest.approx(18.8) and v.follow
    assert not v.follow_playhead(21.0)
    assert v.set_start(1000.0) and v.start == v.max_start() and not v.follow
    v.zoom_by(0.0001, playhead=30.0); assert v.window == v.MIN_WINDOW           # no pasa del mínimo
    v.zoom_fit(); assert v.window == 60.0 and v.start == 0.0
    v.zoom_to(10.0, 14.0); assert v.window == pytest.approx(4.0 * 1.24) and v.start + v.window / 2 == pytest.approx(12.0)


def test_viewport_detail_levels_follow_the_bar_width():
    v = Viewport(); g = Grid(bpm=120.0, beats_per_bar=4, first_beat=0.0, subdivisions=2)
    v.window = 8.0
    assert v.detail_level(2000, g) == 0 and v.arrow_mode(2000, g) == "arrow"
    v.window = 600.0
    assert v.detail_level(800, g) == 3 and v.arrow_mode(800, g) == "none"
    assert v.x(v.start + v.window / 2, 800) == pytest.approx(400) and v.t(400, 800) == pytest.approx(300)


def test_chord_info_reads_current_next_and_bar_chords():
    a, gt = _song([Chord(2.0, "G"), Chord(3.0, "C"), Chord(4.0, "Am")])
    assert chord_info(None, gt, 3.0) is None and chord_info(a, gt, 1.0) is None            # antes del inicio, nada
    i = chord_info(a, gt, 2.5)
    assert i.label == "G" and i.next_label == "C" and i.next_in == "1 pulso"
    i = chord_info(a, gt, 3.2)
    assert i.label == "C" and i.next_label == "Am" and [c.label for c in i.row.items] == ["G", "C"]
    assert [c.active for c in i.row.items] == [False, True] and i.row.beats == 4 and i.next_beats and i.next_in.startswith(i.next_beats)
    assert song_start(a) == 2.0 and song_start(None) == 0.0


def test_free_time_rejects_duplicates_and_clamps():
    cs = [Chord(2.0, "G")]
    assert chordlib.free_time(cs, 2.0, 10.0) is None
    assert chordlib.free_time(cs, 2.2, 10.0, snap=lambda t: 2.0) is None
    assert chordlib.free_time(cs, 2.2, 10.0, snap=lambda t: 2.0, fallback_exact=True) == pytest.approx(2.2)
    assert chordlib.free_time(cs, 99.0, 10.0) == 10.0 and chordlib.free_time(cs, -3.0, 10.0) == 0.0
