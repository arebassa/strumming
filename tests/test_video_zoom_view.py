"""El zoom del vídeo en la vista: la zona llena el rectángulo del vídeo, Mayús + arrastrar la elige y la superposición sigue encima."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QKeyEvent, QMouseEvent, QPainter, QWheelEvent
from PySide6.QtMultimedia import QVideoFrame
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from strumming.adapters.gui.overlay import ChordInfo, OverlayConfig, VideoView
from strumming.domain.grid import BeatPosition
from strumming.domain.video_zoom import MAX_ZOOM, WHOLE, Zoom

RED, GREEN, BLUE, YELLOW = (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)
POS = BeatPosition(bar=2, beat=3, sub=0, k=5, since=0.5, phase=0.0)


def quad_image(w=1600, h=900) -> QImage:
    """Cuatro cuadrantes: rojo (arriba izquierda), verde (arriba derecha), azul (abajo izquierda) y amarillo (abajo derecha)."""
    img = QImage(w, h, QImage.Format_ARGB32); img.fill(0)
    p = QPainter(img)
    for i, c in enumerate((RED, GREEN, BLUE, YELLOW)):
        p.fillRect(QRectF((i % 2) * w / 2, (i // 2) * h / 2, w / 2, h / 2), QColor(*c))
    p.end()
    return img


def feed(v: VideoView, w=1600, h=900) -> None:
    v.video_item.videoSink().setVideoFrame(QVideoFrame(quad_image(w, h)))
    QApplication.processEvents(); QApplication.processEvents()


@pytest.fixture
def view():
    QApplication.instance() or QApplication([])
    v = VideoView(OverlayConfig(toolbar="never", show_dots=False))
    v.ghost_allowed = lambda key: False                      # sin recuadros tenues: solo el vídeo, salvo en las pruebas de la superposición
    v.resize(1000, 500); v.show()
    feed(v)
    return v


def shot(v) -> QImage:
    return v.grab().toImage()


def px(img: QImage, x: float, y: float):
    c = img.pixelColor(int(round(x)), int(round(y)))
    return c.red(), c.green(), c.blue()


def inside(v, fx, fy) -> QPoint:
    """Punto del viewport en la fracción (fx, fy) de lo que se ve del vídeo."""
    r = v.video_rect()
    return QPoint(round(r.left() + r.width() * fx), round(r.top() + r.height() * fy))


def color_in(v, fx, fy, img=None):
    p = inside(v, fx, fy)
    return px(img or shot(v), p.x(), p.y())


def outside_is_black(v, img: QImage) -> bool:
    """Lo que queda fuera del rectángulo del vídeo (las franjas) está negro: de la zona no se sale ni un píxel de vídeo."""
    r, vp = v.video_rect(), v.viewport().rect()
    pts = [(r.left() - 4, r.center().y()), (r.right() + 4, r.center().y()), (r.center().x(), r.top() - 4), (r.center().x(), r.bottom() + 4)]
    inside_vp = [(x, y) for x, y in pts if 0 <= x < vp.width() and 0 <= y < vp.height()]
    return bool(inside_vp) and all(px(img, x, y) == (0, 0, 0) for x, y in inside_vp)


def drag(v, a: QPoint, b: QPoint, mods=Qt.ShiftModifier, steps=6, release=True):
    QTest.mousePress(v.viewport(), Qt.LeftButton, mods, a)
    for i in range(1, steps + 1):
        QTest.mouseMove(v.viewport(), QPoint(round(a.x() + (b.x() - a.x()) * i / steps), round(a.y() + (b.y() - a.y()) * i / steps)))
    if release:
        QTest.mouseRelease(v.viewport(), Qt.LeftButton, mods, b)


def approx_zoom(z: Zoom, x, y, f, tol=0.012):
    return abs(z.x - x) < tol and abs(z.y - y) < tol and abs(z.f - f) < tol


# ───────────────────────────── la zona llena el vídeo ─────────────────────────────
def test_without_zoom_the_whole_video_is_seen_as_before(view):
    assert view.zoom == WHOLE and view.zoom.is_whole
    img = shot(view)
    assert [color_in(view, fx, fy, img) for fx, fy in ((.25, .25), (.75, .25), (.25, .75), (.75, .75))] == [RED, GREEN, BLUE, YELLOW]
    r = view.video_rect()
    assert r.width() / r.height() == pytest.approx(16 / 9, rel=0.01) and r.width() < view.viewport().width()      # con franjas a los lados
    assert not view.renderHints() & QPainter.SmoothPixmapTransform


@pytest.mark.parametrize("zone, colour", [(Zoom(0, 0, .5), RED), (Zoom(.5, 0, .5), GREEN), (Zoom(0, .5, .5), BLUE), (Zoom(.5, .5, .5), YELLOW)])
def test_the_zone_fills_the_video_area_and_the_rest_is_not_seen(view, zone, colour):
    r0 = view.video_rect()
    view.set_zoom(zone)
    assert view.zoom == zone and view.video_rect() == r0            # el rectángulo del vídeo no se mueve: lo que cambia es lo que hay dentro
    img = shot(view)
    assert {color_in(view, fx, fy, img) for fx, fy in ((.05, .05), (.95, .05), (.5, .5), (.05, .95), (.95, .95))} == {colour}
    assert outside_is_black(view, img)                              # fuera de la zona (las franjas) sigue negro: no se ve lo que sobra del vídeo


def test_a_zone_between_quadrants_shows_both_colours(view):
    view.set_zoom(Zoom(.25, .25, .5))                               # el centro del vídeo: las cuatro esquinas, una en cada punta
    img = shot(view)
    assert [color_in(view, fx, fy, img) for fx, fy in ((.1, .1), (.9, .1), (.1, .9), (.9, .9))] == [RED, GREEN, BLUE, YELLOW]


def test_the_zone_still_fills_the_area_after_resizing_and_after_a_new_native_size(view):
    view.set_zoom(Zoom(.5, .5, .5))
    view.resize(700, 700)
    QApplication.processEvents()
    img = shot(view)
    assert {color_in(view, fx, fy, img) for fx, fy in ((.1, .1), (.9, .9), (.5, .5))} == {YELLOW}
    assert outside_is_black(view, img)
    feed(view, 1280, 720)                                           # el vídeo cambia de tamaño (otra resolución de la misma imagen)
    img = shot(view)
    assert view.zoom == Zoom(.5, .5, .5) and {color_in(view, fx, fy, img) for fx, fy in ((.1, .1), (.9, .9), (.5, .5))} == {YELLOW}


def test_zoom_smooths_the_image_and_whole_video_does_not(view):
    view.set_zoom(Zoom(.25, .25, .5))
    assert view.renderHints() & QPainter.SmoothPixmapTransform
    view.reset_zoom()
    assert not view.renderHints() & QPainter.SmoothPixmapTransform


def test_changing_the_zoom_tells_the_window_only_when_it_changes(view):
    seen = []
    view.zoomChanged.connect(lambda: seen.append(view.zoom))
    view.set_zoom(Zoom(.5, .5, .5)); view.set_zoom(Zoom(.5, .5, .5))
    assert seen == [Zoom(.5, .5, .5)]
    view.reset_zoom(); view.reset_zoom()
    assert seen == [Zoom(.5, .5, .5), WHOLE]


# ───────────────────────────── Mayús + arrastrar ─────────────────────────────
def test_shift_drag_picks_a_zone_with_the_shape_of_the_video(view):
    drag(view, inside(view, .1, .2), inside(view, .5, .6))
    assert approx_zoom(view.zoom, .1, .2, .4)


@pytest.mark.parametrize("a, b, expected", [((.7, .8), (.3, .4), (.3, .4, .4)),       # hacia arriba y a la izquierda
                                            ((.7, .2), (.3, .6), (.3, .2, .4)),       # hacia abajo y a la izquierda
                                            ((.2, .8), (.6, .4), (.2, .4, .4))])      # hacia arriba y a la derecha
def test_shift_drag_works_in_every_direction(view, a, b, expected):
    drag(view, inside(view, *a), inside(view, *b))
    assert approx_zoom(view.zoom, *expected)


def test_the_zone_picked_is_the_one_that_fills_the_area(view):
    drag(view, inside(view, .52, .52), inside(view, .98, .98))                  # dentro del cuadrante amarillo
    assert view.zoom.f < .5 and not view.zoom.is_whole
    img = shot(view)
    assert {color_in(view, fx, fy, img) for fx, fy in ((.05, .05), (.95, .95), (.5, .5))} == {YELLOW}


def test_dragging_out_of_the_video_keeps_the_zone_inside_it(view):
    drag(view, inside(view, .6, .6), QPoint(5000, 5000))
    z = view.zoom
    assert z.x + z.f == pytest.approx(1.0, abs=0.012) and z.y + z.f == pytest.approx(1.0, abs=0.012) and not z.is_whole
    drag(view, inside(view, .5, .5), QPoint(-5000, -5000))
    z = view.zoom
    assert z.x >= -1e-9 and z.y >= -1e-9 and z.f <= 0.95


def test_pressing_in_a_black_bar_starts_the_zone_at_the_edge_of_the_video(view):
    r = view.video_rect()
    drag(view, QPoint(2, int(r.top()) + 20), inside(view, .4, .5))
    assert view.zoom.x == pytest.approx(0.0, abs=0.012) and view.zoom.f > 0.3


def test_a_zone_can_be_picked_inside_another_one(view):
    view.set_zoom(Zoom(.5, .5, .5))
    drag(view, inside(view, 0, 0), inside(view, .5, .5))                         # el cuarto de arriba a la izquierda de lo que se ve
    assert approx_zoom(view.zoom, .5, .5, .25)
    drag(view, inside(view, .5, .5), inside(view, 1, 1))
    assert approx_zoom(view.zoom, .625, .625, .125)


def test_the_zoom_never_passes_the_maximum(view):
    drag(view, inside(view, .4, .4), inside(view, .43, .4 + .03))               # una zona mínima pero válida (3 % de lo que se ve)
    assert view.zoom.f == pytest.approx(1 / MAX_ZOOM) and view.zoom.factor == pytest.approx(MAX_ZOOM)


def test_a_click_with_shift_or_a_tiny_drag_changes_nothing(view):
    clicks = []
    view.clicked.connect(lambda: clicks.append(1))
    QTest.mouseClick(view.viewport(), Qt.LeftButton, Qt.ShiftModifier, inside(view, .5, .5))
    drag(view, inside(view, .5, .5), inside(view, .5 + .004, .5 + .002))
    assert view.zoom == WHOLE and clicks == []
    view.set_zoom(Zoom(.25, .25, .5))
    drag(view, inside(view, .3, .3), inside(view, .31, .3))
    assert view.zoom == Zoom(.25, .25, .5)


def test_picking_a_zone_is_not_a_click_on_the_video_but_a_normal_click_still_is(view):
    clicks, dbl = [], []
    view.clicked.connect(lambda: clicks.append(1)); view.doubleClicked.connect(lambda: dbl.append(1))
    drag(view, inside(view, .1, .1), inside(view, .5, .5))
    assert clicks == [] and not view.zoom.is_whole
    QTest.mouseClick(view.viewport(), Qt.LeftButton, Qt.NoModifier, inside(view, .5, .5))
    assert clicks == [1]                                                          # al pulsar, como siempre (en «Marcar acordes» marca ahí)
    QTest.mouseDClick(view.viewport(), Qt.LeftButton, Qt.NoModifier, inside(view, .5, .5))
    assert dbl == [1]
    QTest.mouseDClick(view.viewport(), Qt.LeftButton, Qt.ShiftModifier, inside(view, .5, .5))
    assert dbl == [1]                                                             # Mayús + doble clic no fija el inicio de la canción


def test_the_rubber_band_is_drawn_while_dragging_and_removed_afterwards(view):
    before = shot(view)
    drag(view, inside(view, .2, .2), inside(view, .6, .6), release=False)
    r = view.pick_rect()
    assert r is not None and r.width() / r.height() == pytest.approx(view.video_rect().width() / view.video_rect().height(), rel=0.01)
    during = shot(view)
    assert px(during, r.left(), r.center().y()) != px(before, r.left(), r.center().y())            # el borde se dibuja
    assert view.zoom == WHOLE                                                       # aún no se aplica
    QTest.mouseRelease(view.viewport(), Qt.LeftButton, Qt.ShiftModifier, inside(view, .6, .6))
    assert view.pick_rect() is None and not view.zoom.is_whole


def test_escape_cancels_a_zone_being_picked(view):
    view.setFocus()
    drag(view, inside(view, .2, .2), inside(view, .6, .6), release=False)
    assert view.pick_rect() is not None
    QTest.keyClick(view, Qt.Key_Escape)
    assert view.pick_rect() is None
    QTest.mouseRelease(view.viewport(), Qt.LeftButton, Qt.ShiftModifier, inside(view, .6, .6))
    assert view.zoom == WHOLE


# ───────────────────────────── la superposición ─────────────────────────────
@pytest.fixture
def overlay_view():
    QApplication.instance() or QApplication([])
    v = VideoView(OverlayConfig(toolbar="never", show_dots=False))
    v.resize(1000, 500); v.show(); feed(v)
    v.set_position(POS, 4, 2); v.set_chord(ChordInfo(label="Am", since=9.0))
    v.grab()
    return v


def test_the_overlay_is_drawn_over_the_zone_in_the_same_place(overlay_view):
    v = overlay_view
    before = {k: QRectF(r) for k, r in v._boxes.items()}
    assert {"metro", "chord"} <= set(before)
    v.set_zoom(Zoom(.5, .5, .5)); v.grab()
    assert {k: (r.x(), r.y(), r.width(), r.height()) for k, r in v._boxes.items()} == {k: (r.x(), r.y(), r.width(), r.height()) for k, r in before.items()}
    assert v.video_rect().contains(v._boxes["metro"])


def test_dragging_a_box_still_moves_it_when_there_is_zoom_and_shift_picks_a_zone_instead(overlay_view):
    v = overlay_view
    v.set_zoom(Zoom(.25, .25, .5))
    moved = []
    v.overlayMoved.connect(lambda: moved.append(1))
    start = v._boxes["metro"].center().toPoint()
    drag(v, start, start + QPoint(60, 40), mods=Qt.NoModifier)
    assert moved == [1] and v.zoom == Zoom(.25, .25, .5)                          # sin Mayús, mueve el recuadro
    v.grab()
    start = v._boxes["metro"].center().toPoint()
    cfg_before = (v.cfg.metro_x, v.cfg.metro_y)
    drag(v, start, start + QPoint(120, 70), mods=Qt.ShiftModifier)
    assert moved == [1] and (v.cfg.metro_x, v.cfg.metro_y) == cfg_before          # con Mayús, el recuadro no se mueve…
    assert v.zoom.f < .5                                                          # …y se eligió una zona dentro de la zona


# ───────────────────────────── rueda y trackpad ─────────────────────────────
def wheel(v, angle=(0, 0), pixel=(0, 0), mods=Qt.NoModifier):
    pos = QPointF(v.viewport().rect().center())
    ev = QWheelEvent(pos, QPointF(v.viewport().mapToGlobal(pos.toPoint())), QPoint(*pixel), QPoint(*angle), Qt.NoButton, mods, Qt.NoScrollPhase, False)
    QApplication.sendEvent(v.viewport(), ev)


def test_the_wheel_moves_the_zone_by_a_tenth_of_what_is_seen_per_notch(view):
    view.set_zoom(Zoom(.25, .25, .5))
    wheel(view, angle=(0, -120))                                   # una muesca hacia abajo: el contenido sube y se ve más abajo
    assert (view.zoom.x, view.zoom.y, view.zoom.f) == pytest.approx((.25, .30, .5))
    wheel(view, angle=(0, 120)); wheel(view, angle=(0, 120))
    assert view.zoom.y == pytest.approx(.20)
    wheel(view, angle=(-120, 0))                                   # y de lado: el contenido va a la izquierda y se ve más a la derecha
    assert (view.zoom.x, view.zoom.y) == pytest.approx((.30, .20))
    wheel(view, angle=(0, -120), mods=Qt.ShiftModifier)            # con Mayús el Mac gira la rueda a horizontal; aquí llega vertical y se mueve igual
    assert view.zoom.y == pytest.approx(.25)


def test_two_fingers_on_the_trackpad_move_the_zone_by_the_pixels_they_travel(view):
    view.set_zoom(Zoom(.25, .25, .5))
    r = view.video_rect()
    wheel(view, pixel=(0, -50), angle=(0, -50))
    assert view.zoom.y == pytest.approx(.25 + 50 / r.height() * .5) and view.zoom.x == pytest.approx(.25)
    wheel(view, pixel=(40, 0), angle=(40, 0))
    assert view.zoom.x == pytest.approx(.25 - 40 / r.width() * .5)


def test_the_zone_cannot_be_moved_out_of_the_video(view):
    view.set_zoom(Zoom(.25, .25, .5))
    for _ in range(30):
        wheel(view, angle=(120, 120))
    assert (view.zoom.x, view.zoom.y, view.zoom.f) == pytest.approx((0, 0, .5))
    for _ in range(30):
        wheel(view, angle=(-120, -120))
    assert (view.zoom.x, view.zoom.y, view.zoom.f) == pytest.approx((.5, .5, .5))


def test_the_wheel_does_nothing_without_zoom(view):
    seen = []
    view.zoomChanged.connect(lambda: seen.append(1))
    wheel(view, angle=(0, -120)); wheel(view, pixel=(30, 30), angle=(30, 30))
    assert view.zoom == WHOLE and seen == []


def test_moving_the_zone_shows_other_parts_of_the_video(view):
    view.set_zoom(Zoom(0, 0, .5))
    assert color_in(view, .5, .5) == RED
    for _ in range(5):
        wheel(view, angle=(-120, 0))                               # cinco muescas a la derecha: medio zoom (la mitad de lo que se ve)
    assert view.zoom.x == pytest.approx(.25)
    img = shot(view)
    assert color_in(view, .1, .5, img) == RED and color_in(view, .9, .5, img) == GREEN
    for _ in range(5):
        wheel(view, angle=(-120, 0))
    assert color_in(view, .5, .5) == GREEN


def test_the_zone_is_picked_right_when_the_video_has_bars_above_and_below(view):
    view.resize(600, 900)                                                           # más estrecha que el vídeo: franjas arriba y abajo
    QApplication.processEvents()
    r = view.video_rect()
    assert r.top() > 50 and r.left() < 5                                            # el vídeo toca los lados y sobra por arriba y abajo
    drag(view, inside(view, .1, .2), inside(view, .5, .6))
    assert approx_zoom(view.zoom, .1, .2, .4)
    img = shot(view)
    assert outside_is_black(view, img)


@pytest.mark.parametrize("a, b", [((.2, .2), (.6, .3)),       # hacia la derecha, casi en horizontal
                                  ((.7, .8), (.5, .75)),      # hacia la izquierda, casi en horizontal
                                  ((.3, .7), (.35, .2))])     # hacia arriba, casi en vertical
def test_the_rubber_band_keeps_the_pressed_point_as_a_corner_when_the_pointer_is_off_the_diagonal(view, a, b):
    pa, pb = inside(view, *a), inside(view, *b)
    drag(view, pa, pb, release=False)
    r = view.pick_rect()
    corner = (r.left() if pb.x() >= pa.x() else r.right(), r.top() if pb.y() >= pa.y() else r.bottom())
    assert corner == (pytest.approx(pa.x(), abs=1.5), pytest.approx(pa.y(), abs=1.5))
    QTest.mouseRelease(view.viewport(), Qt.LeftButton, Qt.ShiftModifier, pb)


def hover(view, pt: QPoint, mods=Qt.NoModifier) -> None:
    """Un movimiento del ratón sin botones sobre el vídeo, entregado directamente (QTest.mouseMove depende de lo que hicieran las pruebas anteriores)."""
    ev = QMouseEvent(QEvent.MouseMove, QPointF(pt), QPointF(view.viewport().mapToGlobal(pt)), Qt.NoButton, Qt.NoButton, mods)
    QApplication.sendEvent(view.viewport(), ev)


def test_with_the_magnifier_armed_the_cursor_stays_a_cross_while_the_mouse_moves(view):
    view.set_picking(True)
    view.viewport().setCursor(Qt.ForbiddenCursor)                                   # lo que sea: al mover el ratón se pone la cruz
    hover(view, inside(view, .3, .3))
    assert view.viewport().cursor().shape() == Qt.CrossCursor
    hover(view, inside(view, .4, .4))
    assert view.viewport().cursor().shape() == Qt.CrossCursor
    view.set_picking(False)
    hover(view, inside(view, .5, .5))
    assert view.viewport().cursor().shape() == Qt.ArrowCursor


def test_escape_is_taken_only_when_there_is_something_to_cancel(view):
    def esc() -> bool:
        ev = QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier)
        view.keyPressEvent(ev)
        return ev.isAccepted()
    assert esc() is False and view.cancel_picking() is False                        # nada que cancelar: la tecla sigue su camino
    view.set_picking(True)
    assert esc() is True and not view.picking                                       # la lupa esperando
    view.set_picking(True)
    assert view.cancel_picking() is True and not view.picking
    drag(view, inside(view, .2, .2), inside(view, .6, .6), release=False)
    assert esc() is True and view.pick_rect() is None                               # a medio arrastre
    QTest.mouseRelease(view.viewport(), Qt.LeftButton, Qt.ShiftModifier, inside(view, .6, .6))
    assert view.zoom == WHOLE


# ───────────────────────────── arrastrar para mover la zona ─────────────────────────────
PLAIN, ALT = Qt.NoModifier, Qt.AltModifier


def test_dragging_the_video_moves_the_zone_and_the_picture_follows_the_mouse(view):
    view.set_zoom(Zoom(.25, .25, .5))
    drag(view, inside(view, .5, .5), inside(view, .7, .4), mods=PLAIN)                # un 20 % a la derecha y un 10 % arriba de lo que se ve
    assert (view.zoom.x, view.zoom.y, view.zoom.f) == pytest.approx((.25 - .2 * .5, .25 + .1 * .5, .5), abs=.01)


def test_dragging_shows_other_parts_of_the_video(view):
    view.set_zoom(Zoom(0, 0, .5))
    assert color_in(view, .5, .5) == RED
    drag(view, inside(view, .75, .5), inside(view, .25, .5), mods=PLAIN)               # medio vídeo visto hacia la izquierda: la imagen va a la izquierda
    img = shot(view)
    assert view.zoom.x == pytest.approx(.25, abs=.01) and view.zoom.y == pytest.approx(0)
    assert color_in(view, .1, .5, img) == RED and color_in(view, .9, .5, img) == GREEN


def test_the_zone_never_leaves_the_video_when_dragging(view):
    view.set_zoom(Zoom(.25, .25, .5))
    drag(view, inside(view, .1, .1), inside(view, .9, .9), mods=PLAIN)                # la imagen va hacia abajo y a la derecha: la zona pide salirse por arriba y la izquierda
    assert (view.zoom.x, view.zoom.y, view.zoom.f) == pytest.approx((0, 0, .5))
    view.set_zoom(Zoom(.25, .25, .5))
    drag(view, inside(view, .9, .9), inside(view, .1, .1), mods=PLAIN)                # y al revés: se queda en la esquina de abajo a la derecha
    assert (view.zoom.x, view.zoom.y, view.zoom.f) == pytest.approx((.5, .5, .5))


def test_the_picture_stays_under_the_pointer_when_it_comes_back_from_the_edge(view):
    """Se mide desde donde se pulsó: pasarse del borde y volver deja la imagen donde el ratón la dejó, sin arrastrar el error de lo que no se pudo mover."""
    view.set_zoom(Zoom(.25, .25, .5))
    a = inside(view, .2, .5)
    drag(view, a, inside(view, .9, .5), mods=PLAIN, release=False)
    assert view.zoom.x == pytest.approx(0)                                             # tope del vídeo (+70 % de lo que se ve pedía salirse)
    for fx in (.8, .6, .4):
        QTest.mouseMove(view.viewport(), inside(view, fx, .5))
    QTest.mouseRelease(view.viewport(), Qt.LeftButton, PLAIN, inside(view, .4, .5))
    assert view.zoom.x == pytest.approx(.25 - .2 * .5, abs=.01)                        # +20 % desde donde se pulsó, no desde el tope


def test_a_press_without_moving_is_still_a_click_and_does_not_move_the_zone(view):
    clicks = []
    view.clicked.connect(lambda: clicks.append(1))
    view.set_zoom(Zoom(.25, .25, .5))
    QTest.mouseClick(view.viewport(), Qt.LeftButton, PLAIN, inside(view, .5, .5))
    drag(view, inside(view, .5, .5), inside(view, .503, .5), mods=PLAIN)               # un temblor de pocos píxeles
    assert view.zoom == Zoom(.25, .25, .5) and clicks == [1, 1]


def test_without_zoom_dragging_moves_nothing_and_even_alt_is_just_a_click(view):
    clicks, seen = [], []
    view.clicked.connect(lambda: clicks.append(1)); view.zoomChanged.connect(lambda: seen.append(1))
    drag(view, inside(view, .7, .5), inside(view, .3, .5), mods=PLAIN)
    drag(view, inside(view, .7, .5), inside(view, .3, .5), mods=ALT)                   # ⌥ solo significa algo cuando hay una zona que mover
    assert view.zoom == WHOLE and seen == [] and clicks == [1, 1]


@pytest.mark.parametrize("plain_moves", [True, False], ids=["modo normal", "«Marcar acordes»"])
def test_alt_drag_moves_the_zone_in_any_mode_and_is_never_a_click(view, plain_moves):
    clicks = []
    view.clicked.connect(lambda: clicks.append(1))
    view.drag_moves_zone = plain_moves
    view.set_zoom(Zoom(.25, .25, .5))
    drag(view, inside(view, .5, .5), inside(view, .7, .5), mods=ALT)
    assert view.zoom.x == pytest.approx(.15, abs=.01)
    QTest.mouseClick(view.viewport(), Qt.LeftButton, ALT, inside(view, .5, .5))        # ⌥ + clic sin arrastrar: ni mueve ni cuenta como clic
    assert view.zoom.x == pytest.approx(.15, abs=.01) and clicks == []


def test_when_a_plain_drag_does_not_move_the_zone_the_press_is_a_click_and_the_zone_stays(view):
    clicks = []
    view.clicked.connect(lambda: clicks.append(1))
    view.drag_moves_zone = False                                                       # lo que hace la ventana en «Marcar acordes»
    view.set_zoom(Zoom(.25, .25, .5))
    drag(view, inside(view, .5, .5), inside(view, .7, .5), mods=PLAIN)
    assert view.zoom == Zoom(.25, .25, .5) and clicks == [1]                           # marca al pulsar, como siempre


def test_a_box_of_the_overlay_is_dragged_without_alt_and_alt_moves_the_zone_instead(overlay_view):
    v = overlay_view
    v.set_zoom(Zoom(.25, .25, .5))
    moved = []
    v.overlayMoved.connect(lambda: moved.append(1))
    start = v._boxes["metro"].center().toPoint()
    drag(v, start, start - QPoint(80, 0), mods=ALT)
    assert moved == [] and v.zoom.x > .25 and v.zoom.f == .5                           # con ⌥ la zona se mueve (la imagen va a la izquierda) y el recuadro no
    v.set_zoom(Zoom(.25, .25, .5)); v.grab()
    start = v._boxes["metro"].center().toPoint()
    drag(v, start, start + QPoint(60, 40), mods=PLAIN)
    assert moved == [1] and v.zoom == Zoom(.25, .25, .5)                               # sin ⌥ se coge el recuadro, como siempre
    v.grab()
    empty = QPoint(round(v.video_rect().left() + 12), round(v.video_rect().bottom() - 12))
    assert v._grab_at(QPointF(empty)) is None
    drag(v, empty, empty + QPoint(50, 0), mods=PLAIN)
    assert moved == [1] and v.zoom.x < .25                                             # y en un hueco sin recuadros, arrastrar mueve la zona


def test_with_the_magnifier_armed_a_plain_drag_picks_a_zone_instead_of_moving_it(view):
    view.set_zoom(Zoom(.25, .25, .5))
    view.set_picking(True)
    drag(view, inside(view, .2, .2), inside(view, .6, .6), mods=PLAIN)
    assert view.zoom.f == pytest.approx(.5 * .4, abs=.01) and not view.picking


def test_shift_drag_still_picks_a_zone_and_does_not_move_it(view):
    view.set_zoom(Zoom(.25, .25, .5))
    drag(view, inside(view, .2, .2), inside(view, .6, .6), mods=Qt.ShiftModifier)
    assert view.zoom.f == pytest.approx(.5 * .4, abs=.01)


def test_a_double_click_works_as_before_with_zoom_but_not_with_alt(view):
    dbl = []
    view.doubleClicked.connect(lambda: dbl.append(1))
    view.set_zoom(Zoom(.25, .25, .5))
    QTest.mouseDClick(view.viewport(), Qt.LeftButton, PLAIN, inside(view, .5, .5))
    assert dbl == [1]
    QTest.mouseDClick(view.viewport(), Qt.LeftButton, ALT, inside(view, .5, .5))
    assert dbl == [1] and view.zoom == Zoom(.25, .25, .5)


def test_the_cursor_is_an_open_hand_over_a_zoomed_video_and_a_closed_one_while_dragging(view):
    hover(view, inside(view, .5, .5))
    assert view.viewport().cursor().shape() == Qt.ArrowCursor                         # sin zoom no hay nada que mover
    view.set_zoom(Zoom(.25, .25, .5))
    hover(view, inside(view, .5, .5))
    assert view.viewport().cursor().shape() == Qt.OpenHandCursor
    drag(view, inside(view, .5, .5), inside(view, .7, .5), mods=PLAIN, release=False)
    assert view.viewport().cursor().shape() == Qt.ClosedHandCursor
    QTest.mouseRelease(view.viewport(), Qt.LeftButton, PLAIN, inside(view, .7, .5))
    assert view.viewport().cursor().shape() == Qt.OpenHandCursor
    view.set_picking(True)
    hover(view, inside(view, .5, .5))
    assert view.viewport().cursor().shape() == Qt.CrossCursor                         # la lupa manda


def test_when_a_plain_drag_does_not_move_the_zone_the_open_hand_shows_only_with_alt(view):
    view.drag_moves_zone = False
    view.set_zoom(Zoom(.25, .25, .5))
    hover(view, inside(view, .5, .5))
    assert view.viewport().cursor().shape() == Qt.ArrowCursor
    hover(view, inside(view, .5, .5), mods=ALT)
    assert view.viewport().cursor().shape() == Qt.OpenHandCursor
    hover(view, inside(view, .5, .5))
    assert view.viewport().cursor().shape() == Qt.ArrowCursor


def test_a_lost_release_does_not_leave_the_zone_stuck_to_the_mouse(view):
    view.set_zoom(Zoom(.25, .25, .5))
    drag(view, inside(view, .5, .5), inside(view, .6, .5), mods=PLAIN, release=False)
    x = view.zoom.x
    assert x < .25
    hover(view, inside(view, .9, .5))                                                  # el ratón se mueve sin botones: el soltar se perdió (otra app, un diálogo…)
    hover(view, inside(view, .2, .5))
    assert view.zoom.x == x
    QTest.mouseRelease(view.viewport(), Qt.LeftButton, PLAIN, inside(view, .2, .5))


def test_changing_the_magnification_in_the_middle_of_a_drag_stops_the_drag(view):
    view.set_zoom(Zoom(.25, .25, .5))
    drag(view, inside(view, .5, .5), inside(view, .6, .5), mods=PLAIN, release=False)
    view.zoom_in()                                                                     # una tecla a mitad de arrastre
    z = view.zoom
    QTest.mouseMove(view.viewport(), inside(view, .8, .5))
    QTest.mouseRelease(view.viewport(), Qt.LeftButton, PLAIN, inside(view, .8, .5))
    assert view.zoom == z                                                              # la zona nueva ni se mueve ni vuelve al aumento de antes
