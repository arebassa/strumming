"""Regla de dependencia de la arquitectura hexagonal (ADR 0003): todo apunta hacia el dominio."""
import ast
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src" / "strumming"
# librerías que el dominio no puede usar (solo numpy y la biblioteca estándar «pura»)
FORBIDDEN_IN_DOMAIN = {"cv2", "librosa", "scipy", "soundfile", "PySide6", "subprocess", "json", "threading", "sklearn", "numba"}


def _imports(path: Path):
    """(módulo absoluto o relativo, nivel) de cada import del fichero."""
    for n in ast.walk(ast.parse(path.read_text())):
        if isinstance(n, ast.Import):
            for a in n.names:
                yield a.name, 0
        elif isinstance(n, ast.ImportFrom):
            yield (n.module or ""), n.level


def test_domain_only_imports_numpy_the_standard_library_and_itself():
    offenders = []
    for f in sorted((SRC / "domain").glob("*.py")):
        for mod, level in _imports(f):
            top = mod.split(".")[0]
            if level == 0 and top in FORBIDDEN_IN_DOMAIN:
                offenders.append(f"{f.name}: import {mod}")
            if level >= 2 or (level == 1 and mod.split(".")[0] not in ("", *(p.stem for p in (SRC / "domain").glob("*.py")))):
                offenders.append(f"{f.name}: sale del dominio con from {'.' * level}{mod}")
            if level == 0 and top == "strumming":
                offenders.append(f"{f.name}: import absoluto de strumming ({mod})")
    assert not offenders, "El dominio depende de algo externo:\n" + "\n".join(offenders)
