"""Raíz de composición: el único sitio que conoce a la vez los casos de uso y los adaptadores concretos.

Aquí se decide qué librería cumple cada puerto. Los adaptadores intercambiables (estirado del audio, método de tempo) se
registran por nombre y se eligen desde los ajustes de la app o la línea de órdenes con `select(...)`; un nombre desconocido
vuelve al de por defecto. Para añadir otro: escribir el adaptador en `adapters/` y añadirlo a `STRETCHERS` / `TEMPOS`."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .adapters.git_info import commit_id, is_dirty  # noqa: F401  (lo usan las entradas)
from .adapters.demucs_stems import DemucsStems
from .adapters.ffmpeg import FFmpeg
from .adapters.ffmpeg_atempo import FFmpegAtempo
from .adapters.json_store import JsonSongRepository
from .adapters.macos_desktop import MacDesktop
from .adapters.librosa_audio import LibrosaAudio, LibrosaTempo
from .adapters.opencv_hand import OpenCVHand, OpenCVVideo
from .adapters.portaudio_duplex import PortAudioDuplex
from .adapters.rubberband import RubberBand
from .adapters import rubberband_live
from .adapters.stem_files import SoundFileAudio
from .adapters.take_files import TakeFiles
from .adapters.project_files import DiskProjectFiles, ZipArchive
from .adapters.render_origins import JsonRenderOrigins
from .adapters.text_files import PlainTextFiles
from .adapters.strokes_tempo import StrokesTempo
from .application.analyze_song import AnalyzeSong
from .application.export_practice import ExportPractice
from .application.export_video import ExportVideo
from .application.diagnostic_report import DiagnosticReport
from .application.live_player import LivePlayers
from .application.lyrics_sheet import LyricsSheet
from .application.package import SongPackage
from .application.projects import Projects
from .application.separate_stems import SeparateStems
from .application.trim_video import TrimVideo
from .application.slow_cache import SlowCache
from .application.slow_video import SlowVideo
from .application.song_service import SongService
from .application.versions import Versions
from .domain.projects import default_root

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
_projects_root = default_root(Path.home())          # carpeta de proyectos (la interfaz la cambia con `set_projects_root`)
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


def projects_root() -> Path:
    return _projects_root


def set_projects_root(path) -> Path:
    """Cambia la carpeta de proyectos (también para el almacén de versiones, que depende de ella)."""
    global _projects_root
    _projects_root = Path(path)
    if _cached is not None:
        _cached.repository.projects_root = _projects_root
    return _projects_root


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
    slow_cache: SlowCache
    export_video: ExportVideo
    export_practice: ExportPractice
    songs: SongService
    desktop: MacDesktop
    stems: SeparateStems
    stem_installer: DemucsStems
    audio_files: SoundFileAudio
    live: LivePlayers
    lyrics_sheet: LyricsSheet
    diagnostic_report: DiagnosticReport
    projects: Projects
    versions: Versions
    package: SongPackage
    trim: TrimVideo
    duplex: PortAudioDuplex             # la tarjeta de audio del modo «Pulso» (ADR 0005)
    takes: TakeFiles                    # las tomas del modo «Pulso» en disco


def build(stretch: Optional[str] = None, tempo: Optional[str] = None) -> Services:
    """Conecta los casos de uso con los adaptadores (por defecto, los elegidos con `select`)."""
    stretcher = REGISTRY[STRETCH][stretch or _selected[STRETCH]]
    tempo_est = REGISTRY[TEMPO][tempo or _selected[TEMPO]]
    ff, audio, hand, video = FFmpeg(), LibrosaAudio(), OpenCVHand(), OpenCVVideo()
    repository = JsonSongRepository(_projects_root)
    project_files = DiskProjectFiles()
    files = SoundFileAudio()
    demucs = DemucsStems(files.level_db)
    export = ExportVideo(ff, ff, stretcher, ff, files)
    origins = JsonRenderOrigins()
    slow_video = SlowVideo(ff, ff, stretcher, DEFAULTS[STRETCH], origins)
    return Services(
        probe=ff, inspector=video, audio=audio, hand=hand, repository=repository, stretcher=stretcher, tempo=tempo_est,
        analyze=AnalyzeSong(ff, video, audio, hand, tempo_est),
        slow_video=slow_video, slow_cache=SlowCache(slow_video, origins),
        export_video=export, export_practice=ExportPractice(ff, export, ff, files),
        songs=SongService(repository, tempo_est), desktop=MacDesktop(),
        stems=SeparateStems(ff, demucs, demucs), stem_installer=demucs, audio_files=files, live=LivePlayers(rubberband_live.RubberBandStreams()),
        lyrics_sheet=LyricsSheet(PlainTextFiles()),
        diagnostic_report=DiagnosticReport(PlainTextFiles()),
        projects=Projects(project_files, repository), versions=Versions(repository),
        package=SongPackage(project_files, ZipArchive(), repository), trim=TrimVideo(ff, ff, project_files, repository),
        duplex=PortAudioDuplex(), takes=TakeFiles(),
    )


def services() -> Services:
    """Los servicios con la configuración actual (se reconstruyen cuando cambia una elección)."""
    global _cached
    if _cached is None:
        _cached = build()
    return _cached
