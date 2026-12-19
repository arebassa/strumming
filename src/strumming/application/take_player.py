"""Lo que suena al revisar una toma: su guitarra grabada con el clic regenerado encima, desde donde se quiera.

Es un motor «de tirón»: quien tiene la salida de sonido le pide bloques con `render`. No sabe de pantallas ni de librerías de audio."""
from __future__ import annotations

from typing import Optional

import numpy as np

from ..domain.click import ClickSettings
from ..domain.metronome import ClickVoices, render_click
from ..domain.take import Take
from .ports import AudioReader


class TakePlayer:
    def __init__(self, take: Take, reader: Optional[AudioReader]):
        self.take, self.reader = take, reader
        self.sr = int(reader.sample_rate) if reader is not None else take.sr
        self.line = take.line()
        m = take.meter
        self.settings = (take.click or ClickSettings.default(m.beats, m.subs)).fitted(m.beats, m.subs)
        self.voices = ClickVoices(self.sr)
        self.guitar, self.click = True, True            # qué se oye (las casillas Guitarra y Clic)
        self.playing = False
        self.pos = 0                                    # muestras desde el principio de la línea (cuenta atrás incluida)
        self.shift = int(round(take.round_trip * self.sr))                      # la guitarra llegó a la entrada tanto después de que saliera el clic
        self.end = int(round((take.duration + self.line.lead) * self.sr))

    # ------------------------------------------------------------------ dónde está
    @property
    def seconds(self) -> float:
        """Segundo de la toma por el que va (0 = el primer pulso; negativo durante la cuenta atrás)."""
        return self.pos / self.sr - self.line.lead

    def seek(self, seconds: float) -> None:
        """Se coloca en el segundo `seconds` de la toma (sin pasarse del principio ni del final)."""
        self.pos = max(0, min(self.end, int(round((seconds + self.line.lead) * self.sr))))

    @property
    def finished(self) -> bool:
        return self.pos >= self.end

    # ------------------------------------------------------------------ salida
    def render(self, frames: int) -> np.ndarray:
        """Siguiente bloque de salida (frames×2, float32): silencio si está parado; al llegar al final se para solo."""
        out = np.zeros((frames, 2), np.float32)
        if not self.playing:
            return out
        n = min(frames, self.end - self.pos)
        if n <= 0:
            self.playing = False
            return out
        mix = np.zeros(n, np.float32)
        if self.guitar and self.reader is not None:
            start = self.pos + self.shift                   # al revés que en la toma: la guitarra se adelanta lo que tardó en llegar
            if start >= 0:
                mix += self.reader.read(start, n)
            elif start + n > 0:
                mix[-start:] += self.reader.read(0, n + start)
        if self.click:
            mix += render_click(self.line, self.settings, self.voices, self.pos, n)
        out[:n, 0] = out[:n, 1] = np.clip(mix, -1.0, 1.0)
        self.pos += n
        if self.pos >= self.end:
            self.playing = False
        return out
