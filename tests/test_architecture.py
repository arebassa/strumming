"""Regla de dependencia de la arquitectura hexagonal (ADR 0003): todo apunta hacia el dominio.

  domain       → nada propio fuera de domain; solo numpy y la biblioteca estándar «pura»
  application  → solo domain y application
  adapters/    → de salida (ffmpeg, librosa…): application y domain; nunca otro adaptador ni bootstrap
  gui, cli     → de entrada: application, domain y bootstrap; nunca un adaptador de salida directamente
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
# Excepciones por fichero {nombre: {librerías}}: ninguna desde la fase 4
UI_LIB_EXCEPTIONS: dict = {}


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


DRIVING = {"gui", "cli"}          # adaptadores de entrada: pueden usar bootstrap; los de salida, no


def _adapter_files(driving: bool):
    out = []
    for f in _files("adapters"):
        rel = f.relative_to(SRC / PKG / "adapters").parts
        is_driving = rel[0] in DRIVING or rel[0] in {"cli.py"}
        if rel[0] in {"__init__.py"}:
            continue
        if is_driving == driving:
            out.append(f)
    return out


def _adapter_group(f: Path) -> str:
    return f.relative_to(SRC / PKG / "adapters").parts[0].removesuffix(".py")


def test_driven_adapters_only_know_application_and_domain():
    """Los adaptadores de salida no se conocen entre sí, ni conocen la pantalla, ni bootstrap."""
    bad = []
    for f in _adapter_files(driving=False):
        for m in _imports(f):
            lay = _layer_of(m)
            if lay == "bootstrap":
                bad.append(f"{f.name}: importa {m}")
            parts = m.split(".")
            if lay == "adapters" and len(parts) > 2 and parts[2] != _adapter_group(f):
                bad.append(f"{f.name}: importa otro adaptador ({m})")
    assert not bad, "\n".join(bad)


def test_entry_adapters_reach_the_outside_world_only_through_bootstrap():
    """La interfaz gráfica y la línea de órdenes no importan adaptadores de salida (ffmpeg, librosa, OpenCV, JSON…)."""
    offenders = []
    for f in _adapter_files(driving=True):
        for m in _imports(f):
            parts = m.split(".")
            if _layer_of(m) == "adapters" and len(parts) > 2 and parts[2] not in DRIVING | {"cli"}:
                offenders.append(f"{f.name}: importa {m}")
            top = parts[0]
            if top in {"cv2", "librosa", "scipy", "soundfile", "subprocess"} and top not in UI_LIB_EXCEPTIONS.get(f.name, ()):
                offenders.append(f"{f.name}: usa la librería {m}")
    assert not offenders, "Una entrada salta la raíz de composición:\n" + "\n".join(offenders)


def test_nothing_but_bootstrap_and_entries_knows_the_concrete_adapters():
    """Ni dominio ni aplicación importan adaptadores (ya cubierto arriba); y no queda el paquete antiguo `ui/`."""
    assert not (SRC / PKG / "ui").exists() and not (SRC / PKG / "cli.py").exists()


def test_gui_views_do_not_know_the_use_cases():
    """Los paneles y piezas visuales son vistas: no importan bootstrap ni la capa de aplicación (la ventana los conecta)."""
    gui = SRC / PKG / "adapters" / "gui"
    for name in ("panels.py", "widgets.py", "theme.py", "modes.py", "sections_panel.py", "practice_panel.py", "letra_panel.py", "progress_overlay.py", "pulse_panel.py", "pulse_view.py"):
        bad = [m for m in _imports(gui / name) if _layer_of(m) in ("bootstrap", "application")]
        assert not bad, f"{name} importa {bad}"
