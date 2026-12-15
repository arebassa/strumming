"""Caso de uso: analizar un vídeo completo cruzando el audio (ataques) y la imagen (movimientos de la mano)."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

import numpy as np

from ..domain import quality as Q
from ..domain.crossing import MIN_ALTERNATION, alternation, audio_only_analysis, cross, estimate_offset
from ..domain.models import Analysis
from ..domain.strokes import strokes_from_track
from .ports import AudioAnalyzer, HandTracker, Progress, TempoEstimator, VideoInspector, VideoProbe


class AnalyzeSong:
    def __init__(self, probe: VideoProbe, inspector: VideoInspector, audio: AudioAnalyzer, hand: HandTracker,
                 tempo: TempoEstimator):
        self.probe, self.inspector, self.audio, self.hand, self.tempo = probe, inspector, audio, hand, tempo

    def run(self, video: str | Path, roi: Optional[tuple] = None, use_video: bool = True,
            progress: Optional[Progress] = None, quality: str = Q.DEFAULT) -> Analysis:
        """Analiza un vídeo completo. Lanza ValueError si no tiene audio. `quality`: ver `domain/quality.py`."""
        say = progress or (lambda _m, _f: None)
        video = Path(video)
        if not self.probe.info(video).has_audio:
            raise ValueError("El vídeo no tiene pista de audio: no se pueden detectar rasgueos sonoros.")
        fps, duration = self.inspector.fps_and_duration(video)
        say("Detectando ataques en el audio…", 0.05)
        y = self.audio.load(video)
        onsets = self.audio.detect_onsets(y)
        if not use_video:
            a = audio_only_analysis(video, onsets, fps, duration)
            a.grid = self.tempo.estimate(a.strums, video, y)
            return a
        say("Siguiendo la mano en el vídeo…", 0.2)
        if roi is not None:  # el usuario marcó la mano: el cuadro es una semilla, no el límite
            say("Localizando el recorrido de la mano…", 0.12)
            roi = self.hand.seed_roi(video, roi, quality)
        track = self.hand.track(video, roi, lambda f: say("Siguiendo la mano en el vídeo…", 0.2 + 0.7 * f), quality)
        strokes = strokes_from_track(track)
        alt = alternation(strokes)
        if len(strokes) < 4 or alt < MIN_ALTERNATION:
            # sin una mano que se pueda seguir, el «movimiento» sería ruido: se muestran solo
            # los ataques del audio, sin dirección ni fantasmas, y se avisa
            a = audio_only_analysis(video, onsets, fps, duration)
            a.roi = track.roi
            a.grid = self.tempo.estimate(a.strums, video, y)
            a.warning = ("No se detectó una mano rasgueando en la región analizada "
                         f"(alternancia abajo/arriba {alt:.0%}, se esperaba más de {MIN_ALTERNATION:.0%}). "
                         "Solo se muestran los rasgueos del audio. Prueba «Reanalizar» (región automática) "
                         "o marca la región que cubre el movimiento de la mano de rasgueo.")
            return a
        onsets_loose = self.audio.detect_onsets(y, delta=0.1)
        off = estimate_offset(onsets_loose, strokes)
        env = self.audio.onset_envelope(y)
        env_t = self.audio.envelope_times(env)
        strums = cross(env, env_t, strokes, onsets, off)
        say("Listo", 1.0)
        return Analysis(str(video), duration, fps, strums, self.tempo.estimate(strums, video, y), tuple(track.roi), off)
