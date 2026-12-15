"""Adaptador `HandTracker` con OpenCV: seguimiento de la mano de rasgueo por movimiento + color de piel.

Se descartó MediaPipe como método principal tras probar con un vídeo real: la
mano sale grande, muy desenfocada y parcialmente cortada por el encuadre, y los
detectores de manos pierden el seguimiento. El centroide de los píxeles de piel
en movimiento dentro de una región (ROI) da una oscilación limpia.
"""
from __future__ import annotations

import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Callable, Iterator, Optional

import cv2
import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import find_peaks

from ..domain import quality as Q
from ..domain.strokes import HandTrack

WORK_W = 480  # ancho de trabajo
FLOW_THREADS = 4       # parejas de fotogramas cuyo flujo óptico se calcula a la vez (son independientes entre sí)


def _video_size(video) -> tuple[float, float, float, int]:
    """(ancho, alto, fps, nº de fotogramas) según OpenCV."""
    cap = cv2.VideoCapture(str(video))
    r = (cap.get(cv2.CAP_PROP_FRAME_WIDTH), cap.get(cv2.CAP_PROP_FRAME_HEIGHT),
         cap.get(cv2.CAP_PROP_FPS) or 30.0, int(cap.get(cv2.CAP_PROP_FRAME_COUNT)))
    cap.release()
    return r


def _frames_opencv(video, size, limit=None) -> Iterator[np.ndarray]:
    cap = cv2.VideoCapture(str(video))
    try:
        i = 0
        while limit is None or i < limit:
            ok, f = cap.read()
            if not ok:
                return
            yield cv2.resize(f, size)
            i += 1
    finally:
        cap.release()


def _frames_ffmpeg(video, size, limit=None, hw=True) -> Iterator[np.ndarray]:
    """Fotogramas BGR a `size` decodificados por ffmpeg (con VideoToolbox si se puede) y reducidos allí mismo.

    Mucho más rápido que OpenCV con HEVC de 10 bits (el iPhone): no convierte cada fotograma a tamaño completo."""
    w, h = size
    cmd = ["ffmpeg", "-v", "error", "-nostdin"] + (["-hwaccel", "videotoolbox"] if hw else []) + \
          ["-i", str(video), "-map", "0:v:0"] + (["-frames:v", str(limit)] if limit else []) + \
          ["-vf", f"scale={w}:{h}:flags=bilinear", "-pix_fmt", "bgr24", "-f", "rawvideo", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    n = w * h * 3
    try:
        while True:
            b = proc.stdout.read(n)
            if len(b) < n:
                return
            yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
    finally:
        proc.stdout.close()
        proc.kill()
        proc.wait()


_FFMPEG_OK: dict = {}


def _ffmpeg_agrees(video, size) -> bool:
    """¿El primer fotograma que da ffmpeg es el mismo que da OpenCV (misma orientación y encuadre)?

    Los colores pueden diferir (HDR) pero no el contenido; si difiere (p. ej. un vídeo girado que cada uno interpreta a su modo)
    no se usa ffmpeg y se sigue con OpenCV, que es con lo que se ajustó todo."""
    key = (str(video), size)
    if key not in _FFMPEG_OK:
        ok = False
        try:
            a = next(_frames_opencv(video, size, 1), None)
            b = next(_frames_ffmpeg(video, size, 1, False), None)
            if a is not None and b is not None:
                ga, gb = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY), cv2.cvtColor(b, cv2.COLOR_BGR2GRAY)
                ok = float(np.abs(ga.astype(np.int16) - gb.astype(np.int16)).mean()) < 40.0
        except (OSError, ValueError):
            ok = False
        _FFMPEG_OK[key] = ok
    return _FFMPEG_OK[key]


def frames(video, size, limit=None, decoder: str = "auto") -> Iterator[np.ndarray]:
    """Fotogramas BGR a `size`. decoder: "auto" (ffmpeg y, si no funciona, OpenCV), "ffmpeg" u "opencv"."""
    if decoder in ("auto", "ffmpeg") and (decoder == "ffmpeg" or _ffmpeg_agrees(video, size)):
        for hw in (True, False):
            got = False
            try:
                for f in _frames_ffmpeg(video, size, limit, hw):
                    got = True
                    yield f
            except (OSError, ValueError):
                pass
            if got:
                return
        if decoder == "ffmpeg":
            return
    yield from _frames_opencv(video, size, limit)


def _skin_motion_mask(frame_bgr, prev_gray):
    hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
    skin = cv2.inRange(hsv, (0, 30, 110), (25, 170, 255))
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    if prev_gray is None:
        return None, gray
    moving = (np.abs(gray - prev_gray) > 18).astype(np.uint8) * 255
    return cv2.bitwise_and(skin, moving), gray


def _motion_heat(video, sample_s: float = 20.0, decoder: str = "opencv"):
    """Mapa acumulado de piel en movimiento (a tamaño de trabajo) y datos del vídeo.

    Por defecto se lee con OpenCV: el umbral de «piel» se ajustó con sus colores, y con los de ffmpeg (que en HDR salen distintos)
    la región elegida puede cambiar. Son solo 20 s; el nivel «Rápido» sí usa ffmpeg (ver `quality`)."""
    W, H, fps, count = _video_size(video)
    scale = W / WORK_W
    heat, prev = None, None
    n = int(min(sample_s, count / fps) * fps)
    for f in frames(video, (WORK_W, int(H / scale)), n, decoder):
        m, prev = _skin_motion_mask(f, prev)
        if m is None:
            continue
        m = (m > 0).astype(np.float32)
        heat = m if heat is None else heat + m
    if heat is not None and heat.max() > 0:
        heat = cv2.GaussianBlur(heat, (0, 0), 6)
    return heat, scale, int(W), int(H)


def _bbox(mask, scale, pad=20, shape=None):
    ys, xs = np.nonzero(mask)
    x0, x1 = max(xs.min() - pad, 0), min(xs.max() + pad, mask.shape[1] - 1)
    y0, y1 = max(ys.min() - pad, 0), min(ys.max() + pad, mask.shape[0] - 1)
    return (int(x0 * scale), int(y0 * scale), int((x1 - x0) * scale), int((y1 - y0) * scale))


def auto_roi(video, sample_s: float = 20.0, decoder: str = "opencv") -> tuple:
    """ROI (x,y,w,h en px del vídeo) donde hay más piel en movimiento."""
    heat, scale, W, H = _motion_heat(video, sample_s, decoder)
    if heat is None or heat.max() == 0:
        return (0, 0, W, H)
    binary = (heat > 0.45 * heat.max()).astype(np.uint8)
    n_lab, lab, _, _ = cv2.connectedComponentsWithStats(binary)
    if n_lab > 1:  # componente de mayor "calor" acumulado
        k = 1 + int(np.argmax([heat[lab == i].sum() for i in range(1, n_lab)]))
        return _bbox(lab == k, scale)
    return _bbox(binary > 0, scale)


def seed_roi(video, seed: tuple, sample_s: float = 20.0, decoder: str = "opencv") -> tuple:
    """Región completa de la mano a partir de un cuadro que el usuario dibuja sobre ella.

    El cuadro identifica *qué* es la mano; no hace falta que cubra todo su recorrido.
    Se toma la zona de piel en movimiento que contiene (o está más cerca de) el cuadro
    y se devuelve su extensión completa, unida al propio cuadro.
    """
    heat, scale, W, H = _motion_heat(video, sample_s, decoder)
    sx, sy, sw, sh = seed
    sx1, sy1 = min(sx + sw, W), min(sy + sh, H)
    union = lambda r: (min(r[0], sx), min(r[1], sy),
                       max(r[0] + r[2], sx1) - min(r[0], sx), max(r[1] + r[3], sy1) - min(r[1], sy))
    if heat is None or heat.max() == 0:
        return seed
    binary = (heat > 0.2 * heat.max()).astype(np.uint8)
    n_lab, lab, _, cent = cv2.connectedComponentsWithStats(binary)
    if n_lab <= 1:
        return seed
    # calor acumulado de cada componente dentro del cuadro
    box = np.zeros(heat.shape, bool)
    box[int(sy / scale):int(sy1 / scale) + 1, int(sx / scale):int(sx1 / scale) + 1] = True
    inside = [heat[(lab == i) & box].sum() for i in range(1, n_lab)]
    if max(inside) <= 0:
        # el cuadro no toca ninguna zona con piel en movimiento: no se adivina otra
        # mano más lejos; se analiza lo marcado y, si no hay mano, el análisis avisará
        return seed
    k = 1 + int(np.argmax(inside))
    return union(_bbox(lab == k, scale))


def _flow_vel(prev, g):
    fl = cv2.calcOpticalFlowFarneback(prev, g, None, 0.5, 3, 21, 3, 5, 1.1, 0)
    mag = np.hypot(fl[..., 0], fl[..., 1])
    w = mag > 1.0
    return (float(fl[..., 0][w].mean()), float(fl[..., 1][w].mean())) if w.any() else (0.0, 0.0)


def track_hand(video, roi: Optional[tuple] = None,
               progress: Optional[Callable[[float], None]] = None,
               decoder: str = "opencv", roi_decoder: str = "opencv") -> HandTrack:
    """Velocidad de la mano fotograma a fotograma (flujo óptico en la ROI).

    Cada pareja de fotogramas es independiente de las demás: el flujo de varias parejas se calcula a la vez."""
    W, H, fps, total = _video_size(video)
    scale = W / WORK_W
    if roi is None:
        roi = auto_roi(video, decoder=roi_decoder)
    rx, ry, rw, rh = [int(v / scale) for v in roi]
    rw, rh = max(rw, 16), max(rh, 16)
    grays = (cv2.cvtColor(f[ry:ry + rh, rx:rx + rw], cv2.COLOR_BGR2GRAY)
             for f in frames(video, (WORK_W, int(H / scale)), None, decoder))
    vel, pending, prev = [], [], None
    with ThreadPoolExecutor(FLOW_THREADS) as ex:
        def drain(keep):
            while len(pending) > keep:
                vel.append(pending.pop(0).result())
                if progress and total and len(vel) % 100 == 0:
                    progress(min(len(vel) / total, 1.0))
        for g in grays:
            if prev is None:
                vel.append((0.0, 0.0))
            else:
                pending.append(ex.submit(_flow_vel, prev, g))
                drain(FLOW_THREADS * 2)            # sin acumular fotogramas en memoria
            prev = g
        drain(0)
    return HandTrack(np.arange(len(vel)) / fps, np.array(vel), fps, scale, tuple(roi))


class OpenCVHand:
    """Implementa `HandTracker`: el nivel de calidad decide cómo se leen los fotogramas (ver `domain/quality.py`)."""

    def seed_roi(self, video, seed: tuple, quality: str) -> tuple:
        return seed_roi(video, seed, decoder=Q.roi_decoder(quality))

    def track(self, video, roi, progress, quality: str) -> HandTrack:
        return track_hand(video, roi=roi, progress=progress, decoder=Q.track_decoder(quality), roi_decoder=Q.roi_decoder(quality))


class OpenCVVideo:
    """Implementa `VideoInspector`: fps y duración como los lee OpenCV."""

    def fps_and_duration(self, video) -> tuple[float, float]:
        cap = cv2.VideoCapture(str(video))
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        n = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        cap.release()
        return fps, n / fps

    def frame_rgb(self, video, at_s: float, width: int):
        """Implementa `FrameSource`."""
        cap = cv2.VideoCapture(str(video))
        cap.set(cv2.CAP_PROP_POS_MSEC, at_s * 1000)
        ok, frame = cap.read()
        cap.release()
        if not ok:
            raise RuntimeError("No se pudo leer un fotograma del vídeo")
        h, w = frame.shape[:2]
        frame = cv2.resize(frame, (width, int(h * width / w)))
        return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), w
