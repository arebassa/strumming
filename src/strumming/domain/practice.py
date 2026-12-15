"""Reglas puras de la Práctica: qué stems hay, la mezcla (interruptor, volumen, solo) y la subida progresiva por escalones.

Sin sonido ni pantalla: solo números. Vocabulario en `CONTEXT.md` (Stem, Práctica, Escalón)."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

# orden de presentación de los stems y su nombre en pantalla (los que no están aquí se muestran tal cual)
STEM_ORDER = ["guitar", "vocals", "bass", "drums", "piano", "other"]
STEM_LABELS = {"guitar": "Guitarra", "vocals": "Voz", "bass": "Bajo", "drums": "Batería", "piano": "Piano", "other": "Otros"}
CLICK = "click"                          # el clic del metrónomo es una fila más del mezclador
CLICK_LABEL = "Clic"
SILENCE_DB = -60.0                       # por debajo de este nivel un stem se considera vacío (ajustable)
KEEP_DB = -80.0                          # por debajo de este nivel ni se guarda: el umbral ajustable no puede bajar de aquí
SILENCE_RANGE = (-80, -30)               # márgenes del umbral que puede elegir la persona


def stem_label(name: str) -> str:
    return CLICK_LABEL if name == CLICK else STEM_LABELS.get(name, name.capitalize())


def present_stems(levels_db: dict[str, float], floor: float = SILENCE_DB) -> list[str]:
    """Stems que suenan de verdad (nivel RMS en dB por encima de `floor`), en el orden de presentación."""
    names = [n for n, db in levels_db.items() if db > floor]
    return sorted(names, key=lambda n: (STEM_ORDER.index(n) if n in STEM_ORDER else len(STEM_ORDER), n))


@dataclass
class StemSet:
    """Los stems separados de una canción: dónde están y a qué nivel suena cada uno."""
    folder: Path
    tracks: dict[str, Path]
    levels_db: dict[str, float]
    model: str = ""
    floor: float = SILENCE_DB             # umbral de silencio con el que se decide qué stems se muestran

    @property
    def present(self) -> list[str]:
        return present_stems(self.levels_db, self.floor)


@dataclass
class Channel:
    on: bool = True
    volume: int = 100                    # 0–100


@dataclass
class MixState:
    """Mezcla de la Práctica: un canal por stem (y el clic), con la opción de oír uno solo."""
    channels: dict[str, Channel] = field(default_factory=dict)
    solo: Optional[str] = None

    @staticmethod
    def default(names: list[str], click: bool = True) -> "MixState":
        """Al empezar suena solo la guitarra (si no hay, todo lo que haya); el clic, apagado."""
        chans = {n: Channel(on=(n == "guitar" or "guitar" not in names), volume=100) for n in names}
        if click:
            chans[CLICK] = Channel(on=False, volume=70)
        return MixState(chans)

    def set_on(self, name: str, on: bool) -> None:
        self.channels[name].on = on

    def set_volume(self, name: str, volume: int) -> None:
        self.channels[name].volume = max(0, min(100, int(volume)))

    def toggle_solo(self, name: str) -> None:
        """Doble clic: oír solo ese; otro doble clic sobre el mismo restaura la mezcla anterior."""
        self.solo = None if self.solo == name else name

    def gain(self, name: str) -> float:
        """Ganancia (0–1) con la que suena `name` ahora."""
        ch = self.channels.get(name)
        if ch is None:
            return 0.0
        if self.solo is not None:
            return ch.volume / 100 if name == self.solo else 0.0
        return ch.volume / 100 if ch.on else 0.0

    def gains(self) -> dict[str, float]:
        return {n: self.gain(n) for n in self.channels}

    def audible(self) -> list[str]:
        return [n for n in self.channels if self.gain(n) > 0]

    def to_dict(self) -> dict:
        return {"channels": {n: {"on": c.on, "volume": c.volume} for n, c in self.channels.items()}, "solo": self.solo}

    @staticmethod
    def from_dict(d: dict, names: list[str], click: bool = True) -> "MixState":
        """Recupera una mezcla guardada, ignorando los stems que ya no existen y poniendo por defecto los nuevos."""
        m = MixState.default(names, click)
        try:
            for n, c in (d.get("channels") or {}).items():
                if n in m.channels:
                    m.channels[n] = Channel(bool(c.get("on", True)), max(0, min(100, int(c.get("volume", 100)))))
            solo = d.get("solo")
            m.solo = solo if solo in m.channels else None
        except (AttributeError, TypeError, ValueError):
            return MixState.default(names, click)
        return m


# ───────────────────────────── subida progresiva ─────────────────────────────
@dataclass
class StairPlan:
    """Escalones de velocidad (en %): de `start` a `end` de `step` en `step`, cada uno repetido `laps` vueltas."""
    start: int = 60
    end: int = 100
    step: int = 5
    laps: int = 4

    def __post_init__(self):
        self.start = max(10, min(200, int(self.start)))
        self.end = max(10, min(200, int(self.end)))
        self.step = max(1, int(self.step))
        self.laps = max(1, int(self.laps))

    def steps(self) -> list[int]:
        lo, hi = sorted((self.start, self.end))
        out = list(range(lo, hi + 1, self.step))
        if out[-1] != hi:
            out.append(hi)
        return out if self.start <= self.end else out[::-1]

    def to_dict(self) -> dict:
        return {"start": self.start, "end": self.end, "step": self.step, "laps": self.laps}

    @staticmethod
    def from_dict(d: dict) -> "StairPlan":
        try:
            return StairPlan(d.get("start", 60), d.get("end", 100), d.get("step", 5), d.get("laps", 4))
        except (AttributeError, TypeError, ValueError):
            return StairPlan()


class Stairs:
    """Dónde va la subida: escalón y vuelta actuales. Cada vez que acaba una vuelta se llama a `lap_done()`."""

    def __init__(self, plan: StairPlan):
        self.plan = plan
        self.speeds = plan.steps()
        self.index = 0
        self.lap = 1
        self.finished = False            # ya se hicieron todas las vueltas del último escalón (sigue repitiéndose)

    @property
    def pct(self) -> int:
        return self.speeds[self.index]

    @property
    def next_pct(self) -> Optional[int]:
        return self.speeds[self.index + 1] if self.index + 1 < len(self.speeds) else None

    def lap_done(self) -> int:
        """Una vuelta terminada: pasa a la siguiente vuelta o al siguiente escalón. Devuelve la velocidad (%) que toca ahora."""
        if self.lap < self.plan.laps:
            self.lap += 1
        elif self.index + 1 < len(self.speeds):
            self.index += 1
            self.lap = 1
        else:
            self.finished = True
        return self.pct

    def skip(self) -> int:
        """Salta al siguiente escalón (si es el último, se queda)."""
        if self.index + 1 < len(self.speeds):
            self.index += 1
            self.lap = 1
        return self.pct

    def restart(self) -> int:
        self.index, self.lap, self.finished = 0, 1, False
        return self.pct

    def label(self) -> str:
        s = f"escalón {self.index + 1} de {len(self.speeds)} · vuelta {self.lap} de {self.plan.laps}"
        nxt = self.next_pct
        if self.finished:
            return s + " · último escalón completado"
        return s + (f" · después {nxt} %" if nxt is not None else " · último escalón")

    def schedule(self) -> list[tuple[int, int]]:
        """Plan completo: [(velocidad %, vueltas), …]."""
        return [(v, self.plan.laps) for v in self.speeds]


def export_mix(stems: StemSet, mix: MixState) -> Optional[tuple[dict, str]]:
    """Mezcla para exportar con los stems y volúmenes elegidos: ({WAV: ganancia}, texto que la resume), o None si no suena ninguno."""
    chosen = [(n, g) for n, g in mix.gains().items() if n != CLICK and g > 0 and n in stems.tracks]
    if not chosen:
        return None
    return ({stems.tracks[n]: g for n, g in chosen}, ", ".join(f"{stem_label(n)} {round(g * 100)} %" for n, g in chosen))
