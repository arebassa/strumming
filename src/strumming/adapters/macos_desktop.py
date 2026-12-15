"""Adaptador `Desktop` para macOS: mostrar un archivo en el Finder."""
from __future__ import annotations

import subprocess
from pathlib import Path


class MacDesktop:
    def reveal(self, path: Path) -> None:
        subprocess.run(["open", "-R", str(path)])
