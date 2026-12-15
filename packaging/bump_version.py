"""Publica una versión: pasa lo de «Sin publicar» de changes.log a su sección y actualiza el número de versión.

Uso: python packaging/bump_version.py 0.2.0 [--date AAAA-MM-DD]
Después: packaging/build_app.sh --install  (construye y instala la app con esa versión)."""
from __future__ import annotations

import argparse
import datetime
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UNRELEASED = "## [Sin publicar]"


def current_version(init: Path) -> str:
    return re.search(r'__version__ = "([^"]+)"', init.read_text()).group(1)


def bump(version: str, date: str, init: Path, log: Path) -> None:
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise SystemExit(f"Versión no válida: {version!r} (usa MAYOR.MENOR.PARCHE, p. ej. 0.2.0)")
    old = current_version(init)
    key = lambda v: tuple(int(x) for x in v.split("."))
    if key(version) <= key(old):
        raise SystemExit(f"La versión {version} no es posterior a la actual ({old}).")
    text = log.read_text()
    i = text.find(UNRELEASED)
    if i < 0:
        raise SystemExit(f"No encuentro «{UNRELEASED}» en {log.name}.")
    j = text.find("\n## [", i + len(UNRELEASED))
    body = text[i + len(UNRELEASED): j if j >= 0 else len(text)]
    if not body.strip():
        raise SystemExit("«Sin publicar» está vacío: anota antes los cambios de esta versión.")
    new = f"{UNRELEASED}\n\n\n## [{version}] - {date}{body.rstrip()}\n\n"
    text = text[:i] + new + (text[j:].lstrip("\n") if j >= 0 else "")
    log.write_text(text.rstrip("\n") + "\n")
    init.write_text(re.sub(r'__version__ = "[^"]+"', f'__version__ = "{version}"', init.read_text(), count=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("version")
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    a = ap.parse_args()
    bump(a.version, a.date, ROOT / "src" / "strumming" / "__init__.py", ROOT / "changes.log")
    print(f"Versión {a.version} publicada en changes.log y en src/strumming/__init__.py")
