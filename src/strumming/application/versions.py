"""Caso de uso: versiones anteriores de una canción (ver, restaurar, borrar). Ver «Versión anterior» en CONTEXT.md."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .ports import SongRepository

BEFORE_RESTORE = "-antes-de-restaurar"


@dataclass
class VersionInfo:
    backup: object          # la copia, tal como la entiende el repositorio
    when: float             # segundos desde 1970
    strums: int
    chords: int             # cambios de acorde
    named: int              # cambios de acorde con nombre
    before_restore: bool    # se guardó justo antes de restaurar otra (si no, es automática)


class Versions:
    def __init__(self, repository: SongRepository):
        self.repository = repository

    def list(self, video: Path) -> list[VersionInfo]:
        """Versiones anteriores de la canción, la más reciente primero."""
        out = []
        for b in self.repository.backups(video):
            strums, chords, named = self.repository.describe_backup(b)
            out.append(VersionInfo(b, self.repository.backup_time(b), strums, chords, named, BEFORE_RESTORE in Path(b).name))
        return out

    def restore(self, video: Path, version: VersionInfo) -> Path:
        """Vuelve a esa versión; antes guarda la actual como otra versión, así que restaurar se puede deshacer."""
        return self.repository.restore(video, version.backup)

    def delete(self, version: VersionInfo) -> None:
        self.repository.delete_backup(version.backup)

    def delete_all(self, video: Path) -> int:
        n = 0
        for v in self.list(video):
            self.delete(v)
            n += 1
        return n

    def folder(self, video: Path) -> Path:
        return self.repository.backups_dir(video)
