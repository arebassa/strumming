"""Cruza el audio (ataques) y el vídeo (movimientos de la mano)."""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

import cv2
import numpy as np

from . import audio as audio_mod
from .domain import quality as Q
from .domain.crossing import MIN_ALTERNATION, alternation, audio_only_analysis, cross, estimate_offset
from .domain.strokes import strokes_from_track
from .hand import seed_roi, track_hand
from . import engines
from .domain.models import Analysis, FANTASMA, SONORO, Strum


def video_info(video) -> tuple[float, float]:
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    n = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    cap.release()
    return fps, n / fps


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
