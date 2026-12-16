"""Arrastrar el metrónomo y los acordes sobre el vídeo: posición libre, sin romper los gestos del vídeo."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPoint, QPointF, QRectF, QSettings, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from strumming.domain.grid import BeatPosition
from strumming.adapters.gui.overlay import (ChordInfo, OverlayConfig, OverlayDialog, VideoView, element_xy, place_box,
                                  xy_from_topleft)

POS = BeatPosition(bar=2, beat=3, sub=0, k=5, since=0.5, phase=0.0)


@pytest.fixture
def view(qapp=None):
    QApplication.instance() or QApplication([])
    v = VideoView(OverlayConfig(toolbar="never", show_dots=False))
    v.resize(800, 500); v.show()
    v.video_item.setSize(__import__("PySide6.QtCore", fromlist=["QSizeF"]).QSizeF(1600, 900))
    v.scene().setSceneRect(v.video_item.boundingRect()); v._fit()
    v.set_position(POS, 4, 2); v.set_chord(ChordInfo(label="Am", since=9.0))
    v.grab()                                         # fuerza un dibujo para conocer los recuadros
    return v


def drag(v, start, end, steps=5):
    QTest.mousePress(v.viewport(), Qt.LeftButton, Qt.NoModifier, start)
    for i in range(1, steps + 1):
        p = QPoint(round(start.x() + (end.x() - start.x()) * i / steps), round(start.y() + (end.y() - start.y()) * i / steps))
        QTest.mouseMove(v.viewport(), p)
    QTest.mouseRelease(v.viewport(), Qt.LeftButton, Qt.NoModifier, end)


def test_geometry_roundtrip_and_anchors_are_the_extremes():
    cfg = OverlayConfig()
    video = QRectF(10, 20, 800, 450)
    for anchor, (ex, ey) in {"top-left": (0, 0), "middle-center": (.5, .5), "bottom-right": (1, 1)}.items():
        assert element_xy(OverlayConfig(anchor=anchor), "metro") == (ex, ey)
    cfg.metro_x, cfg.metro_y = 0.3, 0.8
    b = place_box(video, cfg, "metro", 120, 40)
    assert xy_from_topleft(video, cfg, "metro", 120, 40, b.x(), b.y()) == pytest.approx((0.3, 0.8))
    assert xy_from_topleft(video, cfg, "metro", 120, 40, -999, 9999) == (0.0, 1.0)         # nunca sale del vídeo


def test_dragging_the_metronome_moves_it_freely_and_does_not_count_as_a_click(view):
    clicks = []
    view.clicked.connect(lambda: clicks.append(1))
    moved = []
    view.overlayMoved.connect(lambda: moved.append(1))
    b = view._boxes["metro"]
    start = b.center().toPoint()
    drag(view, start, start + QPoint(137, 91))
    assert not clicks and moved == [1]
    nb = view._boxes["metro"] if view.grab() else None
    assert abs(nb.center().x() - (b.center().x() + 137)) < 2 and abs(nb.center().y() - (b.center().y() + 91)) < 2
    assert 0 < view.cfg.metro_x < 1 and 0 < view.cfg.metro_y < 1                # posición libre, no una de las 9
    assert view.cfg.chord_x == -1.0                                              # los acordes no se han tocado


def test_dragging_chords_and_clamping_to_the_video(view):
    b = view._boxes["chord"]
    drag(view, b.center().toPoint(), QPoint(5000, 5000))                         # muy lejos: se queda dentro
    assert (view.cfg.chord_x, view.cfg.chord_y) == (1.0, 1.0)
    vr = view.video_rect()
    view.grab()
    assert vr.contains(view._boxes["chord"])


def test_clicks_elsewhere_still_work_and_clicking_the_box_does_nothing(view):
    clicks, dbl = [], []
    view.clicked.connect(lambda: clicks.append(1)); view.doubleClicked.connect(lambda: dbl.append(1))
    vr = view.video_rect()
    far = QPoint(int(vr.center().x()), int(vr.center().y() + vr.height() * 0.3))
    assert view._grab_at(QPointF(far)) is None
    QTest.mouseClick(view.viewport(), Qt.LeftButton, Qt.NoModifier, far)
    QTest.mouseDClick(view.viewport(), Qt.LeftButton, Qt.NoModifier, far)
    assert clicks and dbl
    n_c, n_d = len(clicks), len(dbl)
    inside = view._boxes["metro"].center().toPoint()
    QTest.mouseClick(view.viewport(), Qt.LeftButton, Qt.NoModifier, inside)      # sin arrastrar
    QTest.mouseDClick(view.viewport(), Qt.LeftButton, Qt.NoModifier, inside)
    assert (len(clicks), len(dbl)) == (n_c, n_d)
    assert view.cfg.metro_x == -1.0                                              # y no se movió nada


def test_grab_zone_is_larger_than_the_visible_box(view):
    b = view._boxes["metro"]
    assert view._grab_at(QPointF(b.left() - 6, b.center().y())) == "metro"
    assert view._grab_at(QPointF(b.left() - 40, b.center().y())) is None


def test_hidden_elements_show_a_ghost_on_hover_so_they_can_be_placed(view):
    view.set_position(None, 4, 2); view.set_chord(None)          # p. ej. antes del inicio de la canción
    view._hover = False; view.grab()
    assert view._boxes == {}
    view._hover = True; view.grab()
    assert set(view._boxes) == {"metro", "chord", "speed", "section"}        # el visor suelto lo permite todo; la ventana filtra (ver abajo)
    b = view._boxes["metro"]
    drag(view, b.center().toPoint(), b.center().toPoint() + QPoint(50, 40))
    assert view.cfg.metro_x >= 0
    view.cfg.enabled = False; view.cfg.chord_enabled = False; view.cfg.speed_enabled = False; view.cfg.show_section = False
    view.grab()
    assert view._boxes == {}                                      # desactivados: nada que coger


def test_custom_position_persists_validates_and_dialog_presets_reset_it(view):
    st = QSettings()
    view.cfg.metro_x, view.cfg.metro_y, view.cfg.chord_x, view.cfg.chord_y = 0.25, 0.6, 0.9, 0.1
    view.cfg.save(st)
    c = OverlayConfig.load(st)
    assert (c.metro_x, c.metro_y, c.chord_x, c.chord_y) == pytest.approx((0.25, 0.6, 0.9, 0.1))
    st.setValue("overlay/metro_x", 7.0); st.setValue("overlay/chord_y", -3.0)           # valores corruptos
    c = OverlayConfig.load(st)
    assert (c.metro_x, c.metro_y) == (-1.0, -1.0) and (c.chord_x, c.chord_y) == (-1.0, -1.0)
    # diálogo: con posición libre no hay esquina marcada en ninguno de los dos elementos; elegir una esquina la descarta
    view.cfg.metro_x, view.cfg.metro_y, view.cfg.chord_x, view.cfg.chord_y = 0.25, 0.6, 0.9, 0.1
    dlg = OverlayDialog(view)
    metro, chords = dlg.groups["metro"], dlg.groups["chords"]
    assert not any(b.isChecked() for b in metro.buttons()) and not any(b.isChecked() for b in chords.buttons())
    assert "libre" in dlg.free_hint["metro"].text().lower() and "libre" in dlg.free_hint["chords"].text().lower()
    dlg.size.setValue(150)                                                                # tocar otro ajuste no pierde la posición
    assert view.cfg.metro_x == 0.25 and view.cfg.chord_x == 0.9
    metro.buttons()[8].click()                                                            # esquina inferior derecha
    assert (view.cfg.metro_x, view.cfg.anchor) == (-1.0, "bottom-right") and view.cfg.chord_x == 0.9
    chords.buttons()[0].click()                                                           # los acordes, igual que el metrónomo
    assert view.cfg.chord_x == -1.0 and view.cfg.chord_anchor == "top-left"
    assert chords.checkedButton().property("anchor") == "top-left" and metro.checkedButton().property("anchor") == "bottom-right"
    # arrastrar de nuevo sobre el vídeo desmarca la esquina (antes quedaba marcada)
    view.cfg.metro_x, view.cfg.metro_y = 0.3, 0.3
    dlg._load_into_widgets()
    assert not any(b.isChecked() for b in metro.buttons()) and "libre" in dlg.free_hint["metro"].text().lower()


def test_metronome_and_chords_have_the_same_settings_laid_out_the_same_way():
    """Misma estructura para los cuatro elementos: mostrar, posición (3×3), aspecto propio y detalles (el destello, salvo la velocidad)."""
    from PySide6.QtWidgets import QFrame
    from strumming.adapters.gui.overlay import ELEMENTS
    QApplication.instance() or QApplication([])
    view = VideoView(OverlayConfig()); dlg = OverlayDialog(view)
    assert dlg.windowTitle() == "Superposición" and [e.key for e in ELEMENTS] == ["metro", "chords", "speed", "section"]
    cards = [f for f in dlg.findChildren(QFrame) if f.objectName() == "section"]
    assert len(cards) == 4 and dlg.tabs.count() == 4                                     # una pestaña por elemento: nada suelto
    assert [dlg.tabs.tabText(i) for i in range(4)] == ["Metrónomo", "Acordes", "Velocidad", "Sección"]
    for el in ELEMENTS:
        assert len(dlg.groups[el.key].buttons()) == 9                                    # misma cuadrícula de posiciones
        if el.flash:                                                                     # destello + color (la velocidad no tiene)
            assert el.flash in dlg.chk and el.flash_color in dlg.colors
        else:
            assert el.key in ("speed", "section")
        assert all(f in dlg.chk for f, _t in el.details)
        for name in OverlayConfig.LOOK:                                                  # y el mismo aspecto, cada uno el suyo
            field = el.prefix + name
            assert (field in dlg.sliders) if name in ("size", "opacity", "margin") else (field in dlg.chk or field in dlg.colors)
    # el aspecto del metrónomo no toca el de los acordes (y al revés)
    cfg = view.cfg
    dlg.sliders["size"].setValue(150)
    assert cfg.size == 150 and cfg.chord_size == 100
    dlg.sliders["chord_opacity"].setValue(40)
    assert cfg.chord_opacity == 40 and cfg.opacity == 90
    dlg.chk["chord_background"].setChecked(False)
    assert cfg.chord_background is False and cfg.background is True
    # cada casilla cambia de verdad su campo de la configuración
    for field in ("show_bar", "chord_next", "flash", "chord_flash", "chord_enabled"):
        w = dlg.chk[field]; before = getattr(cfg, field)
        w.setChecked(not before)
        assert getattr(cfg, field) == (not before), field
    dlg.chk_enabled.setChecked(False)
    assert cfg.enabled is False


def test_chords_inherit_the_old_shared_look_and_use_their_own_margin_and_size(tmp_path):
    from PySide6.QtCore import QSettings
    from strumming.adapters.gui.overlay import paint_chord_overlay
    st = QSettings(str(tmp_path / "old.ini"), QSettings.IniFormat)
    st.setValue("overlay/size", 160); st.setValue("overlay/opacity", 70); st.setValue("overlay/margin", 8)
    st.setValue("overlay/background", False); st.setValue("overlay/text_color", "#ff0000")
    c = OverlayConfig.load(st)                                                           # ajustes de antes: un solo aspecto
    assert (c.chord_size, c.chord_opacity, c.chord_margin, c.chord_background, c.chord_text_color) == (160, 70, 8, False, "#ff0000")
    assert c.look("chord", "size") == 160 and c.look("metro", "margin") == 8
    c.chord_margin = 0; c.margin = 15                                                    # cada elemento con su margen
    video = QRectF(0, 0, 1000, 600)
    assert place_box(video, c, "chord", 100, 40).x() == 0.0 or place_box(video, c, "chord", 100, 40).y() == 0.0
    assert place_box(video, c, "metro", 100, 40).y() == pytest.approx(90.0) or place_box(video, c, "metro", 100, 40).x() == pytest.approx(90.0)


def test_export_uses_the_dragged_position():
    import numpy as np
    from strumming.adapters.gui.exporter import render_overlay_frame
    cfg = OverlayConfig(show_dots=False, chord_enabled=False)
    def where(c):
        raw = render_overlay_frame((640, 360), c, POS, 4, 2, None)
        a = np.frombuffer(raw, np.uint8).reshape(360, 640, 4)[..., 3]
        ys, xs = np.nonzero(a)
        return xs.mean() / 640, ys.mean() / 360
    x0, y0 = where(cfg)                                                   # esquina superior izquierda
    cfg.metro_x, cfg.metro_y = 1.0, 1.0
    x1, y1 = where(cfg)
    assert x0 < 0.3 and y0 < 0.2 and x1 > 0.7 and y1 > 0.8
    cfg.metro_x, cfg.metro_y = 0.5, 0.5
    x2, y2 = where(cfg)
    assert 0.4 < x2 < 0.6 and 0.4 < y2 < 0.6                              # y a medio camino, no solo en las 9 anclas


# ---------- etiqueta de velocidad (tercer elemento) ----------
def test_speed_label_text_rules():
    from strumming.adapters.gui.overlay import SpeedInfo, speed_text
    c = OverlayConfig()
    assert speed_text(c, None) is None and speed_text(c, SpeedInfo(1.0)) is None        # a velocidad normal no se ve…
    assert speed_text(c, SpeedInfo(0.6)) == "60 %"
    assert speed_text(c, SpeedInfo(1.0, 0.6)) == "100 %  →  60 %"                       # …salvo que haya una pendiente
    assert speed_text(c, SpeedInfo(0.6, 0.75)) == "60 %  →  75 %"
    c.speed_pending = False
    assert speed_text(c, SpeedInfo(0.6, 0.75)) == "60 %" and speed_text(c, SpeedInfo(1.0, 0.6)) is None
    c.speed_always = True
    assert speed_text(c, SpeedInfo(1.0)) == "100 %"                                     # «mostrar también a velocidad normal»


def test_speed_label_is_placed_dragged_and_styled_like_the_others():
    from strumming.adapters.gui.overlay import SpeedInfo, paint_speed_overlay, element_xy
    c = OverlayConfig()
    assert c.speed_anchor == "bottom-right" and element_xy(c, "speed") == (1.0, 1.0)
    video = QRectF(0, 0, 1000, 600)
    img = QImage(1000, 600, QImage.Format_ARGB32); img.fill(0); p = QPainter(img)
    box = paint_speed_overlay(p, video, c, SpeedInfo(0.6)); p.end()
    assert box.right() < 1000 and box.bottom() < 600 and box.right() > 850 and box.bottom() > 500   # abajo a la derecha
    c.speed_enabled = False
    p = QPainter(img); assert paint_speed_overlay(p, video, c, SpeedInfo(0.6)) is None; p.end()
    c.speed_enabled = True; c.speed_size = 200
    p = QPainter(img); big = paint_speed_overlay(p, video, c, SpeedInfo(0.6)); p.end()
    assert big.height() > box.height() * 1.8                                           # tamaño propio
    assert c.look("speed", "margin") == c.speed_margin


def test_speed_label_can_be_dragged_and_is_saved(tmp_path):
    from PySide6.QtCore import QSettings
    QApplication.instance() or QApplication([])
    from strumming.adapters.gui.overlay import SpeedInfo
    v = VideoView(OverlayConfig()); v.resize(800, 500); v.show()
    v.video_item.setSize(__import__("PySide6.QtCore", fromlist=["QSizeF"]).QSizeF(800, 450)); v.scene().setSceneRect(v.video_item.boundingRect()); v._fit()
    v.set_speed(SpeedInfo(0.6)); v.grab()
    b = v._boxes["speed"]
    drag(v, b.center().toPoint(), b.center().toPoint() + QPoint(-200, -150))
    assert v.cfg.speed_x >= 0 and v.cfg.speed_y >= 0 and v.cfg.speed_x < 1.0
    st = QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat)
    v.cfg.save(st)
    c = OverlayConfig.load(st)
    assert c.speed_x == pytest.approx(v.cfg.speed_x) and c.speed_anchor == "bottom-right"
    st.setValue("overlay/speed_x", 9.0)
    assert OverlayConfig.load(st).speed_x == -1.0                                      # valor corrupto: se descarta


def test_speed_settings_in_the_dialog_change_the_config():
    QApplication.instance() or QApplication([])
    view = VideoView(OverlayConfig()); dlg = OverlayDialog(view); cfg = view.cfg
    dlg.chk["speed_always"].setChecked(True); assert cfg.speed_always is True
    dlg.chk["speed_pending"].setChecked(False); assert cfg.speed_pending is False
    dlg.sliders["speed_size"].setValue(180); assert cfg.speed_size == 180 and cfg.size == 100
    dlg.chk["speed_enabled"].setChecked(False); assert cfg.speed_enabled is False
    assert "speed_color" in dlg.colors and len(dlg.groups["speed"].buttons()) == 9
    dlg.groups["speed"].buttons()[0].click()
    assert cfg.speed_anchor == "top-left"


def test_nothing_is_drawn_not_even_the_ghosts_while_there_is_no_video():
    QApplication.instance() or QApplication([])
    v = VideoView(OverlayConfig(toolbar="never")); v.resize(800, 500); v.show()
    v._hover = True; v.grab()
    assert v._boxes == {}


def test_ghost_examples_only_appear_for_what_the_song_actually_has(tmp_path):
    from strumming.adapters.gui.main import MainWindow
    from strumming.domain.models import Analysis, Chord, Grid
    from strumming.domain.sections import Section
    QApplication.instance() or QApplication([])
    w = MainWindow(); w.resize(1000, 800); w.show()
    from PySide6.QtCore import QSizeF
    vv = w.vv; vv.video_item.setSize(QSizeF(1600, 900)); vv.scene().setSceneRect(vv.video_item.boundingRect()); vv._fit()
    vv._hover = True; vv.grab()
    assert vv._boxes == {}                                                   # sin canción: ni «Compás 1», ni «Am», ni «60 %»
    a = Analysis(str(tmp_path / "v.mp4"), 20.0, 30.0); w.analysis = a; vv.grab()
    assert vv._boxes == {}                                                   # sin analizar
    a.grid = Grid(120.0, 4, 1.0, 2, anchored=True); vv.grab()
    assert set(vv._boxes) == {"metro"}
    a.chords = [Chord(1.0, "G")]; a.sections = [Section("Verso", 1, 2)]; vv.grab()
    assert set(vv._boxes) == {"metro", "chord", "section"}                   # la velocidad nunca se inventa
    w.close()


def test_the_toolbar_is_not_shown_while_there_is_no_video():
    from PySide6.QtCore import QSizeF
    QApplication.instance() or QApplication([])
    v = VideoView(OverlayConfig(toolbar="always")); v.resize(800, 500); v.show()
    assert not v.bar.isVisibleTo(v)                                   # ni con «siempre»
    v._native_size(QSizeF(1600, 900))
    assert v.bar.isVisibleTo(v)                                       # y aparece al llegar el vídeo
    h = VideoView(OverlayConfig(toolbar="hover")); h.resize(800, 500); h.show()
    QTest.mouseMove(h.viewport(), QPoint(100, 100))
    assert not h.bar.isVisibleTo(h)


def test_dragging_in_an_empty_part_of_the_timeline_moves_the_playhead_back_and_forth(tmp_path):
    """Pulsar en un hueco de la línea de tiempo y arrastrar mueve la línea de reproducción con el ratón, hacia delante y hacia atrás."""
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from strumming.adapters.gui.timeline import Timeline
    QApplication.instance() or QApplication([])
    tl = Timeline(); tl.resize(1000, 140); tl.set_data(100.0, [], None); tl.view.start, tl.view.window = 0.0, 100.0
    seeks = []
    tl.seekRequested.connect(seeks.append)
    y = 60
    QTest.mousePress(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(tl._x(20)), y))
    QTest.mouseMove(tl, QPoint(int(tl._x(50)), y))
    QTest.mouseMove(tl, QPoint(int(tl._x(35)), y))                        # y hacia atrás
    QTest.mouseRelease(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(tl._x(35)), y))
    assert [round(t) for t in seeks] == [20, 50, 35] and tl._drag is None
    QTest.mouseMove(tl, QPoint(int(tl._x(80)), y))                        # soltado el ratón, ya no arrastra
    assert [round(t) for t in seeks] == [20, 50, 35]
