"""Adaptador con ffmpeg/ffprobe: sondeo del vídeo (`VideoProbe`), operaciones de medios (`MediaTool`) y exportación con la capa
dibujada (`VideoComposer`). Es el único sitio que construye órdenes de ffmpeg."""
from __future__ import annotations

import json
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Callable, Optional

from ..application.errors import Cancelled
from ..application.ports import ExportJob
from ..domain import quality as Q
from ..domain.timecodes import VideoInfo, overlay_gain


class FFmpeg:
    # ------------------------------------------------------------------ VideoProbe
    def info(self, video: str | Path) -> VideoInfo:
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

    # ------------------------------------------------------------------ MediaTool
    def extract_audio(self, video: Path, wav: Path, *, start: float = 0.0, span: Optional[float] = None,
                      first_stream: bool = False) -> None:
        """WAV de 24 bits del audio del vídeo (opcionalmente de un tramo). `first_stream`: solo el primer flujo de audio."""
        cut = (["-ss", f"{start}"] if start else []) + (["-t", f"{span}"] if span else [])
        subprocess.run(["ffmpeg", "-y", "-v", "error", *cut, "-i", str(video), "-vn",
                        *(["-map", "0:a:0"] if first_stream else []), "-acodec", "pcm_s24le", str(wav)], check=True)

    def encode_slow_video(self, video: Path, out: Path, *, speed: float, fps: float, preset: str, variable_rate: bool,
                          duration: float = 0.0, on_fraction: Optional[Callable[[float], None]] = None,
                          cancel: Optional[threading.Event] = None) -> None:
        """Vídeo sin audio a `speed`. A fps constante repite fotogramas; con `variable_rate` cada uno dura lo que toca.
        El avance sale del progreso de ffmpeg (`duration` = lo que durará el resultado); si se cancela se mata ffmpeg y no queda el fichero."""
        vf = f"setpts=PTS/{speed}" + ("" if variable_rate else f",fps={fps}")
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(video), "-an", "-vf", vf,
               *(["-fps_mode", "passthrough"] if variable_rate else []),
               "-c:v", "libx264", "-preset", preset, "-crf", "18",
               "-pix_fmt", "yuv420p", "-progress", "pipe:1", "-nostats", str(out)]
        with tempfile.TemporaryFile(mode="w+") as log:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=log, text=True)
            try:
                for line in proc.stdout:
                    if cancel is not None and cancel.is_set():
                        raise Cancelled()
                    if on_fraction is not None and duration > 0 and line.startswith("out_time_us="):
                        try:
                            on_fraction(min(int(line.split("=")[1]) / 1e6 / duration, 0.99))
                        except ValueError:
                            pass
                rc = proc.wait()
            except BaseException:
                proc.kill(); proc.wait()
                out.unlink(missing_ok=True)
                raise
            if rc != 0:
                log.seek(0)
                err = log.read()[-800:]
                out.unlink(missing_ok=True)
                raise RuntimeError("No se pudo ralentizar el vídeo:\n" + err)

    def mux(self, video: Path, wav: Path, out: Path) -> None:
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(video), "-i", str(wav),
             "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-shortest", str(out)], check=True)

    def concat_av(self, videos: list[Path], wav: Path, out: Path) -> None:
        lst = Path(out).with_suffix(".concat.txt")
        lst.write_text("".join("file '" + str(Path(v).resolve()).replace("'", "'\\''") + "'\n" for v in videos))
        try:
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(wav),
                            "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
                            "-movflags", "+faststart", "-shortest", str(out)], check=True)
        finally:
            lst.unlink(missing_ok=True)

    # ------------------------------------------------------------------ VideoTrimmer
    def trim(self, video: Path, part: Path, kept: list, info: VideoInfo, progress: Callable[[float, str], None],
             cancel: Optional[threading.Event]) -> None:
        """Recorta cada rango (imagen y audio) y los une en una sola pasada de codificación: corte exacto al fotograma y sincronía conservada."""
        n = len(kept)
        parts, labels = [], ""
        for i, (a, b) in enumerate(kept):
            parts.append(f"[0:v:0]trim=start={a:.6f}:end={b:.6f},setpts=PTS-STARTPTS[v{i}]")
            labels += f"[v{i}]"
            if info.has_audio:
                parts.append(f"[0:a:0]atrim=start={a:.6f}:end={b:.6f},asetpts=PTS-STARTPTS[a{i}]")
                labels += f"[a{i}]"
        parts.append(f"{labels}concat=n={n}:v=1:a={1 if info.has_audio else 0}[vc]" + ("[a]" if info.has_audio else ""))
        parts.append(f"[vc]fps={info.fps},format=yuv420p[v]")
        tags = []
        for flag, val in (("-color_primaries", info.primaries), ("-color_trc", info.trc), ("-colorspace", info.space)):
            if val and val != "unknown":
                tags += [flag, val]
        total = sum(b - a for a, b in kept)
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(video), "-filter_complex", ";".join(parts), "-map", "[v]",
               *(["-map", "[a]"] if info.has_audio else []),
               "-c:v", "libx264", "-preset", Q.export_preset(Q.DEFAULT), "-crf", "14", "-pix_fmt", "yuv420p", *tags,
               *(["-c:a", "aac", "-b:a", "256k"] if info.has_audio else []),
               "-movflags", "+faststart", "-progress", "pipe:1", "-nostats", str(part)]
        part.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryFile(mode="w+") as log:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=log, text=True)
            progress(0.0, "Generando el vídeo recortado…")
            try:
                for line in proc.stdout:
                    if cancel is not None and cancel.is_set():
                        raise Cancelled()
                    if line.startswith("out_time_us="):
                        try:
                            progress(min(int(line.split("=")[1]) / 1e6 / total, 0.99), "Generando el vídeo recortado…")
                        except ValueError:
                            pass
                rc = proc.wait()
            except BaseException:
                proc.kill(); proc.wait()
                part.unlink(missing_ok=True)
                raise
            if rc != 0:
                log.seek(0)
                err = log.read()[-800:]
                part.unlink(missing_ok=True)
                raise RuntimeError("No se pudo recortar el vídeo:\n" + err)

    # ------------------------------------------------------------------ VideoComposer
    def compose(self, job: ExportJob, render: Optional[Callable[[int, float], Optional[bytes]]],
                progress: Callable[[float, str], None], cancel: Optional[threading.Event]) -> None:
        info, speed, start, span = job.info, job.speed, job.start, job.span
        W, H, fps, n_frames = job.width, job.height, info.fps, job.n_frames
        gain = overlay_gain(info)
        matrix = "bt2020nc" if "2020" in (info.space or info.primaries) else "bt709"
        tags = []
        for flag, val in (("-color_primaries", info.primaries), ("-color_trc", info.trc), ("-colorspace", info.space)):
            if val and val != "unknown":
                tags += [flag, val]
        part, blank = job.part, bytes(W * H * 4)
        audio_in: list[str] = []
        a_codec = ["-an"]
        if job.no_audio:
            a_map = []
        elif info.has_audio:
            if job.stretched_wav is not None:
                audio_in = ["-i", str(job.stretched_wav)]
                a_map = ["-map", "2:a"]
            else:
                audio_in = ["-ss", f"{start}", "-t", f"{span}", "-i", str(job.video)]
                a_map = ["-map", "2:a:0"]
            a_codec = ["-c:a", "aac", "-b:a", "256k"]
        else:
            a_map = []
        extra_filters = ""
        if job.click_wav is not None:
            n_in = 2 + (1 if audio_in else 0)                   # entradas: vídeo, capa y (si hay) el audio original
            audio_in = audio_in + ["-i", str(job.click_wav)]
            if info.has_audio:
                extra_filters = (f";[2:a]aformat=channel_layouts=stereo[a0];[{n_in}:a]aformat=channel_layouts=stereo[a1];"
                                 f"[a0][a1]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.97[aout]")
                a_map = ["-map", "[aout]"]
            else:
                a_map = ["-map", f"{n_in}:a:0"]
            a_codec = ["-c:a", "aac", "-b:a", "256k"]
        crop = f"crop={job.crop[2]}:{job.crop[3]}:{job.crop[0]}:{job.crop[1]}," if job.crop else ""      # el zoom del vídeo: solo la zona
        vf = (f"[0:v:0]{crop}setpts=PTS/{speed},fps={fps},scale={W}:{H}:flags=lanczos,format=yuv420p[v];"
              f"[1:v]colorchannelmixer=rr={gain}:gg={gain}:bb={gain},"
              f"scale=out_color_matrix={matrix}:out_range=tv,format=yuva420p[o];"
              f"[v][o]overlay=0:0:format=yuv420:shortest=1[out]{extra_filters}")
        cmd = ["ffmpeg", "-y", "-v", "error",
               "-ss", f"{start}", "-t", f"{span}", "-i", str(job.video),
               "-f", "rawvideo", "-pix_fmt", "bgra", "-video_size", f"{W}x{H}", "-framerate", f"{fps}", "-i", "pipe:0",
               *audio_in, "-filter_complex", vf, "-map", "[out]", *a_map,
               "-c:v", "libx264", "-preset", Q.export_preset(job.quality), "-crf", "18", "-pix_fmt", "yuv420p", *tags,
               *a_codec, "-movflags", "+faststart", "-shortest", str(part)]
        log_path = Path(job.log_dir) / "ffmpeg.log"
        log = open(log_path, "w")
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=log)
        progress(0.0, "Dibujando la capa y codificando…")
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
                    progress(i / n_frames * 0.97, f"Fotograma {i} de {n_frames}")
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
            err = log_path.read_text(errors="replace")[-800:]
            part.unlink(missing_ok=True)
            raise RuntimeError("No se pudo exportar el vídeo:\n" + err)
