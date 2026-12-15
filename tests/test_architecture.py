"""Regla de dependencia de la arquitectura hexagonal (ADR 0003): todo apunta hacia el dominio.

  domain       → nada propio fuera de domain; solo numpy y la biblioteca estándar «pura»
  application  → solo domain y application
  adapters     → application y domain; nunca otro adaptador, ni la interfaz, ni bootstrap
  ui, cli      → application, domain y bootstrap; nunca un adaptador de salida directamente
  bootstrap    → es la raíz de composición: lo conoce todo
"""
import ast
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
PKG = "strumming"

# librerías externas prohibidas por capa
IO_LIBS = {"cv2", "librosa", "scipy", "soundfile", "subprocess", "json", "sklearn", "numba"}
DOMAIN_FORBIDDEN = IO_LIBS | {"PySide6", "threading"}
APPLICATION_FORBIDDEN = IO_LIBS | {"PySide6"}
# Excepciones temporales de la fase 2 (se eliminan en la fase 3, cuando la interfaz lea fotogramas mediante un caso de uso)
UI_LIB_EXCEPTIONS = {"roi_dialog.py": {"cv2"}, "main.py": {"subprocess"}}     # «Mostrar en Finder» (fase 4)


def _module_name(path: Path) -> str:
    rel = path.relative_to(SRC).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _imports(path: Path):
    """Módulos absolutos importados por el fichero (los relativos, resueltos)."""
    mod = _module_name(path)
    pkg = mod if path.name == "__init__.py" else mod.rpartition(".")[0]
    for n in ast.walk(ast.parse(path.read_text())):
        if isinstance(n, ast.Import):
            for a in n.names:
                yield a.name
        elif isinstance(n, ast.ImportFrom):
            if n.level == 0:
                yield n.module or ""
            else:
                base = pkg.split(".")
                base = base[: len(base) - (n.level - 1)]
                full = ".".join(base + ([n.module] if n.module else []))
                if n.module:
                    yield full
                else:                                        # «from . import x»: cada nombre puede ser un submódulo
                    for a in n.names:
                        yield f"{full}.{a.name}"


def _files(layer: str):
    d = SRC / PKG / layer
    return sorted(d.rglob("*.py")) if d.is_dir() else []


def _layer_of(module: str):
    parts = module.split(".")
    if parts[0] != PKG:
        return None
    if len(parts) == 1 or parts[1] in ("__init__",):
        return "package"
    return parts[1]


def _violations(layer: str, allowed_layers: set, forbidden_libs: set, extra=lambda f, m: None):
    out = []
    for f in _files(layer):
        for m in _imports(f):
            top = m.split(".")[0]
            if top in forbidden_libs:
                out.append(f"{f.name}: usa la librería {m}")
            lay = _layer_of(m)
            if lay is not None and lay != "package" and lay not in allowed_layers:
                out.append(f"{f.name}: importa {m} (capa «{lay}»)")
            e = extra(f, m)
            if e:
                out.append(e)
    return out


def test_domain_only_imports_numpy_the_standard_library_and_itself():
    bad = _violations("domain", {"domain"}, DOMAIN_FORBIDDEN)
    assert not bad, "El dominio depende de algo externo:\n" + "\n".join(bad)


def test_application_only_depends_on_the_domain():
    bad = _violations("application", {"domain", "application"}, APPLICATION_FORBIDDEN)
    assert not bad, "La capa de aplicación depende de algo que no es dominio:\n" + "\n".join(bad)


def test_adapters_do_not_depend_on_each_other_nor_on_the_screen():
    def other_adapter(f, m):
        if _layer_of(m) == "adapters" and m != _module_name(f):
            return f"{f.name}: importa otro adaptador ({m})"
    bad = _violations("adapters", {"domain", "application", "adapters"}, set(), other_adapter)
    bad = [b for b in bad if "importa otro adaptador" in b or "(capa" in b]
    assert not bad, "Los adaptadores se conocen entre sí o conocen la interfaz:\n" + "\n".join(bad)


def test_entry_adapters_reach_the_outside_world_only_through_bootstrap():
    """La interfaz gráfica y la línea de órdenes no importan adaptadores de salida (ffmpeg, librosa, OpenCV, JSON…)."""
    offenders = []
    for f in _files("ui") + [SRC / PKG / "cli.py"]:
        for m in _imports(f):
            if _layer_of(m) == "adapters":
                offenders.append(f"{f.name}: importa {m}")
            top = m.split(".")[0]
            if top in {"cv2", "librosa", "scipy", "soundfile", "subprocess"} and top not in UI_LIB_EXCEPTIONS.get(f.name, ()):
                offenders.append(f"{f.name}: usa la librería {m}")
    assert not offenders, "Una entrada salta la raíz de composición:\n" + "\n".join(offenders)
