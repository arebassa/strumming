"""Caso de uso: proyectos (carpeta de una canción con su vídeo y su análisis). Ver «Proyecto» en CONTEXT.md. Sin interfaz."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..domain import projects as P
from .errors import ProjectError
from .ports import ProjectFiles, SongRepository


@dataclass
class ProjectPlan:
    """Lo que ocurriría al crear el proyecto de un vídeo."""
    folder: Path            # carpeta del proyecto (ya numerada si el nombre estaba cogido)
    video: Path             # dónde quedaría el vídeo
    size: int               # bytes del vídeo
    free: int               # bytes libres en el disco de destino
    has_sidecar: bool       # el vídeo ya tiene análisis (se llevará con él)

    @property
    def fits(self) -> bool:
        """¿Cabe una copia del vídeo?"""
        return self.free >= self.size


class Projects:
    def __init__(self, files: ProjectFiles, repository: SongRepository):
        self.files, self.repository = files, repository

    def has_sidecar(self, video: Path) -> bool:
        return self.files.exists(self.repository.location(video))

    def in_project(self, video: Path, root: Path) -> bool:
        return P.is_in_project(video, root)

    def needs_project(self, video: Path, root: Path) -> bool:
        """¿Hay que ofrecer crear un proyecto? Solo con un vídeo fuera de un proyecto y sin análisis al lado."""
        return P.needs_project(video, root, self.has_sidecar(video))

    def video_in(self, folder: Path):
        """El vídeo de la carpeta de un proyecto, o None si no tiene."""
        return next((f for f in self.files.list_files(folder) if P.is_video(f.name)), None)

    def plan(self, video: Path, root: Path) -> ProjectPlan:
        video, root = Path(video), Path(root)
        folder = P.numbered(root, video.stem, self.files.exists)
        return ProjectPlan(folder, folder / video.name, self.files.size(video), self.files.free_bytes(root), self.has_sidecar(video))

    def create(self, video: Path, root: Path, move: bool = False) -> Path:
        """Crea el proyecto del vídeo y devuelve la ruta del vídeo dentro de él.

        Copiar (por defecto) deja el original intacto; mover traslada el vídeo y su análisis. Si algo falla se deshace todo
        y el vídeo original queda donde estaba."""
        video = Path(video)
        plan = self.plan(video, root)
        if not move and not plan.fits:
            raise ProjectError("No hay espacio en el disco para copiar el vídeo. Libera espacio o elige «Mover».")
        pairs = [(video, plan.video)]
        if plan.has_sidecar:
            pairs.append((self.repository.location(video), self.repository.location(plan.video)))
        return self._transfer(plan.folder, pairs, move, plan.video)

    def attach_video(self, folder: Path, stem: str, video: Path, move: bool = False) -> Path:
        """Pone un vídeo dentro de un proyecto ya creado con el nombre de la canción (`stem` + su extensión), para que encaje con su análisis."""
        video = Path(video)
        dest = Path(folder) / (stem + video.suffix)
        if self.files.exists(dest):
            raise ProjectError(f"El proyecto ya tiene un vídeo llamado «{dest.name}».")
        if not move and self.files.free_bytes(folder) < self.files.size(video):
            raise ProjectError("No hay espacio en el disco para copiar el vídeo. Libera espacio o elige «Mover».")
        return self._transfer(None, [(video, dest)], move, dest)

    # ---------- «Nuevo proyecto…»: un proyecto de cero con el nombre elegido ----------
    def name_problem(self, root: Path, name: str):
        """Por qué ese nombre no vale para un proyecto nuevo (vacío, no válido o ya usado), o None si vale."""
        bad = P.name_problem(name)
        if bad:
            return bad
        if self.files.exists(Path(root) / P.clean_name(name)):
            return "Ya existe un proyecto con ese nombre."
        return None

    def can_move_new(self, video: Path, root: Path) -> bool:
        return P.can_move(self.has_sidecar(video), P.is_in_project(video, root))

    def plan_new(self, video: Path, root: Path, name: str) -> ProjectPlan:
        video, root, name = Path(video), Path(root), P.clean_name(name)
        folder = root / name
        return ProjectPlan(folder, folder / (name + video.suffix), self.files.size(video), self.files.free_bytes(root), self.has_sidecar(video))

    def create_new(self, video: Path, root: Path, name: str, move: bool = False) -> Path:
        """Crea un proyecto de cero llamado `name` con el vídeo (copiado, o movido si es un vídeo nuevo) y devuelve su ruta dentro.

        Nunca lleva ningún análisis. Se niega si el nombre no vale o ya existe, o si se pide mover un vídeo con análisis o de otro proyecto."""
        video = Path(video)
        problem = self.name_problem(root, name)
        if problem:
            raise ProjectError(problem)
        if move and not self.can_move_new(video, root):
            raise ProjectError("Un vídeo con análisis o que ya está en un proyecto solo se puede copiar.")
        plan = self.plan_new(video, root, name)
        if not move and not plan.fits:
            raise ProjectError("No hay espacio en el disco para copiar el vídeo. Libera espacio o elige «Mover».")
        return self._transfer(plan.folder, [(video, plan.video)], move, plan.video)

    def _transfer(self, folder, pairs, move: bool, result: Path) -> Path:
        """Copia o mueve cada (origen, destino); si falla algo, deshace lo hecho (y borra la carpeta si la creó él)."""
        done: list[tuple[Path, Path]] = []
        try:
            if folder is not None:
                self.files.make_dir(folder)
            for src, dst in pairs:
                (self.files.move if move else self.files.copy)(src, dst)
                done.append((src, dst))
        except (OSError, ValueError) as e:
            for src, dst in reversed(done):
                try:
                    if move:
                        self.files.move(dst, src)
                    else:
                        self.files.remove_tree(dst)
                except OSError:
                    pass
            if folder is not None:
                try:
                    self.files.remove_tree(folder)
                except OSError:
                    pass
            raise ProjectError(f"No se ha podido crear el proyecto: {e}") from e
        return result
