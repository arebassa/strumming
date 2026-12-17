"""El mensaje del pie dice la velocidad con la que suena de verdad: al renderizar, al volver al original y al cambiar de modo (sin pantalla)."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from strumming.adapters.gui.main import MODE_FAST, MODE_QUALITY, MainWindow


def make_window(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    w = MainWindow(); w.resize(1000, 800)
    v = tmp_path / "v.mp4"; v.write_bytes(b"x"); w.video = v
    w.orig_pos = lambda: 3.0
    monkeypatch.setattr(w, "set_media", lambda path, ms=0, **k: None)          # no hace falta reproducir nada
    return w


def test_after_a_render_the_footer_says_the_exact_percent(tmp_path, monkeypatch):
    w = make_window(tmp_path, monkeypatch)
    w._slow_done(str(tmp_path / "r.mp4"), 0.58)                                 # 58 % es de los que `int(0.58 * 100)` dejaba en 57
    assert w.status.text() == "Reproduciendo a 58 % (tono conservado)"
    w.close()


def test_going_back_to_100_percent_updates_the_footer(tmp_path, monkeypatch):
    w = make_window(tmp_path, monkeypatch)
    w._slow_done(str(tmp_path / "r.mp4"), 0.6)
    assert w.status.text() == "Reproduciendo a 60 % (tono conservado)"
    w.speed.setValue(100); w.apply_speed()
    assert w.media_speed == 1.0 and w.status.text() == "Reproduciendo a 100 % (el vídeo original)"     # antes seguía diciendo 60 %
    w.close()


def test_changing_the_mode_says_what_plays_now(tmp_path, monkeypatch):
    w = make_window(tmp_path, monkeypatch)
    w._slow_done(str(tmp_path / "r.mp4"), 0.6)
    w.speed.setValue(75)
    w.mode.setCurrentIndex(MODE_FAST)                                           # vuelve al original y usa la casilla en tiempo real
    assert w.status.text() == "Reproduciendo a 75 % (en tiempo real)"
    w.mode.setCurrentIndex(MODE_QUALITY)                                        # y de vuelta: suena el archivo original
    assert w.status.text() == "Reproduciendo a 100 % (el vídeo original)"
    w.close()


def test_in_fast_mode_changing_the_box_updates_the_footer(tmp_path, monkeypatch):
    w = make_window(tmp_path, monkeypatch)
    w.mode.setCurrentIndex(MODE_FAST)
    w.speed.setValue(50)
    assert w.status.text() == "Reproduciendo a 50 % (en tiempo real)"
    w.speed.setValue(80)
    assert w.status.text() == "Reproduciendo a 80 % (en tiempo real)"
    w.close()


def test_in_quality_mode_a_pending_speed_does_not_touch_the_footer(tmp_path, monkeypatch):
    w = make_window(tmp_path, monkeypatch)
    w._slow_done(str(tmp_path / "r.mp4"), 0.6)
    w.speed.setValue(75)                                                        # pedida, sin aplicar: sigue sonando al 60 %
    assert w.status.text() == "Reproduciendo a 60 % (tono conservado)"
    w.close()


def test_without_a_video_the_start_message_stays(tmp_path):
    QApplication.instance() or QApplication([])
    w = MainWindow()
    w.mode.setCurrentIndex(MODE_FAST); w.speed.setValue(60); w.mode.setCurrentIndex(MODE_QUALITY)
    assert w.status.text() == "Abre un vídeo para empezar."
    w.close()
