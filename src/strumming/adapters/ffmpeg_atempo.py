"""Adaptador `AudioStretcher` con el filtro `atempo` de ffmpeg: sin instalar nada más, pero de menor calidad."""
from __future__ import annotations

import subprocess
from pathlib import Path


def atempo_chain(speed: float) -> str:
    """Filtro `atempo` de ffmpeg: cada etapa solo admite factores entre 0,5 y 2, así que se encadenan."""
    parts, s = [], float(speed)
    while s < 0.5:
        parts.append(0.5); s /= 0.5
    while s > 2.0:
        parts.append(2.0); s /= 2.0
    parts.append(s)
    return ",".join(f"atempo={p:.6f}" for p in parts)


class FFmpegAtempo:
    name = "ffmpeg-atempo"
    label = "ffmpeg atempo (más simple)"
    tip = "Más rápido y sin instalar nada más, pero con peor calidad en los transitorios (rasgueos)."

    def stretch(self, wav_in: Path, wav_out: Path, speed: float) -> None:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(wav_in), "-filter:a", atempo_chain(speed),
                        "-acodec", "pcm_s24le", str(wav_out)], check=True, capture_output=True)
