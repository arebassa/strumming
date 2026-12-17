"""Abrir una carpeta o un archivo en el Finder (con `QProcess`: la interfaz no usa `subprocess`)."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QProcess


def show_folder(path: Path) -> None:
    QProcess.startDetached("open", [str(path)])


def reveal(path: Path) -> None:
    QProcess.startDetached("open", ["-R", str(path)])


def reveal_all(paths: list[Path]) -> None:
    """Muestra varios archivos en el Finder, elegidos todos a la vez."""
    if paths:
        QProcess.startDetached("open", ["-R", *map(str, paths)])


def pretty(path: Path) -> str:
    """Ruta con `~` en lugar de la carpeta personal."""
    p, home = str(path), str(Path.home())
    return "~" + p[len(home):] if p == home or p.startswith(home + "/") else p


def size_text(n: int) -> str:
    for unit, k in (("GB", 1e9), ("MB", 1e6)):
        if n >= k:
            return f"{n / k:.1f} {unit}".replace(".", ",") if unit == "GB" or n < 100 * k else f"{n / k:.0f} {unit}"
    return f"{max(1, round(n / 1e3))} KB" if n else "0 KB"
