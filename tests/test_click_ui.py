from PySide6.QtCore import Qt
"""Ajustes del clic en la interfaz: diálogo, guardado por canción, preferencia global, historial, reproducción y exportación."""
import json

from PySide6.QtWidgets import QApplication

from strumming.domain import click as ck
from strumming.adapters import json_store as store
from strumming.domain.models import Analysis, Grid, Strum, SONORO, DOWN, UP
from strumming.adapters.gui.click_dialog import ClickDialog
from strumming.adapters.gui.main import MainWindow


def make_window(tmp_path, subs=2, beats=4):
    QApplication.instance() or QApplication([])
    w = MainWindow(); w.resize(1000, 800)
    v = tmp_path / "v.mp4"; v.write_bytes(b"x"); w.video = v
    sts = [Strum(1.0 + 0.25 * i, SONORO, DOWN if i % 2 == 0 else UP) for i in range(60)]
    w.set_analysis(Analysis(str(v), 16.0, 30.0, sts, grid=Grid(120.0, beats, 1.0, subs, anchored=True)))
    w.orig_pos = lambda: 2.13
    w.show()
    return w


def test_dialog_grid_has_one_cell_per_slot_and_edits_the_chosen_one(tmp_path):
    QApplication.instance() or QApplication([])
    d = ClickDialog(ck.ClickSettings.default(4, 4))
    assert len(d.buttons) == 16 and d.buttons[0].isChecked()
    got = []
    d.edited.connect(got.append)
    d.buttons[6].click()                                              # pulso 2, subdivisión «y»
    assert "pulso 2" in d.lbl_sel.text() and "«y»" in d.lbl_sel.text()
    d.cmb_sound.setCurrentIndex(ck.SOUNDS.index("cencerro")); d.spin_vol.setValue(70)
    assert got[-1].cells[6].sound == "cencerro" and got[-1].cells[6].volume == 70
    assert got[-1].cells[0].sound == "clic"                           # el resto, intacto
    assert d.buttons[6].sound == "cencerro" and d.buttons[6].volume == 70


def test_dialog_shortcuts_preview_and_reset(tmp_path):
    QApplication.instance() or QApplication([])
    d = ClickDialog(ck.ClickSettings.default(4, 2))
    prev, got, resets, defaults = [], [], [], []
    d.previewRequested.connect(lambda s, v: prev.append((s, v))); d.edited.connect(got.append)
    d.resetRequested.connect(lambda: resets.append(1)); d.defaultRequested.connect(defaults.append)
    d.buttons[2].click(); d.cmb_sound.setCurrentIndex(ck.SOUNDS.index("madera")); d.spin_vol.setValue(90)
    d.btn_all_beats.click()
    assert [c.sound for c in got[-1].cells[0::2]] == ["madera"] * 4 and all(c.volume == 90 for c in got[-1].cells[0::2])
    assert [c.sound for c in got[-1].cells[1::2]] == ["silencio"] * 4          # las subdivisiones, intactas
    d.btn_all_subs.click()
    assert all(c.sound == "madera" for c in got[-1].cells)
    d.btn_try.click(); assert prev[-1] == ("madera", 90)
    d.btn_reset.click(); assert resets == [1]
    d.btn_default.click(); assert defaults[-1] == d.s
    d.set_settings(ck.ClickSettings.default(4, 2))
    assert all(b.sound in ("clic", "silencio") for b in d.buttons)           # «Restablecer» refresca la rejilla
    d1 = ClickDialog(ck.ClickSettings.default(4, 1))
    assert not d1.btn_all_subs.isEnabled()                                    # sin subdivisiones no hay a qué aplicar


def test_dialog_without_grid_is_disabled_with_a_warning():
    QApplication.instance() or QApplication([])
    d = ClickDialog(ck.ClickSettings.default(), has_grid=False)
    assert "cuadrícula" in d.lbl_info.text() and not d.editor.isEnabled() and not d.btn_default.isEnabled()


def test_song_settings_are_saved_undone_and_reset_to_the_global(tmp_path):
    w = make_window(tmp_path)
    assert w._click_settings().at(0, 0).sound == "clic" and w.analysis.click is None
    s = w._click_settings().copy(); s.at(0, 0).sound = "cencerro"
    w._click_edited(s)
    assert w.analysis.click.at(0, 0).sound == "cencerro" and store.load(w.video).click.at(0, 0).sound == "cencerro"
    assert w.act_undo.isEnabled() and "ajustes del clic" in w.act_undo.text()
    w.undo()
    assert w.analysis.click is None and w._click_settings().at(0, 0).sound == "clic"
    w.redo()
    assert w.analysis.click.at(0, 0).sound == "cencerro"
    # preferencia global: la usan las canciones sin ajustes propios
    g = ck.ClickSettings.default(4, 2); g.at(1, 0).sound = "pitido"
    w._click_make_default(g)
    assert json.loads(w.settings.value("click_default"))["cells"][2]["sound"] == "pitido"
    w._click_reset()                                                          # «Restablecer»: vuelve a la global
    assert w.analysis.click is None and w._click_settings().at(1, 0).sound == "pitido"
    other = make_window(tmp_path / ".." / tmp_path.name)                       # otra ventana: lee la global de las preferencias
    assert other._click_settings().at(1, 0).sound == "pitido"
    w.close(); other.close()


def test_changing_the_grid_adapts_the_click_without_losing_cells(tmp_path):
    w = make_window(tmp_path, subs=2)
    s = w._click_settings().copy(); s.at(1, 0).sound = "cencerro"; s.at(2, 1).sound = "madera"
    w._click_edited(s)
    w.analysis.grid.subdivisions = 4
    t = w._click_settings()
    assert t.per_bar == 16 and t.at(1, 0).sound == "cencerro" and t.at(2, 2).sound == "madera"
    assert w.analysis.click.per_bar == 8                                      # lo guardado no se toca hasta que se edite
    w.close()


def test_playback_fires_the_cell_of_each_slot(tmp_path):
    w = make_window(tmp_path)
    s = w._click_settings().copy(); s.at(0, 0).sound, s.at(0, 0).volume = "cencerro", 100
    s.at(1, 1).sound, s.at(1, 1).volume = "madera", 30
    w._click_edited(s)
    played = []
    w._play_sound = lambda sound, vol: played.append((sound, vol))
    for k in range(8):
        w._play_click(k)
    assert played[0] == ("cencerro", 100) and played[1] == ("silencio", 45)
    assert played[3] == ("madera", 30) and played[2] == ("clic", 80)
    w.close()


def test_click_volume_does_not_depend_on_the_main_volume(tmp_path):
    w = make_window(tmp_path)
    w.vol.setValue(10); w.chk_mute.setChecked(True)
    calls = []
    class Fx:                                   # el efecto de sonido recibe el volumen del clic, no el general
        def setVolume(self, v): calls.append(v)
        def play(self): calls.append("play")
    w._click_fx["clic"] = Fx()
    w._play_sound("clic", 80)
    assert calls == [0.8, "play"]
    w.close()


def test_click_events_for_export_start_at_the_song_start_and_respect_the_range(tmp_path):
    w = make_window(tmp_path)
    ev = w._click_events(0.0, None)
    assert ev and min(t for t, *_ in ev) >= w._song_start() - 1e-6
    ev = w._click_events(3.0, 5.0)
    assert ev and all(3.0 <= t < 5.0 for t, *_ in ev)
    w.analysis.grid = None; w.timeline.set_data(16.0, w.analysis.strums, None)
    assert w._click_events(0.0, None) == [] and w._click_settings() is None
    w.close()


def test_entry_points_menu_and_bar(tmp_path, monkeypatch):
    w = make_window(tmp_path)
    acts = {a.text(): a for m in w.menuBar().findChildren(type(w.menuBar().addMenu("x"))) for a in m.actions()}
    assert "Ajustes del clic…" in acts and "Clic (metrónomo sonoro)" in acts
    w.show()
    acts["Ajustes del clic…"].trigger()
    win = w._settings_win
    assert win.isVisible() and win.tabs.currentIndex() == 1 and w._click_dlg.has_grid           # el atajo del menú abre Ajustes en la pestaña Clic
    w.btn_settings.click()
    assert w._settings_win is win and win.tabs.currentIndex() == 0                               # el engranaje: la misma ventana, en Superposición
    acts["Ajustes de la superposición…"].trigger(); assert win.tabs.currentIndex() == 0
    assert w.chk_metro.contextMenuPolicy() != Qt.CustomContextMenu                               # el clic derecho del botón del clic ya no abre ajustes
    win.close()
    assert acts["Clic (metrónomo sonoro)"].isChecked() == w.chk_metro.isChecked()
    w.close()


def test_export_dialog_offers_the_click_only_with_a_grid(tone_video):
    from PySide6.QtCore import QSettings
    from strumming.adapters.gui.exporter import ExportDialog
    from strumming.adapters.gui.overlay import OverlayConfig
    QApplication.instance() or QApplication([])
    d = ExportDialog(tone_video, 100, None, OverlayConfig(), True, False, QSettings(), has_click=True)
    assert d.chk_click.isEnabled() and not d.click
    d.chk_click.setChecked(True); assert d.click
    d2 = ExportDialog(tone_video, 100, None, OverlayConfig(), False, False, QSettings(), has_click=False)
    assert not d2.chk_click.isEnabled() and not d2.click


def test_settings_window_has_two_tabs_and_follows_the_open_song(tmp_path):
    w = make_window(tmp_path); w.show()
    w.open_settings_window()
    win = w._settings_win
    assert win.windowTitle() == "Ajustes" and [win.tabs.tabText(i) for i in range(win.tabs.count())] == ["Superposición", "Clic"]
    assert not win.isModal() and not w._overlay_dlg.btn_close.isVisibleTo(win) and not w._click_dlg.btn_close.isVisibleTo(win)   # un solo «Cerrar»
    win.show_tab("clic")
    assert w._click_dlg.has_grid
    from strumming.domain.models import Analysis
    w.set_analysis(Analysis(str(w.video), 16.0, 30.0, []))                                       # otra canción, sin rasgueos ni cuadrícula
    assert not w._click_dlg.has_grid                                                             # la pestaña del clic enseña la suya
    win.close(); w.close()
