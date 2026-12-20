"""Puertos: lo que los casos de uso necesitan del mundo exterior, descrito sin nombrar ninguna librería.

Cada puerto tiene al menos un adaptador en `adapters/`; `bootstrap.py` decide cuál se usa. Para sustituir una librería (otro
estirador de audio, otro detector de tempo…) se escribe un adaptador nuevo que cumpla el puerto y se registra allí."""
from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Optional, Protocol

import numpy as np

from ..domain.models import Analysis, Grid, Strum
from ..domain.practice import StemSet
from ..domain.slow_cache import Origin
from ..domain.strokes import HandTrack
from ..domain.timecodes import VideoInfo

Progress = Callable[[str, float], None]


class VideoProbe(Protocol):
    def info(self, video: Path) -> VideoInfo:
        """Tamaño visible (ya girado), fps, duración, si tiene audio y los datos de color."""


class VideoInspector(Protocol):
    def fps_and_duration(self, video: Path) -> tuple[float, float]:
        """(fotogramas por segundo, duración en s) tal como se leen al seguir la mano."""


class FrameSource(Protocol):
    def frame_rgb(self, video: Path, at_s: float, width: int) -> tuple[np.ndarray, int]:
        """Fotograma del instante `at_s` reescalado a `width` de ancho (matriz RGB alto×ancho×3) y el ancho original.
        RuntimeError si no se puede leer."""


class AudioAnalyzer(Protocol):
    def load(self, video: Path) -> np.ndarray:
        """Audio mono del vídeo, listo para analizar."""

    def onset_envelope(self, y: np.ndarray) -> np.ndarray: ...

    def envelope_times(self, env: np.ndarray) -> np.ndarray:
        """Instante (s) de cada valor de la envolvente."""

    def detect_onsets(self, y: np.ndarray, delta: float = 0.25) -> np.ndarray:
        """Instantes (s) de los ataques del audio."""


class HandTracker(Protocol):
    def seed_roi(self, video: Path, seed: tuple, quality: str) -> tuple:
        """Región de la mano a partir de un cuadro marcado por el usuario (que es una semilla, no el límite)."""

    def track(self, video: Path, roi: Optional[tuple], progress: Callable[[float], None], quality: str) -> HandTrack:
        """Velocidad de la mano a lo largo del vídeo; sin `roi`, la región se busca sola."""


class TempoEstimator(Protocol):
    name: str
    label: str
    tip: str

    def estimate(self, strums: list[Strum], video: Optional[Path] = None, y: Optional[np.ndarray] = None) -> Optional[Grid]:
        """Cuadrícula (tempo, compás, primer pulso) o None si hay pocos datos."""


class AudioStretcher(Protocol):
    name: str
    label: str
    tip: str

    def stretch(self, wav_in: Path, wav_out: Path, speed: float) -> None:
        """Estira `wav_in` a `speed` (0,5 = mitad de velocidad) sin cambiar el tono."""


class MediaTool(Protocol):
    """Operaciones de medios que usan los casos de uso de ralentizar."""

    def extract_audio(self, video: Path, wav: Path, *, start: float = 0.0, span: Optional[float] = None, first_stream: bool = False) -> None: ...

    def encode_slow_video(self, video: Path, out: Path, *, speed: float, fps: float, preset: str, variable_rate: bool,
                          duration: float = 0.0, on_fraction: Optional[Callable[[float], None]] = None,
                          cancel: Optional[threading.Event] = None) -> None:
        """Vídeo sin audio a `speed`. Con `duration` (lo que durará el resultado) avisa del avance (0 a 1) con `on_fraction`; con `cancel` activado para y no deja nada."""

    def mux(self, video: Path, wav: Path, out: Path) -> None: ...

    def concat_av(self, videos: list[Path], wav: Path, out: Path) -> None:
        """Une vídeos sin audio (misma codificación) en el orden dado y les pone `wav` como único audio."""


@dataclass
class ExportJob:
    """Todo lo que `VideoComposer` necesita, ya calculado por el caso de uso."""
    video: Path
    part: Path                  # fichero temporal de salida (el caso de uso lo renombra al terminar)
    info: VideoInfo
    speed: float
    start: float
    span: float
    width: int
    height: int
    n_frames: int
    quality: str
    stretched_wav: Optional[Path] = None      # audio ya estirado (si hay que ralentizar)
    click_wav: Optional[Path] = None          # clic del metrónomo para mezclar
    log_dir: Optional[Path] = None
    no_audio: bool = False                    # sin audio (el audio se une aparte, p. ej. en la subida progresiva)
    crop: Optional[tuple[int, int, int, int]] = None   # zona a exportar (x, y, ancho, alto), en píxeles del vídeo tal como se ve; None = entero


class VideoComposer(Protocol):
    def compose(self, job: ExportJob, render: Optional[Callable[[int, float], Optional[bytes]]],
                progress: Callable[[float, str], None], cancel: Optional[threading.Event]) -> None:
        """Escribe `job.part`: el vídeo con la capa dibujada por `render(i, t)` (BGRA o None) y el audio indicado."""


class VideoTrimmer(Protocol):
    def trim(self, video: Path, part: Path, kept: list[tuple[float, float]], info: VideoInfo,
             progress: Callable[[float, str], None], cancel: Optional[threading.Event]) -> None:
        """Escribe en `part` un vídeo nuevo con solo los rangos `kept` (segundos del original, en orden), unidos: recodificado, corte exacto,
        imagen y audio sincronizados. Lanza Cancelled si se cancela; no deja `part` a medias."""


class Desktop(Protocol):
    def reveal(self, path: Path) -> None:
        """Muestra el archivo en el explorador de archivos del sistema."""


class SongRepository(Protocol):
    def load(self, video: Path) -> Optional[Analysis]: ...

    def save(self, analysis: Analysis, video: Optional[Path] = None) -> Path: ...

    def location(self, video: Path) -> Path:
        """Dónde se guarda el análisis de ese vídeo."""

    def backups(self, video: Path) -> list: ...

    def describe_backup(self, backup) -> tuple[int, int, int]:
        """(rasgueos, cambios de acorde, con nombre) de una copia."""

    def restore(self, video: Path, backup) -> Path: ...

    def backup_time(self, backup) -> float:
        """Cuándo se hizo esa copia (segundos desde 1970)."""

    def delete_backup(self, backup) -> None: ...

    def backups_dir(self, video: Path) -> Path:
        """Carpeta donde están las versiones anteriores de ese vídeo (puede no existir aún)."""


# ───────────────────────────── Práctica (ADR 0004) ─────────────────────────────
class StemSeparator(Protocol):
    """Separa el audio de una canción en stems y los guarda (caché)."""

    def available(self) -> bool:
        """True si las dependencias de la separación están instaladas."""

    def cached(self, video: Path) -> Optional[StemSet]:
        """Los stems ya separados de ese vídeo (y modelo), o None."""

    def separate(self, video: Path, wav: Path, progress: Callable[[str, float], None],
                 cancel: Optional[threading.Event] = None) -> StemSet:
        """Separa `wav` (audio estéreo del vídeo) y devuelve los stems con su nivel; Cancelled si se cancela."""


class StemInstaller(Protocol):
    def installed(self) -> bool: ...

    def size_hint(self) -> str:
        """Texto con el tamaño aproximado de la descarga (para preguntar antes)."""

    def install(self, progress: Callable[[str, float], None], cancel: Optional[threading.Event] = None) -> None:
        """Descarga e instala las dependencias en la carpeta propia de la app."""


class AudioFiles(Protocol):
    """Lectura, mezcla y medida de archivos de audio (stems)."""

    def load(self, path: Path) -> tuple[np.ndarray, int]:
        """Audio estéreo float32 (muestras×2) y su frecuencia de muestreo."""

    def mix(self, gains: dict[Path, float], out: Path, start: float = 0.0, span: Optional[float] = None) -> Path:
        """Suma los archivos con sus ganancias (tramo opcional) y escribe `out` (WAV)."""

    def concat(self, parts: list[Path], out: Path) -> Path:
        """Une WAV consecutivos, sin cortes entre ellos."""

    def level_db(self, wav: Path) -> float:
        """Nivel RMS (dB) del archivo."""

    def fit(self, wav: Path, seconds: float, out: Path) -> Path:
        """`wav` recortado o completado con silencio hasta durar exactamente `seconds`."""


class StreamStretcher(Protocol):
    """Estirador de audio en flujo (tiempo real): se le da audio, se cambia la velocidad en vivo y se recoge el resultado."""
    latency: int                  # retraso de la salida, en muestras

    def set_time_ratio(self, ratio: float) -> None:
        """1/velocidad (1,67 = al 60 %). Puede cambiar con el audio sonando."""

    def required(self) -> int:
        """Muestras que hay que darle antes de poder recoger más salida."""

    def push(self, block: np.ndarray) -> None: ...

    def available(self) -> int: ...

    def pull(self, frames: int) -> np.ndarray: ...

    def reset(self) -> None:
        """Descarta lo que tiene dentro (tras un salto)."""


class StreamStretcherFactory(Protocol):
    """Crea estiradores en flujo (uno por reproducción)."""

    def available(self) -> bool:
        """True si la librería de estirado en vivo está instalada."""

    def create(self, sample_rate: int, channels: int = 2) -> StreamStretcher: ...


class TextFiles(Protocol):
    def write(self, path: Path, text: str) -> Path:
        """Escribe `text` (UTF-8) en `path`, creando la carpeta si falta, y devuelve la ruta."""


class RenderOrigins(Protocol):
    """El registro de qué vídeo hay detrás de cada vídeo ralentizado de la caché (un único archivo junto a ellos)."""

    def load(self, cache: Path) -> dict[str, Origin]:
        """Lo anotado, por nombre de archivo; vacío si no hay registro o no se puede leer."""

    def remember(self, cache: Path, name: str, origin: Origin) -> None:
        """Anota (o corrige) el origen del archivo `name` y de paso olvida el de los que ya no están en `cache`."""

    def forget(self, cache: Path, names: Iterable[str]) -> None:
        """Olvida el origen de esos archivos."""


class ProjectFiles(Protocol):
    """Operaciones de disco de los proyectos y los paquetes (copiar, mover, medir, comprimir)."""

    def exists(self, path: Path) -> bool: ...

    def same_file(self, a: Path, b: Path) -> bool:
        """¿Son el mismo archivo en el disco (aunque se escriban distinto, por mayúsculas o enlaces)? False si alguno no existe."""

    def size(self, path: Path) -> int:
        """Bytes de un archivo o de todo lo que hay dentro de una carpeta."""

    def free_bytes(self, path: Path) -> int:
        """Espacio libre en el disco donde estaría `path` (aunque aún no exista)."""

    def make_dir(self, path: Path) -> None: ...

    def copy(self, src: Path, dst: Path) -> None: ...

    def move(self, src: Path, dst: Path) -> None: ...

    def remove_tree(self, path: Path) -> None: ...

    def list_files(self, folder: Path) -> list[Path]:
        """Archivos (no carpetas) que hay directamente en `folder`; [] si no existe."""


class Archive(Protocol):
    """Un archivo comprimido (`.zip`): empaquetar y desempaquetar con nombres relativos con «/»."""

    def pack(self, dest: Path, entries: list[tuple[Path, str]], progress: Optional[Callable[[float], None]] = None,
             cancel: Optional[threading.Event] = None) -> Path:
        """Crea `dest` con cada (archivo, nombre dentro del paquete); no deja un archivo a medias si falla o se cancela (`Cancelled`).
        `progress` recibe el avance (0 a 1) por bytes."""

    def names(self, src: Path) -> list[str]: ...

    def unpack(self, src: Path, folder: Path, progress: Optional[Callable[[float], None]] = None,
               cancel: Optional[threading.Event] = None) -> None:
        """Extrae todo en `folder` (que se crea) sin salirse nunca de él. `progress` (0 a 1, por bytes); con `cancel` activado lanza `Cancelled`."""


@dataclass(frozen=True)
class AudioCard:
    """Una tarjeta de audio con entrada y salida (lo que el modo «Pulso» puede usar)."""
    name: str
    inputs: int                    # canales de entrada
    outputs: int                   # canales de salida
    sample_rate: int               # frecuencia con la que trabaja por defecto


# El que pide la corriente de audio: recibe un bloque de la guitarra (mono; None si no hay entrada) y devuelve el del clic
# (frames × canales de salida, o solo frames para el mismo en todas). `glitch`: el sistema avisa de un corte (se perdió audio).
AudioCallback = Callable[[Optional[np.ndarray], int, bool], np.ndarray]


class DuplexStream(Protocol):
    """Una corriente de audio abierta en una tarjeta: cada llamada recibe un bloque de entrada y entrega el de salida, así que
    cada muestra de uno y de otro tienen una posición común (ADR 0005)."""
    sample_rate: int
    latency: float                 # s: lo que la tarjeta declara entre que una muestra sale y la guitarra que suena entonces entra
    active: bool                   # False cuando la tarjeta se ha ido (se desconectó) o el sistema paró la corriente

    def start(self) -> None: ...

    def stop(self) -> None: ...

    def close(self) -> None: ...


class DuplexAudio(Protocol):
    """La tarjeta de audio, entrada y salida a la vez."""

    def cards(self) -> list[AudioCard]:
        """Las tarjetas con entrada y salida; [] si no hay ninguna (o el sistema no responde)."""

    def open(self, card: Optional[str], in_channel: Optional[int], callback: AudioCallback) -> DuplexStream:
        """Abre una corriente en la tarjeta `card` (None = la salida por defecto del sistema, sin entrada) con la guitarra en el
        canal `in_channel` (desde 0; None = sin entrada). Lanza `AudioError` con un texto que se puede enseñar tal cual."""


class TakeWriter(Protocol):
    """El audio de una toma, que se va escribiendo mientras se toca (mono, sin pérdida). Vive en un sitio provisional hasta que la toma se guarda."""

    def write(self, block: np.ndarray) -> None:
        """Añade un bloque de la guitarra (mono, float32 entre −1 y 1)."""

    def close(self) -> None:
        """Termina el archivo (se puede llamar más de una vez)."""


class TakeStore(Protocol):
    """Dónde se guardan las tomas del modo «Pulso»: una carpeta con, por cada toma, su audio y su archivo de análisis."""

    def begin(self, sample_rate: int) -> TakeWriter:
        """Empieza el audio de una toma nueva en un sitio provisional. Lanza `OSError` si no se puede."""

    def save(self, name: str, writer: Optional[TakeWriter], analysis: dict, folder: str) -> str:
        """Guarda en `folder` (que se crea si falta) el audio (si lo hay) y el análisis con ese nombre; si ya existe uno igual añade « (2)»… y
        pone en el análisis el nombre final del audio. Devuelve la ruta del archivo de análisis. Si falla lanza `TakeSaveError` sin dejar nada a
        medias en la carpeta y sin tocar el audio provisional (se puede reintentar en otra)."""

    def discard(self, writer: Optional[TakeWriter]) -> None:
        """Tira el audio provisional de una toma que no se guarda."""

    def scan(self, folder: str) -> list["StoredTake"]:
        """Las tomas que hay ahora en `folder` (la carpeta es la lista); [] si no existe. Las que no se pueden leer no salen."""

    def read(self, path: str) -> Optional["StoredTake"]:
        """Una toma por la ruta de su archivo de análisis; None si ya no está o no se puede leer."""

    def open_audio(self, path: str) -> "AudioReader":
        """Abre el audio de una toma para leerlo a trozos. `OSError` si no se puede."""

    def delete_audio(self, path: str) -> None:
        """Borra el audio de la toma y deja su análisis (que pasa a decir que ya no tiene audio)."""

    def delete(self, path: str) -> None:
        """Borra la toma entera: análisis y audio."""

    def request_download(self, path: str) -> None:
        """Pide a iCloud que baje los archivos de la toma (sin esperar)."""


@dataclass(frozen=True)
class StoredTake:
    """Una toma tal como está en la carpeta: su archivo de análisis ya leído y el estado de su audio."""
    path: str                      # el archivo de análisis
    analysis: dict
    audio: str                     # ruta del audio ("" si el análisis no lo nombra)
    audio_state: str               # «ok», «cloud» (solo en iCloud, sin bajar) o «missing» (no está: se borró)


class AudioReader(Protocol):
    """El audio de una toma (mono) para leer a trozos sin cargarlo entero."""
    sample_rate: int
    frames: int

    def read(self, start: int, count: int) -> np.ndarray:
        """`count` muestras desde `start` (float32); lo que cae fuera del audio son ceros."""

    def close(self) -> None: ...
