"""Historial de ediciones del análisis (deshacer / rehacer), sin nada de interfaz.

Cada paso guarda el estado anterior completo de la canción (rasgueos, acordes, inicio, clic, cuadrícula…). Las ediciones
continuas de un mismo control (`key`) se fusionan en un solo paso."""
from __future__ import annotations

import time
from typing import Optional

from ..domain.models import Analysis, Chord, ClickSettings, Grid, Section, Strum
from ..domain.sections import ordered


class EditHistory:
    MAX = 100
    COALESCE_S = 1.5          # ediciones continuas de un mismo control (p. ej. girar el BPM) = un solo paso

    def __init__(self):
        self.undo_stack: list = []      # (etiqueta, estado anterior, clave, instante)
        self.redo_stack: list = []
        self.base = None                # estado actual tal como lo conoce el historial
        self.depth = 0                  # >0 mientras una acción compuesta está en marcha: cuenta como UN paso

    @staticmethod
    def snapshot(a: Optional[Analysis]):
        if a is None:
            return None
        g = a.grid
        return {"strums": tuple((x.time, x.kind, x.direction, x.manual) for x in a.strums),
                "chords": tuple((c.time, c.name) for c in sorted(a.chords, key=lambda c: c.time)),
                "start": a.start, "click": a.click.to_dict() if a.click else None,
                "grid": (g.bpm, g.beats_per_bar, g.first_beat, g.subdivisions, g.anchored) if g else None,
                "roi": tuple(a.roi) if a.roi else None, "av": a.av_offset, "warning": a.warning,
                "sections": tuple((s.name, s.first, s.last, s.start, s.end) for s in ordered(a.sections)),
                "key": a.key,
                "overlay": tuple(sorted((e, tuple(sorted(v.items()))) for e, v in a.overlay.items()))}

    @staticmethod
    def apply(a: Analysis, snap) -> None:
        a.strums = [Strum(*t) for t in snap["strums"]]
        a.chords = [Chord(t, n) for t, n in snap["chords"]]
        a.start = snap["start"]
        a.click = ClickSettings.from_dict(snap["click"]) if snap.get("click") else None
        a.grid = Grid(*snap["grid"]) if snap["grid"] else None
        a.roi, a.av_offset, a.warning = snap["roi"], snap["av"], snap["warning"]
        a.sections = [Section(*t) for t in snap.get("sections", ())]
        a.key = snap.get("key")
        a.overlay = {e: dict(v) for e, v in snap.get("overlay", ())}

    def reset(self, a: Optional[Analysis]) -> None:
        self.undo_stack.clear(); self.redo_stack.clear()
        self.base = self.snapshot(a)

    def record(self, a: Optional[Analysis], label: str, key: Optional[str] = None) -> bool:
        """Llamar DESPUÉS de una edición: si algo cambió, queda un paso (con el estado anterior) y se vacía «rehacer»."""
        if self.depth:
            return False
        cur = self.snapshot(a)
        if cur is None:
            return False
        if self.base is None:
            self.base = cur
            return False
        if cur == self.base:
            return False
        now = time.monotonic()
        top = self.undo_stack[-1] if self.undo_stack else None
        if key and top and top[2] == key and now - top[3] < self.COALESCE_S:
            self.undo_stack[-1] = (top[0], top[1], key, now)         # mismo control, seguido: se amplía el paso anterior
        else:
            self.undo_stack.append((label, self.base, key, now))
            del self.undo_stack[:-self.MAX]
        self.redo_stack.clear()
        self.base = cur
        return True

    def undo(self, a: Analysis) -> Optional[str]:
        """Vuelve al estado anterior; devuelve la etiqueta del paso deshecho (None si no hay nada)."""
        if not self.undo_stack:
            return None
        label, before, _k, _t = self.undo_stack.pop()
        self.redo_stack.append((label, self.base, None, 0.0))
        self.apply(a, before)
        self.base = before
        return label

    def redo(self, a: Analysis) -> Optional[str]:
        if not self.redo_stack:
            return None
        label, after, _k, _t = self.redo_stack.pop()
        self.undo_stack.append((label, self.base, None, 0.0))
        self.apply(a, after)
        self.base = after
        return label

    @property
    def undo_label(self) -> Optional[str]:
        return self.undo_stack[-1][0] if self.undo_stack else None

    @property
    def redo_label(self) -> Optional[str]:
        return self.redo_stack[-1][0] if self.redo_stack else None
