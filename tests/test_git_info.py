"""El commit y si hay cambios sin commitear, para los metadatos de una exportación."""
import subprocess

from strumming.adapters.git_info import commit_id, is_dirty


def git(folder, *args):
    subprocess.run(["git", "-C", str(folder), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True)


def test_clean_modified_and_new_files(tmp_path):
    git(tmp_path, "init", "-q")
    (tmp_path / ".gitignore").write_text("salidas/\n")
    (tmp_path / "a.py").write_text("1\n")
    git(tmp_path, "add", "-A"); git(tmp_path, "commit", "-qm", "x")
    (tmp_path / "salidas").mkdir(); (tmp_path / "salidas" / "v.mp4").write_text("x")
    assert commit_id(tmp_path) and is_dirty(tmp_path) is False                  # lo ignorado no cuenta
    (tmp_path / "nuevo.py").write_text("2\n")
    assert is_dirty(tmp_path) is True
    (tmp_path / "nuevo.py").unlink(); (tmp_path / "a.py").write_text("3\n")
    assert is_dirty(tmp_path) is True


def test_outside_a_repository_it_is_unknown(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    assert is_dirty(tmp_path) is None and commit_id(tmp_path) is None
