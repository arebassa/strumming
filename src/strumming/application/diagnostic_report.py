"""Caso de uso: guardar el informe de depuración (un archivo con el estado de la app) que el usuario adjunta al contar un problema."""
from __future__ import annotations

from pathlib import Path

from .ports import TextFiles


class DiagnosticReport:
    def __init__(self, files: TextFiles):
        self.files = files

    def save(self, path: Path, text: str) -> Path:
        return self.files.write(path, text)
