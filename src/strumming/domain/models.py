"""Modelo de dominio (ver CONTEXT.md)."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Optional

from .click import ClickSettings
from .sections import Section, ordered
from .tonality import Key

SONORO = "sonoro"
FANTASMA = "fantasma"
DOWN = "down"
UP = "up"


@dataclass
class Strum:
    """Un rasgueo. `direction` puede ser None si el vídeo no lo determina."""
    time: float
    kind: str = SONORO
    direction: Optional[str] = None
    manual: bool = False  # creado o modificado por el usuario

    def to_dict(self):
        return asdict(self)


@dataclass
class Grid:
    """Cuadrícula: tempo, compás y primer pulso."""
    bpm: float
    beats_per_bar: int = 4
    first_beat: float = 0.0
    subdivisions: int = 2  # por pulso (2 = corcheas, 4 = semicorcheas)
    anchored: bool = False  # el usuario fijó dónde empieza el compás 1 (antes de ahí no hay metrónomo)

    @property
    def beat_s(self) -> float:
        return 60.0 / self.bpm

    def to_dict(self):
        return asdict(self)


@dataclass
class Chord:
    """Cambio de acorde: instante del vídeo original (s) y, si se ha nombrado, el acorde del tramo que empieza ahí."""
    time: float
    name: Optional[str] = None

    def to_dict(self):
        return {"time": self.time, "name": self.name}


@dataclass
class Analysis:
    video: str
    duration: float
    fps: float
    strums: list[Strum] = field(default_factory=list)
    grid: Optional[Grid] = None
    roi: Optional[tuple[int, int, int, int]] = None  # x, y, w, h en píxeles del vídeo
    av_offset: float = 0.0  # desfase audio-vídeo estimado (s)
    warning: Optional[str] = None  # p. ej. no se pudo seguir la mano: solo hay rasgueos del audio
    chords: list[Chord] = field(default_factory=list)  # cambios de acorde (ADR 0002)
    start: Optional[float] = None  # instante en que el usuario fijó que empieza la canción (None = automático)
    click: Optional[ClickSettings] = None  # ajustes del clic de esta canción (None = usa la preferencia global)
    sections: list[Section] = field(default_factory=list)  # secciones con nombre (intervalos de compases)
    lyrics: str = ""  # letra de la canción: texto libre en ChordPro (panel «Letra»)
    key: Optional[Key] = None  # tonalidad que la persona fijó (None = la que proponga la app; la propuesta no se guarda)
    overlay: dict = field(default_factory=dict)  # lo que esta canción cambia de la superposición global (ADR 0006)

    @property
    def analyzed(self) -> bool:
        """¿Se analizó el vídeo? Un análisis sin rasgueos es solo lo que la persona guardó antes de analizar (sus bucles): no tiene cuadrícula ni hay
        nada de lo que estimarla."""
        return bool(self.strums)

    def to_dict(self):
        return {
            "video": self.video, "duration": self.duration, "fps": self.fps,
            "strums": [s.to_dict() for s in self.strums],
            "grid": self.grid.to_dict() if self.grid else None,
            "roi": list(self.roi) if self.roi else None,
            "av_offset": self.av_offset,
            "warning": self.warning,
            "chords": [c.to_dict() for c in sorted(self.chords, key=lambda c: c.time)],
            "start": self.start,
            "click": self.click.to_dict() if self.click else None,
            "sections": [s.to_dict() for s in ordered(self.sections)],
            "lyrics": self.lyrics,
            "key": self.key.to_dict() if self.key else None,
            "overlay": self.overlay,
        }

    @staticmethod
    def from_dict(d):
        grid = Grid(**d["grid"]) if d.get("grid") else None
        start = d.get("start")
        if start is None and grid is not None and grid.anchored:
            start = grid.first_beat           # ficheros anteriores: el inicio fijado era el primer pulso
        return Analysis(
            video=d["video"], duration=d["duration"], fps=d["fps"],
            strums=[Strum(**s) for s in d.get("strums", [])],
            grid=grid,
            roi=tuple(d["roi"]) if d.get("roi") else None,
            av_offset=d.get("av_offset", 0.0), warning=d.get("warning"),
            chords=[Chord(**c) for c in d.get("chords", [])], start=start,
            click=ClickSettings.from_dict(d["click"]) if d.get("click") else None,
            sections=[Section.from_dict(s) for s in d.get("sections", [])], lyrics=d.get("lyrics") or "",
            key=Key.from_dict(d.get("key")), overlay=d.get("overlay") or {})
