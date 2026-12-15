"""Sonido del clic (metrónomo sonoro): un efecto por timbre, con volumen propio, y la preferencia global de ajustes."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, QSettings, QUrl
from PySide6.QtMultimedia import QSoundEffect

from ...domain import click as clickmod
from ...domain.click import ClickSettings
from ...domain.models import Analysis


class ClickPlayer(QObject):
    def __init__(self, settings: QSettings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.fx: dict[str, QSoundEffect] = {}
        self.dir = Path(tempfile.mkdtemp(prefix="strumming_click_"))
        self.global_settings: Optional[ClickSettings] = self._load_default()

    def _load_default(self) -> Optional[ClickSettings]:
        raw = self.settings.value("click_default", "")
        try:
            return ClickSettings.from_dict(json.loads(raw)) if raw else None
        except (TypeError, ValueError):
            return None

    def make_default(self, s: ClickSettings) -> None:
        self.global_settings = s.copy()
        self.settings.setValue("click_default", json.dumps(s.to_dict()))

    def settings_for(self, a: Optional[Analysis]) -> Optional[ClickSettings]:
        """Ajustes que suenan ahora (los de la canción o, si no tiene, la preferencia global), o None sin cuadrícula.
        No se modifican: para editar se copian."""
        g = a.grid if a else None
        if not g:
            return None
        base = a.click or self.global_settings
        if base is not None and (base.beats, base.subs) == (g.beats_per_bar, g.subdivisions) and len(base.cells) == base.per_bar:
            return base
        return clickmod.effective(a.click, self.global_settings, g.beats_per_bar, g.subdivisions)

    def play(self, sound: str, volume: int) -> None:
        if sound == clickmod.SILENCE or volume <= 0:
            return
        fx = self.fx.get(sound)
        if fx is None:
            wav = clickmod.write_wav(self.dir / f"{sound}.wav", clickmod.synth(sound))
            fx = QSoundEffect(self)
            fx.setSource(QUrl.fromLocalFile(str(wav)))
            self.fx[sound] = fx
        fx.setVolume(min(1.0, max(0.0, volume / 100)))
        fx.play()
