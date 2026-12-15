"""Lista de vídeos recientes (se guarda en los ajustes de la aplicación)."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings

MAX_RECENT = 8


class RecentFiles:
    def __init__(self, settings: QSettings):
        self.settings = settings

    def paths(self) -> list:
        r = self.settings.value("recent", [])
        return [r] if isinstance(r, str) else list(r or [])

    def remember(self, path) -> None:
        r = [str(path)] + [x for x in self.paths() if x != str(path)]
        self.settings.setValue("recent", r[:MAX_RECENT])
        self.settings.setValue("last_dir", str(Path(path).parent))

    def forget(self, path) -> None:
        self.settings.setValue("recent", [x for x in self.paths() if x != str(path)])

    def clear(self) -> None:
        self.settings.setValue("recent", [])
