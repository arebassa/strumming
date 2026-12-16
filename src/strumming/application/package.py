"""Caso de uso: paquete de una canción (`.zip` con su análisis y sus versiones anteriores; el vídeo, solo si se pide). Sin interfaz."""
from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from ..domain import projects as P
from .errors import Cancelled, ProjectError
from .ports import Archive, ProjectFiles, SongRepository


@dataclass
class Imported:
    folder: Path              # carpeta del proyecto creada
    stem: str                 # nombre base de la canción (el de su `.strum.json`)
    video: Optional[Path]     # el vídeo, si el paquete lo traía; None si hay que pedirlo


class SongPackage:
    def __init__(self, files: ProjectFiles, archive: Archive, repository: SongRepository):
        self.files, self.archive, self.repository = files, archive, repository

    def entries(self, video: Path, include_video: bool) -> list[tuple[Path, str]]:
        sidecar = self.repository.location(video)
        if not self.files.exists(sidecar):
            raise ProjectError("Esta canción aún no tiene análisis guardado: no hay nada que empaquetar.")
        out = [(sidecar, sidecar.name)]
        folder = self.repository.backups_dir(video)
        out += [(f, f"{P.VERSIONS_DIR}/{f.name}") for f in self.files.list_files(folder)]
        if include_video:
            out.append((Path(video), Path(video).name))
        return out

    def size(self, video: Path, include_video: bool) -> int:
        """Bytes que sumará el paquete antes de comprimir (cota superior del tamaño final)."""
        return sum(self.files.size(p) for p, _ in self.entries(video, include_video))

    def export(self, video: Path, dest: Path, include_video: bool = False, progress: Optional[Callable[[float], None]] = None,
               cancel: Optional[threading.Event] = None) -> Path:
        try:
            return self.archive.pack(Path(dest), self.entries(video, include_video), progress, cancel)
        except OSError as e:
            raise ProjectError(f"No se ha podido guardar el paquete: {e}") from e

    def _stem(self, src: Path) -> str:
        try:
            stem = P.sidecar_stem(self.archive.names(src))
        except (OSError, ValueError) as e:
            raise ProjectError(f"No se puede leer el paquete: {e}") from e
        if stem is None:
            raise ProjectError("Este archivo no es un paquete de Strumming (no trae ningún análisis).")
        return stem

    def existing(self, src: Path, root: Path) -> Optional[Path]:
        """La carpeta de proyecto con el nombre de la canción del paquete, si ya la tienes."""
        folder = Path(root) / self._stem(src)
        return folder if self.files.exists(folder) else None

    def import_package(self, src: Path, root: Path, progress: Optional[Callable[[float], None]] = None,
                       cancel: Optional[threading.Event] = None) -> Imported:
        """Descomprime el paquete en una carpeta nueva de la carpeta de proyectos (numerada si el nombre ya existe)."""
        stem = self._stem(src)
        names = self.archive.names(src)
        folder = P.numbered(Path(root), stem, self.files.exists)
        try:
            self.archive.unpack(src, folder, progress, cancel)
        except Cancelled:
            self.files.remove_tree(folder)                  # cancelado: no queda la carpeta a medias
            raise
        except (OSError, ValueError) as e:
            try:
                self.files.remove_tree(folder)
            except OSError:
                pass
            raise ProjectError(f"No se ha podido importar el paquete: {e}") from e
        v = P.package_video(names)
        return Imported(folder, stem, folder / v if v else None)
