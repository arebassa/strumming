"""Proyecto: la carpeta de una canción (vídeo + análisis) dentro de la carpeta de proyectos. Ver «Proyecto» en CONTEXT.md.

Reglas puras, sin tocar el disco: ¿un vídeo está en un proyecto?, ¿hay que ofrecer crear uno?, nombre de carpeta numerado y el contenido
de un paquete."""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

VIDEO_EXTS = (".mov", ".mp4", ".m4v", ".avi", ".mkv")
VERSIONS_DIR = "Versiones anteriores"           # subcarpeta del proyecto con sus versiones anteriores
ROOT_NAME = "Strumming"                          # carpeta de proyectos por defecto: ~/Documents/Strumming
SIDECAR_SUFFIX = ".strum.json"


def default_root(home: Path) -> Path:
    return Path(home) / "Documents" / ROOT_NAME


def project_of(video: Path, root: Path) -> Optional[Path]:
    """La carpeta del proyecto al que pertenece el vídeo (hija directa de la carpeta de proyectos), o None."""
    video, root = Path(video), Path(root)
    return video.parent if video.parent.parent == root else None


def is_in_project(video: Path, root: Path) -> bool:
    return project_of(video, root) is not None


def needs_project(video: Path, root: Path, has_sidecar: bool) -> bool:
    """True si hay que ofrecer crear un proyecto: el vídeo no está en uno y no tiene análisis al lado."""
    return not has_sidecar and not is_in_project(video, root)


def numbered(parent: Path, name: str, exists: Callable[[Path], bool]) -> Path:
    """`parent/name`, o `parent/name 2`, `name 3`… la primera que no exista."""
    p, i = Path(parent) / name, 2
    while exists(p):
        p = Path(parent) / f"{name} {i}"
        i += 1
    return p


def is_video(name: str) -> bool:
    return name.lower().endswith(VIDEO_EXTS)


def sidecar_stem(names: list[str]) -> Optional[str]:
    """El nombre base de la canción de un paquete (el del `.strum.json` de la raíz), o None si no hay."""
    for n in names:
        if "/" not in n and n.endswith(SIDECAR_SUFFIX):
            return n[: -len(SIDECAR_SUFFIX)]
    return None


def package_video(names: list[str]) -> Optional[str]:
    """El vídeo de la raíz del paquete, si lo trae."""
    return next((n for n in names if "/" not in n and is_video(n)), None)


BAD_NAME_CHARS = "/:\\"


def clean_name(name: str) -> str:
    """El nombre escrito para un proyecto, sin espacios al borde (nunca se numera ni se cambia más)."""
    return (name or "").strip()


def name_problem(name: str) -> Optional[str]:
    """Por qué un nombre no vale para la carpeta de un proyecto (vacío, caracteres no válidos), o None si vale."""
    n = clean_name(name)
    if not n or n in (".", ".."):
        return "Escribe un nombre para el proyecto."
    if any(c in n for c in BAD_NAME_CHARS) or "\x00" in n or n.startswith("."):
        return "El nombre no puede llevar «/», «:» ni «\\» ni empezar por un punto."
    return None


def can_move(has_analysis: bool, in_project: bool) -> bool:
    """Un vídeo solo se puede mover a un proyecto nuevo si no tiene análisis ni está ya en otro proyecto."""
    return not has_analysis and not in_project
