"""La zona del zoom del vídeo (dominio puro): elegirla, acercar, alejar, moverla, y qué recorte y tamaño de salida da."""
import itertools

import pytest

from strumming.domain.timecodes import VideoInfo, target_size
from strumming.domain.video_zoom import MAX_ZOOM, MIN_PICK, STEP, WHOLE, Zoom, crop_box, output_size, rubber_rect

AREA = (100.0, 50.0, 800.0, 450.0)          # (izquierda, arriba, ancho, alto) de un vídeo 16:9 en pantalla


def info(w=1920, h=1080) -> VideoInfo:
    return VideoInfo(w, h, 30.0, 10.0, True)


def same(a: Zoom, b: Zoom, tol=1e-9) -> bool:
    return abs(a.x - b.x) < tol and abs(a.y - b.y) < tol and abs(a.f - b.f) < tol


# ───────────────────────────── la zona ─────────────────────────────
def test_by_default_there_is_no_zoom():
    z = Zoom()
    assert z == WHOLE and z.is_whole and z.factor == 1.0 and (z.x, z.y, z.f) == (0.0, 0.0, 1.0)
    assert not z.can_zoom_out and z.can_zoom_in


def test_picking_a_quadrant_of_the_whole_video():
    assert same(WHOLE.pick(0, 0, 0.5), Zoom(0, 0, 0.5))
    assert same(WHOLE.pick(0.5, 0.5, 0.5), Zoom(0.5, 0.5, 0.5))
    z = WHOLE.pick(0.1, 0.2, 0.4)
    assert same(z, Zoom(0.1, 0.2, 0.4)) and z.factor == pytest.approx(2.5) and not z.is_whole


def test_picking_inside_a_zoom_composes_with_it():
    yellow = WHOLE.pick(0.5, 0.5, 0.5)
    assert same(yellow.pick(0, 0, 0.5), Zoom(0.5, 0.5, 0.25))
    assert same(yellow.pick(0.5, 0.5, 0.5), Zoom(0.75, 0.75, 0.25))
    assert same(yellow.pick(0.25, 0.25, 0.5), Zoom(0.625, 0.625, 0.25))
    assert same(yellow.pick(0, 0, 1), yellow)                    # lo que se ve entero: nada cambia


def test_a_tiny_pick_is_ignored_and_the_zoom_never_passes_the_maximum():
    assert WHOLE.pick(0.4, 0.4, MIN_PICK / 2) is None and WHOLE.pick(0.4, 0.4, 0) is None
    z = WHOLE.pick(0.4, 0.4, 0.05)                               # más de 8 veces: se queda en 8, centrado en lo elegido
    assert z.f == pytest.approx(1 / MAX_ZOOM) and z.factor == pytest.approx(MAX_ZOOM)
    assert z.x + z.f / 2 == pytest.approx(0.425) and z.y + z.f / 2 == pytest.approx(0.425)
    assert not z.can_zoom_in and z.can_zoom_out


def test_a_pick_near_the_edge_stays_inside_the_video():
    z = WHOLE.pick(0.0, 0.0, 0.05)
    assert (z.x, z.y) == (0.0, 0.0) and z.f == pytest.approx(1 / MAX_ZOOM)
    z = WHOLE.pick(0.97, 0.97, 0.03)
    assert z.x + z.f == pytest.approx(1.0) and z.y + z.f == pytest.approx(1.0)


def test_zoom_steps_keep_the_centre_and_come_back_to_the_whole_video():
    z = WHOLE.zoom_in()
    assert z.f == pytest.approx(1 / STEP) and (z.x + z.f / 2, z.y + z.f / 2) == pytest.approx((0.5, 0.5))
    z = WHOLE.pick(0.25, 0.1, 0.5)                               # lo que se ve está centrado en (0.5, 0.35)
    closer = z.zoom_in()
    assert closer.f == pytest.approx(z.f / STEP) and (closer.x + closer.f / 2, closer.y + closer.f / 2) == pytest.approx((0.5, 0.35))
    assert WHOLE.zoom_in().zoom_out() == WHOLE and WHOLE.zoom_out() == WHOLE
    zoom = WHOLE
    for _ in range(20):
        zoom = zoom.zoom_in()
    assert zoom.f == pytest.approx(1 / MAX_ZOOM) and same(zoom.zoom_in(), zoom)
    for _ in range(20):
        zoom = zoom.zoom_out()
    assert zoom == WHOLE


def test_zooming_out_next_to_an_edge_moves_the_zone_so_it_does_not_leave_the_video():
    z = Zoom(0.0, 0.0, 0.25).zoom_out()
    assert (z.x, z.y) == (0.0, 0.0) and z.f == pytest.approx(0.375)
    z = Zoom(0.75, 0.6, 0.25).zoom_out()
    assert z.x + z.f == pytest.approx(1.0) and 0 <= z.y <= 1 - z.f


def test_panning_moves_the_zone_and_stops_at_the_edges():
    z = Zoom(0.25, 0.25, 0.5)
    assert same(z.pan(0.1, -0.05), Zoom(0.35, 0.2, 0.5))
    assert same(z.pan(-9, -9), Zoom(0, 0, 0.5)) and same(z.pan(9, 9), Zoom(0.5, 0.5, 0.5))
    assert WHOLE.pan(0.3, 0.3) == WHOLE                          # sin zoom no hay nada que mover


def test_every_zone_is_square_in_fractions_so_it_has_the_shape_of_the_video():
    z = WHOLE
    for step in itertools.islice(itertools.cycle(["in", "pan", "pick", "out"]), 40):
        if step == "in":
            z = z.zoom_in()
        elif step == "out":
            z = z.zoom_out()
        elif step == "pan":
            z = z.pan(0.07, -0.03)
        else:
            z = z.pick(0.3, 0.2, 0.6) or z
        assert 1 / MAX_ZOOM - 1e-9 <= z.f <= 1.0 and -1e-9 <= z.x <= 1 - z.f + 1e-9 and -1e-9 <= z.y <= 1 - z.f + 1e-9


# ───────────────────────────── el rectángulo que se dibuja ─────────────────────────────
def test_the_rubber_band_has_the_shape_of_the_video_in_every_direction():
    ar = AREA[2] / AREA[3]
    for sx, sy in itertools.product((1, -1), (1, -1)):
        o = (500.0, 300.0)
        l, t, w, h = rubber_rect(AREA, o, (o[0] + sx * 100, o[1] + sy * 10))      # manda el lado que más se aleja, ya con la forma
        assert (w, h) == pytest.approx((100.0, 100.0 / ar))
        assert (l, t) == pytest.approx((o[0] if sx > 0 else o[0] - w, o[1] if sy > 0 else o[1] - h))
        l, t, w, h = rubber_rect(AREA, o, (o[0] + sx * 10, o[1] + sy * 100))
        assert (w, h) == pytest.approx((100.0 * ar, 100.0))


def test_the_rubber_band_never_leaves_the_video_and_keeps_its_shape():
    ar = AREA[2] / AREA[3]
    l, t, w, h = rubber_rect(AREA, (880.0, 200.0), (5000.0, 260.0))               # pegado al borde derecho
    assert l == pytest.approx(880.0) and l + w == pytest.approx(AREA[0] + AREA[2]) and w / h == pytest.approx(ar)
    l, t, w, h = rubber_rect(AREA, (500.0, 490.0), (900.0, 5000.0))               # y al inferior
    assert t + h == pytest.approx(AREA[1] + AREA[3]) and w / h == pytest.approx(ar)
    l, t, w, h = rubber_rect(AREA, (150.0, 100.0), (-5000.0, -5000.0))            # hacia arriba y a la izquierda
    assert l == pytest.approx(AREA[0]) and t >= AREA[1] - 1e-9 and w / h == pytest.approx(ar)


def test_the_rubber_band_starts_inside_the_video_even_if_pressed_in_a_black_bar():
    l, t, w, h = rubber_rect(AREA, (10.0, 10.0), (300.0, 200.0))                  # pulsado fuera, arriba a la izquierda
    assert (l, t) == pytest.approx((AREA[0], AREA[1])) and w > 0
    assert rubber_rect(AREA, (300.0, 300.0), (300.0, 300.0))[2:] == (0.0, 0.0)    # sin arrastrar no hay rectángulo


# ───────────────────────────── recorte y tamaño de salida ─────────────────────────────
def test_the_crop_of_the_whole_video_is_the_whole_video():
    assert crop_box(WHOLE, 1920, 1080) == (0, 0, 1920, 1080)
    assert crop_box(WHOLE, 1001, 563) == (0, 0, 1000, 562)        # tamaño par, como el de salida de siempre


def test_the_crop_of_a_zone_is_in_even_pixels_and_inside_the_video():
    assert crop_box(Zoom(0.5, 0.5, 0.5), 1920, 1080) == (960, 540, 960, 540)
    assert crop_box(Zoom(0.0, 0.0, 0.25), 1920, 1080) == (0, 0, 480, 270)
    for w, h in ((1920, 1080), (1001, 563), (320, 240), (1080, 1920), (721, 1281)):
        for z in (Zoom(0.1, 0.2, 0.3), Zoom(0.75, 0.75, 0.25), Zoom(0.33, 0.66, 0.34), Zoom(0.0, 0.875, 0.125), Zoom(0.875, 0.0, 0.125)):
            x, y, cw, ch = crop_box(z, w, h)
            assert x % 2 == y % 2 == cw % 2 == ch % 2 == 0 and cw >= 2 and ch >= 2
            assert 0 <= x and x + cw <= w and 0 <= y and y + ch <= h
            assert abs(cw - (w / h) * ch) <= 1 + w / h + 1e-9        # la forma del vídeo, con el margen de redondear a par


def test_the_output_size_without_zoom_is_the_usual_one():
    for mh in (None, 1080, 720, 480):
        for i in (info(1920, 1080), info(1001, 563), info(1080, 1920)):
            assert output_size(i, mh) == target_size(i, mh) == output_size(i, mh, None) == output_size(i, mh, WHOLE)


def test_the_output_size_of_a_zone_is_its_real_size_and_is_never_enlarged():
    z = Zoom(0.5, 0.5, 0.5)
    assert output_size(info(), None, z) == (960, 540)
    assert output_size(info(), 1080, z) == (960, 540) and output_size(info(), 720, z) == (960, 540)   # no se amplía
    assert output_size(info(), 270, z) == (480, 270)                                                    # solo se reduce
    assert output_size(info(), 540, z) == (960, 540)
    w, h = output_size(info(1001, 563), 200, Zoom(0.1, 0.1, 0.5))
    assert w % 2 == 0 and h % 2 == 0 and h <= 200


def test_a_perfectly_straight_drag_still_grows_from_the_pressed_corner():
    # sin desplazamiento en un eje no hay «dirección» en él: el punto pulsado sigue siendo la esquina de arriba a la izquierda
    l, t, w, h = rubber_rect(AREA, (300.0, 200.0), (300.0, 290.0))                 # justo hacia abajo
    assert (l, t) == (300.0, 200.0) and (w, h) == (pytest.approx(160.0), pytest.approx(90.0))
    l, t, w, h = rubber_rect(AREA, (300.0, 200.0), (380.0, 200.0))                 # justo hacia la derecha
    assert (l, t) == (300.0, 200.0) and (w, h) == (pytest.approx(80.0), pytest.approx(45.0))


def test_a_selection_that_is_practically_everything_is_exactly_the_whole_video():
    assert WHOLE.pick(0.0, 0.0, 1 - 1e-12) == WHOLE                                  # sin restos de coma flotante que se vean como un zoom
    assert Zoom(.25, .25, .5).pick(0.0, 0.0, 1.0) == Zoom(.25, .25, .5)
