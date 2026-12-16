"""Proyectos, versiones anteriores y paquetes (PRD 0012): reglas puras y ficheros reales en una carpeta temporal."""
import json
import zipfile
from pathlib import Path

import pytest

from strumming.adapters import json_store as store
from strumming.adapters.project_files import DiskProjectFiles, ZipArchive
from strumming.application.errors import ProjectError
from strumming.application.package import SongPackage
from strumming.application.projects import Projects
from strumming.application.versions import Versions
from strumming.domain import projects as P
from strumming.domain.models import Analysis, Chord, Strum


# ───────────── reglas puras ─────────────
def test_project_rules():
    root = Path("/p")
    assert P.project_of(Path("/p/Canción/v.mov"), root) == Path("/p/Canción")
    assert P.project_of(Path("/p/v.mov"), root) is None                   # suelto en la carpeta de proyectos: no es un proyecto
    assert P.project_of(Path("/p/a/b/v.mov"), root) is None               # más hondo: tampoco
    assert P.project_of(Path("/otro/Canción/v.mov"), root) is None
    assert P.needs_project(Path("/x/v.mov"), root, has_sidecar=False)
    assert not P.needs_project(Path("/x/v.mov"), root, has_sidecar=True)               # ya tiene análisis al lado
    assert not P.needs_project(Path("/p/Canción/v.mov"), root, has_sidecar=False)      # ya está en un proyecto


def test_numbered_name_takes_first_free_one():
    taken = {Path("/p/A"), Path("/p/A 2")}
    assert P.numbered(Path("/p"), "A", taken.__contains__) == Path("/p/A 3")
    assert P.numbered(Path("/p"), "B", taken.__contains__) == Path("/p/B")


def test_package_contents_rules():
    names = ["Canción.strum.json", f"{P.VERSIONS_DIR}/x.strum.json", "Canción.MOV"]
    assert P.sidecar_stem(names) == "Canción" and P.package_video(names) == "Canción.MOV"
    assert P.sidecar_stem([f"{P.VERSIONS_DIR}/x.strum.json"]) is None      # el de una subcarpeta no cuenta
    assert P.package_video(["a.strum.json"]) is None


# ───────────── ficheros ─────────────
@pytest.fixture
def env(tmp_path):
    root = tmp_path / "Proyectos"
    repo = store.JsonSongRepository(root)
    files = DiskProjectFiles()
    video = tmp_path / "fuera" / "Quan Somrius.MOV"
    video.parent.mkdir()
    video.write_bytes(b"v" * 5000)
    return {"root": root, "repo": repo, "files": files, "video": video, "projects": Projects(files, repo),
            "package": SongPackage(files, ZipArchive(), repo), "versions": Versions(repo), "tmp": tmp_path}


def mk(n_chords=3):
    return Analysis("v.mov", 10.0, 30.0, [Strum(1.0)], chords=[Chord(float(i + 1), "Am") for i in range(n_chords)])


def test_new_video_needs_a_project_but_not_with_json_or_inside_one(env):
    p, root, video = env["projects"], env["root"], env["video"]
    assert p.needs_project(video, root)
    env["repo"].save(mk(), video)
    assert not p.needs_project(video, root)                                # ya tiene JSON al lado
    created = p.create(video, root)
    assert not p.needs_project(created, root)                              # dentro de un proyecto


def test_create_copies_and_keeps_the_original(env):
    p, root, video = env["projects"], env["root"], env["video"]
    new = p.create(video, root)
    assert new == root / "Quan Somrius" / "Quan Somrius.MOV" and new.read_bytes() == video.read_bytes()
    assert video.exists()                                                  # el original no se toca
    assert not (root / "Quan Somrius" / "Quan Somrius.strum.json").exists()


def test_create_takes_the_json_along_copy_and_move(env):
    p, root, video, repo = env["projects"], env["root"], env["video"], env["repo"]
    repo.save(mk(5), video)
    new = p.create(video, root)                                            # copiar
    assert len(repo.load(new).chords) == 5 and repo.location(video).exists()
    other = env["tmp"] / "otra" / "Quan Somrius.MOV"; other.parent.mkdir(); other.write_bytes(b"w" * 10)
    repo.save(mk(2), other)
    moved = p.create(other, root, move=True)                               # mover: se lleva el JSON y no queda nada
    assert moved == root / "Quan Somrius 2" / "Quan Somrius.MOV"
    assert len(repo.load(moved).chords) == 2
    assert not other.exists() and not repo.location(other).exists()


def test_plan_shows_numbered_folder_and_size(env):
    p, root, video = env["projects"], env["root"], env["video"]
    (root / "Quan Somrius").mkdir(parents=True)
    plan = p.plan(video, root)
    assert plan.folder == root / "Quan Somrius 2" and plan.size == 5000 and plan.fits and not plan.has_sidecar


def test_not_enough_space_is_reported_and_nothing_is_created(env, monkeypatch):
    p, root, video = env["projects"], env["root"], env["video"]
    monkeypatch.setattr(env["files"], "free_bytes", lambda path: 10)
    with pytest.raises(ProjectError, match="espacio"):
        p.create(video, root)
    assert not root.exists() or not any(root.iterdir())


def test_failure_halfway_leaves_nothing_behind(env, monkeypatch):
    p, root, video, repo = env["projects"], env["root"], env["video"], env["repo"]
    repo.save(mk(), video)
    real = env["files"].copy
    def flaky(src, dst):
        if str(dst).endswith(".strum.json"):
            raise OSError("disco lleno")
        real(src, dst)
    monkeypatch.setattr(env["files"], "copy", flaky)
    with pytest.raises(ProjectError, match="disco lleno"):
        p.create(video, root)
    assert not (root / "Quan Somrius").exists() and video.exists() and repo.location(video).exists()


def test_move_failure_puts_the_files_back(env, monkeypatch):
    p, root, video, repo = env["projects"], env["root"], env["video"], env["repo"]
    repo.save(mk(), video)
    real = env["files"].move
    def flaky(src, dst):
        if str(dst).endswith(".strum.json"):
            raise OSError("no se puede")
        real(src, dst)
    monkeypatch.setattr(env["files"], "move", flaky)
    with pytest.raises(ProjectError):
        p.create(video, root, move=True)
    assert video.exists() and repo.location(video).exists() and not (root / "Quan Somrius").exists()


def test_attach_video_renames_it_after_the_song(env):
    p, root = env["projects"], env["root"]
    folder = root / "Canción"; folder.mkdir(parents=True)
    other = env["tmp"] / "IMG_0001.MOV"; other.write_bytes(b"x")
    got = p.attach_video(folder, "Canción", other)
    assert got == folder / "Canción.MOV" and other.exists()


# ───────────── versiones anteriores ─────────────
def test_versions_live_inside_the_project_and_outside_in_app_support(env):
    repo, video, root = env["repo"], env["video"], env["root"]
    assert store.backup_dir(video, root).parts[-3:-1] != ("strumming",) and root not in store.backup_dir(video, root).parents
    new = env["projects"].create(video, root)
    assert repo.backups_dir(new) == new.parent / P.VERSIONS_DIR
    a = mk(); repo.save(a, new); a.chords[0].name = "G"; repo.save(a, new)
    assert (new.parent / P.VERSIONS_DIR).is_dir() and len(repo.backups(new)) == 1
    assert not list(new.parent.glob("*.bak"))                              # ya no hay .bak


def test_project_starts_without_versions(env):
    repo, video, root = env["repo"], env["video"], env["root"]
    repo.save(mk(), video); a = mk(); a.chords[0].name = "G"; repo.save(a, video)
    assert repo.backups(video)                                             # el vídeo suelto sí tiene versiones…
    assert env["versions"].list(env["projects"].create(video, root)) == []  # …pero el proyecto empieza de cero


def test_versions_list_restore_and_delete(env):
    repo, v, video = env["repo"], env["versions"], env["video"]
    a = mk(20); repo.save(a, video)
    a.chords[:] = a.chords[:2]; repo.save(a, video)                        # pierde acordes → versión automática
    items = v.list(video)
    assert items and items[0].chords == 20 and not items[0].before_restore and items[0].when > 0
    v.restore(video, items[0])
    assert len(repo.load(video).chords) == 20
    items = v.list(video)
    assert any(i.before_restore and i.chords == 2 for i in items)          # la actual se guardó antes: restaurar se puede deshacer
    n = len(items)
    v.delete(items[0]); assert len(v.list(video)) == n - 1
    assert v.delete_all(video) == n - 1 and v.list(video) == []


# ───────────── paquete ─────────────
def make_song_with_versions(env):
    repo, video = env["repo"], env["video"]
    new = env["projects"].create(video, env["root"])
    a = mk(20); repo.save(a, new); a.chords[:] = a.chords[:2]; repo.save(a, new)
    return new


def test_package_has_json_and_versions_and_video_only_if_asked(env):
    new = make_song_with_versions(env)
    pk = env["package"]
    out = pk.export(new, env["tmp"] / "p.zip")
    names = ZipArchive().names(out)
    assert "Quan Somrius.strum.json" in names and any(n.startswith(P.VERSIONS_DIR + "/") for n in names)
    assert "Quan Somrius.MOV" not in names
    full = pk.export(new, env["tmp"] / "full.zip", include_video=True)
    assert "Quan Somrius.MOV" in ZipArchive().names(full)
    assert pk.size(new, True) == pk.size(new, False) + 5000                # el tamaño que enseña el diálogo
    assert not list(env["tmp"].glob("*.part"))


def test_package_of_a_song_without_analysis_is_refused(env):
    with pytest.raises(ProjectError, match="análisis"):
        env["package"].export(env["video"], env["tmp"] / "x.zip")


def test_import_package_with_video_and_numbering(env):
    new = make_song_with_versions(env)
    z = env["package"].export(new, env["tmp"] / "full.zip", include_video=True)
    assert env["package"].existing(z, env["root"]) == new.parent            # ya tienes esa canción
    got = env["package"].import_package(z, env["root"])
    assert got.folder == env["root"] / "Quan Somrius 2" and got.stem == "Quan Somrius"
    assert got.video == got.folder / "Quan Somrius.MOV" and got.video.read_bytes() == new.read_bytes()
    assert len(env["repo"].load(got.video).chords) == 2
    assert len(env["repo"].backups(got.video)) == len(env["repo"].backups(new))      # las versiones viajan en el paquete
    assert new.exists()                                                    # no pisa nada


def test_import_without_video_then_attach_one(env):
    new = make_song_with_versions(env)
    z = env["package"].export(new, env["tmp"] / "p.zip")
    got = env["package"].import_package(z, env["tmp"] / "otra-raiz")
    assert got.video is None and (got.folder / "Quan Somrius.strum.json").exists()
    video = env["projects"].attach_video(got.folder, got.stem, new)
    assert env["repo"].load(video) is not None                             # el vídeo adjunto encaja con su análisis


def test_import_refuses_what_is_not_a_package_and_unsafe_names(env):
    bad = env["tmp"] / "n.zip"
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("cosa.txt", "x")
    with pytest.raises(ProjectError, match="no es un paquete"):
        env["package"].import_package(bad, env["root"])
    evil = env["tmp"] / "e.zip"
    with zipfile.ZipFile(evil, "w") as z:
        z.writestr("A.strum.json", "{}"); z.writestr("../fuera.txt", "x")
    with pytest.raises(ProjectError):
        env["package"].import_package(evil, env["root"])
    assert not (env["tmp"] / "fuera.txt").exists() and not (env["root"] / "A").exists()
    with pytest.raises(ProjectError):
        env["package"].import_package(env["tmp"] / "no-existe.zip", env["root"])


# ---------- progreso y cancelación de los paquetes (PRD 0014) ----------
def test_zip_archive_reports_progress_by_bytes_and_cancel_leaves_nothing(tmp_path):
    import threading
    from strumming.adapters.project_files import ZipArchive, CHUNK
    from strumming.application.errors import Cancelled
    big = tmp_path / "big.bin"; big.write_bytes(b"a" * (CHUNK * 3 + 5))
    small = tmp_path / "s.txt"; small.write_text("hola")
    seen = []
    out = ZipArchive().pack(tmp_path / "p.zip", [(small, "s.txt"), (big, "big.bin")], progress=seen.append)
    assert out.exists() and seen == sorted(seen) and seen[-1] == 1.0 and len(seen) >= 4       # avanza por trozos, no de golpe
    ev = threading.Event(); ev.set()
    with pytest.raises(Cancelled):
        ZipArchive().pack(tmp_path / "c.zip", [(big, "big.bin")], cancel=ev)
    assert not (tmp_path / "c.zip").exists() and not (tmp_path / "c.zip.part").exists()
    seen.clear()
    ZipArchive().unpack(out, tmp_path / "un", progress=seen.append)
    assert (tmp_path / "un" / "big.bin").stat().st_size == big.stat().st_size and seen[-1] == 1.0
    with pytest.raises(Cancelled):
        ZipArchive().unpack(out, tmp_path / "un2", cancel=ev)
