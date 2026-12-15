"""Cruza el audio (ataques) y el vídeo (movimientos de la mano)."""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

import cv2
import numpy as np

from . import audio as audio_mod
from . import quality as Q
from .hand import HandTrack, Stroke, seed_roi, strokes_from_track, track_hand
from . import engines
from .models import Analysis, FANTASMA, SONORO, Strum

MATCH_TOL = 0.07  # s
MIN_ALTERNATION = 0.8  # un rasgueo continuo alterna abajo/arriba (~0,95); el ruido, ~0,6


def alternation(strokes: list[Stroke]) -> float:
    """Fracción de movimientos consecutivos que cambian de dirección."""
    if len(strokes) < 2:
        return 0.0
    return float(np.mean([a.direction != b.direction for a, b in zip(strokes[:-1], strokes[1:])]))


def estimate_offset(onsets, strokes: list[Stroke], search: float = 0.15, step: float = 0.01) -> float:
    """Desfase audio-vídeo que maximiza las coincidencias ataque-movimiento."""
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
    si no -> fantasma. Los ataques fuertes sin movimiento cercano (`extra_onsets`)
    se añaden como sonoros sin dirección.
    """
    if not strokes:
        return []
    et = env_times - offset  # tiempos de audio expresados en el reloj del vídeo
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
            out.append(Strum(float(tp + offset), SONORO, s.direction))
        else:
            out.append(Strum(float(s.time + offset), FANTASMA, s.direction))
    st = np.array([s.time + offset for s in strokes])
    for o in extra_onsets:
        if np.abs(st - o).min() > 2 * tol:
            out.append(Strum(float(o), SONORO, None))
    out.sort(key=lambda s: s.time)
    return out


def video_info(video) -> tuple[float, float]:
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    n = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    cap.release()
    return fps, n / fps


def audio_only_analysis(video, onsets, fps, duration) -> Analysis:
    return Analysis(str(video), duration, fps, [Strum(float(o), SONORO) for o in onsets])


def analyze(video: str | Path, roi: Optional[tuple] = None,
            use_video: bool = True,
            progress: Optional[Callable[[str, float], None]] = None, quality: str = Q.DEFAULT) -> Analysis:
    """Analiza un vídeo completo. Lanza ValueError si no tiene audio. `quality`: ver `quality.py`."""
    from .slowdown import has_audio
    say = progress or (lambda _m, _f: None)
    video = Path(video)
    if not has_audio(video):
        raise ValueError("El vídeo no tiene pista de audio: no se pueden detectar rasgueos sonoros.")
    fps, duration = video_info(video)
    say("Detectando ataques en el audio…", 0.05)
    y = audio_mod.load_audio(video)
    onsets = audio_mod.detect_onsets(y)
    if not use_video:
        a = audio_only_analysis(video, onsets, fps, duration)
        a.grid = engines.estimate_grid(a.strums, video, y)
        return a
    say("Siguiendo la mano en el vídeo…", 0.2)
    if roi is not None:  # el usuario marcó la mano: el cuadro es una semilla, no el límite
        say("Localizando el recorrido de la mano…", 0.12)
        roi = seed_roi(video, roi, decoder=Q.roi_decoder(quality))
    track = track_hand(video, roi=roi, progress=lambda f: say("Siguiendo la mano en el vídeo…", 0.2 + 0.7 * f),
                       decoder=Q.track_decoder(quality), roi_decoder=Q.roi_decoder(quality))
    strokes = strokes_from_track(track)
    alt = alternation(strokes)
    if len(strokes) < 4 or alt < MIN_ALTERNATION:
        # sin una mano que se pueda seguir, el «movimiento» sería ruido: se muestran solo
        # los ataques del audio, sin dirección ni fantasmas, y se avisa
        a = audio_only_analysis(video, onsets, fps, duration)
        a.roi = track.roi
        a.grid = engines.estimate_grid(a.strums, video, y)
        a.warning = ("No se detectó una mano rasgueando en la región analizada "
                     f"(alternancia abajo/arriba {alt:.0%}, se esperaba más de {MIN_ALTERNATION:.0%}). "
                     "Solo se muestran los rasgueos del audio. Prueba «Reanalizar» (región automática) "
                     "o marca la región que cubre el movimiento de la mano de rasgueo.")
        return a
    onsets_loose = audio_mod.detect_onsets(y, delta=0.1)
    off = estimate_offset(onsets_loose, strokes)
    env = audio_mod.onset_envelope(y)
    env_t = np.arange(len(env)) * audio_mod.HOP / audio_mod.SR
    strums = cross(env, env_t, strokes, onsets, off)
    say("Listo", 1.0)
    return Analysis(str(video), duration, fps, strums, engines.estimate_grid(strums, video, y), tuple(track.roi), off)
