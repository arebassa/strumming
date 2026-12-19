"""La toma del modo «Pulso»: lo que se toca de una vez con el metrónomo y su análisis, rasgueo a rasgueo.

Puro (ni ficheros ni pantallas): el archivo de análisis lo escribe y lo lee un adaptador a partir de `Take.to_dict` y `Take.from_dict`.
Ese archivo lleva una versión: lo que sobra se ignora y una versión de más adelante se ignora entera, sin error."""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Sequence

from .click import ClickSettings
from .metronome import Meter, MetronomeLine, Plan, Segment
from .pulse import Hit, Objective, Summary, fmt_ms, summarize

TAKE_VERSION = 1
MIN_TAKE_S = 10.0                  # una toma de menos no se guarda: son pruebas
MEDIAN_S = 4.0                     # la línea de la toma enseña la mediana del desvío de cada tramo de tantos segundos
NAME_FORMAT = "Toma %Y-%m-%d %H.%M"


def take_name(when: datetime) -> str:
    """«Toma 2026-12-20 10.31»: el nombre (sin extensión) con el que se guarda."""
    return when.strftime(NAME_FORMAT)


def fmt_clock(seconds: float) -> str:
    """Una duración como m:ss (o h:mm:ss a partir de la hora)."""
    s = max(0, int(seconds + 0.5))
    h, rest = divmod(s, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def summary_text(duration: float, s: Summary) -> str:
    """El resumen de una toma en una línea: «5:12 · 214 rasgueos · 71 % en zona · media −4 ms · dispersión 18 ms»."""
    if not s.count:
        return f"{fmt_clock(duration)} · sin rasgueos"
    return (f"{fmt_clock(duration)} · {s.count} rasgueo{'' if s.count == 1 else 's'} · {round(s.percent)} % en zona · "
            f"media {fmt_ms(s.mean_ms, sign=True, whole=True)} ms · dispersión {fmt_ms(s.std_ms, whole=True)} ms")


def discard_reason(duration: float, strums: int) -> str:
    """Por qué una toma no merece guardarse ("" si merece): demasiado corta o sin ningún rasgueo."""
    if duration < MIN_TAKE_S:
        return f"La toma dura menos de {MIN_TAKE_S:.0f} s: no se ha guardado."
    if strums == 0:
        return "La toma no tiene ningún rasgueo: no se ha guardado."
    return ""


@dataclass(frozen=True)
class Span:
    """Un tramo de la toma con el mismo tempo: un escalón del plan o, a tempo fijo, toda la toma."""
    step: Optional[int]            # escalón del plan (None a tempo fijo)
    bpm: float
    start: float                   # s desde el primer pulso de la toma
    end: float
    bars: float                    # compases que sonaron (con decimales el último)

    def to_dict(self) -> dict:
        return {"step": self.step, "bpm": self.bpm, "start": round(self.start, 3), "end": round(self.end, 3), "bars": round(self.bars, 3)}

    @staticmethod
    def from_dict(d) -> Optional["Span"]:
        try:
            step = d.get("step")
            return Span(None if step is None else int(step), float(d["bpm"]), float(d["start"]), float(d["end"]), float(d["bars"]))
        except (AttributeError, KeyError, TypeError, ValueError):
            return None


@dataclass
class Take:
    when: datetime
    duration: float                # s desde el primer pulso hasta que se paró
    sr: int
    card: str
    channel: int
    latency_ms: float              # lo que declaraba la tarjeta (ida y vuelta)
    correction_ms: float           # lo que sumó la persona
    meter: Meter
    count_in: bool
    spans: list                    # [Span], en orden
    plan: Optional[Plan]           # el plan con el que se empezó (None = tempo fijo)
    objective: Objective
    click: Optional[ClickSettings]
    hits: list                     # [Hit], en orden
    audio: str = ""                # nombre del audio junto al análisis ("" si no lo hay)
    note: str = ""                 # algo que contar de cómo acabó (la tarjeta se fue, el audio no se pudo escribir…)

    # ------------------------------------------------------------------ lo que se deduce
    @property
    def round_trip(self) -> float:
        """s: la latencia de ida y vuelta que se aplicó a lo que entró."""
        return (self.latency_ms + self.correction_ms) / 1000.0

    def line(self) -> MetronomeLine:
        """La línea del metrónomo tal como sonó (el último tramo, hasta el final)."""
        n = len(self.spans)
        segs = [Segment(s.bpm, None if i == n - 1 else max(1, round(s.bars)), s.step) for i, s in enumerate(self.spans)]
        return MetronomeLine(self.meter, segs or [Segment(80.0)], self.count_in)

    def summary(self) -> Summary:
        return summarize(self.hits, self.objective)

    def tempo_text(self) -> str:
        """«80 BPM» o «60 → 100 BPM» (el plan con el que se empezó)."""
        if self.plan is not None:
            return f"{self.plan.start} → {self.plan.end} BPM"
        return f"{self.spans[0].bpm:g} BPM" if self.spans else ""

    # ------------------------------------------------------------------ el archivo de análisis
    def to_dict(self) -> dict:
        s = self.summary()
        return {
            "version": TAKE_VERSION,
            "date": self.when.isoformat(timespec="seconds"),
            "duration": round(self.duration, 3),
            "sample_rate": self.sr,
            "card": self.card,
            "channel": self.channel,
            "latency_ms": round(self.latency_ms, 3),
            "correction_ms": round(self.correction_ms, 3),
            "audio": self.audio,
            "meter": {"beats": self.meter.beats, "subs": self.meter.subs},
            "count_in": self.count_in,
            "click": self.click.to_dict() if self.click is not None else None,
            "objective": self.objective.to_dict(),
            "plan": self.plan.to_dict() if self.plan is not None else None,
            "segments": [sp.to_dict() for sp in self.spans],
            "summary": {"strums": s.count, "in_zone": s.in_zone,
                        "mean_ms": None if s.mean_ms is None else round(s.mean_ms, 2),
                        "std_ms": None if s.std_ms is None else round(s.std_ms, 2)},
            "hits": [[round(h.t, 4), h.slot, round(h.dev_ms, 2)] for h in self.hits],
            "note": self.note,
        }

    @staticmethod
    def from_dict(d) -> Optional["Take"]:
        """La toma que describe un archivo de análisis; None si no es uno, está estropeado o es de una versión de más adelante."""
        try:
            v = d.get("version")
            if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= TAKE_VERSION:
                return None
            m = d["meter"]
            spans = [sp for sp in (Span.from_dict(x) for x in d.get("segments") or []) if sp is not None]
            plan = d.get("plan")
            take = Take(
                when=datetime.fromisoformat(str(d["date"])), duration=max(0.0, float(d["duration"])), sr=int(d["sample_rate"]),
                card=str(d.get("card") or ""), channel=int(d.get("channel") or 0),
                latency_ms=float(d.get("latency_ms") or 0.0), correction_ms=float(d.get("correction_ms") or 0.0),
                meter=Meter(int(m["beats"]), int(m["subs"])), count_in=bool(d.get("count_in")), spans=spans,
                plan=Plan.from_dict(plan) if isinstance(plan, dict) else None, objective=Objective.from_dict(d.get("objective")),
                click=ClickSettings.from_dict(d["click"]) if isinstance(d.get("click"), dict) else None, hits=[],
                audio=str(d.get("audio") or ""), note=str(d.get("note") or ""))
            if take.sr <= 0:
                return None
            line, per = take.line(), take.meter.per_bar
            for x in d.get("hits") or []:
                try:
                    t, slot, dev = float(x[0]), int(x[1]), float(x[2])
                except (IndexError, KeyError, TypeError, ValueError):
                    continue
                step = line.step_at(slot)
                take.hits.append(Hit(t=t, slot=slot, dev_ms=dev, in_bar=slot % per, bar=slot // per, step=0 if step is None else step,
                                     bpm=line.bpm_at(slot)))
            return take
        except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
            return None


def medians(hits: Sequence[Hit], window: float = MEDIAN_S) -> list:
    """La mediana del desvío de cada tramo de `window` s de la toma: [(instante central, mediana, rasgueos)], en orden y sin los tramos vacíos."""
    groups: dict = {}
    for h in hits:
        groups.setdefault(max(0, math.floor(h.t / window)), []).append(h.dev_ms)
    return [((i + 0.5) * window, statistics.median(v), len(v)) for i, v in sorted(groups.items())]
