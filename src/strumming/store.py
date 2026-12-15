"""Persistencia del análisis junto al vídeo: `<vídeo>.strum.json`."""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Optional

from .domain.models import Analysis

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


def backup_dir(video: str | Path) -> Path:
    """Carpeta de copias con historial de un vídeo (fuera de la carpeta del vídeo)."""
    root = Path(os.environ.get("STRUMMING_BACKUP_DIR") or (Path.home() / "Library" / "Application Support" / "strumming" / "backups"))
    video = Path(video).resolve()
    key = hashlib.sha1(str(video).encode()).hexdigest()[:10]
    return root / f"{video.stem}-{key}"


def list_backups(video: str | Path) -> list[Path]:
    """Copias con historial, la más reciente primero."""
    d = backup_dir(video)
    return sorted(d.glob("*.strum.json"), reverse=True) if d.is_dir() else []


def _counts(raw: bytes) -> tuple[int, int, int]:
    try:
        d = json.loads(raw)
        return len(d.get("strums", [])), len(d.get("chords", [])), sum(1 for c in d.get("chords", []) if c.get("name"))
    except (ValueError, AttributeError):
        return (0, 0, 0)


def _history_backup(path: Path, video: Path, new_data: dict) -> None:
    """Guarda la versión que se va a sustituir si ha pasado un rato o si el cambio pierde trabajo."""
    try:
        old = path.read_bytes()
        d = backup_dir(video)
        d.mkdir(parents=True, exist_ok=True)
        last = list_backups(video)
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
        for extra in list_backups(video)[BACKUP_KEEP:]:
            extra.unlink(missing_ok=True)
    except OSError:
        pass


def restore(video: str | Path, backup: Path) -> Path:
    """Vuelve a una copia con historial (antes guarda la versión actual como copia)."""
    video = Path(video)
    path = sidecar_path(video)
    if path.exists():
        d = backup_dir(video); d.mkdir(parents=True, exist_ok=True)
        _unique(d, "-antes-de-restaurar.strum.json").write_bytes(path.read_bytes())
    path.write_bytes(Path(backup).read_bytes())
    return path


def save(analysis: Analysis, video: Optional[str | Path] = None) -> Path:
    video = Path(video or analysis.video)
    path = sidecar_path(video)
    data = {"version": VERSION, **analysis.to_dict()}
    if path.exists():  # no se pierde el análisis anterior: queda una copia (y un historial aparte)
        _history_backup(path, video, data)
        bak = path.with_name(path.name + ".bak")
        try:
            bak.write_bytes(path.read_bytes())
        except OSError:
            pass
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


def merge_keep_manual(new: Analysis, old: Optional[Analysis], tol: float = 0.05) -> Analysis:
    """Al volver a analizar, conserva las correcciones manuales previas."""
    if old is None:
        return new
    manual = [s for s in old.strums if s.manual]
    kept = [s for s in new.strums
            if not any(abs(s.time - m.time) <= tol for m in manual)]
    new.strums = sorted(kept + manual, key=lambda s: s.time)
    if old.grid:
        new.grid = old.grid
    new.chords = list(old.chords)     # los acordes no dependen de los rasgueos detectados
    new.start = old.start             # ni el inicio de la canción que fijó el usuario
    new.click = old.click             # ni los ajustes del clic
    return new
