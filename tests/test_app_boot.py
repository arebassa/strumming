"""Arranque de la app empaquetada: PATH de las herramientas, aviso si faltan y ajustes heredados."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from strumming import app as boot


def test_path_gets_the_homebrew_folders_without_duplicates(monkeypatch):
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    monkeypatch.setattr(boot, "BREW_DIRS", ("/usr/bin", "/tmp"))
    boot.prepare_environment()
    parts = os.environ["PATH"].split(os.pathsep)
    assert parts[:2] == ["/usr/bin", "/tmp"] and parts.count("/usr/bin") == 1 and "/bin" in parts


def test_missing_tools_and_install_hint(monkeypatch):
    monkeypatch.setattr(boot.shutil, "which", lambda t: None if t in ("rubberband", "ffprobe") else "/x/" + t)
    miss = boot.missing_tools()
    assert miss == ["ffprobe", "rubberband"]
    hint = boot.install_hint(miss)
    assert "brew install ffmpeg rubberband" in hint and "ffprobe" in hint
    assert boot.install_hint(["rubberband"]).count("brew install rubberband") == 1


def test_legacy_settings_are_copied_once(tmp_path):
    QApplication.instance() or QApplication([])
    legacy = tmp_path / "legacy.plist"
    old = QSettings(str(legacy), QSettings.NativeFormat)
    old.setValue("workmode", "marcar"); old.setValue("overlay/chord_bar", True); old.sync()
    new = QSettings(str(tmp_path / "new.ini"), QSettings.IniFormat)
    assert boot.migrate_legacy_settings(new, legacy) >= 2
    assert new.value("workmode") == "marcar"
    new.setValue("workmode", "nombrar"); new.sync()
    assert boot.migrate_legacy_settings(new, legacy) == 0                    # ya hay ajustes propios: no se pisan
    assert new.value("workmode") == "nombrar"
    assert boot.migrate_legacy_settings(QSettings(str(tmp_path / "x.ini"), QSettings.IniFormat), tmp_path / "no.plist") == 0


def test_run_uses_the_boot_module_and_the_file_open_filter_opens_videos(monkeypatch, tmp_path):
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QFileOpenEvent
    from strumming.adapters.gui import main as ui
    assert ui.boot is boot
    QApplication.instance() or QApplication([])
    opened = []

    from PySide6.QtCore import QObject

    class Win(QObject):
        class projects:                                   # abrir un vídeo elegido por la persona pasa por «proyectos»
            request_open = staticmethod(opened.append)
    f = ui._FileOpenFilter(Win())
    assert f.eventFilter(None, QFileOpenEvent(str(tmp_path / "v.mp4"))) is True
    assert opened == [str(tmp_path / "v.mp4")]
    assert f.eventFilter(None, QEvent(QEvent.Type.User)) is False


def test_set_macos_app_name_changes_the_bundle_name_and_is_harmless_elsewhere():
    import sys
    from strumming import app
    if sys.platform != "darwin":
        assert app.set_macos_app_name() is False
        return
    before = app.macos_app_name()
    try:
        assert app.set_macos_app_name("Strumming") is True
        assert app.macos_app_name() == "Strumming"
    finally:
        if before:
            app.set_macos_app_name(before)


def test_without_a_video_the_app_shows_ver_and_the_last_mode_returns_when_the_first_video_opens(tmp_path, monkeypatch):
    """Sin vídeo no se puede hacer nada: arranca en «Ver» (sin olvidar el último modo) y, al abrir el primer vídeo, vuelve a él."""
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication
    from strumming.adapters.gui.main import MainWindow
    QApplication.instance() or QApplication([])
    w0 = MainWindow(); w0.set_workmode("marcar"); w0.close()                      # el último modo usado
    w = MainWindow()
    assert w.workmode == "ver" and QSettings().value("workmode") == "marcar"     # se enseña «Ver» pero no se pisa el recuerdo
    v = tmp_path / "v.mp4"; v.write_bytes(b"x")
    w.open_video(v)
    assert w.workmode == "marcar"                                                # el primer vídeo: de vuelta al último modo
    w.set_workmode("ver"); w.open_video(v)
    assert w.workmode == "ver"                                                   # luego manda lo que elija el usuario
    w.close()
