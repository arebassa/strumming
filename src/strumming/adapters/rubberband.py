"""Adaptador `AudioStretcher` con Rubber Band (la herramienta `rubberband`): la máxima calidad, requiere Homebrew."""
from __future__ import annotations

import subprocess
from pathlib import Path


class RubberBand:
    name = "rubberband"
    label = "Rubber Band (alta calidad)"
    tip = "Estirado de audio de la máxima calidad; requiere «rubberband» (brew install rubberband)."

    def stretch(self, wav_in: Path, wav_out: Path, speed: float) -> None:
        subprocess.run(["rubberband", "-3", "-c", "5", "-T", f"{speed}", str(wav_in), str(wav_out)], check=True, capture_output=True)
