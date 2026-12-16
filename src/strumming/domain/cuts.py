"""Recorte: un vídeo dividido en segmentos de los que se eliminan los que sobran. Ver «Recorte» en CONTEXT.md.

Reglas puras (sin tocar el disco ni la pantalla): dividir en un instante, eliminar/restaurar, unir dos segmentos contiguos, los rangos que se
conservan y un historial propio de deshacer/rehacer."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

MIN_SEGMENT = 0.5            # s: ningún segmento dura menos (imposible de ver o de elegir en la línea de tiempo)
TRIMMED = "recortado"
CONTAINERS = (".mov", ".mp4", ".m4v")


@dataclass
class Segment:
    start: float
    end: float
    removed: bool = False

    @property
    def length(self) -> float:
        return self.end - self.start


def trimmed_path(video: Path, exists: Callable[[Path], bool]) -> Path:
    """Dónde se guarda el vídeo recortado: junto al original, «<nombre> recortado.<ext>» (o «recortado 2»…). Mismo contenedor si es mov/mp4/m4v; si no, mp4."""
    video = Path(video)
    ext = video.suffix if video.suffix.lower() in CONTAINERS else ".mp4"
    p, i = video.with_name(f"{video.stem} {TRIMMED}{ext}"), 2
    while exists(p):
        p = video.with_name(f"{video.stem} {TRIMMED} {i}{ext}")
        i += 1
    return p


class CutList:
    """Los segmentos de un vídeo de `duration` s. Empieza con uno solo (todo el vídeo, conservado)."""

    def __init__(self, duration: float):
        self.duration = float(duration)
        self.segments: list[Segment] = [Segment(0.0, self.duration)] if duration > 0 else []
        self._undo: list[tuple[str, list[Segment]]] = []
        self._redo: list[tuple[str, list[Segment]]] = []
        self.message = ""            # por qué la última orden no hizo nada (para decírselo a la persona)

    # ---------- consultas ----------
    def index_at(self, t: float) -> int:
        """El segmento que contiene el instante t (el último si t está al final)."""
        for i, s in enumerate(self.segments):
            if s.start <= t < s.end:
                return i
        return len(self.segments) - 1

    def divisions(self) -> list[float]:
        return [s.start for s in self.segments[1:]]

    @property
    def pending(self) -> bool:
        """¿Hay segmentos eliminados sin aplicar?"""
        return any(s.removed for s in self.segments)

    def removed_count(self) -> int:
        return sum(s.removed for s in self.segments)

    def kept(self) -> list[tuple[float, float]]:
        """Los rangos que se conservan, en orden; los contiguos se funden en uno."""
        out: list[list[float]] = []
        for s in self.segments:
            if s.removed:
                continue
            if out and abs(out[-1][1] - s.start) < 1e-9:
                out[-1][1] = s.end
            else:
                out.append([s.start, s.end])
        return [(a, b) for a, b in out]

    def kept_duration(self) -> float:
        return sum(b - a for a, b in self.kept())

    def jump_from(self, t: float) -> Optional[float]:
        """Para previsualizar el resultado: si `t` cae en un segmento eliminado, a dónde saltar (el inicio del siguiente segmento conservado;
        `self.duration` si lo que queda hasta el final está eliminado). None si `t` está en un segmento conservado."""
        i = self.index_at(t)
        if not self.segments or not self.segments[i].removed:
            return None
        for s in self.segments[i:]:
            if not s.removed:
                return s.start
        return self.duration

    def first_kept_start(self) -> float:
        return next((s.start for s in self.segments if not s.removed), 0.0)

    def can_apply(self) -> bool:
        return self.pending and self.kept_duration() >= MIN_SEGMENT

    # ---------- historial ----------
    def _snapshot(self) -> list[Segment]:
        return [Segment(s.start, s.end, s.removed) for s in self.segments]

    def _push(self, label: str) -> None:
        self._undo.append((label, self._snapshot()))
        self._redo.clear()

    @property
    def undo_label(self) -> Optional[str]:
        return self._undo[-1][0] if self._undo else None

    @property
    def redo_label(self) -> Optional[str]:
        return self._redo[-1][0] if self._redo else None

    def undo(self) -> Optional[str]:
        if not self._undo:
            return None
        label, snap = self._undo.pop()
        self._redo.append((label, self._snapshot()))
        self.segments = snap
        return label

    def redo(self) -> Optional[str]:
        if not self._redo:
            return None
        label, snap = self._redo.pop()
        self._undo.append((label, self._snapshot()))
        self.segments = snap
        return label

    # ---------- órdenes (devuelven si cambiaron algo; si no, `message` dice por qué) ----------
    def _no(self, why: str) -> bool:
        self.message = why
        return False

    def split(self, t: float) -> bool:
        """Divide el segmento que contiene `t` en dos."""
        if not self.segments:
            return self._no("No hay vídeo que dividir.")
        i = self.index_at(t)
        s = self.segments[i]
        if any(abs(t - d) < 1e-6 for d in self.divisions()):
            return self._no("Ya hay una división aquí.")
        if t - s.start < MIN_SEGMENT or s.end - t < MIN_SEGMENT:
            return self._no(f"Quedaría un segmento de menos de {MIN_SEGMENT:g} s: mueve el cursor.".replace(".", ","))
        self._push("dividir")
        self.segments[i:i + 1] = [Segment(s.start, t, s.removed), Segment(t, s.end, s.removed)]
        return True

    def set_removed(self, i: int, removed: bool) -> bool:
        if not 0 <= i < len(self.segments) or self.segments[i].removed == removed:
            return self._no("Ese segmento ya está así.")
        if removed and all(s.removed for k, s in enumerate(self.segments) if k != i):
            return self._no("No se puede eliminar todo el vídeo.")
        self._push("eliminar segmento" if removed else "restaurar segmento")
        self.segments[i].removed = removed
        return True

    def can_join(self, d: int) -> Optional[str]:
        """None si se puede quitar la división `d` (entre los segmentos d y d+1); si no, el motivo."""
        if not 0 <= d < len(self.segments) - 1:
            return "No hay división."
        if self.segments[d].removed != self.segments[d + 1].removed:
            return "Restaura o elimina primero uno de los dos segmentos: uno está eliminado y el otro no."
        return None

    def join(self, d: int) -> bool:
        """Quita la división `d`: los segmentos d y d+1 vuelven a ser uno."""
        why = self.can_join(d)
        if why:
            return self._no(why)
        self._push("quitar división")
        a, b = self.segments[d], self.segments[d + 1]
        self.segments[d:d + 2] = [Segment(a.start, b.end, a.removed)]
        return True

    def reset(self) -> None:
        """Descarta todos los cortes: vuelve a un solo segmento (esto también se puede deshacer)."""
        if len(self.segments) > 1 or self.pending:
            self._push("descartar recortes")
            self.segments = [Segment(0.0, self.duration)]
