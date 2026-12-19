"""Caso de uso: exportar el vídeo con la capa (metrónomo y acordes) dibujada, para practicar sin el ordenador.

La capa la dibuja quien llama (la interfaz, con el mismo código que usa en pantalla) fotograma a fotograma; aquí se preparan el
tramo, el tamaño, el audio (estirado si hay que ralentizar) y el clic, y se entrega todo a `VideoComposer`."""
from __future__ import annotations

import tempfile
import threading
from pathlib import Path
from typing import Callable, Optional

from ..domain import quality as Q
from ..domain.click import click_track, write_wav
from ..domain.timecodes import frame_times
from ..domain.video_zoom import Zoom, crop_box, output_size
from .ports import AudioFiles, AudioStretcher, ExportJob, MediaTool, VideoComposer, VideoProbe


class ExportVideo:
    def __init__(self, probe: VideoProbe, media: MediaTool, stretcher: AudioStretcher, composer: VideoComposer,
                 files: Optional[AudioFiles] = None):
        self.probe, self.media, self.stretcher, self.composer, self.files = probe, media, stretcher, composer, files

    def prepare_audio(self, video: Path, speed: float, start: float, span: float, tmp: Path,
                      stem_mix: Optional[dict] = None) -> Optional[Path]:
        """WAV del audio del tramo ya a `speed`: la mezcla de stems elegida (`stem_mix` = {archivo: ganancia}) o el audio del
        vídeo. None si no hay audio que preparar."""
        if stem_mix:
            if self.files is None:
                raise RuntimeError("Falta el lector de audio para mezclar stems.")
            wav_in = self.files.mix(stem_mix, tmp / "a.wav", start=start, span=span)
        elif self.probe.info(video).has_audio:
            wav_in = tmp / "a.wav"
            self.media.extract_audio(video, wav_in, start=start, span=span, first_stream=True)
        else:
            return None
        if abs(speed - 1.0) <= 1e-6:
            return wav_in
        out = tmp / "a_slow.wav"
        self.stretcher.stretch(wav_in, out, speed)
        return out

    def run(self, video: str | Path, out: str | Path, *, speed: float = 1.0, start: float = 0.0,
            end: Optional[float] = None, max_height: Optional[int] = None,
            render: Optional[Callable[[int, float], Optional[bytes]]] = None,
            progress: Optional[Callable[[float, str], None]] = None,
            cancel: Optional[threading.Event] = None,
            click: Optional[list] = None, quality: str = Q.DEFAULT, stem_mix: Optional[dict] = None,
            with_audio: bool = True, zoom: Optional[Zoom] = None) -> Path:
        """Escribe en `out` un .mp4 (H.264 + AAC) con la capa mezclada.

        `render(i, t)` devuelve los píxeles BGRA (sin premultiplicar) de la capa del fotograma de salida `i`, cuyo
        instante en el vídeo ORIGINAL es `t`; None = fotograma transparente. `start`/`end` recortan un tramo
        (segundos del original). `click` = disparos del clic [(instante del original, sonido, volumen %)] que se mezclan en
        el audio siguiendo a la imagen. `stem_mix` = {WAV de un stem: ganancia}: en lugar del audio del vídeo suena esa mezcla.
        `with_audio=False` escribe solo la imagen (el audio se une aparte). `zoom` = la zona del vídeo que se exporta en lugar del vídeo entero
        (la capa se dibuja sobre ella: `render` devuelve fotogramas del tamaño de la zona). Se escribe en un archivo temporal y solo se renombra si todo salió bien."""
        video, out = Path(video), Path(out)
        if not (0.1 <= speed <= 4.0):
            raise ValueError("speed debe estar entre 0.1 y 4.0")
        say = progress or (lambda f, m: None)
        info = self.probe.info(video)
        end = info.duration if end is None else min(end, info.duration)
        span = max(end - start, 0.0)
        if span <= 0.05:
            raise ValueError("El tramo a exportar está vacío.")
        W, H = output_size(info, max_height, zoom)
        crop = None if zoom is None or zoom.is_whole else crop_box(zoom, info.width, info.height)
        n_frames = len(frame_times(info, speed, start, end))
        part = out.with_name(out.stem + ".part" + out.suffix)
        out.parent.mkdir(parents=True, exist_ok=True)

        with tempfile.TemporaryDirectory() as tmpd:
            tmp = Path(tmpd)
            click_wav = write_wav(tmp / "click.wav", click_track(click, speed=speed, t0=start, span=span)) if (click and with_audio) else None
            stretched = None
            if with_audio and (stem_mix or (info.has_audio and abs(speed - 1.0) > 1e-6)):
                say(0.0, "Estirando el audio (tono conservado)…")
                stretched = self.prepare_audio(video, speed, start, span, tmp, stem_mix)
            job = ExportJob(video=video, part=part, info=info, speed=speed, start=start, span=span, width=W, height=H,
                            n_frames=n_frames, quality=quality, stretched_wav=stretched, click_wav=click_wav, log_dir=tmp,
                            no_audio=not with_audio, crop=crop)
            self.composer.compose(job, render, say, cancel)
        part.replace(out)
        say(1.0, "Listo")
        return out
