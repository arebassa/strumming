"""Gestión de versiones: una sola fuente del número, changes.log al día y el script de publicación."""
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest

import strumming

ROOT = Path(__file__).resolve().parent.parent


def _bump_module():
    spec = importlib.util.spec_from_file_location("bump_version", ROOT / "packaging" / "bump_version.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def test_changes_log_latest_release_matches_the_package_version():
    log = (ROOT / "changes.log").read_text()
    versions = re.findall(r"^## \[(\d+\.\d+\.\d+)\] - \d{4}-\d{2}-\d{2}$", log, re.M)
    assert versions and versions[0] == strumming.__version__
    assert "## [Sin publicar]" in log and log.index("## [Sin publicar]") < log.index(f"## [{versions[0]}]")


def test_about_and_cli_show_the_version(capsys):
    from strumming.adapters import cli
    with pytest.raises(SystemExit):
        cli.main(["--version"])
    assert strumming.__version__ in capsys.readouterr().out
    pyproject = (ROOT / "pyproject.toml").read_text()
    assert 'dynamic = ["version"]' in pyproject and "strumming.__version__" in pyproject


def test_bump_moves_unreleased_notes_into_the_new_version(tmp_path):
    b = _bump_module()
    init = tmp_path / "__init__.py"; init.write_text('__version__ = "0.1.0"\n')
    log = tmp_path / "changes.log"
    log.write_text("# Registro\n\n## [Sin publicar]\n\n### Añadido\n- Algo nuevo\n\n\n## [0.1.0] - 2026-12-15\n\n### Añadido\n- Todo\n")
    b.bump("0.2.0", "2026-12-20", init, log)
    t = log.read_text()
    assert t.index("## [Sin publicar]") < t.index("## [0.2.0] - 2026-12-20") < t.index("## [0.1.0] - 2026-12-15")
    new_section = t[t.index("## [0.2.0]"): t.index("## [0.1.0]")]
    assert "- Algo nuevo" in new_section
    assert "Algo nuevo" not in t[: t.index("## [0.2.0]")]                     # «Sin publicar» queda vacío
    assert b.current_version(init) == "0.2.0"


def test_bump_refuses_empty_notes_old_or_invalid_versions(tmp_path):
    b = _bump_module()
    init = tmp_path / "__init__.py"; init.write_text('__version__ = "0.2.0"\n')
    log = tmp_path / "changes.log"; log.write_text("## [Sin publicar]\n\n\n## [0.2.0] - 2026-12-20\n\n- x\n")
    for v in ("0.3.0", "0.1.0", "abc"):
        with pytest.raises(SystemExit):
            b.bump(v, "2026-12-21", init, log)                                  # vacío / anterior / formato
    assert b.current_version(init) == "0.2.0"
