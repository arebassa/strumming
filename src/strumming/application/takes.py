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
from .ports import TakeStore, TakeWriter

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
