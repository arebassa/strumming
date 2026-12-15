"""¿Está el archivo realmente en este Mac? Los de iCloud Drive pueden estar «solo en la nube» (sin contenido local): abrirlos obliga a
descargarlos y, mientras tanto, el reproductor se queda esperando sin decir nada."""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QProcess

SF_DATALESS = 0x40000000      # indicador de macOS: el archivo existe pero su contenido no está descargado


def is_dataless(path: Path) -> bool:
    try:
        st = os.stat(path)
    except OSError:
        return False
    if getattr(st, "st_flags", 0) & SF_DATALESS:
        return True
    return st.st_size > 0 and st.st_blocks == 0           # sin bloques en disco: nada descargado


def request_download(path: Path) -> None:
    """Pide a iCloud que baje el archivo sin esperar (si la orden no existe, la lectura posterior lo descargará igualmente)."""
    QProcess.startDetached("brctl", ["download", str(path)])
