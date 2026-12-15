"""Motores intercambiables: las piezas que se pueden sustituir por otra librería sin tocar el resto de la aplicación.

Hoy hay dos, porque son las que de verdad pueden cambiar:
  · «stretch»: estirar el audio sin cambiar el tono (Rubber Band, ffmpeg…).
  · «tempo»: calcular la cuadrícula (tempo, compás y primer pulso) a partir de los rasgueos y el audio.

Para añadir uno nuevo: escribir una función y registrarla con `register(...)`. La elección (ajustes de la app o `--stretch` /
`--tempo` en la línea de órdenes) se hace por nombre con `select(...)`; un nombre desconocido vuelve al motor por defecto.
No es una arquitectura por capas: el resto del código sigue llamando a las librerías directamente."""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Callable, NamedTuple, Optional

import numpy as np

STRETCH, TEMPO = "stretch", "tempo"
DEFAULTS = {STRETCH: "rubberband", TEMPO: "strokes"}


class Engine(NamedTuple):
    name: str
    label: str
    run: Callable
    tip: str = ""


_REGISTRY: dict[str, dict[str, Engine]] = {STRETCH: {}, TEMPO: {}}
_SELECTED: dict[str, str] = dict(DEFAULTS)


def register(kind: str, name: str, label: str, run: Callable, tip: str = "") -> None:
    _REGISTRY[kind][name] = Engine(name, label, run, tip)


def choices(kind: str) -> list[Engine]:
    return list(_REGISTRY[kind].values())


def selected(kind: str) -> str:
    return _SELECTED[kind]


def select(kind: str, name: Optional[str]) -> str:
    """Elige el motor `name` (o el de por defecto si no existe). Devuelve el nombre elegido."""
    _SELECTED[kind] = name if name in _REGISTRY[kind] else DEFAULTS[kind]
    return _SELECTED[kind]


def current(kind: str) -> Engine:
    return _REGISTRY[kind][_SELECTED[kind]]


# ---------------------------------------------------------------- estirar el audio: run(wav_in, wav_out, speed)

def _rubberband(wav_in: Path, wav_out: Path, speed: float) -> None:
    subprocess.run(["rubberband", "-3", "-c", "5", "-T", f"{speed}", str(wav_in), str(wav_out)], check=True, capture_output=True)


def atempo_chain(speed: float) -> str:
    """Filtro `atempo` de ffmpeg: cada etapa solo admite factores entre 0,5 y 2, así que se encadenan."""
    parts, s = [], float(speed)
    while s < 0.5:
        parts.append(0.5); s /= 0.5
    while s > 2.0:
        parts.append(2.0); s /= 2.0
    parts.append(s)
    return ",".join(f"atempo={p:.6f}" for p in parts)


def _ffmpeg_atempo(wav_in: Path, wav_out: Path, speed: float) -> None:
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(wav_in), "-filter:a", atempo_chain(speed),
                    "-acodec", "pcm_s24le", str(wav_out)], check=True, capture_output=True)


def stretch_audio(wav_in: Path, wav_out: Path, speed: float) -> None:
    """Estira `wav_in` a `speed` (0,5 = mitad de velocidad) sin cambiar el tono, con el motor elegido."""
    current(STRETCH).run(Path(wav_in), Path(wav_out), speed)


register(STRETCH, "rubberband", "Rubber Band (alta calidad)", _rubberband,
         "Estirado de audio de la máxima calidad; requiere «rubberband» (brew install rubberband).")
register(STRETCH, "ffmpeg-atempo", "ffmpeg atempo (más simple)", _ffmpeg_atempo,
         "Más rápido y sin instalar nada más, pero con peor calidad en los transitorios (rasgueos).")


# ---------------------------------------------------------------- tempo: run(strums, video=None, y=None) -> Grid | None

def _from_strokes(strums, video=None, y=None):
    from .domain.grid import estimate_grid
    return estimate_grid(strums)


def _from_librosa(strums, video=None, y=None):
    """Tempo con `librosa.beat.beat_track` sobre el audio; compás 4/4 y corcheas. Sin audio, usa el método de los rasgueos."""
    from . import audio
    if y is None and video is not None:
        y = audio.load_audio(video)
    if y is None:
        return _from_strokes(strums)
    import librosa
    from .domain.models import Grid
    tempo, beats = librosa.beat.beat_track(y=y, sr=audio.SR, hop_length=audio.HOP, units="time")
    bpm = float(np.atleast_1d(tempo)[0])
    if bpm <= 0 or len(beats) == 0:
        return _from_strokes(strums)
    while bpm > 160:                       # misma ventana que el método de los rasgueos: el usuario ajusta la octava si hace falta
        bpm /= 2
    while bpm < 60:
        bpm *= 2
    return Grid(bpm=round(bpm, 2), beats_per_bar=4, first_beat=float(beats[0]), subdivisions=2)


def estimate_grid(strums, video=None, y=None):
    """Cuadrícula estimada con el método de tempo elegido (`strums`: rasgueos; `video`/`y`: audio, si el método lo usa)."""
    return current(TEMPO).run(strums, video, y)


register(TEMPO, "strokes", "Rasgueos detectados (por defecto)", _from_strokes,
         "Ajusta una rejilla periódica a los instantes de los rasgueos; sigue lo que tocas, no un pulso teórico.")
register(TEMPO, "librosa", "librosa (beat_track sobre el audio)", _from_librosa,
         "Tempo del audio con librosa; compás 4/4 y corcheas. Útil para comparar con el método de los rasgueos.")
