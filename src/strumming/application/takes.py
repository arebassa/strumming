"""Las tomas del modo «Pulso»: armar la que acaba de sonar y guardarla (o descartarla) a través del puerto `TakeStore`.

No sabe de pantallas ni de ficheros: la carpeta es un texto que decide quien llama y el almacén es el puerto."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

from ..domain.metronome import Plan
from ..domain.pulse import Objective
from ..domain.take import Span, Take, take_name
from .ports import AudioReader, StoredTake, TakeStore, TakeWriter

SUFFIX = ".pulso.json"


@dataclass(frozen=True)
class Saved:
    name: str                      # el nombre con el que quedó (sin extensión)
    path: str                      # el archivo de análisis


def build_take(session, run, objective: Objective, plan: Optional[Plan], when: datetime, note: str = "") -> Take:
    """La toma que acaba de parar: `run` es lo que devolvió `PulseSession.stop()`; `plan` el plan con el que se empezó (None = tempo fijo)."""
    track, line = run.track, run.line
    duration = max(0.0, track.end_s - line.lead)
    spans = [Span(s["step"], s["bpm"], s["start"], s["end"], s["bars"]) for s in line.spans(duration)]
    notes = [n for n in (note, f"No se pudo guardar el audio: {track.audio_error}" if track.audio_error else "") if n]
    return Take(when=when, duration=duration, sr=session.sr, card=session.card or "", channel=session.in_channel or 0,
                latency_ms=session.latency * 1000.0, correction_ms=session.correction * 1000.0, meter=line.meter, count_in=line.count_in,
                spans=spans, plan=plan, objective=objective, click=run.settings, hits=list(track.hits), note=" ".join(notes))


def save_take(store: TakeStore, folder: str, take: Take, writer: Optional[TakeWriter]) -> Saved:
    """Guarda la toma y su audio en `folder`. `TakeSaveError` si no se puede (el audio provisional queda para reintentar)."""
    path = store.save(take_name(take.when), writer, take.to_dict(), folder)
    return Saved(name=Path(path).name[: -len(SUFFIX)] if path.endswith(SUFFIX) else Path(path).stem, path=path)


@dataclass(frozen=True)
class TakeEntry:
    """Una toma de la carpeta lista para enseñar: su análisis y cómo está su audio."""
    path: str                      # el archivo de análisis
    take: Take
    audio: str                     # ruta del audio ("" si no lo hay)
    audio_state: str               # «ok», «cloud» o «missing»

    @property
    def name(self) -> str:
        return Path(self.path).name[: -len(SUFFIX)] if self.path.endswith(SUFFIX) else Path(self.path).stem


def _entry(stored: Optional[StoredTake]) -> Optional[TakeEntry]:
    take = Take.from_dict(stored.analysis) if stored is not None else None
    return None if take is None else TakeEntry(stored.path, take, stored.audio, stored.audio_state)


def list_takes(store: TakeStore, folder: str) -> list:
    """Las tomas de la carpeta, la más reciente primero. Lo que no es una toma (o es de una versión de más adelante) no sale."""
    entries = [e for e in (_entry(s) for s in store.scan(folder)) if e is not None]
    return sorted(entries, key=lambda e: (e.take.when, e.name), reverse=True)


def open_take(store: TakeStore, path: str) -> Optional[TakeEntry]:
    return _entry(store.read(path))


def open_audio(store: TakeStore, entry: TakeEntry) -> Optional[AudioReader]:
    """El audio de la toma para reproducirla; None si no se puede (borrado, solo en iCloud o ilegible)."""
    if entry.audio_state != "ok":
        return None
    try:
        return store.open_audio(entry.audio)
    except OSError:
        return None
