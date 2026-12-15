"""Seguimiento de la mano de rasgueo por movimiento + color de piel.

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


@dataclass
class HandTrack:
    times: np.ndarray      # (N,) s
    vel: np.ndarray        # (N,2) velocidad media de la mano (px de trabajo / fotograma)
    fps: float
    scale: float           # factor trabajo -> píxeles del vídeo
    roi: tuple             # x,y,w,h en píxeles del vídeo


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


@dataclass
class Stroke:
    time: float
    direction: str  # "down" | "up"
    strength: float


def strokes_from_track(track: HandTrack, min_strength: float = 0.3,
                       min_separation: float = 0.10) -> list[Stroke]:
    """Convierte la velocidad de la mano en rasgueos: cada lóbulo es un movimiento.

    La velocidad se proyecta sobre su eje principal y se orienta para que
    "abajo" apunte hacia la parte inferior de la imagen.

    Entre dos lóbulos a menos de `min_separation` s gana el más fuerte: un
    rasgueo real no tiene otro a esa distancia (a 30 fps ni se resolvería), y
    sin esta supresión el ruido y los movimientos partidos en dos se cuentan
    como rasgueos extra, sobre todo en regiones pequeñas o mal elegidas.
    """
    v2, t = track.vel, track.times
    if len(t) < 10 or not np.any(v2):
        return []
    _, _, vt = np.linalg.svd(v2, full_matrices=False)
    axis = vt[0]
    if axis[1] < 0:
        axis = -axis
    v = v2 @ axis
    eps = 0.12 * np.percentile(np.abs(v), 90)
    sign = np.where(v > eps, 1, np.where(v < -eps, -1, 0))
    # lóbulos: tramos consecutivos del mismo signo; huecos de 1 fotograma se puentean
    for i in range(1, len(sign) - 1):
        if sign[i] == 0 and sign[i - 1] == sign[i + 1] != 0:
            sign[i] = sign[i - 1]
    lobes, i = [], 0
    while i < len(sign):
        if sign[i] == 0:
            i += 1
            continue
        j = i
        while j + 1 < len(sign) and sign[j + 1] == sign[i]:
            j += 1
        seg = np.abs(v[i:j + 1])
        lobes.append((i, j, int(sign[i]), float(seg.sum()),
                      float((t[i:j + 1] * seg).sum() / seg.sum())))
        i = j + 1
    if not lobes:
        return []
    ref = np.percentile([l[3] for l in lobes], 90)
    accepted: list = []
    for lb in sorted(lobes, key=lambda l: -l[3]):     # del más fuerte al más débil
        if lb[3] < min_strength * ref:
            break
        if all(abs(lb[4] - a[4]) >= min_separation for a in accepted):
            accepted.append(lb)
    accepted.sort(key=lambda l: l[4])
    return [Stroke(tc, "down" if sg > 0 else "up", area / ref) for (_, _, sg, area, tc) in accepted]
