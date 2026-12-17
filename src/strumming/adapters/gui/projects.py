"""Proyectos en la interfaz: diálogo «Crear proyecto», ajustes de la carpeta de proyectos, y la entrada a las versiones anteriores y a los paquetes.
Ver «Proyecto» y «Versión anterior» en CONTEXT.md y el PRD 0012."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QRadioButton,
                               QVBoxLayout)

from ... import bootstrap
from ...application.errors import ProjectError
from ...domain.projects import VIDEO_EXTS, default_root
from . import diagnostics, finder
from .settings_dialog import SettingsDialog
from .workers import PackageWorker


@dataclass
class NewProject:
    """Lo que el diálogo necesita saber para funcionar en modo «Nuevo proyecto…» (ver el PRD 0015)."""
    name: str                                            # nombre propuesto (el del vídeo)
    check: Callable[[Path, str], Optional[str]]          # (carpeta de proyectos, nombre) -> por qué no vale, o None
    has_analysis: bool = False                           # el vídeo ya tiene análisis (al lado o por estar en un proyecto)
    can_move: bool = True
    blocked: Optional[str] = None                        # motivo por el que no se puede crear (p. ej. vídeo solo en iCloud)


class CreateProjectDialog(QDialog):
    """«<vídeo> es un vídeo nuevo»: crear su proyecto copiando (por defecto) o moviendo el vídeo, o abrirlo sin proyecto.

    `plan_for(carpeta de proyectos) -> ProjectPlan`; `choose_root(actual) -> carpeta | None` abre el selector de «Cambiar carpeta…»."""

    def __init__(self, video: Path, root: Path, plan_for: Callable, choose_root: Callable, parent=None, new: Optional[NewProject] = None):
        super().__init__(parent)
        self.new = new
        self.setWindowTitle("Nuevo proyecto" if new else "Crear proyecto")
        self.root, self._plan_for, self._choose = Path(root), plan_for, choose_root
        if new:      # en modo «Nuevo» `plan_for(carpeta, nombre)`; el nombre se elige y nunca se numera solo
            t = QLabel(f"<b>Nuevo proyecto con «{video.name}»</b>")
            q = QLabel("Se crea un proyecto con su propia copia del vídeo y empieza de cero, sin análisis.")
        else:
            t = QLabel(f"<b>«{video.name}» es un vídeo nuevo</b>")
            q = QLabel("¿Quieres crear un proyecto para esta canción? Reúne el vídeo y su análisis (acordes, secciones, letra) en una carpeta.")
        t.setStyleSheet("font-size:15px")
        q.setWordWrap(True); q.setObjectName("muted")
        self.name_edit = QLineEdit(new.name if new else ""); self.name_head = QLabel("NOMBRE"); self.name_head.setObjectName("sect")
        self.notice = QLabel("Este vídeo ya tiene análisis. El proyecto nuevo empezará de cero: no se lleva ninguno.")
        self.notice.setWordWrap(True); self.notice.setStyleSheet("color:#e5a45c")
        head = QLabel("SE CREARÁ EN"); head.setObjectName("sect")
        self.dest = QLineEdit(); self.dest.setReadOnly(True)
        self.btn_folder = QPushButton("Cambiar carpeta…")
        row = QHBoxLayout(); row.addWidget(self.dest, 1); row.addWidget(self.btn_folder)
        self.copy, self.move = QRadioButton(), QRadioButton("Mover el vídeo — no se duplica, deja de estar donde está")
        self.copy.setChecked(True)
        self.warning = QLabel(); self.warning.setWordWrap(True); self.warning.setStyleSheet("color:#e5a45c")
        self.btn_skip, self.btn_create = QPushButton("Cancelar" if new else "Abrir sin proyecto"), QPushButton("Crear proyecto")
        self.btn_create.setDefault(True)
        bottom = QHBoxLayout(); bottom.addStretch(); bottom.addWidget(self.btn_skip); bottom.addWidget(self.btn_create)
        lay = QVBoxLayout(self); lay.setContentsMargins(20, 16, 20, 16); lay.setSpacing(8)
        for w in (t, q):
            lay.addWidget(w)
        if new:
            lay.addSpacing(6); lay.addWidget(self.name_head); lay.addWidget(self.name_edit)
            self.notice.setVisible(new.has_analysis)
            lay.addWidget(self.notice)
        lay.addSpacing(6); lay.addWidget(head); lay.addLayout(row); lay.addSpacing(4)
        lay.addWidget(self.copy); lay.addWidget(self.move); lay.addWidget(self.warning); lay.addSpacing(8); lay.addLayout(bottom)
        self.btn_skip.clicked.connect(self.reject); self.btn_create.clicked.connect(self.accept)
        self.btn_folder.clicked.connect(self.change_folder)
        self.copy.toggled.connect(self._refresh)
        self.name_edit.textChanged.connect(self._refresh)
        if new and not new.can_move:
            self.move.setEnabled(False)
        self.setMinimumWidth(540)
        self._refresh()

    @property
    def move_video(self) -> bool:
        return self.move.isChecked()

    def change_folder(self) -> None:
        p = self._choose(self.root)
        if p:
            self.root = Path(p)
            self._refresh()

    @property
    def project_name(self) -> str:
        return self.name_edit.text().strip()

    def _refresh(self, *_) -> None:
        plan = self._plan_for(self.root, self.project_name) if self.new else self._plan_for(self.root)
        self.plan = plan
        self.dest.setText(finder.pretty(plan.folder)); self.dest.setToolTip(str(plan.folder))
        self.copy.setText(f"Copiar el vídeo ({finder.size_text(plan.size)}) — el original no se toca")
        blocked = self.copy.isChecked() and not plan.fits
        msgs = []
        if blocked:
            msgs.append(f"No hay espacio para copiar el vídeo ({finder.size_text(plan.size)}; libres {finder.size_text(plan.free)}). "
                        + ("Cambia de carpeta." if self.new and not self.new.can_move else "Elige «Mover» o cambia de carpeta."))
        problem = self.new.check(self.root, self.project_name) if self.new else None
        if problem:
            msgs.append(problem)
        if self.new and self.new.blocked:
            msgs.append(self.new.blocked)
        self.warning.setText("\n".join(msgs))
        self.btn_create.setEnabled(not blocked and not problem and not (self.new and self.new.blocked))


class ProjectsController:
    """Une la ventana principal con los casos de uso de proyectos, versiones y paquetes."""

    ROOT_KEY = "projects/root"

    def __init__(self, win):
        self.win = win
        self._pkg_worker = None
        bootstrap.set_projects_root(self.root())

    # ---------- carpeta de proyectos ----------
    def root(self) -> Path:
        v = self.win.settings.value(self.ROOT_KEY)
        return Path(str(v)) if v else default_root(Path.home())

    def set_root(self, path: Path) -> Path:
        self.win.settings.setValue(self.ROOT_KEY, str(path))
        return bootstrap.set_projects_root(path)

    def open_settings(self) -> None:
        SettingsDialog(self.root, self.set_root, self.win).exec()

    # ---------- abrir un vídeo: ofrecer crear el proyecto ----------
    def ask_create(self, video: Path) -> Optional[tuple[Path, bool]]:
        """Enseña el diálogo. Devuelve (carpeta de proyectos, mover) o None si se elige «Abrir sin proyecto»."""
        projects = bootstrap.services().projects

        def choose(current: Path):
            start = current
            while not start.is_dir() and start != start.parent:
                start = start.parent
            p = QFileDialog.getExistingDirectory(self.win, "Carpeta de proyectos", str(start))
            return Path(p) if p else None
        dlg = CreateProjectDialog(video, self.root(), lambda r: projects.plan(video, r), choose, self.win)
        if dlg.exec() != QDialog.Accepted:
            return None
        return dlg.root, dlg.move_video

    # ---------- «Nuevo proyecto…» (PRD 0015) ----------
    def choose_video(self) -> Optional[Path]:
        """Selector de vídeo de «Nuevo proyecto…»: arranca en el vídeo abierto."""
        w = self.win
        start = str(w.video) if w.video else str(w.settings.value("last_dir", str(Path.home())))
        p, _ = QFileDialog.getOpenFileName(w, "Nuevo proyecto: elige el vídeo", start,
                                           "Vídeo (" + " ".join("*" + x for x in VIDEO_EXTS) + ")")
        return Path(p) if p else None

    def ask_new(self, video: Path) -> Optional[tuple[Path, str, bool]]:
        """Diálogo en modo «Nuevo». Devuelve (carpeta de proyectos, nombre, mover) o None si se cancela."""
        from . import icloud
        projects = bootstrap.services().projects
        analysed = projects.has_sidecar(video)

        def choose(current: Path):
            start = current
            while not start.is_dir() and start != start.parent:
                start = start.parent
            p = QFileDialog.getExistingDirectory(self.win, "Carpeta de proyectos", str(start))
            return Path(p) if p else None
        info = NewProject(video.stem, projects.name_problem, analysed, projects.can_move_new(video, self.root()),
                          "El vídeo está solo en iCloud: descárgalo antes de crear el proyecto." if icloud.is_dataless(video) else None)
        dlg = CreateProjectDialog(video, self.root(), lambda r, n: projects.plan_new(video, r, n or video.stem), choose, self.win, new=info)
        if dlg.exec() != QDialog.Accepted:
            return None
        return dlg.root, dlg.project_name, dlg.move_video

    def new_project(self) -> None:
        """Archivo ▸ «Nuevo proyecto…»: elige un vídeo y crea un proyecto de cero con el nombre que se elija; luego lo abre."""
        w = self.win
        if w.cutter.pending:
            w.status.setText("Hay recortes sin aplicar: aplícalos o quítalos antes de crear un proyecto.")
            diagnostics.LOG.add("acción", "nuevo proyecto: rechazado, hay recortes sin aplicar")
            return
        if w._worker is not None:
            w.status.setText("Hay una tarea en curso: espera a que termine antes de crear un proyecto.")
            diagnostics.LOG.add("acción", "nuevo proyecto: rechazado, hay una tarea en curso")
            return
        video = self.choose_video()
        if video is None:
            return
        answer = self.ask_new(video)
        if answer is None:
            return
        root, name, move = answer
        if root != self.root():
            self.set_root(root)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        w.status.setText("Creando el proyecto…"); QApplication.processEvents()
        try:
            new = bootstrap.services().projects.create_new(video, root, name, move)
        except ProjectError as e:
            QApplication.restoreOverrideCursor()
            diagnostics.LOG.add("acción", f"nuevo proyecto «{name}» con {video.name}: falló ({e})")
            QMessageBox.warning(w, "Strumming", str(e))
            return
        QApplication.restoreOverrideCursor()
        diagnostics.LOG.add("acción", f"nuevo proyecto «{name}» con {video.name} ({'movido' if move else 'copiado'}): {new}")
        w.open_video(new)
        w.status.setText(f"Proyecto creado en {finder.pretty(new.parent)}")

    def request_open(self, path) -> None:
        """Abrir un vídeo elegido por la persona. Si es nuevo (fuera de un proyecto y sin análisis al lado) ofrece crear su proyecto."""
        from . import icloud
        path = Path(path)
        w = self.win
        if not path.is_file() or icloud.is_dataless(path) or not bootstrap.services().projects.needs_project(path, self.root()):
            w.open_video(path)
            return
        answer = self.ask_create(path)
        if answer is None:
            w.open_video(path)
            return
        root, move = answer
        if root != self.root():
            self.set_root(root)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        w.status.setText("Creando el proyecto…"); QApplication.processEvents()
        try:
            new = bootstrap.services().projects.create(path, root, move)
        except ProjectError as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(w, "Strumming", f"{e}\n\nEl vídeo se abrirá sin proyecto.")
            w.open_video(path)
            return
        QApplication.restoreOverrideCursor()
        w.open_video(new)
        w.status.setText(f"Proyecto creado en {finder.pretty(new.parent)}")

    # ---------- versiones anteriores ----------
    def refresh_actions(self) -> None:
        w = self.win
        has_video = w.video is not None
        w._acts["Versiones anteriores…"].setEnabled(has_video)
        saved = has_video and bootstrap.services().projects.has_sidecar(w.video)
        act = w._acts["Exportar paquete…"]
        act.setEnabled(saved)
        act.setToolTip("Guarda el análisis y las versiones anteriores en un .zip" if saved else "Esta canción aún no tiene análisis guardado.")

    def open_versions(self) -> None:
        from .versions import VersionsDialog
        w = self.win
        if w.video is None:
            w.status.setText("Abre un vídeo primero.")
            return
        VersionsDialog(w, bootstrap.services().versions, w.video, self.reload_after_restore).exec()

    def reload_after_restore(self) -> None:
        """Tras restaurar una versión: vuelve a leer el análisis del disco y lo enseña."""
        w = self.win
        a = bootstrap.services().songs.open(w.video)
        if a is not None:
            w.set_analysis(a, keep_history=False)

    # ---------- paquetes ----------
    def export_package(self) -> None:
        from .package_ui import PackageExportDialog
        w = self.win
        svc = bootstrap.services()
        if w.video is None or not svc.projects.has_sidecar(w.video):
            w.status.setText("Esta canción aún no tiene análisis guardado.")
            return
        dlg = PackageExportDialog(w.video.stem, lambda inc: svc.package.size(w.video, inc), w)
        if dlg.exec() != QDialog.Accepted:
            return
        default = w.video.with_name(f"{w.video.stem}.zip")
        path, _ = QFileDialog.getSaveFileName(w, "Guardar el paquete", str(default), "Paquete (*.zip)")
        if not path:
            return
        video, dest, include = w.video, Path(path if path.lower().endswith(".zip") else path + ".zip"), dlg.include_video
        self._run_package("Exportando el paquete", "Comprimiendo…",
                          lambda progress, cancel: svc.package.export(video, dest, include, progress, cancel), self._exported)

    def _exported(self, out: Path) -> None:
        self.win.status.setText(f"Paquete guardado en {out.name}")
        finder.reveal(out)

    # ---------- trabajo en segundo plano de los paquetes (el progreso sale sobre el vídeo) ----------
    def _run_package(self, title: str, phase: str, job, on_done) -> None:
        w = self.win
        if self._pkg_worker is not None:
            w.status.setText("Ya hay un paquete en marcha.")
            return
        worker = PackageWorker(job, phase, w)
        w.tasks.begin(title, cancel=worker.cancel)
        worker.progress.connect(lambda m, f: (w.status.setText(m), w.tasks.progress(m, f)))
        worker.done.connect(lambda out: (self._package_finished(), on_done(out)))
        worker.failed.connect(lambda msg: (self._package_finished(), QMessageBox.warning(w, "Strumming", msg)))
        worker.cancelled.connect(lambda: (self._package_finished(), w.status.setText("Cancelado.")))
        worker.finished.connect(worker.deleteLater)
        self._pkg_worker = worker
        worker.start()

    def _package_finished(self) -> None:
        self._pkg_worker = None
        self.win.tasks.end()

    def ask_existing(self, folder: Path) -> Optional[str]:
        """Ya tienes esa canción: 'importar' (como copia numerada), 'abrir' (la existente) o None (cancelar)."""
        box = QMessageBox(QMessageBox.Question, "Importar proyecto", f"Ya tienes «{folder.name}» en tu carpeta de proyectos.", parent=self.win)
        imp = box.addButton("Importar como copia", QMessageBox.AcceptRole)
        opn = box.addButton("Abrir la existente", QMessageBox.ActionRole)
        box.addButton("Cancelar", QMessageBox.RejectRole)
        box.exec()
        return "importar" if box.clickedButton() is imp else "abrir" if box.clickedButton() is opn else None

    def ask_video(self, stem: str) -> Optional[tuple[Path, bool]]:
        """El paquete no trae vídeo: pide el de la canción y si se copia o se mueve. None si no lo tienes."""
        w = self.win
        p, _ = QFileDialog.getOpenFileName(w, f"El paquete no trae el vídeo. Elige el de «{stem}»", str(Path.home()),
                                           "Vídeo (" + " ".join("*" + x for x in VIDEO_EXTS) + ")")
        if not p:
            return None
        box = QMessageBox(QMessageBox.Question, "Vídeo del proyecto", "¿Copiar o mover el vídeo al proyecto?", parent=w)
        c = box.addButton("Copiar", QMessageBox.AcceptRole); m = box.addButton("Mover", QMessageBox.ActionRole)
        box.addButton("Cancelar", QMessageBox.RejectRole)
        box.exec()
        return None if box.clickedButton() not in (c, m) else (Path(p), box.clickedButton() is m)

    def import_package(self) -> None:
        w = self.win
        svc = bootstrap.services()
        src, _ = QFileDialog.getOpenFileName(w, "Importar proyecto", str(Path.home()), "Paquete (*.zip)")
        if not src:
            return
        root = self.root()
        try:
            existing = svc.package.existing(Path(src), root)
            if existing is not None:
                choice = self.ask_existing(existing)
                if choice is None:
                    return
                if choice == "abrir":
                    video = svc.projects.video_in(existing)
                    if video is not None:
                        w.open_video(video)
                    else:
                        w.status.setText(f"«{existing.name}» no tiene vídeo: ponlo en su carpeta con el nombre de la canción.")
                    return
        except ProjectError as e:
            QMessageBox.warning(w, "Strumming", str(e))
            return
        self._run_package("Importando el proyecto", "Descomprimiendo…",
                          lambda progress, cancel: svc.package.import_package(Path(src), root, progress, cancel), self._imported)

    def _imported(self, got) -> None:
        w = self.win
        svc = bootstrap.services()
        video = got.video
        try:
            if video is None:
                answer = self.ask_video(got.stem)
                if answer is not None:
                    video = svc.projects.attach_video(got.folder, got.stem, answer[0], answer[1])
        except ProjectError as e:
            QMessageBox.warning(w, "Strumming", str(e))
            return
        if video is None:
            w.status.setText(f"Proyecto importado en {finder.pretty(got.folder)}, sin vídeo: pon el vídeo en esa carpeta con el nombre «{got.stem}» y ábrelo.")
            return
        w.open_video(video)
        w.status.setText(f"Proyecto importado en {finder.pretty(got.folder)}")
