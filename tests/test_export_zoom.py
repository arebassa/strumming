"""Exportar con el zoom del vídeo: el vídeo sale con solo la zona (tamaño, imagen y capa) y sin zoom sale como siempre (ffmpeg de verdad)."""
import subprocess

import cv2
import numpy as np
import pytest

from strumming import bootstrap
from strumming.application.export_practice import Piece
from strumming.application.export_video import ExportVideo
from strumming.domain.video_zoom import WHOLE, Zoom
from support import export_video, probe_info

RED, GREEN, BLUE, YELLOW = "red", "green", "blue", "yellow"
BGR = {RED: (0, 0, 255), GREEN: (0, 255, 0), BLUE: (255, 0, 0), YELLOW: (0, 255, 255)}


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", "-y", *args], check=True)


@pytest.fixture(scope="module")
def quad(tmp_path_factory):
    """320×240, 2 s, con sonido: rojo (arriba izquierda), verde (arriba derecha), azul (abajo izquierda) y amarillo (abajo derecha)."""
    out = tmp_path_factory.mktemp("quad") / "quad.mp4"
    srcs = []
    for c in ("red", "lime", "blue", "yellow"):
        srcs += ["-f", "lavfi", "-i", f"color=c={c}:s=160x120:r=30:d=2"]
    ffmpeg(*srcs, "-f", "lavfi", "-i", "sine=frequency=440:duration=2:sample_rate=44100",
           "-filter_complex", "[0:v][1:v][2:v][3:v]xstack=inputs=4:layout=0_0|w0_0|0_h0|w0_h0[v]", "-map", "[v]", "-map", "4:a",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(out))
    return out


@pytest.fixture(scope="module")
def quad_rotated(tmp_path_factory, quad):
    """El mismo vídeo guardado en 320×240 pero con una rotación de 90° en el archivo: se ve de 240×320 (como los del móvil en vertical)."""
    out = tmp_path_factory.mktemp("rot") / "quad_rot.mp4"
    ffmpeg("-noautorotate", "-display_rotation", "90", "-i", str(quad), "-c", "copy", str(out))
    return out


def frames_of(path):
    cap = cv2.VideoCapture(str(path)); out = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        out.append(f)
    return out


def colour_at(frame, fx, fy):
    h, w = frame.shape[:2]
    px = frame[min(int(fy * h), h - 1), min(int(fx * w), w - 1)].astype(int)
    return min(BGR, key=lambda name: sum((px[i] - BGR[name][i]) ** 2 for i in range(3)))


def corners(frame):
    """Los colores de las cuatro esquinas de lo que se ve (algo metidos, lejos de los bordes entre colores)."""
    return [colour_at(frame, fx, fy) for fx, fy in ((.1, .1), (.9, .1), (.1, .9), (.9, .9))]


def red_corner(w, h, from_frame=0):
    """Capa del tamaño de la salida con un cuadrado rojo opaco arriba a la izquierda."""
    box = np.zeros((h, w, 4), np.uint8)
    box[0:30, 0:40] = (0, 0, 255, 255)
    data = box.tobytes()
    return lambda i, t: data if i >= from_frame else None


def duration_of(path):
    return probe_info(path).duration


# ───────────────────────────── sin zoom, como siempre ─────────────────────────────
@pytest.mark.parametrize("zoom", [None, WHOLE], ids=["sin zoom", "vídeo entero"])
def test_without_zoom_the_export_is_the_whole_video(quad, tmp_path, zoom):
    out = export_video(quad, tmp_path / "o.mp4", zoom=zoom)
    info = probe_info(out)
    assert (info.width, info.height) == (320, 240)
    assert corners(frames_of(out)[10]) == [RED, GREEN, BLUE, YELLOW]


# ───────────────────────────── con zoom ─────────────────────────────
def test_the_export_with_zoom_has_the_size_and_the_image_of_the_zone(quad, tmp_path):
    out = export_video(quad, tmp_path / "o.mp4", zoom=Zoom(.5, .5, .5))
    info = probe_info(out)
    assert (info.width, info.height) == (160, 120) and info.has_audio and abs(info.duration - 2.0) < 0.2
    fr = frames_of(out)
    assert len(fr) >= 55 and all(corners(f) == [YELLOW] * 4 for f in (fr[0], fr[len(fr) // 2], fr[-1]))


def test_a_zone_that_crosses_the_quadrants_shows_a_piece_of_each(quad, tmp_path):
    out = export_video(quad, tmp_path / "o.mp4", zoom=Zoom(.25, .25, .5))
    assert (probe_info(out).width, probe_info(out).height) == (160, 120)
    assert corners(frames_of(out)[10]) == [RED, GREEN, BLUE, YELLOW]


@pytest.mark.parametrize("max_height,size", [(60, (80, 60)), (720, (160, 120)), (120, (160, 120)), (None, (160, 120))],
                         ids=["reduce", "no amplía", "igual", "original"])
def test_the_size_of_the_zone_follows_the_usual_rule_and_is_never_enlarged(quad, tmp_path, max_height, size):
    out = export_video(quad, tmp_path / "o.mp4", zoom=Zoom(.5, .5, .5), max_height=max_height)
    info = probe_info(out)
    assert (info.width, info.height) == size
    assert corners(frames_of(out)[5]) == [YELLOW] * 4


def test_the_smallest_zone_still_exports(quad, tmp_path):
    out = export_video(quad, tmp_path / "o.mp4", zoom=Zoom(0, 0.875, .125))               # 8 aumentos: 40×30 píxeles
    info = probe_info(out)
    assert (info.width, info.height) == (40, 30) and corners(frames_of(out)[5]) == [BLUE] * 4


def test_the_layer_is_drawn_over_the_zone_at_the_size_of_the_output(quad, tmp_path):
    out = export_video(quad, tmp_path / "o.mp4", zoom=Zoom(.5, .5, .5), render=red_corner(160, 120, from_frame=3))
    fr = frames_of(out)
    assert colour_at(fr[10], .1, .1) == RED and colour_at(fr[10], .9, .9) == YELLOW        # la capa arriba a la izquierda de la zona
    assert colour_at(fr[0], .1, .1) == YELLOW                                              # aún no había capa
    h, w = fr[10].shape[:2]
    assert fr[10][12, 12].tolist()[2] > 200 and fr[10][12, 12].tolist()[1] < 80            # rojo puro: sin recortes ni escalados raros


def test_the_zone_is_slowed_and_trimmed_with_the_video(quad, tmp_path):
    out = export_video(quad, tmp_path / "o.mp4", zoom=Zoom(0, 0, .5), speed=0.5, start=0.5, end=1.5)
    info = probe_info(out)
    assert (info.width, info.height) == (160, 120) and abs(info.duration - 2.0) < 0.25 and info.has_audio
    assert corners(frames_of(out)[10]) == [RED] * 4


def test_the_crop_is_made_on_the_picture_as_it_is_seen_not_as_it_is_stored(quad_rotated, tmp_path):
    info = probe_info(quad_rotated)
    assert (info.width, info.height) == (240, 320)                                       # se ve girado
    whole = export_video(quad_rotated, tmp_path / "w.mp4")
    seen = [colour_at(frames_of(whole)[5], fx, fy) for fx, fy in ((.25, .25), (.75, .25), (.25, .75), (.75, .75))]
    assert sorted(seen) == sorted([RED, GREEN, BLUE, YELLOW])
    for i, (fx, fy) in enumerate(((0, 0), (.5, 0), (0, .5), (.5, .5))):
        out = export_video(quad_rotated, tmp_path / f"z{i}.mp4", zoom=Zoom(fx, fy, .5))
        o = probe_info(out)
        assert (o.width, o.height) == (120, 160)
        assert corners(frames_of(out)[5]) == [seen[i]] * 4                                # cada cuarto de lo que se ve, con su color


def test_several_parts_in_one_video_carry_the_same_zone(quad, tmp_path):
    sv = bootstrap.services()
    pieces = [Piece(0.0, 1.0, 100, 1, red_corner(160, 120), "a"), Piece(1.0, 2.0, 100, 1, None, "b")]
    out = sv.export_practice.run_pieces(quad, tmp_path / "p.mp4", pieces, zoom=Zoom(.5, .5, .5))
    info = probe_info(out)
    assert (info.width, info.height) == (160, 120) and abs(info.duration - 2.0) < 0.25
    fr = frames_of(out)
    assert colour_at(fr[5], .1, .1) == RED and colour_at(fr[-3], .1, .1) == YELLOW and colour_at(fr[-3], .9, .9) == YELLOW


def test_the_ramp_export_also_takes_the_zone(quad, tmp_path):
    from strumming.application.export_practice import RampStep
    sv = bootstrap.services()
    steps = [RampStep(100, 1, None), RampStep(50, 1, None)]
    out = sv.export_practice.run(quad, tmp_path / "r.mp4", steps, start=0.0, end=1.0, zoom=Zoom(0, .5, .5))
    info = probe_info(out)
    assert (info.width, info.height) == (160, 120) and corners(frames_of(out)[8]) == [BLUE] * 4


# ───────────────────────────── lo que se le pide a ffmpeg ─────────────────────────────
class SpyComposer:
    def __init__(self):
        self.job = None

    def compose(self, job, render, progress, cancel):
        self.job = job
        job.part.write_bytes(b"x")


def test_the_job_carries_the_crop_and_the_size_only_when_there_is_a_zoom(quad, tmp_path):
    sv = bootstrap.services()
    spy = SpyComposer()
    uc = ExportVideo(sv.probe, sv.probe, sv.stretcher, spy)
    uc.run(quad, tmp_path / "a.mp4", with_audio=False)
    assert spy.job.crop is None and (spy.job.width, spy.job.height) == (320, 240)
    uc.run(quad, tmp_path / "b.mp4", zoom=WHOLE, with_audio=False)
    assert spy.job.crop is None and (spy.job.width, spy.job.height) == (320, 240)
    uc.run(quad, tmp_path / "c.mp4", zoom=Zoom(.5, .5, .5), with_audio=False)
    assert spy.job.crop == (160, 120, 160, 120) and (spy.job.width, spy.job.height) == (160, 120)
    uc.run(quad, tmp_path / "d.mp4", zoom=Zoom(.25, .25, .5), max_height=60, with_audio=False)
    assert spy.job.crop == (80, 60, 160, 120) and (spy.job.width, spy.job.height) == (80, 60)
