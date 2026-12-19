"""Caso de uso: exportar en un solo vídeo varias partes seguidas (la subida progresiva de la Práctica, varias secciones, o ambas).

Cada parte (un tramo a una velocidad) se dibuja una vez, con su capa, y se repite sus vueltas. El audio de cada escalón se prepara aparte
(stems elegidos y clic, estirados por archivo) y se recorta a la duración exacta de su imagen; todo el audio se une de forma
continua y se codifica una sola vez, para que no haya cortes ni chasquidos entre escalones ni se acumule desfase."""
from __future__ import annotations

import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from ..domain import quality as Q
from ..domain.click import click_track, write_wav
from ..domain.timecodes import frame_times
from ..domain.video_zoom import Zoom
from .errors import Cancelled
from .export_video import ExportVideo
from .ports import AudioFiles, MediaTool, VideoProbe


@dataclass
@dataclass
class RampStep:
    pct: int                                              # velocidad (%)
    laps: int                                             # vueltas de este escalón
    render: Optional[Callable[[int, float], Optional[bytes]]] = None     # capa de cada fotograma de este escalón


@dataclass
class Piece:
    """Una parte del vídeo final: un tramo del original a una velocidad, repetido `laps` veces (una sección, un escalón de una sección…)."""
    start: float
    end: float
    pct: int = 100
    laps: int = 1
    render: Optional[Callable[[int, float], Optional[bytes]]] = None
    label: str = ""

    @property
    def seconds(self) -> float:
        """Lo que dura esta parte en el vídeo final (todas sus vueltas)."""
        return self.laps * max(self.end - self.start, 0.0) / (self.pct / 100)


class ExportPractice:
    def __init__(self, probe: VideoProbe, export: ExportVideo, media: MediaTool, files: AudioFiles):
        self.probe, self.export, self.media, self.files = probe, export, media, files

    @staticmethod
    def duration(steps: list[RampStep], span: float) -> float:
        """Lo que durará el vídeo: la suma de cada escalón (tramo / velocidad) por sus vueltas."""
        return sum(st.laps * span / (st.pct / 100) for st in steps)

    @staticmethod
    def pieces_duration(pieces: list[Piece]) -> float:
        return sum(p.seconds for p in pieces)

    def run(self, video: str | Path, out: str | Path, steps: list[RampStep], *, start: float = 0.0, end: Optional[float] = None,
            max_height: Optional[int] = None, stem_mix: Optional[dict] = None, click: Optional[list] = None,
            quality: str = Q.DEFAULT, progress: Optional[Callable[[float, str], None]] = None,
            cancel: Optional[threading.Event] = None, zoom: Optional[Zoom] = None) -> Path:
        """La subida progresiva de un tramo: una parte por escalón."""
        if not steps:
            raise ValueError("No hay escalones que exportar.")
        n = len(steps)
        info = self.probe.info(Path(video))
        end = info.duration if end is None else min(end, info.duration)
        pieces = [Piece(start, end, st.pct, st.laps, st.render, f"Escalón {i + 1} de {n} ({st.pct} %)") for i, st in enumerate(steps)]
        return self.run_pieces(video, out, pieces, max_height=max_height, stem_mix=stem_mix, click=click, quality=quality,
                               progress=progress, cancel=cancel, zoom=zoom)

    def run_pieces(self, video: str | Path, out: str | Path, pieces: list[Piece], *, max_height: Optional[int] = None,
                   stem_mix: Optional[dict] = None, click: Optional[list] = None, quality: str = Q.DEFAULT,
                   progress: Optional[Callable[[float, str], None]] = None, cancel: Optional[threading.Event] = None,
                   zoom: Optional[Zoom] = None) -> Path:
        """Un solo vídeo con las partes seguidas, en el orden dado. `click` = disparos del clic de todo el vídeo (cada parte usa los suyos).
        `zoom` = la zona del vídeo que sale en todas las partes."""
        video, out = Path(video), Path(out)
        if not pieces:
            raise ValueError("No hay nada que exportar.")
        say = progress or (lambda f, m: None)
        info = self.probe.info(video)
        pieces = [Piece(p.start, min(p.end, info.duration), p.pct, p.laps, p.render, p.label) for p in pieces]
        if any(p.end - p.start <= 0.05 for p in pieces):
            raise ValueError("Un tramo a exportar está vacío.")
        part = out.with_name(out.stem + ".part" + out.suffix)
        out.parent.mkdir(parents=True, exist_ok=True)
        n = len(pieces)
        with tempfile.TemporaryDirectory() as tmpd:
            tmp = Path(tmpd)
            videos: list[Path] = []
            wavs: list[Optional[Path]] = []
            for i, pc in enumerate(pieces):
                if cancel is not None and cancel.is_set():
                    raise Cancelled()
                speed = pc.pct / 100
                base = i / n
                sub = tmp / f"s{i}"
                sub.mkdir()
                vid = sub / "v.mp4"
                name = pc.label or f"Parte {i + 1} de {n}"
                self.export.run(video, vid, speed=speed, start=pc.start, end=pc.end, max_height=max_height, render=pc.render,
                                quality=quality, with_audio=False, cancel=cancel, zoom=zoom,
                                progress=lambda f, m, base=base, name=name: say(base + f / n * 0.9, f"{name}: {m}"))
                videos.append(vid)
                wavs.append(self._audio(video, speed, pc.start, pc.end - pc.start, sub, stem_mix, click, info))
            say(0.92, "Uniendo las partes…")
            seq_v = [videos[i] for i, pc in enumerate(pieces) for _ in range(pc.laps)]
            seq_a = [wavs[i] for i, pc in enumerate(pieces) for _ in range(pc.laps) if wavs[i] is not None]
            if not seq_a:
                raise ValueError("Este vídeo no tiene audio: no hay nada que exportar con varias partes o con la subida progresiva.")
            self.media.concat_av(seq_v, self.files.concat(seq_a, tmp / "audio.wav"), part)
        if cancel is not None and cancel.is_set():
            part.unlink(missing_ok=True)
            raise Cancelled()
        part.replace(out)
        say(1.0, "Listo")
        return out

    def _audio(self, video: Path, speed: float, start: float, span: float, tmp: Path, stem_mix, click, info) -> Optional[Path]:
        """Audio de una vuelta de este escalón, con la duración exacta de su imagen."""
        wav = self.export.prepare_audio(video, speed, start, span, tmp, stem_mix)
        if click:
            ck = write_wav(tmp / "click.wav", click_track(click, speed=speed, t0=start, span=span))
            if wav is None:
                wav = ck
            else:
                wav = self.files.mix({wav: 1.0, ck: 1.0}, tmp / "mix_click.wav")
        if wav is None:
            return None
        seconds = len(frame_times(info, speed, start, start + span)) / info.fps
        return self.files.fit(wav, seconds, tmp / "lap.wav")
