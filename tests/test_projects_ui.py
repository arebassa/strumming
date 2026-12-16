"""Proyectos en la interfaz (PRD 0012), sin pantalla: Ajustes, «Crear proyecto», versiones anteriores, paquetes y la letra."""
import os
import time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path

import pytest
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

import strumming.bootstrap as bs
from strumming.adapters.gui import finder
from strumming.adapters.gui.main import MainWindow
from strumming.adapters.gui.package_ui import PackageExportDialog
from strumming.adapters.gui.projects import CreateProjectDialog
from strumming.adapters.gui.settings_dialog import SettingsDialog
from strumming.adapters.gui.versions import VersionsDialog
from strumming.domain.models import Analysis, Chord, Strum


@pytest.fixture
def env(tmp_path):
    QApplication.instance() or QApplication([])
    w = MainWindow(); w.resize(1000, 800)
    root = tmp_path / "Proyectos"
    w.projects.set_root(root)
    video = tmp_path / "fuera" / "Quan.mp4"; video.parent.mkdir(); video.write_bytes(b"not a real video" * 100)
    opened = []
    w.open_video = lambda p: opened.append(Path(p))                     # no hace falta reproducir nada
    yield {"w": w, "root": root, "video": video, "opened": opened, "tmp": tmp_path}
    w.close()


def song(n=3):
    return Analysis("v", 10.0, 30.0, [Strum(1.0)], chords=[Chord(float(i + 1), "Am") for i in range(n)])


# ───────────── Ajustes ─────────────
def test_settings_action_is_cmd_comma_and_shows_the_default_folder_without_creating_it(tmp_path):
    QApplication.instance() or QApplication([])
    w = MainWindow()
    act = w._acts["Ajustes…"]
    assert act.shortcut() == QKeySequence(QKeySequence.Preferences)
    w.settings.remove(w.projects.ROOT_KEY)
    assert w.projects.root() == Path.home() / "Documents" / "Strumming"
    d = SettingsDialog(w.projects.root, w.projects.set_root, w)
    assert d.edit.text() == "~/Documents/Strumming" or d.edit.text().endswith("Strumming")
    if not w.projects.root().exists():
        assert not d.btn_finder.isEnabled() and not w.projects.root().exists()      # mirar los ajustes no crea nada
    w.close()


def test_changing_the_folder_is_remembered_across_windows(env, tmp_path, monkeypatch):
    w = env["w"]
    new = tmp_path / "Otra"
    monkeypatch.setattr("strumming.adapters.gui.settings_dialog.QFileDialog.getExistingDirectory", lambda *a, **k: str(new))
    d = SettingsDialog(w.projects.root, w.projects.set_root, w)
    d.change()
    assert w.projects.root() == new and bs.projects_root() == new
    w2 = MainWindow()
    assert w2.projects.root() == new                                   # se recuerda al volver a abrir la app
    w2.close()


def test_show_in_finder_opens_the_folder(env, monkeypatch):
    env["root"].mkdir()
    calls = []
    monkeypatch.setattr(finder.QProcess, "startDetached", lambda prog, args: calls.append((prog, args)))
    d = SettingsDialog(env["w"].projects.root, env["w"].projects.set_root, env["w"])
    assert d.btn_finder.isEnabled()
    d.show_in_finder()
    assert calls == [("open", [str(env["root"])])]


# ───────────── abrir un vídeo ─────────────
def test_a_new_video_offers_a_project_and_creating_it_opens_the_copy(env, monkeypatch):
    w, root, video = env["w"], env["root"], env["video"]
    asked = []
    monkeypatch.setattr(w.projects, "ask_create", lambda p: (asked.append(p), (root, False))[1])
    w.projects.request_open(video)
    new = root / "Quan" / "Quan.mp4"
    assert asked == [video] and env["opened"] == [new] and new.read_bytes() == video.read_bytes() and video.exists()


def test_open_without_project_opens_the_video_as_always_and_creates_nothing(env, monkeypatch):
    w = env["w"]
    monkeypatch.setattr(w.projects, "ask_create", lambda p: None)         # «Abrir sin proyecto»
    w.projects.request_open(env["video"])
    assert env["opened"] == [env["video"]] and not env["root"].exists()


def test_a_video_with_json_next_to_it_or_inside_a_project_opens_without_asking(env, monkeypatch):
    w, root, video = env["w"], env["root"], env["video"]
    monkeypatch.setattr(w.projects, "ask_create", lambda p: pytest.fail("no debe preguntar"))
    bs.services().repository.save(song(), video)                          # ya tiene su .strum.json al lado
    w.projects.request_open(video)
    inside = root / "Otra" / "Otra.mp4"; inside.parent.mkdir(parents=True); inside.write_bytes(b"x")
    w.projects.request_open(inside)                                       # ya está en un proyecto
    assert env["opened"] == [video, inside]


def test_moving_takes_video_and_json_and_a_failure_is_reported_and_opens_the_original(env, monkeypatch):
    w, root, video = env["w"], env["root"], env["video"]
    bs.services().repository.save(song(), video)
    other = env["tmp"] / "fuera" / "Otro.mp4"; other.write_bytes(b"y")
    monkeypatch.setattr(w.projects, "ask_create", lambda p: (root, True))
    monkeypatch.setattr(w.projects, "ask_create", lambda p: (root, True))
    w.projects.request_open(other)                                        # mover (sin JSON: lo mueve y listo)
    assert not other.exists() and (root / "Otro" / "Otro.mp4").exists()
    warned = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: warned.append(a[2]))
    monkeypatch.setattr(bs.services().projects.files, "copy", lambda s, d: (_ for _ in ()).throw(OSError("disco lleno")))
    third = env["tmp"] / "fuera" / "Tercero.mp4"; third.write_bytes(b"z")
    monkeypatch.setattr(w.projects, "ask_create", lambda p: (root, False))
    w.projects.request_open(third)
    assert warned and "disco lleno" in warned[0] and env["opened"][-1] == third and not (root / "Tercero").exists()


def test_create_dialog_shows_destination_size_numbering_and_blocks_when_there_is_no_room(env):
    w, root, video = env["w"], env["root"], env["video"]
    (root / "Quan").mkdir(parents=True)
    projects = bs.services().projects
    d = CreateProjectDialog(video, root, lambda r: projects.plan(video, r), lambda cur: None, w)
    assert d.dest.text().endswith("Quan 2") and d.copy.isChecked() and not d.move_video          # copiar por defecto; nombre numerado
    assert "KB" in d.copy.text() or "MB" in d.copy.text()
    assert d.btn_skip.text() == "Abrir sin proyecto" and d.btn_create.text() == "Crear proyecto" and d.btn_create.isDefault()
    plan = projects.plan(video, root)
    plan.free = 1
    d2 = CreateProjectDialog(video, root, lambda r: plan, lambda cur: None, w)
    assert not d2.btn_create.isEnabled() and "espacio" in d2.warning.text()
    d2.move.setChecked(True)
    assert d2.btn_create.isEnabled() and d2.move_video                                # mover no necesita sitio
    d.btn_skip.click()
    assert d.result() == QDialog.Rejected


def test_create_dialog_change_folder_recomputes_the_plan(env):
    w, video = env["w"], env["video"]
    projects = bs.services().projects
    other = env["tmp"] / "Elegida"
    d = CreateProjectDialog(video, env["root"], lambda r: projects.plan(video, r), lambda cur: other, w)
    d.change_folder()
    assert d.root == other and str(other) in d.dest.toolTip()


# ───────────── versiones anteriores ─────────────
def make_versions(env):
    w, video = env["w"], env["video"]
    new = bs.services().projects.create(video, env["root"])
    w.video = new
    a = song(20); bs.services().repository.save(a, new)
    a.chords[:] = a.chords[:2]; bs.services().repository.save(a, new)
    w.analysis = a
    return new


def test_versions_menu_needs_an_open_song(env):
    w = env["w"]
    w.video = None
    w.projects.refresh_actions()
    assert not w._acts["Versiones anteriores…"].isEnabled() and not w._acts["Exportar paquete…"].isEnabled()
    make_versions(env)
    w.projects.refresh_actions()
    assert w._acts["Versiones anteriores…"].isEnabled() and w._acts["Exportar paquete…"].isEnabled()


def test_versions_dialog_lists_restores_and_deletes(env, monkeypatch):
    w = env["w"]
    new = make_versions(env)
    reloaded = []
    d = VersionsDialog(w, bs.services().versions, new, lambda: reloaded.append(1))
    assert d.table.rowCount() >= 1 and d.table.item(0, 2).text() == "20" and d.table.item(0, 4).text() == "Automática"
    d.restore_selected()
    assert reloaded and len(bs.services().repository.load(new).chords) == 20
    assert any(d.table.item(r, 4).text() == "Antes de restaurar" for r in range(d.table.rowCount()))
    n = d.table.rowCount()
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.No)
    d.delete_selected(); assert d.table.rowCount() == n                    # si dices que no, no se borra
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    d.delete_selected(); assert d.table.rowCount() == n - 1
    d.delete_all(); assert d.table.rowCount() == 0 and not d.btn_all.isEnabled() and "Aún no hay" in d.lbl.text()


def test_versions_dialog_finder_button(env, monkeypatch):
    new = make_versions(env)
    calls = []
    monkeypatch.setattr(finder.QProcess, "startDetached", lambda prog, args: calls.append(args))
    d = VersionsDialog(env["w"], bs.services().versions, new, lambda: None)
    d.show_in_finder()
    assert calls == [[str(new.parent / "Versiones anteriores")]]


def test_restoring_reloads_the_song_on_screen(env):
    w = env["w"]
    new = make_versions(env)
    w.projects.reload_after_restore()
    assert len(w.analysis.chords) == 2                                     # lo que hay ahora en disco
    v = bs.services().versions.list(new)[0]
    bs.services().versions.restore(new, v)
    w.projects.reload_after_restore()
    assert len(w.analysis.chords) == 20


# ───────────── paquete ─────────────
def test_package_dialog_shows_size_with_and_without_video():
    QApplication.instance() or QApplication([])
    d = PackageExportDialog("Quan", lambda inc: 5_000_000 if inc else 2_000, None)
    assert not d.include_video and "KB" in d.lbl_size.text()
    d.chk_video.setChecked(True)
    assert d.include_video and "MB" in d.lbl_size.text()


def wait_package(w, seconds=5):
    """Los paquetes se hacen en segundo plano: espera a que acabe el trabajo y a que se atienda su resultado."""
    end = time.time() + seconds
    while w.projects._pkg_worker is not None and time.time() < end:
        QApplication.processEvents(); time.sleep(0.01)
    QApplication.processEvents()
    assert w.projects._pkg_worker is None


def test_export_and_import_package_roundtrip_asks_for_the_video(env, monkeypatch):
    w = env["w"]
    new = make_versions(env)
    out = env["tmp"] / "Quan.zip"
    monkeypatch.setattr("strumming.adapters.gui.projects.QFileDialog.getSaveFileName", lambda *a, **k: (str(out), ""))
    monkeypatch.setattr("strumming.adapters.gui.package_ui.PackageExportDialog.exec", lambda self: QDialog.Accepted)
    monkeypatch.setattr(finder.QProcess, "startDetached", lambda *a: None)
    w.projects.export_package()
    wait_package(w)
    assert out.exists() and "Paquete guardado" in w.status.text()
    # importar en otra carpeta de proyectos: el paquete no trae el vídeo, se pide
    other_root = env["tmp"] / "Otros"
    w.projects.set_root(other_root)
    monkeypatch.setattr("strumming.adapters.gui.projects.QFileDialog.getOpenFileName", lambda *a, **k: (str(out), ""))
    monkeypatch.setattr(w.projects, "ask_video", lambda stem: (new, False))
    w.projects.import_package()
    wait_package(w)
    got = other_root / "Quan" / "Quan.mp4"
    assert env["opened"] == [got] and got.exists() and "importado" in w.status.text()


def test_import_without_a_video_leaves_the_project_and_says_so(env, monkeypatch):
    w = env["w"]
    new = make_versions(env)
    out = env["tmp"] / "Quan.zip"
    bs.services().package.export(new, out)
    w.projects.set_root(env["tmp"] / "Otros")
    monkeypatch.setattr("strumming.adapters.gui.projects.QFileDialog.getOpenFileName", lambda *a, **k: (str(out), ""))
    monkeypatch.setattr(w.projects, "ask_video", lambda stem: None)
    w.projects.import_package()
    wait_package(w)
    assert env["opened"] == [] and (env["tmp"] / "Otros" / "Quan" / "Quan.strum.json").exists() and "sin vídeo" in w.status.text()


def test_import_of_a_song_you_already_have_offers_copy_open_or_cancel(env, monkeypatch):
    w = env["w"]
    new = make_versions(env)
    out = env["tmp"] / "Quan.zip"
    bs.services().package.export(new, out, include_video=True)
    monkeypatch.setattr("strumming.adapters.gui.projects.QFileDialog.getOpenFileName", lambda *a, **k: (str(out), ""))
    monkeypatch.setattr(w.projects, "ask_existing", lambda folder: None)
    w.projects.import_package()
    wait_package(w)
    assert not (env["root"] / "Quan 2").exists() and env["opened"] == []             # cancelar no hace nada
    monkeypatch.setattr(w.projects, "ask_existing", lambda folder: "abrir")
    w.projects.import_package()
    wait_package(w)
    assert env["opened"] == [new] and not (env["root"] / "Quan 2").exists()          # abre la existente
    monkeypatch.setattr(w.projects, "ask_existing", lambda folder: "importar")
    w.projects.import_package()
    wait_package(w)
    assert (env["root"] / "Quan 2" / "Quan.mp4").exists() and new.exists()          # copia numerada, sin pisar


def test_importing_something_that_is_not_a_package_warns(env, monkeypatch, tmp_path):
    import zipfile
    bad = tmp_path / "x.zip"
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("a.txt", "x")
    warned = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: warned.append(a[2]))
    monkeypatch.setattr("strumming.adapters.gui.projects.QFileDialog.getOpenFileName", lambda *a, **k: (str(bad), ""))
    env["w"].projects.import_package()
    wait_package(env["w"])
    assert warned and "no es un paquete" in warned[0]


# ───────────── letra e informe de depuración ─────────────
def test_lyrics_are_proposed_in_the_project_folder_for_a_project_video(env):
    w = env["w"]
    new = bs.services().projects.create(env["video"], env["root"])
    w.video = new
    assert w.lyrics_export.default_path().parent == new.parent                     # dentro del proyecto
    w.video = env["video"]
    assert w.lyrics_export.default_path().parent == env["video"].parent            # fuera de un proyecto, junto al vídeo como siempre


def test_debug_report_tells_if_the_video_is_in_a_project(env):
    from strumming.adapters.gui import diagnostics
    new = make_versions(env)
    info = diagnostics.collect(env["w"])["vídeo_abierto"]["proyecto"]
    assert info["está_en_un_proyecto"] and info["carpeta_de_versiones"].endswith("Versiones anteriores") and info["versiones"] >= 1
    assert env["w"].projects.root() == Path(info["carpeta_de_proyectos"])


def test_size_text():
    assert finder.size_text(0) == "0 KB" and finder.size_text(1500) == "2 KB"
    assert finder.size_text(412_000_000) == "412 MB" and finder.size_text(2_500_000_000) == "2,5 GB"


def test_packages_show_the_pill_and_cancel_leaves_nothing(env, monkeypatch):
    import threading
    w = env["w"]
    new = make_versions(env)
    out = env["tmp"] / "Cancel.zip"
    monkeypatch.setattr("strumming.adapters.gui.projects.QFileDialog.getSaveFileName", lambda *a, **k: (str(out), ""))
    monkeypatch.setattr("strumming.adapters.gui.package_ui.PackageExportDialog.exec", lambda self: QDialog.Accepted)
    monkeypatch.setattr(w.tasks, "DELAY_MS", 0)
    started = threading.Event()
    real = bs.services().package.archive.pack

    def slow_pack(dest, entries, progress=None, cancel=None):
        progress(0.4); started.set()
        while not cancel.is_set():
            time.sleep(0.01)
        return real(dest, entries, progress, cancel)                           # ya cancelado: para y no deja nada
    monkeypatch.setattr(bs.services().package.archive, "pack", slow_pack)
    w.projects.export_package()
    started.wait(5)
    end = time.time() + 3
    while not (w.tasks.overlay.isVisibleTo(w.vv.viewport()) and w.tasks.overlay.fraction) and time.time() < end:
        QApplication.processEvents(); time.sleep(0.01)
    ov = w.tasks.overlay
    assert not ov.blocking and ov.percent_text() == "40 %" and "paquete" in ov.title
    ov.btn_cancel_small.click()
    wait_package(w)
    assert not out.exists() and not (env["tmp"] / "Cancel.zip.part").exists() and "Cancelado" in w.status.text() and not w.tasks.active
