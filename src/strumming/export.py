"""Exportar el vídeo con la capa (metrónomo y acordes) dibujada, para practicar sin el ordenador.

La capa la dibuja quien llama (la interfaz, con el mismo código que usa en pantalla) fotograma a
fotograma; aquí solo se mezcla con el vídeo en una pasada de ffmpeg. El audio, si hay que ralentizar,
se estira con Rubber Band (tono conservado) igual que en el modo calidad.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from .click import click_track, write_wav
from . import quality as Q
from .slowdown import slow_audio


class Cancelled(Exception):
    pass


@dataclass
class VideoInfo:
    width: int            # tamaño con el que se ve (ya girado)
    height: int
    fps: float
    duration: float
    has_audio: bool
    trc: str = ""         # función de transferencia (arib-std-b67 = HLG, smpte2084 = PQ)
    primaries: str = ""
    space: str = ""


def probe_info(video: str | Path) -> VideoInfo:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)],
                         capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    v = next(s for s in d["streams"] if s.get("codec_type") == "video")
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(round(float(sd["rotation"])))
    rot = int(v.get("tags", {}).get("rotate", rot) or rot)
    w, h = int(v["width"]), int(v["height"])
    if abs(rot) % 180 == 90:
        w, h = h, w
    num, den = v["r_frame_rate"].split("/")
    dur = float(v.get("duration") or d.get("format", {}).get("duration") or 0.0)
    return VideoInfo(w, h, float(num) / float(den), dur,
                     any(s.get("codec_type") == "audio" for s in d["streams"]),
                     v.get("color_transfer", "") or "", v.get("color_primaries", "") or "", v.get("color_space", "") or "")


def target_size(info: VideoInfo, max_height: Optional[int]) -> tuple[int, int]:
    """Tamaño de salida (pares), sin ampliar nunca."""
    w, h = info.width, info.height
    if max_height and h > max_height:
        w, h = round(w * max_height / h), max_height
    return w - w % 2, h - h % 2


def overlay_gain(info: VideoInfo) -> float:
    """En vídeos HDR el blanco a todo brillo deslumbra: la capa se dibuja a ~«blanco de referencia»."""
    return {"arib-std-b67": 0.75, "smpte2084": 0.58}.get(info.trc, 1.0)


def parse_time(text: str) -> Optional[float]:
    """«18,8», «18.8», «0:18,8», «1:05» o «1:02:03» → segundos; None si no se entiende."""
    t = (text or "").strip().replace(",", ".")
    if not t:
        return None
    try:
        parts = [float(x) for x in t.split(":")]
    except ValueError:
        return None
    if len(parts) > 3 or any(x < 0 or x != x for x in parts):
        return None
    if any(x >= 60 for x in parts[1:]):
        return None
    secs = 0.0
    for x in parts:
        secs = secs * 60 + x
    return secs


def format_time(t: float) -> str:
    """Segundos → «m:ss,d» (como se ve en la línea de tiempo, con coma decimal)."""
    m, s = divmod(max(t, 0.0), 60.0)
    return f"{int(m)}:{s:04.1f}".replace(".", ",")


def bar_range_span(spans: dict, first: int, last: int) -> Optional[tuple[float, float]]:
    """(inicio, fin) en segundos de los compases `first`..`last` (numerados desde 1, ambos incluidos).

    `spans` es la tabla de compases con rasgueos (clave = número de compás − 1). Si el primero o el último no tienen
    rasgueos se usa el compás más cercano dentro del rango pedido. None si no hay ninguno."""
    if last < first:
        first, last = last, first
    inside = [b for b in sorted(spans) if first - 1 <= b <= last - 1]
    if not inside:
        return None
    return max(0.0, spans[inside[0]][0]), spans[inside[-1]][1]


def frame_times(info: VideoInfo, speed: float, start: float = 0.0, end: Optional[float] = None) -> list[float]:
    """Instante (en el vídeo ORIGINAL) de cada fotograma de salida; misma cuenta que usa `export_video`."""
    end = info.duration if end is None else min(end, info.duration)
    n = max(1, round(max(end - start, 0.0) / speed * info.fps))
    return [start + i / info.fps * speed for i in range(n)]


def export_video(video: str | Path, out: str | Path, *, speed: float = 1.0, start: float = 0.0,
                 end: Optional[float] = None, max_height: Optional[int] = None,
                 render: Optional[Callable[[int, float], Optional[bytes]]] = None,
                 progress: Optional[Callable[[float, str], None]] = None,
                 cancel: Optional[threading.Event] = None,
                 click: Optional[list] = None, quality: str = Q.DEFAULT) -> Path:
    """Escribe en `out` un .mp4 (H.264 + AAC) con la capa mezclada.

    `render(i, t)` devuelve los píxeles BGRA (sin premultiplicar) de la capa del fotograma de salida `i`, cuyo
    instante en el vídeo ORIGINAL es `t`; None = fotograma transparente. `start`/`end` recortan un tramo
    (segundos del original). `click` = disparos del clic [(instante del original, sonido, volumen %)] que se mezclan en
    el audio siguiendo a la imagen (ver `click.click_track`). Se escribe en un archivo temporal y solo se renombra si todo salió bien."""
    video, out = Path(video), Path(out)
    if not (0.1 <= speed <= 4.0):
        raise ValueError("speed debe estar entre 0.1 y 4.0")
    say = progress or (lambda f, m: None)
    info = probe_info(video)
    end = info.duration if end is None else min(end, info.duration)
    span = max(end - start, 0.0)
    if span <= 0.05:
        raise ValueError("El tramo a exportar está vacío.")
    W, H = target_size(info, max_height)
    fps = info.fps
    n_frames = len(frame_times(info, speed, start, end))
    gain = overlay_gain(info)
    matrix = "bt2020nc" if "2020" in (info.space or info.primaries) else "bt709"
    tags = []
    for flag, val in (("-color_primaries", info.primaries), ("-color_trc", info.trc), ("-colorspace", info.space)):
        if val and val != "unknown":
            tags += [flag, val]
    part = out.with_name(out.stem + ".part" + out.suffix)
    out.parent.mkdir(parents=True, exist_ok=True)
    blank = bytes(W * H * 4)

    with tempfile.TemporaryDirectory() as tmpd:
        tmp = Path(tmpd)
        audio_in: list[str] = []
        a_codec = ["-an"]
        click_wav = None
        if click:
            click_wav = write_wav(tmp / "click.wav", click_track(click, speed=speed, t0=start, span=span))
        if info.has_audio:
            if abs(speed - 1.0) > 1e-6:
                say(0.0, "Estirando el audio con Rubber Band (tono conservado)…")
                wav = slow_audio(video, speed, tmp, start=start, span=span)
                audio_in = ["-i", str(wav)]
                a_map = ["-map", "2:a"]
                a_codec = ["-c:a", "aac", "-b:a", "256k"]
            else:
                audio_in = ["-ss", f"{start}", "-t", f"{span}", "-i", str(video)]
                a_map = ["-map", "2:a:0"]
                a_codec = ["-c:a", "aac", "-b:a", "256k"]
        else:
            a_map = []
        extra_filters = ""
        if click_wav is not None:
            n_in = 2 + (1 if audio_in else 0)                   # entradas: vídeo, capa y (si hay) el audio original
            audio_in = audio_in + ["-i", str(click_wav)]
            if info.has_audio:
                extra_filters = (f";[2:a]aformat=channel_layouts=stereo[a0];[{n_in}:a]aformat=channel_layouts=stereo[a1];"
                                 f"[a0][a1]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.97[aout]")
                a_map = ["-map", "[aout]"]
            else:
                a_map = ["-map", f"{n_in}:a:0"]
            a_codec = ["-c:a", "aac", "-b:a", "256k"]
        vf = (f"[0:v:0]setpts=PTS/{speed},fps={fps},scale={W}:{H}:flags=lanczos,format=yuv420p[v];"
              f"[1:v]colorchannelmixer=rr={gain}:gg={gain}:bb={gain},"
              f"scale=out_color_matrix={matrix}:out_range=tv,format=yuva420p[o];"
              f"[v][o]overlay=0:0:format=yuv420:shortest=1[out]{extra_filters}")
        cmd = ["ffmpeg", "-y", "-v", "error",
               "-ss", f"{start}", "-t", f"{span}", "-i", str(video),
               "-f", "rawvideo", "-pix_fmt", "bgra", "-video_size", f"{W}x{H}", "-framerate", f"{fps}", "-i", "pipe:0",
               *audio_in, "-filter_complex", vf, "-map", "[out]", *a_map,
               "-c:v", "libx264", "-preset", Q.export_preset(quality), "-crf", "18", "-pix_fmt", "yuv420p", *tags,
               *a_codec, "-movflags", "+faststart", "-shortest", str(part)]
        log = open(tmp / "ffmpeg.log", "w")
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=log)
        say(0.0, "Dibujando la capa y codificando…")
        try:
            for i in range(n_frames):
                if cancel is not None and cancel.is_set():
                    raise Cancelled()
                t = start + i / fps * speed
                frame = render(i, t) if render else None
                try:
                    proc.stdin.write(frame if frame is not None else blank)
                except (BrokenPipeError, OSError):
                    break
                if i % 15 == 0:
                    say(i / n_frames * 0.97, f"Fotograma {i} de {n_frames}")
            try:
                proc.stdin.close()
            except OSError:
                pass
            rc = proc.wait()
        except BaseException:
            proc.kill(); proc.wait()
            part.unlink(missing_ok=True)
            raise
        finally:
            log.close()
        if rc != 0:
            err = (tmp / "ffmpeg.log").read_text(errors="replace")[-800:]
            part.unlink(missing_ok=True)
            raise RuntimeError("ffmpeg no pudo exportar el vídeo:\n" + err)
    part.replace(out)
    say(1.0, "Listo")
    return out
