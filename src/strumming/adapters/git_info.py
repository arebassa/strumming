"""El commit del código que se está ejecutando, para los metadatos de una exportación."""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Optional


def commit_id() -> Optional[str]:
    """None si no hay Git o la app no corre desde un repositorio (p. ej. el paquete instalado)."""
    try:
        r = subprocess.run(["git", "-C", str(Path(__file__).parent), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    return (r.stdout.strip() or None) if r.returncode == 0 else None
