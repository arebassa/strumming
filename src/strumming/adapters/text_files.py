"""Adaptador del puerto `TextFiles`: archivos de texto planos (UTF-8) en disco."""
from __future__ import annotations

from pathlib import Path


class PlainTextFiles:
    def write(self, path: Path, text: str) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.name + ".part")
        part.write_text(text, encoding="utf-8")
        part.replace(path)
        return path
