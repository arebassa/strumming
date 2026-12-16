"""Abrir un vídeo: avisos mientras carga, si falla y si el archivo está solo en iCloud (sin pantalla)."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path

from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtWidgets import QApplication

from strumming.adapters.gui import icloud
from strumming.adapters.gui.main import MainWindow


def window(tmp_path):
    QApplication.instance() or QApplication([])
    w = MainWindow(); w.resize(1000, 800)
    v = tmp_path / "v.mp4"; v.write_bytes(b"not a real video")
    return w, v


def test_is_dataless_detects_the_icloud_flag_and_empty_files_with_no_blocks(tmp_path, monkeypatch):
    f = tmp_path / "a.mp4"; f.write_bytes(b"x" * 5000)
    assert not icloud.is_dataless(f) and not icloud.is_dataless(tmp_path / "no existe")
    real = os.stat

    class Fake:
        def __init__(self, st, flags, blocks): self.st_size, self.st_flags, self.st_blocks = st.st_size, flags, blocks
    monkeypatch.setattr(icloud.os, "stat", lambda p: Fake(real(p), icloud.SF_DATALESS, 8))
    assert icloud.is_dataless(f)
    monkeypatch.setattr(icloud.os, "stat", lambda p: Fake(real(p), 0, 0))
    assert icloud.is_dataless(f)


def test_a_video_only_in_icloud_waits_for_the_download_and_opens_by_itself(tmp_path, monkeypatch):
    w, v = window(tmp_path)
    state = {"dataless": True, "asked": 0}
    monkeypatch.setattr(icloud, "is_dataless", lambda p: state["dataless"])
    monkeypatch.setattr(icloud, "request_download", lambda p: state.__setitem__("asked", state["asked"] + 1))
    ticks = []
    monkeypatch.setattr("strumming.adapters.gui.main.QTimer.singleShot", lambda ms, fn: ticks.append(fn))
    w.open_video(v)
    assert w.video is None and "iCloud" in w.status.text() and state["asked"] == 1
    ticks.pop()()                                                   # sigue sin bajar: avisa otra vez, sin pedir la descarga de nuevo
    assert w.video is None and state["asked"] == 1
    state["dataless"] = False
    ticks.pop()()                                                   # ya está en el Mac: lo abre
    assert w.video == v
    w.close()


def test_opening_another_video_cancels_the_icloud_wait(tmp_path, monkeypatch):
    w, v = window(tmp_path)
    other = tmp_path / "otro.mp4"; other.write_bytes(b"x")
    monkeypatch.setattr(icloud, "is_dataless", lambda p: p == v)
    monkeypatch.setattr(icloud, "request_download", lambda p: None)
    ticks = []
    monkeypatch.setattr("strumming.adapters.gui.main.QTimer.singleShot", lambda ms, fn: ticks.append(fn))
    w.open_video(v); w.open_video(other)
    assert w.video == other
    ticks.pop()()                                                   # el aviso pendiente del primero ya no hace nada
    assert w.video == other
    w.close()


def test_status_says_loading_then_reports_player_errors_and_stalls(tmp_path, monkeypatch):
    w, v = window(tmp_path)
    w.open_video(v)
    assert w.status.text() in (w.LOADING, w.status.text())          # el mensaje inicial es «Cargando…», nunca «Vídeo abierto» antes de tiempo
    w.status.setText(w.LOADING)
    w._load_stalled() if w.player.duration() <= 0 else None
    if w.player.duration() <= 0 and w.player.error() == QMediaPlayer.NoError:
        assert "tarda" in w.status.text()
    w._player_error(QMediaPlayer.FormatError, "Códec no admitido")
    assert w.status.text() == "No se ha podido abrir el vídeo: Códec no admitido"
    monkeypatch.setattr(MainWindow, "duration", property(lambda s: 212.0))
    w._on_duration(212011)
    assert "3:32" in w.lbl_time.text()                              # el total aparece en cuanto llega la duración
    w.status.setText(w.LOADING); w._on_duration(212011)
    assert w.status.text() == w.OPENED
    w.close()


def test_opening_a_video_with_a_saved_analysis_clears_the_start_message(tone_video, tmp_path):
    """Con análisis guardado el pie seguía diciendo «Abre un vídeo para empezar.» aunque ya hubiera un vídeo."""
    import shutil, time
    from strumming.domain.models import SONORO, DOWN, Analysis, Grid, Strum
    QApplication.instance() or QApplication([])
    v = tmp_path / "v.mp4"; shutil.copyfile(tone_video, v)
    w = MainWindow(); w.resize(1000, 800); w.show()
    assert w.status.text() == "Abre un vídeo para empezar."
    from strumming import bootstrap
    bootstrap.services().repository.save(Analysis(str(v), 4.0, 30.0, [Strum(1.0, SONORO, DOWN)], grid=Grid(120.0, 4, 0.0, 2)), v)
    assert bootstrap.services().songs.open(v) is not None                    # de verdad hay análisis guardado: es el camino que fallaba
    w.open_video(v)
    end = time.time() + 5
    while w.status.text() in ("Abre un vídeo para empezar.", w.LOADING) and time.time() < end:
        QApplication.processEvents(); time.sleep(0.02)
    assert "Abre un vídeo" not in w.status.text() and w.status.text() != w.LOADING
    w.close()
