"""Lectura estable de los acordes (PRD 0021): fila por casillas, huecos reservados, colocación, plantillas antiguas y lo propio de la canción."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QRectF, QSettings  # noqa: E402
from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from strumming.adapters.gui import chord_overlay as co  # noqa: E402
from strumming.adapters.gui.overlay import OverlayConfig  # noqa: E402
from strumming.domain import overlay_layout as geo  # noqa: E402
from strumming.domain.chord_reading import chord_info  # noqa: E402
from strumming.domain.chord_row import build_row, tolerance  # noqa: E402
from strumming.domain.chord_template import split_legacy  # noqa: E402
from strumming.domain.chords import segments  # noqa: E402
from strumming.domain.gridtime import GridTime  # noqa: E402
from strumming.domain.models import Analysis, Chord, Grid, Strum  # noqa: E402

BEATS = [0.0, 0.5, 1.0, 1.5, 2.0]          # 120 bpm
SIZE = (1280, 720)


@pytest.fixture(autouse=True)
def _qt_app():
    return QApplication.instance() or QApplication([])


def row(marks, t=0.1, times=BEATS, subs=4):
    segs = segments([Chord(w, n) for w, n in marks], 20.0, None)
    return build_row(segs, times, subs, t, None)


def cells(r):
    return [(i.label, i.cell, i.late) for i in r.items]


# ───────────────────────── la fila

def test_three_bars_with_the_same_chords_can_be_told_apart():
    assert cells(row([(0, "C"), (1.0, "G")])) == [("C", 0, False), ("G", 2, False)]
    assert cells(row([(0, "C"), (1.5, "G")])) == [("C", 0, False), ("G", 3, False)]
    assert cells(row([(0, "C"), (0.5, "G")])) == [("C", 0, False), ("G", 1, False)]


@pytest.mark.parametrize("delta,expected", [(-0.039, ("G", 2, False)), (0.039, ("G", 2, False)), (-0.041, ("G", 1, True)), (0.041, ("G", 2, True))])
def test_the_tolerance_around_a_beat(delta, expected):
    r = row([(0, "C"), (1.0 + delta, "G")])
    assert cells(r)[1] == expected
    assert r.items[1].start == pytest.approx((1.0 + delta) / 0.5)          # la línea, siempre en el instante real


def test_the_tolerance_is_never_more_than_half_a_subdivision():
    assert tolerance(0.5, 4) == pytest.approx(0.040)
    assert tolerance(0.25, 4) == pytest.approx(0.03125)                    # 240 bpm con semicorcheas
    fast = [i * 0.25 for i in range(5)]
    assert cells(row([(0, "C"), (0.5 - 0.035, "G")], times=fast))[1] == ("G", 1, True)


def test_changes_around_the_downbeat():
    before = row([(0, "C"), (1.961, "G")])                                  # 39 ms antes del 1 siguiente: es del compás nuevo
    assert cells(before) == [("C", 0, False), ("G", -1, False)]             # solo su tramo en la línea
    assert cells(row([(0, "C"), (1.959, "G")]))[1] == ("G", 3, True)
    nxt = [2.0, 2.5, 3.0, 3.5, 4.0]
    assert cells(row([(0, "C"), (1.961, "G")], times=nxt, t=2.1)) == [("G", 0, False)]
    just_after = cells(row([(0, "C"), (2.039, "G")], times=nxt, t=2.1))
    assert just_after == [("C", -1, False), ("G", 0, False)]          # C solo asoma en la línea
    assert cells(row([(0, "C"), (2.041, "G")], times=nxt, t=2.1)) == [("C", 0, False), ("G", 0, True)]


def test_several_changes_in_one_beat_stay_in_it_in_order():
    r = row([(0, "C"), (1.0, "F"), (1.125, "Am"), (1.25, "G")])
    assert [(i.label, i.cell) for i in r.items] == [("C", 0), ("F", 2), ("Am", 2), ("G", 2)] and r.changing == (2,)


def test_a_change_is_placed_with_the_real_length_of_its_beat():
    uneven = [0.0, 0.4, 1.2, 1.6, 2.0]
    r = row([(0, "C"), (0.8, "G")], times=uneven)
    assert r.items[1].start == pytest.approx(1.5) and r.items[1].cell == 1          # la mitad del segundo pulso, que dura el doble


def test_three_beats_per_bar():
    assert row([(0, "C"), (1.0, "G")], times=BEATS[:4]).beats == 3


# ───────────────────────── plantillas antiguas

def test_the_old_single_template_is_shared_out_between_the_elements():
    assert split_legacy("{current}") == ("{current}", "{next}", "en {beats}", False)
    assert split_legacy("{current}\n→ {next}\nen {in}") == ("{current}", "→ {next}", "en {in}", False)
    assert split_legacy("{current}[->{next}][ // {grade}]") == ("{current}[ {grade}]", "{next}", "en {beats}", True)


def test_loading_old_settings_keeps_what_was_chosen_and_the_original_template():
    st = QSettings(); st.clear()
    st.setValue("overlay/chord_next", True); st.setValue("overlay/chord_template", "{current}->{next}")
    c = OverlayConfig.load(st)
    assert c.chord_next and c.chord_beats and c.chord_template == "{current}" and c.chord_template_original == "{current}->{next}"
    c.save(st)
    again = OverlayConfig.load(st)
    assert again.chord_template_original == "{current}->{next}" and again.chord_template == "{current}"


# ───────────────────────── nada se mueve

def song():
    grid = Grid(120.0, 4, 0.0, 2)
    strums = [Strum(i * 0.25, "sonoro", "down" if i % 2 == 0 else "up") for i in range(48)]
    a = Analysis("v.mp4", 12.0, 30.0, strums, grid)
    a.chords = [Chord(0.0, "C"), Chord(2.0, "F#m7(b5)"), Chord(4.5, "G"), Chord(6.0, "Am"), Chord(8.0, "C")]
    return a, GridTime(strums, grid, 12.0)


def config(**k):
    return OverlayConfig(chord_next=True, chord_beats=True, chord_bar=True, chord_flash=False, chord_template="{current}[ {grade}]", **k)


def places(cfg, t):
    a, gt = song()
    info = chord_info(a, gt, t)
    return co.layout(cfg, info.song, *SIZE).rects


def test_no_element_moves_while_the_song_plays():
    first = places(config(), 0.1)
    for t in (2.1, 3.9, 4.6, 6.2, 9.0, 11.5):
        assert places(config(), t) == first


def test_turning_an_element_off_does_not_move_the_others():
    full = places(config(), 0.1)
    for field in ("chord_show_current", "chord_next", "chord_beats", "chord_bar", "chord_arrow"):
        cfg = config(); setattr(cfg, field, False)
        assert places(cfg, 0.1) == full, field


def test_the_current_name_is_drawn_at_the_same_pixels_whatever_surrounds_it():
    a, gt = song()
    cfg = OverlayConfig(chord_flash=False, chord_background=False, chord_template="{current}\n{grade}")

    def ink(t):
        img = QImage(*SIZE, QImage.Format_ARGB32); img.fill(0)
        p = QPainter(img); co.paint_chord_overlay(p, QRectF(0, 0, *SIZE), cfg, chord_info(a, gt, t)); p.end()
        return bytes(img.constBits())
    assert ink(0.1) == ink(8.5)                      # el mismo acorde (C) con siguientes y compases distintos


@pytest.mark.parametrize("side", geo.SIDES)
@pytest.mark.parametrize("with_", geo.BEATS_WITH)
def test_the_eight_layouts_do_not_overlap_and_the_beats_never_sit_between_the_chords(side, with_):
    r = geo.group((100, 60), (80, 50), (90, 30), side, with_, 20, 3)
    cur, nxt, beats = r["current"], r["next"], r["beats"]
    assert not geo.overlaps(cur, nxt) and not geo.overlaps(beats, cur) and not geo.overlaps(beats, nxt)
    assert (cur.cx, cur.cy) == (0, 0)
    host = nxt if with_ == "next" else cur
    assert min(abs(beats.y - host.bottom), abs(host.y - beats.bottom)) == pytest.approx(3)          # más cerca de su acorde que entre acordes
    if side in ("up", "down"):
        top, low = sorted((cur, nxt), key=lambda x: x.y)
        assert not (top.bottom <= beats.y and beats.bottom <= low.y)


def test_a_group_dragged_against_an_edge_is_brought_inside_without_changing_the_setting():
    cfg = config(chord_x=1.0, chord_y=1.0)
    a, gt = song()
    rects = co.layout(cfg, chord_info(a, gt, 0.1).song, *SIZE).rects
    box = geo.union([rects[k] for k in ("current", "next", "beats")])
    assert box.right <= SIZE[0] and box.bottom <= SIZE[1] and (cfg.chord_x, cfg.chord_y) == (1.0, 1.0)
    assert rects["row"].bottom <= rects["current"].y          # unida, no cabía debajo


def test_what_does_not_fit_is_reported_with_its_cause_and_can_be_fitted():
    a, gt = song()
    cfg = config(chord_size=400)
    s = chord_info(a, gt, 0.1).song
    messages = co.composition_warnings(cfg, s, *SIZE)
    assert any("supera" in m and "F#m7(b5)" in m and "compás 2" in m for m in messages)
    fit = co.fit_to_video(cfg, s, *SIZE)
    assert fit["chord_size"] < 400
    for field, value in fit.items():
        setattr(cfg, field, value)
    assert not co.too_big(cfg, s, *SIZE) and cfg.chord_next_scale == 80


def test_overlaps_with_other_elements_are_named_and_hidden_ones_are_ignored():
    a, gt = song()
    s = chord_info(a, gt, 0.1).song
    cfg = config()
    everywhere = {"metro": geo.Rect(0, 0, *SIZE)}
    assert any("se solapa con el metrónomo" in m for m in co.composition_warnings(cfg, s, *SIZE, others=everywhere))
    cfg = config(chord_enabled=False)
    assert co.composition_warnings(cfg, s, *SIZE, others=everywhere) == []


# ───────────────────────── lo propio de la canción

def test_a_song_keeps_only_what_differs_and_follows_the_rest():
    cfg = OverlayConfig()
    cfg.bind({})
    cfg.chord_x, cfg.chord_y = 0.3, 0.4
    own = cfg.overrides()
    assert own == {"chord": {"x": 0.3, "y": 0.4}} and cfg.own_blocks() == ("group",)
    changed = OverlayConfig(chord_size=150)          # después cambia el tamaño global
    changed.bind(own)
    assert (changed.chord_size, changed.chord_x) == (150, 0.3)
    changed.restore_block("group")
    assert changed.overrides() == {} and changed.chord_x == -1.0


def test_saving_the_global_settings_does_not_take_what_belongs_to_the_song():
    st = QSettings(); st.clear()
    cfg = OverlayConfig()
    cfg.bind({"chord": {"size": 200}})
    cfg.save(st)
    assert OverlayConfig.load(st).chord_size == 100 and cfg.chord_size == 200
    cfg.make_default(); cfg.save(st)
    assert OverlayConfig.load(st).chord_size == 200 and cfg.overrides() == {}
    cfg.bind(None)
    assert cfg.chord_size == 200


def test_the_song_file_remembers_it():
    a, _gt = song()
    a.overlay = {"chord": {"x": 0.25}}
    assert Analysis.from_dict(a.to_dict()).overlay == a.overlay
    assert Analysis.from_dict({k: v for k, v in a.to_dict().items() if k != "overlay"}).overlay == {}
