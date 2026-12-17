"""Indicador de la velocidad real que suena: pastilla de la franja, etiqueta sobre el vídeo y casilla al exportar."""
import numpy as np
from PySide6.QtWidgets import QApplication

from strumming.domain.models import Analysis, Grid, Strum, SONORO, DOWN, UP
from strumming.adapters.gui.main import MODE_FAST, MODE_QUALITY, MainWindow


def make_window(tmp_path):
    QApplication.instance() or QApplication([])
    w = MainWindow(); w.resize(1000, 800)
    v = tmp_path / "v.mp4"; v.write_bytes(b"x"); w.video = v
    sts = [Strum(1.0 + 0.25 * i, SONORO, DOWN if i % 2 == 0 else UP) for i in range(60)]
    w.set_analysis(Analysis(str(v), 16.0, 30.0, sts, grid=Grid(120.0, 4, 1.0, 2, anchored=True)))
    w.orig_pos = lambda: 2.13
    w.show()
    return w


def test_pill_shows_the_real_speed_and_the_pending_one(tmp_path):
    w = make_window(tmp_path)
    assert w.mode.currentIndex() == MODE_QUALITY
    assert w.speed_pill.text() == "100 %" and w.speed_pill.property("slow") is False
    assert w.speed_pill.parent() is w.btn_play.parent()                     # en la franja, junto al tiempo
    w.speed.setValue(60)                                                    # pedida, sin aplicar: suena al 100 %
    assert w.speed_pill.text() == "100 %  ·  60 % pendiente" and "sin aplicar" in w.speed_pill.toolTip()
    assert w._real_speed() == 1.0 and w._pending_speed() == 0.6
    w.media_speed = 0.6; w._update_speed_ui()                               # aplicada: ya suena al 60 %
    assert w.speed_pill.text() == "60 %" and w.speed_pill.property("slow") is True and w._pending_speed() is None
    w.speed.setValue(75)
    assert w.speed_pill.text() == "60 %  ·  75 % pendiente"
    assert w.vv.speed_info.value == 0.6 and w.vv.speed_info.pending == 0.75      # y la misma información, sobre el vídeo
    w.close()


def test_in_fast_mode_the_box_is_the_real_speed(tmp_path):
    w = make_window(tmp_path)
    w.mode.setCurrentIndex(MODE_FAST)
    w.speed.setValue(50)
    assert w._real_speed() == 0.5 and w._pending_speed() is None and w.speed_pill.text() == "50 %"
    w.mode.setCurrentIndex(MODE_QUALITY)
    assert w._real_speed() == 1.0 and w.speed_pill.property("slow") is False               # vuelve al archivo original…
    assert w.speed_pill.text() == "100 %  ·  50 % pendiente"                               # …y el 50 % de la casilla queda pendiente
    w.close()


def test_clicking_the_pill_goes_to_slowdown_mode_when_it_cannot_change_the_speed(tmp_path):
    """En «Rápido» no hay archivos que cargar: la pastilla sigue siendo un enlace a Ralentizar (con el desplegable, ver `tests/test_speed_menu.py`)."""
    w = make_window(tmp_path)
    w.mode.setCurrentIndex(MODE_FAST)
    w.set_workmode("marcar"); w.speed_pill.click()
    assert w.workmode == "ralentizar"
    w.close()


def test_speed_label_is_drawn_over_the_video_only_when_not_normal(tmp_path):
    w = make_window(tmp_path)
    from PySide6.QtCore import QSizeF
    w.vv.video_item.setSize(QSizeF(1600, 900)); w.vv.scene().setSceneRect(w.vv.video_item.boundingRect())   # con vídeo real; sin él no se dibuja
    w.vv.grab()
    assert "speed" not in w.vv._boxes or w.vv._hover                        # a velocidad normal no hay etiqueta
    w.media_speed = 0.6; w._update_speed_ui(); w.vv.grab()
    assert "speed" in w.vv._boxes
    w.overlay_cfg.speed_enabled = False; w.vv.grab()
    assert "speed" not in w.vv._boxes
    w.close()


def test_export_dialog_has_the_speed_checkbox_following_the_config(tone_video):
    from PySide6.QtCore import QSettings
    from strumming.adapters.gui.exporter import ExportDialog
    from strumming.adapters.gui.overlay import OverlayConfig
    QApplication.instance() or QApplication([])
    d = ExportDialog(tone_video, 60, None, OverlayConfig(), True, False, QSettings())
    assert d.chk_speed.isChecked() and d.speed_label
    d.chk_speed.setChecked(False); assert not d.speed_label
    d2 = ExportDialog(tone_video, 60, None, OverlayConfig(speed_enabled=False), True, False, QSettings())
    assert not d2.speed_label


def test_exported_frames_carry_the_speed_label_only_when_asked():
    from strumming.adapters.gui.exporter import render_overlay_frame
    from strumming.adapters.gui.overlay import OverlayConfig, SpeedInfo
    cfg = OverlayConfig()
    assert render_overlay_frame((640, 360), cfg, None, 4, 2, None, SpeedInfo(1.0)) is None         # 100 %: nada
    f = render_overlay_frame((640, 360), cfg, None, 4, 2, None, SpeedInfo(0.5))
    a = np.frombuffer(f, np.uint8).reshape(360, 640, 4)
    ys, xs = np.nonzero(a[..., 3] > 0)
    assert len(xs) > 200 and xs.min() > 320 and ys.min() > 180                                     # abajo a la derecha, la etiqueta
    assert render_overlay_frame((640, 360), OverlayConfig(speed_enabled=False), None, 4, 2, None, SpeedInfo(0.5)) is None
    assert render_overlay_frame((640, 360), OverlayConfig(speed_always=True), None, 4, 2, None, SpeedInfo(1.0)) is not None
