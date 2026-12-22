"""Los botones del zoom en la botonera flotante del vídeo y la lupa que elige la zona sin Mayús."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QIcon
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from strumming.adapters.gui import icons
from strumming.adapters.gui.overlay import ChordInfo, OverlayConfig, VideoView
from strumming.domain.video_zoom import MAX_ZOOM, STEP, WHOLE, Zoom

from test_video_zoom_view import POS, approx_zoom, drag, feed, inside


@pytest.fixture
def view():
    QApplication.instance() or QApplication([])
    v = VideoView(OverlayConfig(toolbar="always", show_dots=False))
    v.ghost_allowed = lambda key: False
    v.resize(1000, 500); v.show()
    feed(v)
    return v


def clicks_of(v):
    seen = []
    v.clicked.connect(lambda: seen.append(1))
    return seen


# ───────────────────────────── los botones ─────────────────────────────
def test_the_zoom_buttons_come_after_a_separator_to_the_right_of_the_settings(view):
    b = view.bar
    parts = (b.btn_settings, b.zoom_sep, b.btn_pick, b.btn_out, b.btn_in, b.btn_all)
    xs = [p.geometry().x() for p in parts]
    assert xs == sorted(xs) and len(set(xs)) == len(xs)
    assert b.btn_pick.isCheckable() and not any(x.isCheckable() for x in (b.btn_out, b.btn_in, b.btn_all))
    assert b.height() == b.btn_settings.height() + 8                           # la botonera no crece en alto
    assert b.isVisible() and view.video_rect().contains(b.geometry())          # y cabe sobre el vídeo, centrada abajo
    assert abs(b.geometry().center().x() - view.video_rect().center().x()) <= 1


def test_the_new_icons_draw_in_every_state_and_each_one_its_own():
    QApplication.instance() or QApplication([])
    seen = {}
    for kind in ("lupa", "minus", "zoom_all", "plus"):
        assert kind in icons.KINDS
        ic = icons.icon(kind, "#ffffff", 20)
        for mode in (QIcon.Normal, QIcon.Disabled, QIcon.Active):
            img = ic.pixmap(20, 20, mode).toImage()
            assert any(img.pixelColor(x, y).alpha() for x in range(img.width()) for y in range(img.height())), (kind, mode)   # un nombre mal escrito dibuja nada
        seen[kind] = ic.pixmap(20, 20).toImage()
    imgs = list(seen.values())
    assert all(imgs[i] != imgs[j] for i in range(len(imgs)) for j in range(i + 1, len(imgs)))


def test_the_buttons_zoom_like_the_keys_and_follow_the_zoom_wherever_it_changes(view):
    b = view.bar
    assert b.btn_in.isEnabled() and not b.btn_out.isEnabled() and not b.btn_all.isEnabled()
    b.btn_in.click()
    assert view.zoom.f == pytest.approx(1 / STEP) and b.btn_out.isEnabled() and b.btn_all.isEnabled() and b.btn_in.isEnabled()
    b.btn_out.click()
    assert view.zoom == WHOLE and not b.btn_out.isEnabled() and not b.btn_all.isEnabled()
    drag(view, inside(view, .4, .4), inside(view, .5, .5))           # elegir una zona con el ratón también los actualiza
    assert not view.zoom.is_whole and b.btn_all.isEnabled() and b.btn_out.isEnabled()
    view.set_zoom(Zoom(0, 0, 1 / MAX_ZOOM))
    assert not b.btn_in.isEnabled() and b.btn_out.isEnabled()
    b.btn_all.click()
    assert view.zoom == WHOLE and b.btn_in.isEnabled() and not b.btn_all.isEnabled()


# ───────────────────────────── la lupa ─────────────────────────────
def test_the_magnifier_arms_the_next_plain_drag_and_switches_itself_off(view):
    clicks = clicks_of(view)
    b = view.bar.btn_pick
    b.click()
    assert view.picking and b.isChecked() and view.viewport().cursor().shape() == Qt.CrossCursor
    drag(view, inside(view, .1, .2), inside(view, .5, .6), mods=Qt.NoModifier)               # sin Mayús
    assert approx_zoom(view.zoom, .1, .2, .4)
    assert not view.picking and not b.isChecked() and view.viewport().cursor().shape() != Qt.CrossCursor and clicks == []
    drag(view, inside(view, .1, .1), inside(view, .6, .6), mods=Qt.NoModifier)               # ya sin la lupa, un arrastre normal no elige nada: mueve la zona, con el mismo aumento
    assert abs(view.zoom.f - .4) < .012 and (view.zoom.x, view.zoom.y) == pytest.approx((0, 0))


def test_with_the_magnifier_a_click_or_a_tiny_drag_keeps_it_armed_and_marks_nothing(view):
    clicks = clicks_of(view)
    view.bar.btn_pick.click()
    QTest.mouseClick(view.viewport(), Qt.LeftButton, Qt.NoModifier, inside(view, .5, .5))
    drag(view, inside(view, .5, .5), inside(view, .505, .5), mods=Qt.NoModifier)
    assert view.picking and view.bar.btn_pick.isChecked() and view.zoom == WHOLE and clicks == []
    drag(view, inside(view, .2, .2), inside(view, .6, .6), mods=Qt.NoModifier)
    assert not view.picking and not view.zoom.is_whole


def test_the_magnifier_is_cancelled_by_pressing_it_again_or_with_escape(view):
    b = view.bar.btn_pick
    b.click(); b.click()
    assert not view.picking and not b.isChecked() and view.viewport().cursor().shape() != Qt.CrossCursor
    b.click(); view.setFocus()
    QTest.keyClick(view, Qt.Key_Escape)
    assert not view.picking and not b.isChecked() and view.zoom == WHOLE
    b.click()                                                                                # Esc en pleno arrastre: suelta la zona y la lupa
    drag(view, inside(view, .2, .2), inside(view, .6, .6), mods=Qt.NoModifier, release=False)
    assert view.pick_rect() is not None
    QTest.keyClick(view, Qt.Key_Escape)
    QTest.mouseRelease(view.viewport(), Qt.LeftButton, Qt.NoModifier, inside(view, .6, .6))
    assert view.pick_rect() is None and not view.picking and view.zoom == WHOLE


def test_the_magnifier_wins_over_dragging_an_overlay_box_while_it_is_armed():
    QApplication.instance() or QApplication([])
    v = VideoView(OverlayConfig(toolbar="never", show_dots=False))
    v.resize(1000, 500); v.show(); feed(v)
    v.set_position(POS, 4, 2); v.set_chord(ChordInfo(label="Am", since=9.0)); v.grab()
    moved = []
    v.overlayMoved.connect(lambda: moved.append(1))
    v.set_picking(True)
    start = v._boxes["metro"].center().toPoint()
    drag(v, start, start + QPoint(150, 80), mods=Qt.NoModifier)
    assert moved == [] and not v.zoom.is_whole and not v.picking


def test_without_a_picture_the_magnifier_does_not_arm():
    QApplication.instance() or QApplication([])
    v = VideoView(OverlayConfig(toolbar="always", show_dots=False))
    v.resize(1000, 500); v.show()
    assert not v.has_picture
    v.set_picking(True)
    assert not v.picking
    v.bar.btn_pick.click()                                                                   # el botón también se queda sin pulsar
    assert not v.picking and not v.bar.btn_pick.isChecked()
    feed(v)
    assert v.has_picture
    v.set_picking(True)
    assert v.picking


def test_the_picking_signal_tells_the_buttons_and_the_menu(view):
    seen = []
    view.pickingChanged.connect(seen.append)
    view.set_picking(True); view.set_picking(True); view.set_picking(False); view.set_picking(False)
    assert seen == [True, False]
    view.bar.btn_pick.click()
    assert seen == [True, False, True] and view.bar.btn_pick.isChecked()
    view.set_picking(False)
    assert not view.bar.btn_pick.isChecked()
