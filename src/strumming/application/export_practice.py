"""Caso de uso: exportar la subida progresiva completa de la Práctica en un solo vídeo.

Cada escalón (una velocidad) se dibuja una vez, con su capa, y se repite sus vueltas. El audio de cada escalón se prepara aparte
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
from .errors import Cancelled
from .export_video import ExportVideo
from .ports import AudioFiles, MediaTool, VideoProbe


@dataclass
class RampStep:
    pct: int                                              # velocidad (%)
    laps: int                                             # vueltas de este escalón
    render: Optional[Callable[[int, float], Optional[bytes]]] = None     # capa de cada fotograma de este escalón


class ExportPractice:
    def __init__(self, probe: VideoProbe, export: ExportVideo, media: MediaTool, files: AudioFiles):
        self.probe, self.export, self.media, self.files = probe, export, media, files

    @staticmethod
    def duration(steps: list[RampStep], span: float) -> float:
        """Lo que durará el vídeo: la suma de cada escalón (tramo / velocidad) por sus vueltas."""
        return sum(st.laps * span / (st.pct / 100) for st in steps)

    def run(self, video: str | Path, out: str | Path, steps: list[RampStep], *, start: float = 0.0, end: Optional[float] = None,
            max_height: Optional[int] = None, stem_mix: Optional[dict] = None, click: Optional[list] = None,
            quality: str = Q.DEFAULT, progress: Optional[Callable[[float, str], None]] = None,
            cancel: Optional[threading.Event] = None) -> Path:
        video, out = Path(video), Path(out)
        if not steps:
            raise ValueError("No hay escalones que exportar.")
        say = progress or (lambda f, m: None)
        info = self.probe.info(video)
        end = info.duration if end is None else min(end, info.duration)
        span = max(end - start, 0.0)
        if span <= 0.05:
            raise ValueError("El tramo a exportar está vacío.")
        part = out.with_name(out.stem + ".part" + out.suffix)
        out.parent.mkdir(parents=True, exist_ok=True)
        n = len(steps)
        with tempfile.TemporaryDirectory() as tmpd:
            tmp = Path(tmpd)
            videos: list[Path] = []
            wavs: list[Path] = []
            for i, st in enumerate(steps):
                if cancel is not None and cancel.is_set():
                    raise Cancelled()
                speed = st.pct / 100
                base = i / n
                sub = tmp / f"s{i}"
                sub.mkdir()
                vid = sub / "v.mp4"
                self.export.run(video, vid, speed=speed, start=start, end=end, max_height=max_height, render=st.render,
                                quality=quality, with_audio=False, cancel=cancel,
                                progress=lambda f, m, base=base, i=i: say(base + f / n * 0.9, f"Escalón {i + 1} de {n} ({st.pct} %): {m}"))
                videos.append(vid)
                wavs.append(self._audio(video, speed, start, span, sub, stem_mix, click, info))
            say(0.92, "Uniendo los escalones…")
            seq_v = [videos[i] for i, st in enumerate(steps) for _ in range(st.laps)]
            seq_a = [wavs[i] for i, st in enumerate(steps) for _ in range(st.laps) if wavs[i] is not None]
            if not seq_a:
                raise ValueError("Este vídeo no tiene audio: no hay nada que exportar con la subida progresiva.")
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
