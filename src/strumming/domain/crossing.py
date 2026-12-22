"""Cruce de los ataques del audio con los movimientos de la mano (puro: sin librerías de audio ni de vídeo)."""
from __future__ import annotations

import numpy as np

from .models import Analysis, FANTASMA, SONORO, Strum
from .strokes import Stroke


MATCH_TOL = 0.07  # s


MIN_ALTERNATION = 0.8  # un rasgueo continuo alterna abajo/arriba (~0,95); el ruido, ~0,6


def alternation(strokes: list[Stroke]) -> float:
    """Fracción de movimientos consecutivos que cambian de dirección."""
    if len(strokes) < 2:
        return 0.0
    return float(np.mean([a.direction != b.direction for a, b in zip(strokes[:-1], strokes[1:])]))


def estimate_offset(onsets, strokes: list[Stroke], search: float = 0.15, step: float = 0.01) -> float:
    """Desfase audio-vídeo que maximiza las coincidencias ataque-movimiento. Es «mano − audio»: un movimiento en `t` suena en `t − desfase`."""
    if len(onsets) == 0 or not strokes:
        return 0.0
    st = np.array([s.time for s in strokes])
    best, best_score = 0.0, -1.0
    for off in np.arange(-search, search + 1e-9, step):
        d = np.abs(st[None, :] - (onsets[:, None] + off)).min(axis=1)
        score = np.sum(np.clip(1 - d / MATCH_TOL, 0, 1))
        if score > best_score + 1e-9:
            best, best_score = float(off), float(score)
    return best


def cross(env: np.ndarray, env_times: np.ndarray, strokes: list[Stroke],
          extra_onsets=(), offset: float = 0.0, tol: float = MATCH_TOL,
          rel_threshold: float = 0.2) -> list[Strum]:
    """Clasifica cada rasgueo como sonoro o fantasma.

    Para cada movimiento de la mano se mira la energía de ataque del audio en una
    ventana +-tol (corregido el desfase audio-vídeo). Si supera un umbral relativo
    a la fuerza típica de la grabación -> sonoro (tiempo = pico del audio);
    si no -> fantasma. `offset` es el de `estimate_offset` (mano − audio) y los
    instantes que salen están en el reloj del audio. Los ataques fuertes sin movimiento cercano (`extra_onsets`)
    se añaden como sonoros sin dirección.
    """
    if not strokes:
        return []
    et = env_times + offset  # tiempos de audio expresados en el reloj del vídeo
    win = []
    for s in strokes:
        m = (et >= s.time - tol) & (et <= s.time + tol)
        if m.any():
            k = np.argmax(env[m])
            win.append((float(env[m][k]), float(et[m][k])))
        else:
            win.append((0.0, s.time))
    strengths = np.array([w[0] for w in win])
    thr = rel_threshold * np.percentile(strengths, 75) if strengths.max() > 0 else np.inf
    out: list[Strum] = []
    for s, (v, tp) in zip(strokes, win):
        if v >= thr and v > 0:
            out.append(Strum(float(tp - offset), SONORO, s.direction))
        else:
            out.append(Strum(float(s.time - offset), FANTASMA, s.direction))
    st = np.array([s.time - offset for s in strokes])
    for o in extra_onsets:
        if np.abs(st - o).min() > 2 * tol:
            out.append(Strum(float(o), SONORO, None))
    out.sort(key=lambda s: s.time)
    return out


def audio_only_analysis(video, onsets, fps, duration) -> Analysis:
    return Analysis(str(video), duration, fps, [Strum(float(o), SONORO) for o in onsets])
