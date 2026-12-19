"""La opción «Con el zoom del vídeo» del diálogo de exportar y la exportación desde la ventana con zoom."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import subprocess

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog

from strumming.adapters.gui.exporter import ExportDialog
from strumming.adapters.gui.overlay import OverlayConfig
from strumming.domain.video_zoom import WHOLE, Zoom
from support import probe_info
from test_export import wait_idle, window_with_overlays

ZONE = Zoom(.5, .5, .5)


@pytest.fixture(scope="module")
def big_video(tmp_path_factory):
    """1920×1080, 1 s: lo justo para que el diálogo ofrezca más de un tamaño."""
    out = tmp_path_factory.mktemp("big") / "big.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=1920x1080:rate=5:duration=1", "-f", "lavfi", "-i",
                    "sine=frequency=440:duration=1:sample_rate=44100", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast",
                    "-c:a", "aac", "-shortest", str(out)], check=True)
    return out


def dialog(video, zoom=None):
    QApplication.instance() or QApplication([])
    return ExportDialog(video, 100, None, OverlayConfig(), True, True, QSettings(), zoom=zoom)


def sizes(d):
    return [(d.cmb_h.itemText(i), d.cmb_h.itemData(i)) for i in range(d.cmb_h.count())]


# ───────────────────────────── el diálogo ─────────────────────────────
@pytest.mark.parametrize("zoom", [None, WHOLE], ids=["sin zoom", "vídeo entero"])
def test_without_zoom_the_dialog_has_no_zoom_option_and_nothing_changes(big_video, zoom):
    d = dialog(big_video, zoom)
    assert d.chk_zoom.isHidden() and d.zoom is None and d.view_zoom is None
    assert sizes(d) == [("Original (1920×1080)", None), ("720p (1280×720)", 720)]
    assert d.max_height is None


def test_with_zoom_the_option_is_there_and_checked_and_unchecking_exports_the_whole_video(big_video):
    d = dialog(big_video, ZONE)
    assert not d.chk_zoom.isHidden() and d.chk_zoom.isChecked() and d.chk_zoom.text() == "Con el zoom del vídeo"
    assert d.zoom == ZONE
    d.chk_zoom.setChecked(False)
    assert d.zoom is None
    d.chk_zoom.setChecked(True)
    assert d.zoom == ZONE


def test_the_size_options_talk_about_the_zone_when_it_is_checked(big_video):
    d = dialog(big_video, ZONE)                                                    # un cuarto: 960×540
    assert sizes(d) == [("Original (960×540)", None)]                              # no se ofrece ampliar a 720p
    d.chk_zoom.setChecked(False)
    assert sizes(d) == [("Original (1920×1080)", None), ("720p (1280×720)", 720)]
    d2 = dialog(big_video, Zoom(.1, .1, .75))                                      # 1440×810: 720p sí es menor
    assert sizes(d2) == [("Original (1440×810)", None), ("720p (1280×720)", 720)]


def test_the_chosen_height_survives_ticking_and_unticking_the_zoom(big_video):
    d = dialog(big_video, ZONE)
    d.chk_zoom.setChecked(False)
    d.cmb_h.setCurrentIndex(d.cmb_h.findData(720))
    assert d.max_height == 720 and d.preferred_height == 720
    d.chk_zoom.setChecked(True)                                                    # la zona solo ofrece «Original»…
    assert d.max_height is None and d.preferred_height == 720                      # …pero lo elegido no se pierde
    d.chk_zoom.setChecked(False)
    assert d.max_height == 720


def test_the_height_saved_in_the_settings_is_used_and_not_lost_when_it_does_not_fit(big_video):
    s = QSettings(); s.setValue("export_height", 720)
    d = ExportDialog(big_video, 100, None, OverlayConfig(), True, True, s, zoom=ZONE)
    assert d.max_height is None and d.preferred_height == 720                      # con la zona, «Original»; la preferencia sigue siendo 720p
    d.chk_zoom.setChecked(False)
    assert d.max_height == 720


# ───────────────────────────── desde la ventana ─────────────────────────────
def accept_dialog(monkeypatch, out, uncheck_zoom=False):
    seen = []

    def fake_exec(self):
        seen.append(self)
        if uncheck_zoom:
            self.chk_zoom.setChecked(False)
        return QDialog.Accepted
    monkeypatch.setattr(ExportDialog, "exec", fake_exec)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(out), ""))
    return seen


def test_exporting_from_the_window_with_zoom_gives_the_zone_and_leaves_the_zoom_alone(tone_video, tmp_path, monkeypatch):
    app, w = window_with_overlays(tone_video, tmp_path, monkeypatch)
    w.vv.set_zoom(ZONE)
    out = tmp_path / "zoom.mp4"
    seen = accept_dialog(monkeypatch, out)
    w.export_dialog()
    assert seen and seen[0].view_zoom == ZONE
    assert wait_idle(app, w) and out.exists()
    info = probe_info(out)
    assert (info.width, info.height) == (160, 120)
    assert w.vv.zoom == ZONE                                                       # exportar no cambia lo que se ve


def test_exporting_with_the_option_unchecked_gives_the_whole_video(tone_video, tmp_path, monkeypatch):
    app, w = window_with_overlays(tone_video, tmp_path, monkeypatch)
    w.vv.set_zoom(ZONE)
    out = tmp_path / "entero.mp4"
    accept_dialog(monkeypatch, out, uncheck_zoom=True)
    w.export_dialog()
    assert wait_idle(app, w) and out.exists()
    info = probe_info(out)
    assert (info.width, info.height) == (320, 240) and w.vv.zoom == ZONE


def test_exporting_without_zoom_is_the_usual_whole_video(tone_video, tmp_path, monkeypatch):
    app, w = window_with_overlays(tone_video, tmp_path, monkeypatch)
    out = tmp_path / "normal.mp4"
    seen = accept_dialog(monkeypatch, out)
    w.export_dialog()
    assert seen[0].chk_zoom.isHidden()
    assert wait_idle(app, w) and (probe_info(out).width, probe_info(out).height) == (320, 240)


def test_several_parts_from_the_controller_carry_the_zone(tone_video, tmp_path, monkeypatch):
    app, w = window_with_overlays(tone_video, tmp_path, monkeypatch)
    out = tmp_path / "partes.mp4"
    w.exporter.start_pieces(out, [(0.0, 1.0, "A"), (1.0, 2.0, "B")], None, 1.0, None, True, True, zoom=ZONE)
    assert wait_idle(app, w) and out.exists()
    info = probe_info(out)
    assert (info.width, info.height) == (160, 120) and abs(info.duration - 2.0) < 0.3


def test_the_saved_height_is_what_the_person_chose_not_what_the_zone_forced(tone_video, tmp_path, monkeypatch):
    app, w = window_with_overlays(tone_video, tmp_path, monkeypatch)
    w.settings.setValue("export_height", 720)                                      # la preferencia de siempre
    w.vv.set_zoom(ZONE)
    out = tmp_path / "x.mp4"
    accept_dialog(monkeypatch, out)
    w.export_dialog()
    assert wait_idle(app, w)
    assert int(w.settings.value("export_height")) == 720


@pytest.fixture
def layer_sizes(monkeypatch):
    """Los tamaños a los que los hilos de exportación dibujan la capa de la superposición."""
    from strumming.adapters.gui import exporter
    sizes, real = [], exporter.render_overlay_frame

    def spy(size, *a, **k):
        sizes.append(tuple(size))
        return real(size, *a, **k)
    monkeypatch.setattr(exporter, "render_overlay_frame", spy)
    return sizes


def test_the_overlay_is_drawn_at_the_size_of_the_zone_when_exporting_from_the_window(tone_video, tmp_path, monkeypatch, layer_sizes):
    app, w = window_with_overlays(tone_video, tmp_path, monkeypatch)
    w.vv.set_zoom(ZONE)
    out = tmp_path / "capa.mp4"
    accept_dialog(monkeypatch, out)
    w.export_dialog()
    assert wait_idle(app, w) and out.exists()
    assert layer_sizes and set(layer_sizes) == {(160, 120)}


def test_the_overlay_is_drawn_at_the_size_of_the_zone_in_every_part(tone_video, tmp_path, monkeypatch, layer_sizes):
    app, w = window_with_overlays(tone_video, tmp_path, monkeypatch)
    out = tmp_path / "capas.mp4"
    w.exporter.start_pieces(out, [(0.0, 1.0, "A"), (1.0, 2.0, "B")], None, 1.0, None, True, True, zoom=ZONE)
    assert wait_idle(app, w) and out.exists()
    assert layer_sizes and set(layer_sizes) == {(160, 120)}


def test_without_zoom_the_overlay_is_drawn_at_the_size_of_the_whole_video(tone_video, tmp_path, monkeypatch, layer_sizes):
    app, w = window_with_overlays(tone_video, tmp_path, monkeypatch)
    out = tmp_path / "entero_capa.mp4"
    accept_dialog(monkeypatch, out)
    w.export_dialog()
    assert wait_idle(app, w) and out.exists()
    assert layer_sizes and set(layer_sizes) == {(320, 240)}
