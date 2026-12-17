"""Caso de uso: ralentizar un vídeo conservando el tono (con caché).

El audio se estira con el `AudioStretcher` elegido y el vídeo se ralentiza con `MediaTool`; ambos se hacen a la vez."""
from __future__ import annotations

import hashlib
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable, Optional

from ..domain import quality as Q
from ..domain.slow_cache import Origin, render_name
from ..domain.speeds import MAX_PCT, MIN_PCT
from .errors import Cancelled
from .ports import AudioStretcher, MediaTool, RenderOrigins, VideoProbe

DEFAULT_CACHE = Path.home() / "Library" / "Caches" / "strumming"


class SlowVideo:
    def __init__(self, probe: VideoProbe, media: MediaTool, stretcher: AudioStretcher, default_stretcher: str,
                 origins: Optional[RenderOrigins] = None):
        self.probe, self.media, self.stretcher, self.default_stretcher = probe, media, stretcher, default_stretcher
        self.origins = origins              # donde anotar de qué vídeo sale cada vídeo ralentizado nuevo (sin él no se anota)

    def cache_key(self, video: Path, speed: float, quality: str = Q.DEFAULT) -> str:
        st = video.stat()
        raw = f"{video.resolve()}|{st.st_size}|{int(st.st_mtime)}|{speed:.4f}"
        if Q.normalize(quality) != Q.MAX:         # el de máxima calidad conserva su clave de siempre (la caché ya hecha sigue valiendo)
            raw += f"|{Q.slow_preset(quality)}"
        if self.stretcher.name != self.default_stretcher:      # otro motor de audio = otro resultado
            raw += f"|{self.stretcher.name}"
        return hashlib.sha1(raw.encode()).hexdigest()[:16]

    @staticmethod
    def folder(cache_dir: Optional[Path] = None) -> Path:
        """La carpeta de la caché de ralentización: la dada o la del sistema."""
        return Path(cache_dir) if cache_dir else DEFAULT_CACHE

    def cache_file(self, video: Path, speed: float, cache_dir: Optional[Path] = None, quality: str = Q.DEFAULT) -> Path:
        """Dónde queda en la caché (o ya está) `video` a `speed`: el nombre que usa `run`."""
        return self.folder(cache_dir) / render_name(video.stem, speed, self.cache_key(video, speed, quality))

    @staticmethod
    def origin_of(video: Path, quality: str = Q.DEFAULT) -> Origin:
        """De qué vídeo sale lo que se renderiza ahora: su ruta, tamaño y fecha (lo mismo que entra en la clave de la caché) y la calidad."""
        st = video.stat()
        return Origin(str(video.resolve()), st.st_size, int(st.st_mtime), Q.normalize(quality))

    def _remember(self, cache: Path, out: Path, origin: Origin) -> None:
        """Anota el origen de `out`, un vídeo ralentizado recién hecho. Es un extra: si no se puede escribir, el vídeo vale igual (queda «sin datos»)."""
        if self.origins is None:
            return
        try:
            self.origins.remember(cache, out.name, origin)
        except OSError:
            pass

    def cached(self, video: Path, speed: float, cache_dir: Optional[Path] = None, quality: str = Q.DEFAULT) -> Optional[Path]:
        """El vídeo ya renderizado a `speed` con esa calidad, o None si aún no está en la caché (`run` lo renderizaría)."""
        try:
            out = self.cache_file(Path(video), speed, cache_dir, quality)
        except OSError:                          # el vídeo ya no existe
            return None
        return out if out.exists() else None

    def cached_speeds(self, video: Path, quality: str = Q.DEFAULT, cache_dir: Optional[Path] = None) -> list[float]:
        """Las velocidades a las que `video` ya está en la caché con esa calidad, de la más lenta a la más rápida. Solo las que se pueden pedir
        desde Ralentizar (pasos de 1 % entre `MIN_PCT` y `MAX_PCT`)."""
        return [p / 100 for p in range(MIN_PCT, MAX_PCT + 1) if self.cached(video, p / 100, cache_dir, quality) is not None]

    def slow_audio(self, video: Path, speed: float, tmp: Path, start: float = 0.0, span: Optional[float] = None) -> Path:
        """WAV del audio (primer flujo) a `speed` sin cambiar el tono, opcionalmente de un tramo."""
        wav_in, wav_out = tmp / "a.wav", tmp / "a_slow.wav"
        self.media.extract_audio(video, wav_in, start=start, span=span, first_stream=True)
        self.stretcher.stretch(wav_in, wav_out, speed)
        return wav_out

    def run(self, video: str | Path, speed: float, cache_dir: Optional[Path] = None,
            progress: Optional[Callable[[str], None]] = None, quality: str = Q.DEFAULT,
            on_fraction: Optional[Callable[[float], None]] = None, cancel: Optional[threading.Event] = None) -> Path:
        """Devuelve la ruta de un .mp4 a `speed` (0.5 = mitad de velocidad). Si ya existe en caché, se reutiliza.

        `on_fraction` recibe el avance real (0 a 1): el vídeo ocupa hasta el 90 % (lo que dice ffmpeg), esperar al audio, si va más lento, lo deja en 90 %, y unir audio y
        vídeo termina. Con `cancel` activado se para y no queda nada a medias (la caché solo se escribe al final)."""
        video = Path(video)
        if not (0.1 <= speed <= 4.0):
            raise ValueError("speed debe estar entre 0.1 y 4.0")
        cache = self.folder(cache_dir)
        cache.mkdir(parents=True, exist_ok=True)
        out = self.cache_file(video, speed, cache, quality)
        if out.exists():
            return out
        origin = self.origin_of(video, quality)

        say = progress or (lambda _m: None)
        frac = on_fraction or (lambda _f: None)

        def check():
            if cancel is not None and cancel.is_set():
                raise Cancelled()
        info = self.probe.info(video)
        fps, audio = info.fps, info.has_audio
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            vid_slow = tmp / "v.mp4"
            wav_out = tmp / "a_slow.wav"

            def stretch_audio():
                wav_in = tmp / "a.wav"
                self.media.extract_audio(video, wav_in)
                self.stretcher.stretch(wav_in, wav_out, speed)

            # el audio se estira a la vez que se recodifica el vídeo (no dependen el uno del otro): tarda lo que el más lento
            with ThreadPoolExecutor(1) as ex:
                job = ex.submit(stretch_audio) if audio else None
                say("Ralentizando el vídeo y estirando el audio…" if audio else "Ralentizando el vídeo…")
                # Máxima calidad: fps constante (se repiten fotogramas). Los otros niveles no los repiten: cada fotograma se queda en
                # pantalla el tiempo que toca (mismos fotogramas e instantes, mitad de trabajo para el codificador).
                vfr = speed < 1.0 and not Q.slow_duplicates_frames(quality)
                frac(0.0)
                try:
                    self.media.encode_slow_video(video, vid_slow, speed=speed, fps=fps, preset=Q.slow_preset(quality), variable_rate=vfr,
                                                 duration=info.duration / speed, on_fraction=lambda f: frac(f * 0.9), cancel=cancel)
                    frac(0.9)
                    if job is not None:
                        say("Terminando de estirar el audio…")
                        job.result()
                finally:
                    if job is not None:
                        job.cancel()
            check()
            if not audio:
                vid_slow.replace(out)
                self._remember(cache, out, origin)
                frac(1.0)
                return out
            say("Uniendo audio y vídeo…"); frac(0.95)
            part = tmp / "out.mp4"
            self.media.mux(vid_slow, wav_out, part)
            check()
            part.replace(out)
            self._remember(cache, out, origin)
        say("Listo"); frac(1.0)
        return out

    @staticmethod
    def clear_cache(cache_dir: Optional[Path] = None) -> int:
        cache = SlowVideo.folder(cache_dir)
        n = 0
        if cache.exists():
            for f in cache.glob("*.mp4"):
                f.unlink()
                n += 1
        return n
