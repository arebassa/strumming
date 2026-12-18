"""Línea de tiempo: zoom (botones, atajos, deslizador), detalle según el ancho, altura ajustable y ocultarla."""
import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from test_speed_indicator import make_window
from strumming.adapters.gui.timeline_bar import DEFAULT_HEIGHT, MIN_HEIGHT


def test_zoom_methods_keep_the_anchor_and_respect_the_limits(tmp_path):
    w = make_window(tmp_path); tl = w.timeline
    tl._set_window(8.0, 4.0); tl.set_playhead(6.0)
    before = (6.0 - tl.start) / tl.window
    tl.zoom_by(0.5)                                                  # acercar: el cursor sigue en el mismo sitio de la pantalla
    assert tl.window == pytest.approx(4.0) and (6.0 - tl.start) / tl.window == pytest.approx(before)
    for _ in range(10):
        tl.zoom_by(0.5)
    assert tl.window == tl.MIN_WINDOW                                # no pasa del mínimo
    tl.zoom_fit(); assert tl.window == max(tl.duration, 3.0) and tl.start == 0.0
    tl.zoom_by(2.0); assert tl.window == max(tl.duration, 3.0)       # ni del vídeo entero
    w.close()


def test_zoom_to_loop_fits_the_loop_with_a_margin_and_needs_one(tmp_path):
    w = make_window(tmp_path); tl = w.timeline
    tl._set_window(8.0, 0.0)
    tl.zoom_to_loop(); assert tl.window == 8.0                       # sin bucle no hace nada
    assert not w.zoom_row.btn_loop.isEnabled() and not w.act_zoom_loop.isEnabled()
    tl.loop = (10.0, 14.0)
    assert w.zoom_row.btn_loop.isEnabled() and w.act_zoom_loop.isEnabled()
    w.zoom_row.btn_loop.click()
    assert tl.window == pytest.approx(4.0 * 1.24) and tl.start < 10.0 and tl.start + tl.window > 14.0
    assert (tl.start + tl.window / 2) == pytest.approx(12.0)         # centrado en el bucle
    w.close()


def test_zoom_actions_and_shortcuts_are_in_the_menu_and_help(tmp_path):
    w = make_window(tmp_path); A = w._acts
    assert A["Acercar la línea de tiempo"].shortcuts()[0].toString() == "Ctrl+="
    assert A["Alejar la línea de tiempo"].shortcut().toString() == "Ctrl+-"
    assert A["Ver todo el vídeo en la línea de tiempo"].shortcut().toString() == "Ctrl+0"
    tl = w.timeline; tl._set_window(8.0, 0.0)
    A["Acercar la línea de tiempo"].trigger(); assert tl.window < 8.0
    A["Alejar la línea de tiempo"].trigger(); assert tl.window == pytest.approx(8.0)
    A["Ver todo el vídeo en la línea de tiempo"].trigger(); assert tl.window == tl.duration
    assert w.zoom_row.btn_fit.toolTip().endswith("(⌘0)")
    w.close()


def test_slider_follows_and_drives_the_zoom(tmp_path):
    w = make_window(tmp_path); tl = w.timeline; s = w.zoom_row.slider
    tl.zoom_fit(); assert s.value() == 0                             # todo el vídeo: alejado del todo
    tl._set_window(tl.MIN_WINDOW, 0.0); assert s.value() == 100      # lo más cerca posible
    s.setValue(50); assert tl.MIN_WINDOW < tl.window < tl.duration   # a medio camino
    w.close()


def test_minus_and_plus_buttons_zoom_out_and_in_and_there_is_no_zoom_text(tmp_path):
    from PySide6.QtWidgets import QLabel
    w = make_window(tmp_path); tl = w.timeline; r = w.zoom_row
    assert [l.text() for l in r.findChildren(QLabel) if l is not w.loop_mode_panel.label] == []      # sin la palabra «Zoom»: los controles hablan solos (solo el selector de bucles lleva su «Bucles:»)
    assert r.btn_out.text() == "−" and r.btn_in.text() == "+" and "⌘" in r.btn_in.toolTip()
    tl.zoom_fit(); far = tl.window
    r.btn_in.click(); near = tl.window
    assert near < far                                                          # «+» acerca
    r.btn_out.click(); assert abs(tl.window - far) < 1e-6 or tl.window > near  # «−» aleja
    w.close()


def test_detail_follows_the_bar_width_and_hides_what_does_not_fit(tmp_path):
    w = make_window(tmp_path); tl = w.timeline; tl.resize(1200, 196)
    tl._set_window(6.0, 0.0)
    assert tl.detail_level() == 0 and tl.arrow_mode() == "arrow"
    tl.resize(800, 196); tl._set_window(tl.duration, 0.0)            # el vídeo entero en 800 px con compás de 2 s: 100 px por compás
    assert tl.detail_level() == 1 and tl.arrow_mode() == "tick"      # sin números de pulso; los rasgueos, trazos
    tl.resize(120, 196); tl._set_window(tl.duration, 0.0)
    assert tl.detail_level() == 3 and tl.arrow_mode() == "none"      # muy estrecho: ni rasgueos
    tl.grab()                                                        # y se dibuja sin fallar en cada nivel
    w.close()


def test_hide_timeline_button_lives_in_the_transport_strip(tmp_path):
    w = make_window(tmp_path)
    assert w.btn_timeline.parent() is w.btn_play.parent() and w.btn_timeline.isChecked()
    assert w.timeline.isVisible() and w.grip.isVisible() and w.zoom_row.isVisible()
    w.btn_timeline.click()
    assert not (w.timeline.isVisible() or w.grip.isVisible() or w.zoom_row.isVisible()) and w.btn_play.isVisible()
    assert not w._acts["Mostrar la línea de tiempo"].isChecked() and w.settings.value("timeline_visible") in (False, "false")
    w._acts["Mostrar la línea de tiempo"].trigger()
    assert w.timeline.isVisible() and w.btn_timeline.isChecked()
    w.close()


def _mouse(w, typ, y, button=Qt.LeftButton):
    e = QMouseEvent(typ, QPointF(10, 3), QPointF(10, y), button, button, Qt.NoModifier)
    QApplication.sendEvent(w, e)


def test_grip_drags_the_height_within_limits_and_double_click_resets(tmp_path):
    w = make_window(tmp_path); g = w.grip
    assert g.cursor().shape() == Qt.SplitVCursor and g.height() == 6
    h0 = w.timeline.height(); assert h0 == DEFAULT_HEIGHT
    _mouse(g, QEvent.MouseButtonPress, 500)
    _mouse(g, QEvent.MouseMove, 440)                                 # arrastrar 60 px hacia arriba: más alta
    assert w.timeline.height() == h0 + 60
    _mouse(g, QEvent.MouseMove, 900)                                 # hacia abajo de más: mínimo
    assert w.timeline.height() == MIN_HEIGHT
    _mouse(g, QEvent.MouseMove, -5000)                               # hacia arriba de más: como mucho la mitad de la ventana
    assert w.timeline.height() <= max(MIN_HEIGHT, w.centralWidget().height() // 2)
    _mouse(g, QEvent.MouseButtonRelease, -5000)
    assert int(float(w.settings.value("timeline_h"))) == w.timeline.height()
    _mouse(g, QEvent.MouseButtonDblClick, 3)
    assert w.timeline.height() == DEFAULT_HEIGHT
    w.close()


def test_manual_strum_marker_has_a_tooltip(monkeypatch):
    from PySide6.QtCore import QEvent, QPoint, QPointF
    from PySide6.QtGui import QHelpEvent
    from PySide6.QtWidgets import QToolTip
    from PySide6.QtWidgets import QApplication
    from strumming.domain.models import DOWN, SONORO, Strum
    from strumming.adapters.gui.timeline import Timeline
    QApplication.instance() or QApplication([])
    tl = Timeline(); tl.resize(800, 200)
    tl.set_data(10.0, [Strum(2.0, SONORO, DOWN, manual=True), Strum(4.0, SONORO, DOWN)], None)
    tl.start, tl.window = 0.0, 8.0
    shown = []
    monkeypatch.setattr(QToolTip, "showText", lambda pos, text, *a: shown.append(text))
    tl.event(QHelpEvent(QEvent.ToolTip, QPoint(int(tl._x(2.0)), 60), QPoint(0, 0)))
    assert shown and "a mano" in shown[0]
    shown.clear()
    tl.event(QHelpEvent(QEvent.ToolTip, QPoint(int(tl._x(4.0)), 60), QPoint(0, 0)))
    assert not shown


def test_strum_markers_that_do_not_explain_themselves_have_a_tooltip(monkeypatch):
    """El punto (dirección desconocida) y el fantasma dicen qué son; una flecha normal no lleva tooltip; solo con flechas (no con trazos)."""
    from PySide6.QtCore import QEvent, QPoint
    from PySide6.QtGui import QHelpEvent
    from PySide6.QtWidgets import QToolTip
    from PySide6.QtWidgets import QApplication
    from strumming.domain.models import DOWN, FANTASMA, SONORO, UP, Strum
    from strumming.adapters.gui.timeline import Timeline
    QApplication.instance() or QApplication([])
    tl = Timeline(); tl.resize(800, 200)
    tl.set_data(10.0, [Strum(1.0, SONORO, None), Strum(2.0, FANTASMA, UP), Strum(3.0, SONORO, DOWN),
                       Strum(4.0, SONORO, None, manual=True), Strum(5.0, FANTASMA, None)], None)
    tl.start, tl.window = 0.0, 6.0
    assert tl.arrow_mode() == "arrow"
    shown = []
    monkeypatch.setattr(QToolTip, "showText", lambda pos, text, *a: shown.append(text))

    def tip_at(t):
        shown.clear()
        tl.event(QHelpEvent(QEvent.ToolTip, QPoint(int(tl._x(t)), 60), QPoint(0, 0)))
        return shown[0] if shown else None

    dot = tip_at(1.0)
    assert dot and dot.startswith("• Rasgueo de dirección desconocida") and "Se oyó en el audio" in dot and "✎" not in dot
    ghost = tip_at(2.0)
    assert ghost and ghost.startswith("(↑) Rasgueo fantasma") and "ningún ataque en el audio" in ghost and "✎" not in ghost
    assert tip_at(3.0) is None                                           # una flecha normal se entiende sola
    mine = tip_at(4.0)                                                   # el punto que se añadió a mano no «se oyó»: dice las dos cosas
    assert mine and "dirección desconocida" in mine and "Se oyó" not in mine and "✎" in mine
    assert tip_at(5.0).startswith("(•) Rasgueo fantasma")
    tl.start, tl.window = 0.0, 20.0                                      # más lejos: trazos cortos, y ahí no hay tooltip
    assert tl.arrow_mode() == "tick" and tip_at(1.0) is None


def _wheel(tl, dy, mods=Qt.NoModifier, dx=0):
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtGui import QWheelEvent
    p = QPointF(500, 60)
    QApplication.sendEvent(tl, QWheelEvent(p, tl.mapToGlobal(p), QPoint(0, 0), QPoint(dx, dy), Qt.NoButton, mods, Qt.NoScrollPhase, False))


def test_wheel_scrolls_and_shift_wheel_zooms(tmp_path):
    w = make_window(tmp_path); tl = w.timeline
    tl._set_window(4.0, 4.0)
    win0, s0 = tl.window, tl.start
    _wheel(tl, -120)                                                  # rueda sola: desplaza (hacia delante)
    assert tl.window == win0 and tl.start > s0
    s1 = tl.start; _wheel(tl, 120); assert tl.start < s1 and tl.window == win0
    s2 = tl.start; _wheel(tl, 0, dx=-120); assert tl.start > s2       # gesto horizontal del trackpad: también desplaza
    s3 = tl.start; _wheel(tl, 120, Qt.ShiftModifier)                  # Mayús + rueda: zoom (acerca)
    assert tl.window < win0
    far = tl.window; _wheel(tl, -120, Qt.ShiftModifier); assert tl.window > far
    _wheel(tl, 0, Qt.ShiftModifier, dx=120); assert tl.window < far * 1.3          # con Mayús macOS manda el giro como horizontal: sigue siendo zoom
    w.close()
