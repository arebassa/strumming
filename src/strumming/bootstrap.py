"""Raíz de composición: el único sitio que conoce a la vez los casos de uso y los adaptadores concretos.

Aquí se decide qué librería cumple cada puerto. Los adaptadores intercambiables (estirado del audio, método de tempo) se
registran por nombre y se eligen desde los ajustes de la app o la línea de órdenes con `select(...)`; un nombre desconocido
vuelve al de por defecto. Para añadir otro: escribir el adaptador en `adapters/` y añadirlo a `STRETCHERS` / `TEMPOS`."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .adapters.demucs_stems import DemucsStems
from .adapters.ffmpeg import FFmpeg
from .adapters.ffmpeg_atempo import FFmpegAtempo
from .adapters.json_store import JsonSongRepository
from .adapters.macos_desktop import MacDesktop
from .adapters.librosa_audio import LibrosaAudio, LibrosaTempo
from .adapters.opencv_hand import OpenCVHand, OpenCVVideo
from .adapters.rubberband import RubberBand
from .adapters import rubberband_live
from .adapters.stem_files import SoundFileAudio
from .adapters.strokes_tempo import StrokesTempo
from .application.analyze_song import AnalyzeSong
from .application.export_practice import ExportPractice
from .application.export_video import ExportVideo
from .application.live_player import LivePlayer
from .application.separate_stems import SeparateStems
from .domain import click as clickmod
from .application.slow_video import SlowVideo
from .application.song_service import SongService

STRETCH, TEMPO = "stretch", "tempo"
DEFAULTS = {STRETCH: "rubberband", TEMPO: "strokes"}


def _tempos() -> dict:
    strokes = StrokesTempo()
    return {strokes.name: strokes, "librosa": LibrosaTempo(fallback=strokes)}


REGISTRY = {
    STRETCH: {e.name: e for e in (RubberBand(), FFmpegAtempo())},
    TEMPO: _tempos(),
}
_selected = dict(DEFAULTS)
_cached: Optional["Services"] = None


def choices(kind: str) -> list:
    """Adaptadores disponibles de ese tipo (cada uno con `name`, `label` y `tip`)."""
    return list(REGISTRY[kind].values())


def selected(kind: str) -> str:
    return _selected[kind]


def select(kind: str, name: Optional[str]) -> str:
    """Elige el adaptador `name` (o el de por defecto si no existe). Devuelve el nombre elegido."""
    global _cached
    _selected[kind] = name if name in REGISTRY[kind] else DEFAULTS[kind]
    _cached = None
    return _selected[kind]


class LiveFactory:
    """Crea el motor de la Práctica (estirado en vivo con Rubber Band) para unos stems ya cargados."""

    @staticmethod
    def available() -> bool:
        return rubberband_live.available()

    @staticmethod
    def create(tracks: dict, sample_rate: int = clickmod.SR) -> LivePlayer:
        return LivePlayer(rubberband_live.RubberBandStream(sample_rate, 2), tracks, sample_rate, click_wave=clickmod.synth)


@dataclass
class Services:
    probe: FFmpeg
    inspector: OpenCVVideo
    audio: LibrosaAudio
    hand: OpenCVHand
    repository: JsonSongRepository
    stretcher: object
    tempo: object
    analyze: AnalyzeSong
    slow_video: SlowVideo
    export_video: ExportVideo
    export_practice: ExportPractice
    songs: SongService
    desktop: MacDesktop
    stems: SeparateStems
    stem_installer: DemucsStems
    audio_files: SoundFileAudio
    live: LiveFactory


def build(stretch: Optional[str] = None, tempo: Optional[str] = None) -> Services:
    """Conecta los casos de uso con los adaptadores (por defecto, los elegidos con `select`)."""
    stretcher = REGISTRY[STRETCH][stretch or _selected[STRETCH]]
    tempo_est = REGISTRY[TEMPO][tempo or _selected[TEMPO]]
    ff, audio, hand, video = FFmpeg(), LibrosaAudio(), OpenCVHand(), OpenCVVideo()
    repository = JsonSongRepository()
    demucs, files = DemucsStems(), SoundFileAudio()
    export = ExportVideo(ff, ff, stretcher, ff, files)
    return Services(
        probe=ff, inspector=video, audio=audio, hand=hand, repository=repository, stretcher=stretcher, tempo=tempo_est,
        analyze=AnalyzeSong(ff, video, audio, hand, tempo_est),
        slow_video=SlowVideo(ff, ff, stretcher, DEFAULTS[STRETCH]),
        export_video=export, export_practice=ExportPractice(ff, export, ff, files),
        songs=SongService(repository, tempo_est), desktop=MacDesktop(),
        stems=SeparateStems(ff, demucs, demucs), stem_installer=demucs, audio_files=files, live=LiveFactory(),
    )


def services() -> Services:
    """Los servicios con la configuración actual (se reconstruyen cuando cambia una elección)."""
    global _cached
    if _cached is None:
        _cached = build()
    return _cached
