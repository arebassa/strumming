"""«Nuevo proyecto…» (PRD 0015): reglas del nombre, caso de uso con ficheros reales y ventana sin pantalla."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path

import pytest
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication, QMessageBox

import strumming.bootstrap as bs
from strumming.adapters.gui.main import MainWindow
from strumming.adapters.gui.projects import CreateProjectDialog, NewProject
from strumming.application.errors import ProjectError
from strumming.domain import projects as P
from strumming.domain.models import Analysis, Chord, Strum


# ───────────── reglas puras ─────────────
def test_name_rules():
    assert P.name_problem("Gloria – sin ajustar") is None
    assert P.name_problem("   ") and P.name_problem("") and P.name_problem("a/b") and P.name_problem("a:b") and P.name_problem(".oculto")
    assert P.clean_name("  Gloria 2 ") == "Gloria 2"


def test_only_a_new_video_can_be_moved():
    assert P.can_move(has_analysis=False, in_project=False)
    assert not P.can_move(True, False) and not P.can_move(False, True)


@pytest.fixture
def env(tmp_path):
    QApplication.instance() or QApplication([])
    w = MainWindow(); w.resize(1000, 800)
    root = tmp_path / "Proyectos"
    w.projects.set_root(root)
    video = tmp_path / "fuera" / "Gloria.mp4"; video.parent.mkdir(); video.write_bytes(b"video" * 200)
    opened = []
    w.open_video = lambda p: opened.append(Path(p))
    yield {"w": w, "root": root, "video": video, "opened": opened, "tmp": tmp_path, "svc": bs.services().projects}
    w.close()


def analysed(video):
    bs.services().repository.save(Analysis("v", 10.0, 30.0, [Strum(1.0)], chords=[Chord(1.0, "C")]), video)


# ───────────── caso de uso con ficheros reales ─────────────
def test_create_new_copies_the_video_with_the_chosen_name_and_nothing_else(env):
    svc, root, video = env["svc"], env["root"], env["video"]
    out = svc.create_new(video, root, "  Gloria – limpia ")
    assert out == root / "Gloria – limpia" / "Gloria – limpia.mp4" and out.read_bytes() == video.read_bytes() and video.exists()
    assert [f.name for f in out.parent.iterdir()] == [out.name]


def test_create_new_from_an_analysed_video_carries_no_analysis_and_leaves_the_original(env):
    svc, root, video = env["svc"], env["root"], env["video"]
    analysed(video)
    before = bs.services().repository.location(video).read_bytes()
    out = svc.create_new(video, root, "Limpia")
    assert [f.name for f in out.parent.iterdir()] == ["Limpia.mp4"]
    assert bs.services().repository.location(video).read_bytes() == before
    inside = svc.create_new(out, root, "Otra")                      # un vídeo de un proyecto también se puede copiar
    assert inside.exists() and out.exists()


def test_create_new_refuses_existing_names_bad_names_and_moving_what_cannot_move(env):
    svc, root, video = env["svc"], env["root"], env["video"]
    svc.create_new(video, root, "Uno")
    for bad in ("Uno", "uno", "", "a/b"):
        with pytest.raises(ProjectError):
            svc.create_new(video, root, bad)
    analysed(video)
    with pytest.raises(ProjectError):
        svc.create_new(video, root, "Dos", move=True)
    assert not (root / "Dos").exists() and video.exists()
    with pytest.raises(ProjectError):
        svc.create_new(root / "Uno" / "Uno.mp4", root, "Tres", move=True)


def test_create_new_can_move_a_new_video(env):
    svc, root, video = env["svc"], env["root"], env["video"]
    out = svc.create_new(video, root, "Movido", move=True)
    assert out.exists() and not video.exists()


def test_create_new_without_room_or_with_a_failure_leaves_nothing(env, monkeypatch):
    svc, root, video = env["svc"], env["root"], env["video"]
    monkeypatch.setattr(svc.files, "free_bytes", lambda p: 1)
    with pytest.raises(ProjectError):
        svc.create_new(video, root, "Sin sitio")
    assert not (root / "Sin sitio").exists()
    monkeypatch.undo()
    monkeypatch.setattr(svc.files, "copy", lambda s, d: (_ for _ in ()).throw(OSError("disco lleno")))
    with pytest.raises(ProjectError):
        svc.create_new(video, root, "Falla")
    assert not (root / "Falla").exists()


# ───────────── ventana sin pantalla ─────────────
def test_menu_entry_is_cmd_n_and_active_without_a_video(env):
    act = env["w"]._acts["Nuevo proyecto…"]
    assert act.shortcut() == QKeySequence(QKeySequence.New) and act.isEnabled() and env["w"].video is None


def dialog(env, video, blocked=None):
    svc = env["svc"]
    info = NewProject(video.stem, svc.name_problem, svc.has_sidecar(video), svc.can_move_new(video, env["root"]), blocked)
    return CreateProjectDialog(video, env["root"], lambda r, n: svc.plan_new(video, r, n or video.stem), lambda c: None, env["w"], new=info)


def test_dialog_new_mode_proposes_the_video_name_and_blocks_existing_empty_and_invalid_names(env):
    video, svc, root = env["video"], env["svc"], env["root"]
    d = dialog(env, video)
    assert d.name_edit.text() == "Gloria" and d.btn_skip.text() == "Cancelar" and d.btn_create.isEnabled() and not d.notice.isVisibleTo(d)
    assert d.dest.text().endswith("Gloria") and d.copy.isChecked() and d.move.isEnabled()
    svc.create_new(video, root, "Gloria")
    d._refresh()                                                              # el diálogo estaba abierto antes de que existiera la carpeta
    for name, ok in (("Gloria", False), ("", False), ("a/b", False), ("Gloria 2", True)):
        d.name_edit.setText(name)
        assert d.btn_create.isEnabled() is ok, name
    d.name_edit.setText("Gloria")
    assert "Ya existe un proyecto" in d.warning.text()
    d.name_edit.setText("Gloria 2")
    assert d.project_name == "Gloria 2" and d.warning.text() == ""            # lo escrito no se numera ni se toca


def test_dialog_warns_and_forbids_moving_when_the_video_has_analysis(env):
    video = env["video"]
    analysed(video)
    d = dialog(env, video)
    assert d.notice.isVisibleTo(d) and "ya tiene análisis" in d.notice.text() and not d.move.isEnabled() and not d.move_video


def test_dialog_blocks_without_room_and_with_an_icloud_only_video(env):
    video, svc = env["video"], env["svc"]
    plan = svc.plan_new(video, env["root"], "Gloria"); plan.free = 1
    info = NewProject("Gloria", svc.name_problem, False, False)
    d = CreateProjectDialog(video, env["root"], lambda r, n: plan, lambda c: None, env["w"], new=info)
    assert not d.btn_create.isEnabled() and "espacio" in d.warning.text()
    d2 = dialog(env, video, blocked="El vídeo está solo en iCloud")
    assert not d2.btn_create.isEnabled() and "iCloud" in d2.warning.text()


def test_new_project_creates_opens_and_leaves_the_origin_alone(env, monkeypatch):
    w, root, video = env["w"], env["root"], env["video"]
    analysed(video)
    monkeypatch.setattr(w.projects, "choose_video", lambda: video)
    monkeypatch.setattr(w.projects, "ask_new", lambda v: (root, "Limpia", False))
    w.projects.new_project()
    new = root / "Limpia" / "Limpia.mp4"
    assert env["opened"] == [new] and [f.name for f in new.parent.iterdir()] == ["Limpia.mp4"] and bs.services().repository.load(video)
    assert "Proyecto creado" in w.status.text()


def test_new_project_cancel_creates_nothing(env, monkeypatch):
    w, root = env["w"], env["root"]
    monkeypatch.setattr(w.projects, "choose_video", lambda: None)
    w.projects.new_project()
    monkeypatch.setattr(w.projects, "choose_video", lambda: env["video"])
    monkeypatch.setattr(w.projects, "ask_new", lambda v: None)
    w.projects.new_project()
    assert not root.exists() and env["opened"] == []


def test_new_project_failure_warns_and_keeps_the_current_project(env, monkeypatch):
    w, root, video = env["w"], env["root"], env["video"]
    warned = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: warned.append(a[2]))
    monkeypatch.setattr(w.projects, "choose_video", lambda: video)
    monkeypatch.setattr(w.projects, "ask_new", lambda v: (root, "Falla", False))
    monkeypatch.setattr(bs.services().projects.files, "copy", lambda s, d: (_ for _ in ()).throw(OSError("disco lleno")))
    w.projects.new_project()
    assert warned and "disco lleno" in warned[0] and env["opened"] == [] and not (root / "Falla").exists()


def test_new_project_is_refused_with_pending_cuts_or_a_running_task(env, monkeypatch):
    w = env["w"]
    picked = []
    monkeypatch.setattr(w.projects, "choose_video", lambda: picked.append(1))
    monkeypatch.setattr(type(w.cutter), "pending", property(lambda self: True))
    w.projects.new_project()
    assert not picked and "recortes" in w.status.text()
    monkeypatch.undo()
    monkeypatch.setattr(w.projects, "choose_video", lambda: picked.append(1))
    w._worker = object()
    w.projects.new_project()
    w._worker = None
    assert not picked and "tarea" in w.status.text() and not env["root"].exists()


def test_the_automatic_dialog_is_unchanged(env):
    video, svc, root = env["video"], env["svc"], env["root"]
    (root / "Gloria").mkdir(parents=True)
    d = CreateProjectDialog(video, root, lambda r: svc.plan(video, r), lambda c: None, env["w"])
    assert d.dest.text().endswith("Gloria 2") and d.btn_skip.text() == "Abrir sin proyecto" and d.windowTitle() == "Crear proyecto"
