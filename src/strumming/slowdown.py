"""Ralentizar un vídeo conservando el tono (modo calidad, con caché).

El audio se estira con Rubber Band (motor R3, "fine") y el vídeo se ralentiza
duplicando fotogramas, de modo que ambos quedan sincronizados.
"""
from __future__ import annotations

import hashlib
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable, Optional

from . import engines
from .domain import quality as Q

DEFAULT_CACHE = Path.home() / "Library" / "Caches" / "strumming"


def _cache_key(video: Path, speed: float, quality: str = Q.DEFAULT) -> str:
    st = video.stat()
    raw = f"{video.resolve()}|{st.st_size}|{int(st.st_mtime)}|{speed:.4f}"
    if Q.normalize(quality) != Q.MAX:         # el de máxima calidad conserva su clave de siempre (la caché ya hecha sigue valiendo)
        raw += f"|{Q.slow_preset(quality)}"
    if engines.selected(engines.STRETCH) != engines.DEFAULTS[engines.STRETCH]:      # otro motor de audio = otro resultado
        raw += f"|{engines.selected(engines.STRETCH)}"
    return hashlib.sha1(raw.encode()).hexdigest()[:16]


def probe_fps(video: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=r_frame_rate", "-of", "default=nw=1:nk=1", str(video)],
        capture_output=True, text=True, check=True).stdout.strip()
    num, den = out.split("/")
    return float(num) / float(den)


def has_audio(video: Path) -> bool:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
         "stream=codec_type", "-of", "default=nw=1:nk=1", str(video)],
        capture_output=True, text=True, check=True).stdout.strip()
    return out == "audio"


def slow_audio(video: Path, speed: float, tmp: Path, start: float = 0.0, span: Optional[float] = None) -> Path:
    """WAV del audio (primer flujo) a `speed` sin cambiar el tono (motor de estirado elegido, Rubber Band por defecto), opcionalmente de un tramo."""
    wav_in, wav_out = tmp / "a.wav", tmp / "a_slow.wav"
    cut = (["-ss", f"{start}"] if start else []) + (["-t", f"{span}"] if span else [])
    subprocess.run(["ffmpeg", "-y", "-v", "error", *cut, "-i", str(video), "-vn", "-map", "0:a:0",
                    "-acodec", "pcm_s24le", str(wav_in)], check=True)
    engines.stretch_audio(wav_in, wav_out, speed)
    return wav_out


def slow_video(video: str | Path, speed: float,
               cache_dir: Optional[Path] = None,
               progress: Optional[Callable[[str], None]] = None, quality: str = Q.DEFAULT) -> Path:
    """Devuelve la ruta de un .mp4 a `speed` (0.5 = mitad de velocidad).

    Si ya existe en caché, se reutiliza sin recalcular.
    """
    video = Path(video)
    if not (0.1 <= speed <= 4.0):
        raise ValueError("speed debe estar entre 0.1 y 4.0")
    cache = Path(cache_dir) if cache_dir else DEFAULT_CACHE
    cache.mkdir(parents=True, exist_ok=True)
    out = cache / f"{video.stem}_{speed:g}x_{_cache_key(video, speed, quality)}.mp4"
    if out.exists():
        return out

    say = progress or (lambda _m: None)
    fps = probe_fps(video)
    audio = has_audio(video)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        vid_slow = tmp / "v.mp4"
        wav_out = tmp / "a_slow.wav"

        def stretch_audio():
            wav_in = tmp / "a.wav"
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vn",
                 "-acodec", "pcm_s24le", str(wav_in)], check=True)
            engines.stretch_audio(wav_in, wav_out, speed)

        # el audio se estira a la vez que se recodifica el vídeo (no dependen el uno del otro): tarda lo que el más lento
        with ThreadPoolExecutor(1) as ex:
            job = ex.submit(stretch_audio) if audio else None
            say(f"Ralentizando vídeo y estirando el audio ({engines.current(engines.STRETCH).label})…" if audio else "Ralentizando vídeo…")
            # Máxima calidad: fps constante (se repiten fotogramas). Los otros niveles no los repiten: cada fotograma se queda en
            # pantalla el tiempo que toca (mismos fotogramas e instantes, mitad de trabajo para el codificador).
            vfr = speed < 1.0 and not Q.slow_duplicates_frames(quality)
            vf = f"setpts=PTS/{speed}" + ("" if vfr else f",fps={fps}")
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-i", str(video), "-an", "-vf", vf,
                 *(["-fps_mode", "passthrough"] if vfr else []),
                 "-c:v", "libx264", "-preset", Q.slow_preset(quality), "-crf", "18",
                 "-pix_fmt", "yuv420p", str(vid_slow)], check=True)
            if job is not None:
                job.result()
        if not audio:
            vid_slow.replace(out)
            return out
        say("Uniendo audio y vídeo…")
        part = tmp / "out.mp4"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(vid_slow), "-i", str(wav_out),
             "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-shortest",
             str(part)], check=True)
        part.replace(out)
    say("Listo")
    return out


def clear_cache(cache_dir: Optional[Path] = None) -> int:
    cache = Path(cache_dir) if cache_dir else DEFAULT_CACHE
    n = 0
    if cache.exists():
        for f in cache.glob("*.mp4"):
            f.unlink()
            n += 1
    return n
