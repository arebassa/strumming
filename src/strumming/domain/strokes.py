"""Rasgueos a partir de la velocidad de la mano (puro: sin OpenCV ni vídeo)."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class HandTrack:
    times: np.ndarray      # (N,) s
    vel: np.ndarray        # (N,2) velocidad media de la mano (px de trabajo / fotograma)
    fps: float
    scale: float           # factor trabajo -> píxeles del vídeo
    roi: tuple             # x,y,w,h en píxeles del vídeo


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
