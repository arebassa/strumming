"""Adaptador `SongRepository`: el análisis se guarda junto al vídeo, en `<vídeo>.strum.json`, con copias de seguridad."""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Optional

from ..domain.models import Analysis
from ..domain.projects import VERSIONS_DIR, is_in_project

VERSION = 1
BACKUP_EVERY_S = 120        # como mucho una copia con historial cada 2 minutos…
BACKUP_KEEP = 60            # …y se conservan las últimas 60


def sidecar_path(video: str | Path) -> Path:
    video = Path(video)
    return video.with_name(video.name.rsplit(".", 1)[0] + ".strum.json") if "." in video.name \
        else video.with_name(video.name + ".strum.json")


def _stamp() -> str:
    t = time.time()
    return time.strftime("%Y%m%d-%H%M%S", time.localtime(t)) + f"-{int(t * 1000) % 1000:03d}"


def _unique(d: Path, suffix: str = ".strum.json") -> Path:
    """Nombre de copia que no existe todavía (dos copias seguidas no se pisan)."""
    base = _stamp()
    p, i = d / (base + suffix), 1
    while p.exists():
        p = d / f"{base}-{i}{suffix}"
        i += 1
    return p


def backup_dir(video: str | Path, projects_root: Optional[str | Path] = None) -> Path:
    """Carpeta de versiones anteriores de un vídeo: dentro de su proyecto si está en uno; si no, en `Application Support`."""
    if projects_root is not None and is_in_project(Path(video), Path(projects_root)):
        return Path(video).parent / VERSIONS_DIR
    root = Path(os.environ.get("STRUMMING_BACKUP_DIR") or (Path.home() / "Library" / "Application Support" / "strumming" / "backups"))
    video = Path(video).resolve()
    key = hashlib.sha1(str(video).encode()).hexdigest()[:10]
    return root / f"{video.stem}-{key}"


def list_backups(video: str | Path, projects_root: Optional[str | Path] = None) -> list[Path]:
    """Copias con historial, la más reciente primero."""
    d = backup_dir(video, projects_root)
    return sorted(d.glob("*.strum.json"), reverse=True) if d.is_dir() else []


def _counts(raw: bytes) -> tuple[int, int, int]:
    try:
        d = json.loads(raw)
        return len(d.get("strums", [])), len(d.get("chords", [])), sum(1 for c in d.get("chords", []) if c.get("name"))
    except (ValueError, AttributeError):
        return (0, 0, 0)


def _history_backup(path: Path, video: Path, new_data: dict, projects_root=None) -> None:
    """Guarda la versión que se va a sustituir si ha pasado un rato o si el cambio pierde trabajo."""
    try:
        old = path.read_bytes()
        d = backup_dir(video, projects_root)
        d.mkdir(parents=True, exist_ok=True)
        last = list_backups(video, projects_root)
        old_n = _counts(old)
        new_n = (len(new_data.get("strums", [])), len(new_data.get("chords", [])),
                 sum(1 for c in new_data.get("chords", []) if c.get("name")))
        loses = any(n < o for n, o in zip(new_n, old_n))          # menos rasgueos, acordes o nombres
        stale = not last or time.time() - last[0].stat().st_mtime >= BACKUP_EVERY_S
        if not (stale or loses):
            return
        if last and last[0].read_bytes() == old:
            return
        _unique(d).write_bytes(old)
        for extra in list_backups(video, projects_root)[BACKUP_KEEP:]:
            extra.unlink(missing_ok=True)
    except OSError:
        pass


def restore(video: str | Path, backup: Path, projects_root=None) -> Path:
    """Vuelve a una copia con historial (antes guarda la versión actual como copia)."""
    video = Path(video)
    path = sidecar_path(video)
    if path.exists():
        d = backup_dir(video, projects_root); d.mkdir(parents=True, exist_ok=True)
        _unique(d, "-antes-de-restaurar.strum.json").write_bytes(path.read_bytes())
    path.write_bytes(Path(backup).read_bytes())
    return path


def save(analysis: Analysis, video: Optional[str | Path] = None, projects_root=None) -> Path:
    video = Path(video or analysis.video)
    path = sidecar_path(video)
    data = {"version": VERSION, **analysis.to_dict()}
    if path.exists():  # no se pierde el análisis anterior: queda, si toca, como versión anterior
        _history_backup(path, video, data, projects_root)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)
    return path


def load(video: str | Path) -> Optional[Analysis]:
    path = sidecar_path(video)
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return Analysis.from_dict(data)


class JsonSongRepository:
    """Implementa el puerto `SongRepository` con los ficheros `.strum.json`.

    `projects_root` es la carpeta de proyectos actual: los vídeos que están en un proyecto guardan sus versiones anteriores dentro de él."""

    def __init__(self, projects_root: Optional[str | Path] = None):
        self.projects_root = projects_root

    def load(self, video):
        return load(video)

    def save(self, analysis, video=None):
        return save(analysis, video, self.projects_root)

    def location(self, video):
        return sidecar_path(video)

    def backups(self, video):
        return list_backups(video, self.projects_root)

    def backups_dir(self, video):
        return backup_dir(video, self.projects_root)

    def describe_backup(self, backup):
        return _counts(Path(backup).read_bytes())

    def backup_time(self, backup):
        return Path(backup).stat().st_mtime

    def delete_backup(self, backup):
        Path(backup).unlink(missing_ok=True)

    def restore(self, video, backup):
        return restore(video, backup, self.projects_root)
