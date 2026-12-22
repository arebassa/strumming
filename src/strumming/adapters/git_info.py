"""El estado en Git del código que se está ejecutando, para los metadatos de una exportación."""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Optional

_HERE = Path(__file__).parent


def _git(folder: Path, *args: str) -> Optional[str]:
    """La salida de la orden, o None si no hay Git o `folder` no está en un repositorio (p. ej. el paquete instalado)."""
    try:
        r = subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def commit_id(folder: Path = _HERE) -> Optional[str]:
    return _git(folder, "rev-parse", "HEAD") or None


def is_dirty(folder: Path = _HERE) -> Optional[bool]:
    """Si hay cambios sin commitear, contando archivos nuevos (no los ignorados); None si no se puede saber."""
    out = _git(folder, "--no-optional-locks", "status", "--porcelain", "--untracked-files=normal")
    return None if out is None else bool(out)
