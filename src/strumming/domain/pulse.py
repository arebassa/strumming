"""Lo que se mide en el modo «Pulso»: el objetivo, cada rasgueo respecto al pulso (su desvío) y los resúmenes que se enseñan.

Todo en milisegundos; el desvío es negativo si el rasgueo cae ANTES del hueco y positivo si cae DESPUÉS."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Optional, Sequence

from .metronome import MetronomeLine

KINDS = ("sobre", "antes", "despues")
KIND_NAMES = {"sobre": "Sobre", "antes": "Antes", "despues": "Después"}
PRESETS = {"sobre": (0, 15), "antes": (-30, 15), "despues": (30, 15)}        # desvío y margen de partida de cada objetivo
OFFSET_RANGE = (-100, 100)
MARGIN_RANGE = (1, 50)
LAST_STRIP = 16                       # los rasgueos que enseña la franja
LAST_MEAN = 8                         # los de la media que se enseña junto a ella
GAP_BARS = 8                          # los compases de «Huecos del compás» en vivo


def fmt_ms(v: float, sign: bool = False, whole: bool = False) -> str:
    """Milisegundos como se escriben en pantalla: signo de menos de verdad y, salvo que se pida redondear (`whole`), con decimales solo si hacen falta."""
    v = float(v)
    if whole:
        v = math.floor(abs(v) + 0.5) * (1 if v >= 0 else -1)
    r = round(v)
    text = f"{abs(v):.0f}" if abs(v - r) < 0.05 else f"{abs(v):.1f}".replace(".", ",")
    if abs(v) < 0.05:
        return "0"
    return ("−" if v < 0 else ("+" if sign else "")) + text


@dataclass(frozen=True)
class Objective:
    """Dónde quiero que caigan los rasgueos: sobre el pulso, antes o después, con su desvío y su margen (vale para todos los huecos)."""
    kind: str = "sobre"
    offset_ms: float = 0.0
    margin_ms: float = 15.0

    def __post_init__(self):
        kind = self.kind if self.kind in KINDS else "sobre"
        object.__setattr__(self, "kind", kind)
        object.__setattr__(self, "offset_ms", float(min(max(self.offset_ms, OFFSET_RANGE[0]), OFFSET_RANGE[1])))
        object.__setattr__(self, "margin_ms", float(min(max(self.margin_ms, MARGIN_RANGE[0]), MARGIN_RANGE[1])))

    @staticmethod
    def preset(kind: str) -> "Objective":
        offset, margin = PRESETS.get(kind, PRESETS["sobre"])
        return Objective(kind, offset, margin)

    @property
    def low(self) -> float:
        return self.offset_ms - self.margin_ms

    @property
    def high(self) -> float:
        return self.offset_ms + self.margin_ms

    def in_zone(self, dev_ms: float) -> bool:
        return self.low - 1e-9 <= dev_ms <= self.high + 1e-9

    def miss_ms(self, dev_ms: float) -> float:
        """0 si está en zona; si no, lo que le falta para entrar (negativo = demasiado pronto, positivo = demasiado tarde)."""
        if dev_ms < self.low - 1e-9:
            return dev_ms - self.low
        if dev_ms > self.high + 1e-9:
            return dev_ms - self.high
        return 0.0

    def verdict(self, dev_ms: float) -> str:
        m = self.miss_ms(dev_ms)
        if m == 0.0:
            return "en zona"
        return f"fuera de la zona: {max(1, math.floor(abs(m) + 0.5))} ms {'tarde' if m > 0 else 'pronto'}"

    def label(self) -> str:
        """«Antes −30 ± 15 ms»."""
        return f"{KIND_NAMES[self.kind]} {fmt_ms(self.offset_ms, sign=True)} ± {fmt_ms(self.margin_ms)} ms"

    def to_dict(self) -> dict:
        return {"kind": self.kind, "offset_ms": self.offset_ms, "margin_ms": self.margin_ms}

    @staticmethod
    def from_dict(d) -> "Objective":
        d = d or {}
        return Objective(str(d.get("kind", "sobre")), float(d.get("offset_ms", 0.0)), float(d.get("margin_ms", 15.0)))


@dataclass(frozen=True)
class Hit:
    """Un rasgueo: dónde cayó respecto al hueco más cercano de la cuadrícula."""
    t: float             # s desde el primer pulso de la toma, en el reloj del metrónomo (ya sin la latencia)
    slot: int            # hueco más cercano (0 = el primer pulso)
    dev_ms: float        # desvío respecto a ese hueco (negativo = antes)
    in_bar: int          # hueco dentro del compás (0 = el primer pulso del compás)
    bar: int             # compás (0 = el primero de la toma)
    step: int            # escalón del plan (0 con un tempo fijo)
    bpm: float           # tempo en ese hueco
    frame: int = -1      # muestra de la corriente de entrada en la que empezó el ataque


def assign(line: MetronomeLine, input_s: float, round_trip_s: float, frame: int = -1) -> Optional[Hit]:
    """Asigna un ataque al hueco más cercano. `input_s` es el instante del ataque en el reloj de la línea (0 = su principio, con la cuenta
    atrás); `round_trip_s` es la latencia de ida y vuelta (declarada + corrección): un rasgueo justo en el pulso llega a la entrada tanto
    después de que salga el clic. Los de la cuenta atrás no cuentan (None)."""
    t = input_s - round_trip_s
    k = line.nearest_slot(t)
    if k < 0:
        return None
    per = line.meter.per_bar
    step = line.step_at(k)
    return Hit(t=t - line.lead, slot=k, dev_ms=(t - line.slot_time(k)) * 1000.0, in_bar=k % per, bar=k // per,
               step=0 if step is None else step, bpm=line.bpm_at(k), frame=frame)


@dataclass(frozen=True)
class Summary:
    count: int
    in_zone: int
    mean_ms: Optional[float]
    std_ms: Optional[float]

    @property
    def percent(self) -> Optional[float]:
        return 100.0 * self.in_zone / self.count if self.count else None


def summarize(hits: Sequence[Hit], objective: Objective) -> Summary:
    """Rasgueos, cuántos en zona, media y dispersión (desviación típica) de los desvíos."""
    devs = [h.dev_ms for h in hits]
    if not devs:
        return Summary(0, 0, None, None)
    mean = sum(devs) / len(devs)
    std = math.sqrt(sum((d - mean) ** 2 for d in devs) / len(devs))
    return Summary(len(devs), sum(1 for d in devs if objective.in_zone(d)), mean, std)


@dataclass(frozen=True)
class LiveStats:
    """Lo que enseña la franja de desvío: el último desvío y los resúmenes de los últimos 16 y de los últimos 8."""
    last: Optional[Hit]
    strip: tuple                      # los desvíos de los últimos 16, el más viejo primero
    n16: int
    in_zone16: int
    mean8: Optional[float]
    std16: Optional[float]


def live_stats(hits: Sequence[Hit], objective: Objective) -> LiveStats:
    last16 = list(hits[-LAST_STRIP:])
    s16 = summarize(last16, objective)
    s8 = summarize(last16[-LAST_MEAN:], objective)
    return LiveStats(hits[-1] if hits else None, tuple(h.dev_ms for h in last16), s16.count, s16.in_zone, s8.mean_ms, s16.std_ms)


@dataclass(frozen=True)
class GapTable:
    """«Huecos del compás»: una fila por compás (el más viejo primero) y una columna por hueco; cada celda, el desvío medio de los rasgueos que
    cayeron ahí (None = sin tocar); `means`, la media de cada hueco a lo largo de las filas."""
    rows: tuple                       # ((compás, (celdas…)), …)
    means: tuple


def gap_table(hits: Sequence[Hit], per_bar: int, current_bar: int, bars: int = GAP_BARS) -> GapTable:
    first = max(0, current_bar - bars + 1)
    cells: dict = {}
    for h in hits:
        if first <= h.bar <= current_bar:
            cells.setdefault((h.bar, h.in_bar), []).append(h.dev_ms)
    rows = tuple((b, tuple((sum(cells[(b, i)]) / len(cells[(b, i)])) if (b, i) in cells else None for i in range(per_bar)))
                 for b in range(first, current_bar + 1))
    means = []
    for i in range(per_bar):
        col = [r[1][i] for r in rows if r[1][i] is not None]
        means.append(sum(col) / len(col) if col else None)
    return GapTable(rows, tuple(means))
