"""Arranque de la aplicación de escritorio: entorno, ajustes heredados y herramientas externas.

Una app abierta desde el Finder o el Dock no hereda el PATH de la terminal, así que `ffmpeg`, `ffprobe` y `rubberband`
(instalados con Homebrew) no se encontrarían sin añadir sus carpetas."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

TOOLS = ("ffmpeg", "ffprobe", "rubberband")
BREW_DIRS = ("/opt/homebrew/bin", "/usr/local/bin")                       # Apple Silicon e Intel
LEGACY_SETTINGS = Path.home() / "Library" / "Preferences" / "org.python.python.Python.plist"   # cuando se lanzaba con `./strumming`


def bundled_bin_dir() -> Path | None:
    """Carpeta `bin` dentro de la app empaquetada (por si algún día se incluyen las herramientas), o None."""
    base = getattr(sys, "_MEIPASS", None)
    if not base:
        return None
    d = Path(base) / "bin"
    return d if d.is_dir() else None


def prepare_environment() -> None:
    """Añade al PATH las carpetas donde viven las herramientas externas (la incluida en la app primero)."""
    extra = [str(d) for d in ([bundled_bin_dir()] if bundled_bin_dir() else [])] + [d for d in BREW_DIRS if os.path.isdir(d)]
    cur = os.environ.get("PATH", "").split(os.pathsep) if os.environ.get("PATH") else []
    os.environ["PATH"] = os.pathsep.join(extra + [p for p in cur if p not in extra])


def missing_tools() -> list[str]:
    return [t for t in TOOLS if shutil.which(t) is None]


def install_hint(missing: list[str]) -> str:
    pkgs = sorted({"rubberband" if t == "rubberband" else "ffmpeg" for t in missing})
    return (f"Faltan herramientas externas: {', '.join(missing)}.\n\n"
            f"Instálalas con Homebrew desde la Terminal:\n\n    brew install {' '.join(pkgs)}\n\n"
            "y vuelve a abrir Strumming. Sin ellas no se puede analizar, ralentizar ni exportar.")


def migrate_legacy_settings(settings, legacy: Path = LEGACY_SETTINGS) -> int:
    """Primera vez con el nombre propio: copia los ajustes de cuando se lanzaba con Python (posiciones, modo, calidad…).

    No hace nada si ya hay ajustes propios o no existe el antiguo. Devuelve cuántas claves copió."""
    from PySide6.QtCore import QSettings
    if settings.allKeys() or not legacy.is_file():
        return 0
    old = QSettings(str(legacy), QSettings.NativeFormat)
    keys = [k for k in old.allKeys() if not k.startswith(("NS", "Apple", "AK", "com.apple"))]
    for k in keys:
        settings.setValue(k, old.value(k))
    settings.sync()
    return len(keys)
