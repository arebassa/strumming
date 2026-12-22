"""Clic: el metrónomo sonoro (ver CONTEXT.md).

Cada hueco del compás (pulsos por compás × subdivisiones por pulso) tiene su propio sonido y su propio volumen; un
«acento» es solo un hueco con otro sonido. Este módulo es puro (sin interfaz): ajustes, sonidos sintetizados, los
disparos de una canción y la pista de audio que se mezcla al exportar.
"""
from __future__ import annotations

import wave
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

import numpy as np

SR = 44100
SILENCE = "silencio"
SOUNDS = ["clic", "madera", "cencerro", "pitido", SILENCE]
SOUND_LABELS = {"clic": "Clic", "madera": "Madera", "cencerro": "Cencerro", "pitido": "Pitido", SILENCE: "Silencio"}
BEAT_VOLUME, SUB_VOLUME = 80, 45            # valores por defecto de un pulso y de una subdivisión (%)


def _env(n: int, tau: float, attack: float = 0.0015, sr: int = SR) -> np.ndarray:
    t = np.arange(n) / sr
    e = np.exp(-t / tau)
    a = int(attack * sr)
    if a:
        e[:a] *= np.linspace(0, 1, a)
    return e


def synth(name: str, sr: int = SR) -> np.ndarray:
    """Muestras (float, pico 0,9) del sonido `name` a `sr` muestras por segundo (por defecto, la del clic de siempre).
    «Silencio» devuelve un vector vacío. El modo «Pulso» lo pide a la frecuencia de la tarjeta de audio, sin remuestrear."""
    if name == SILENCE or name not in SOUNDS:
        return np.zeros(0, dtype=np.float32)
    if name == "clic":                                  # el clic de siempre: seno de 1500 Hz muy corto
        n = int(0.03 * sr); t = np.arange(n) / sr
        x = np.sin(2 * np.pi * 1500 * t) * np.exp(-t / 0.006)
    elif name == "madera":                              # golpe seco de bloque de madera
        n = int(0.07 * sr); t = np.arange(n) / sr
        x = (np.sin(2 * np.pi * 880 * t) + 0.5 * np.sin(2 * np.pi * 1760 * t) + 0.25 * np.sin(2 * np.pi * 2640 * t)) * _env(n, 0.012, 0.0005, sr)
    elif name == "cencerro":                            # metálico y agudo: dos tonos no armónicos
        n = int(0.22 * sr); t = np.arange(n) / sr
        x = (np.sign(np.sin(2 * np.pi * 587 * t)) * 0.5 + np.sign(np.sin(2 * np.pi * 845 * t)) * 0.5) * _env(n, 0.05, 0.0005, sr)
    else:                                               # pitido: tono limpio con ataque y final suaves
        n = int(0.09 * sr); t = np.arange(n) / sr
        x = np.sin(2 * np.pi * 1000 * t)
        a = int(0.006 * sr); x[:a] *= np.linspace(0, 1, a); x[-a:] *= np.linspace(1, 0, a)
    return (x / max(float(np.max(np.abs(x))), 1e-9) * 0.9).astype(np.float32)


def write_wav(path: str | Path, samples: np.ndarray, sr: int = SR) -> Path:
    path = Path(path)
    pcm = (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return path


@dataclass
class Cell:
    sound: str = "clic"
    volume: int = BEAT_VOLUME                           # 0–100 %

    def to_dict(self):
        return {"sound": self.sound, "volume": self.volume}

    @staticmethod
    def from_dict(d) -> "Cell":
        s = d.get("sound", "clic")
        try:
            v = int(round(float(d.get("volume", BEAT_VOLUME))))
        except (TypeError, ValueError):
            v = BEAT_VOLUME
        return Cell(s if s in SOUNDS else "clic", min(100, max(0, v)))


def default_cell(sub: int) -> Cell:
    """Un pulso suena con «Clic»; una subdivisión queda en silencio (con su volumen listo para cuando se active)."""
    return Cell("clic", BEAT_VOLUME) if sub == 0 else Cell(SILENCE, SUB_VOLUME)


@dataclass
class ClickSettings:
    beats: int
    subs: int
    cells: list[Cell] = field(default_factory=list)      # beats × subs celdas, en orden de compás

    @staticmethod
    def default(beats: int = 4, subs: int = 2) -> "ClickSettings":
        beats, subs = max(1, int(beats)), max(1, int(subs))
        return ClickSettings(beats, subs, [default_cell(i % subs) for i in range(beats * subs)])

    @property
    def per_bar(self) -> int:
        return self.beats * self.subs

    def at(self, beat: int, sub: int) -> Cell:
        """Hueco del pulso `beat` (desde 0) y la subdivisión `sub` (desde 0)."""
        return self.cells[beat * self.subs + sub]

    def cell(self, k: int) -> Cell:
        """Hueco de la posición absoluta `k` de la cuadrícula (se repite en cada compás)."""
        return self.cells[k % self.per_bar]

    def copy(self) -> "ClickSettings":
        return ClickSettings(self.beats, self.subs, [Cell(c.sound, c.volume) for c in self.cells])

    def fitted(self, beats: int, subs: int) -> "ClickSettings":
        """Adapta los ajustes a otra cuadrícula conservando lo que sigue existiendo.

        Los pulsos se conservan por número. Las subdivisiones, por lugar musical dentro del pulso: al pasar de corcheas a
        semicorcheas la «y» sigue siendo la «y» (lugar 2 de 4), y al revés se conservan las que caen en la nueva cuadrícula.
        Lo que es nuevo toma el valor por defecto."""
        beats, subs = max(1, int(beats)), max(1, int(subs))
        if (beats, subs) == (self.beats, self.subs) and len(self.cells) == self.per_bar:
            return self.copy()
        out = ClickSettings.default(beats, subs)
        for b in range(min(beats, self.beats)):
            for s in range(subs):
                num = s * self.subs
                if num % subs:                           # ese lugar del pulso no existía en los ajustes anteriores
                    continue
                old_s = num // subs
                if old_s < self.subs and b * self.subs + old_s < len(self.cells):
                    c = self.at(b, old_s)
                    out.cells[b * subs + s] = Cell(c.sound, c.volume)
        return out

    def to_dict(self):
        return {"beats": self.beats, "subs": self.subs, "cells": [c.to_dict() for c in self.cells]}

    @staticmethod
    def from_dict(d) -> Optional["ClickSettings"]:
        try:
            beats, subs = max(1, int(d["beats"])), max(1, int(d["subs"]))
            cells = [Cell.from_dict(c) for c in d["cells"]]
        except (KeyError, TypeError, ValueError, AttributeError):
            return None
        s = ClickSettings(beats, subs, cells)
        if len(cells) != beats * subs:                   # fichero dañado o editado a mano: se completa con los valores por defecto
            base = ClickSettings.default(beats, subs)
            s.cells = (cells + base.cells[len(cells):])[: beats * subs]
        return s

    def __eq__(self, other):
        return isinstance(other, ClickSettings) and self.to_dict() == other.to_dict()


def effective(song: Optional[ClickSettings], global_: Optional[ClickSettings], beats: int, subs: int) -> ClickSettings:
    """Ajustes que suenan: los de la canción; si no tiene, la preferencia global; si tampoco, los de fábrica. Siempre
    adaptados a la cuadrícula de la canción."""
    base = song or global_ or ClickSettings.default(beats, subs)
    return base.fitted(beats, subs)


def settings_for(beats: int, subs: int, own: Optional[ClickSettings], default: Optional[ClickSettings]) -> ClickSettings:
    """Los ajustes que suenan en una canción con esa cuadrícula: los suyos o, si no tiene, la preferencia global."""
    base = own or default
    if base is not None and (base.beats, base.subs) == (beats, subs) and len(base.cells) == base.per_bar:
        return base
    return effective(own, default, beats, subs)


def click_events(ktimes, kmin: int, settings: ClickSettings, *, anchored: bool = False, song_start: float = 0.0,
                 t0: float = 0.0, t1: float = float("inf")) -> list[tuple[float, str, int]]:
    """Disparos (instante del vídeo original, sonido, volumen) de los huecos que suenan.

    `ktimes[j]` es el instante de la posición `kmin + j` (`slot_timeline`). No suena nada antes del inicio de la canción
    ni, con la cuadrícula anclada, antes de su primer pulso; solo se devuelven los de [t0, t1)."""
    out = []
    n = len(ktimes)
    for j in range(max(n - 1, 0)):                      # la última posición no tiene final conocido: no se usa (como al reproducir)
        k = kmin + j
        if anchored and k < 0:
            continue
        t = float(ktimes[j])
        if t < song_start - 1e-6 or t < t0 - 1e-9 or t >= t1:
            continue
        c = settings.cell(k)
        if c.sound != SILENCE and c.volume > 0:
            out.append((t, c.sound, c.volume))
    return out


def click_track(events: Iterable[tuple[float, str, int]], *, speed: float, t0: float, span: float, sr: int = SR) -> np.ndarray:
    """Audio mono (float, -1..1) del clic para un tramo exportado de `span` s del original que empieza en `t0`.

    Sigue a la imagen: el instante `t` del original cae en (t - t0) / speed del vídeo exportado."""
    n = int(np.ceil(span / speed * sr)) + 1
    out = np.zeros(n, dtype=np.float32)
    cache = {name: synth(name) for name in SOUNDS}
    for t, sound, vol in events:
        x = cache.get(sound)
        if x is None or not len(x):
            continue
        i = int(round((t - t0) / speed * sr))
        if i < 0 or i >= n:
            continue
        seg = x[: n - i]
        out[i:i + len(seg)] += seg * (vol / 100.0)
    return np.clip(out, -1.0, 1.0)
