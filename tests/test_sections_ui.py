"""Secciones de la canción en la ventana, sin pantalla (PRD 0009)."""
import json

import pytest
from PySide6.QtWidgets import QApplication

from strumming import bootstrap
from strumming.domain.models import Section
from tests.test_practice_ui import make


@pytest.fixture()
def win(tmp_path):
    w, svc = make(tmp_path)
    w.sections.set_mode("bars")                                       # estas pruebas son de las secciones en compases: parten del modo Compases (el de entrada es Libre)
    w.names, w.warnings, w.jumps = [], [], []
    sc = w.sections
    sc._ask_name = lambda suggestions, text, title, info: w.names.pop(0) if w.names else None
    sc._warn = lambda title, text: w.warnings.append(text)
    w.seek_orig = lambda t: w.jumps.append(round(t, 2))               # sin vídeo real: solo se anota el salto
    yield w
    w.close()


def bars(w):
    e = w.timeline.gt.bar_edges()
    return e, len(e) - 1


def loop(w, a, b):
    w.timeline.loop = (a, b)
    w._loop_changed((a, b))


def secs(w):
    return [(s.name, s.first, s.last) for s in w.sections.sections]


def test_save_loop_as_section_rounds_to_bars_and_lists_it(win):
    w = win
    e, n = bars(w)
    assert n >= 6 and not w.sections_panel.btn_save_section.isEnabled()          # sin bucle: no se puede
    assert "Marca un bucle" in w.sections_panel.hint.text()
    loop(w, e[3] + 0.3, e[5] - 0.2)                                              # a ojo: del compás 3 al 4
    assert w.sections_panel.btn_save_section.isEnabled() and "compases 3–4" in w.sections_panel.hint.text()
    w.names.append("Verso")
    w.sections_panel.btn_save_section.click()
    assert secs(w) == [("Verso", 3, 4)] and w.timeline.loop is None             # el bucle libre se quita al guardarlo
    t = w.sections_panel.sections_table
    assert t.topLevelItemCount() == 1 and t.topLevelItem(0).text(0) == "Verso" and t.topLevelItem(0).text(1) == "3–4"
    assert w.timeline.sections and w.timeline.sections[0][2] == "Verso"
    saved = json.loads(bootstrap.services().repository.location(w.video).read_text())
    assert saved["sections"] == [{"name": "Verso", "first": 3, "last": 4}]


def test_cancelling_the_name_saves_nothing_and_names_can_repeat(win):
    w = win
    e, n = bars(w)
    loop(w, e[1], e[2]); w.sections.save_loop()                                  # sin nombre (cancelado)
    assert secs(w) == []
    w.names += ["Estribillo", "Estribillo"]
    loop(w, e[1], e[2]); w.sections.save_loop()
    loop(w, e[5], e[6]); w.sections.save_loop()
    assert secs(w) == [("Estribillo", 1, 1), ("Estribillo", 5, 5)]               # huecos y nombre repetido, bien


def test_overlap_is_rejected_naming_the_clashing_section(win):
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section("Verso", 3, 4)]
    w.sections.refresh()
    loop(w, e[4], e[6])                                                          # compases 4–5: choca con Verso
    assert "Se cruza con «Verso»" in w.sections_panel.hint.text()
    w.names.append("Puente"); w.sections.save_loop()
    assert secs(w) == [("Verso", 3, 4)] and "«Verso»" in w.warnings[0] and w.names == ["Puente"]


def test_without_a_grid_a_section_in_bars_has_no_place_on_the_strip_but_one_in_seconds_still_does(win):
    w = win
    w.analysis.sections = [Section("Verso", 3, 4), Section.in_seconds("Riff", 2.0, 3.0)]
    w.analysis.grid = None
    w.timeline.grid = None
    w.timeline.refresh(); w._update_pattern()
    assert [b[2] for b in w.timeline.sections] == ["Verso", "Riff"]              # la lista y la franja siguen siendo la misma (los índices coinciden)
    assert w.timeline.sections[0][0] == w.timeline.sections[0][1] == 0.0         # la de compases no tiene dónde ponerse: sin ancho
    assert w.timeline.sections[1][:3] == (2.0, 3.0, "Riff")
    w.timeline.grab()                                                            # pintar la franja con un bloque sin ancho no falla
    w.timeline.sectionClicked.emit(1)
    assert w.sections.chosen.name == "Riff"
    w.sections.save_loop()                                                       # sin bucle no hay nada que guardar
    assert [s.name for s in w.analysis.sections] == ["Verso", "Riff"]


def test_click_goes_to_the_start_and_double_click_makes_the_loop(win):
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section("Intro", 1, 2), Section("Verso", 3, 4)]
    w.sections.refresh()
    w.sections_panel.clicked.emit(1)
    assert w.jumps[-1] == round(e[3], 2) and w.timeline.loop is None
    w.sections_panel.activated.emit(1)
    a, b = w.timeline.loop
    assert abs(a - e[3]) < 1e-6 and abs(b - e[5]) < 1e-6 and w.jumps[-1] == round(e[3], 2)
    w.sections_panel.clicked.emit(7)                                             # índice fuera de rango: no pasa nada
    w.sections_panel.activated.emit(-1)


def test_next_and_previous_section_follow_the_player_conventions(win):
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section("A", 1, 2), Section("B", 3, 4), Section("C", 5, 6)]
    w.sections.refresh()
    pos = {"t": e[1] + 0.1}
    w.orig_pos = lambda: pos["t"]
    w.sections.step(1); assert w.jumps[-1] == round(e[3], 2)                     # de A a B
    pos["t"] = e[5] + 0.1                                                        # en C, empezando
    w.sections.step(-1); assert w.jumps[-1] == round(e[3], 2)                    # a B (C acaba de empezar)
    pos["t"] = e[5] + 3.0                                                        # bien dentro de C
    w.sections.step(-1); assert w.jumps[-1] == round(e[5], 2)                    # al inicio de C
    pos["t"] = e[7]; k = len(w.jumps)
    w.sections.step(1); assert len(w.jumps) == k                                 # tras la última: nada
    w.analysis.sections = []; w.sections.refresh()
    w.sections.step(1); w.sections.step(-1); assert len(w.jumps) == k            # sin secciones: nada


def test_shortcuts_and_menu_entries_exist(win):
    w = win
    for name, key in (("Sección anterior", "["), ("Sección siguiente", "]")):
        assert w._acts[name].shortcut().toString() == key


def test_rename_adjust_delete_and_undo_redo(win):
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section("Verso", 1, 2), Section("Coro", 4, 5)]
    w._reset_history(); w.sections.refresh()
    w.names.append("Estribillo"); w.sections.rename(1)
    assert secs(w)[1][0] == "Estribillo"
    w.sections._ask_bars = lambda s, nb: (3, 5)
    w.sections.adjust(0)                                                         # 3–5 choca con Estribillo (4–5)
    assert secs(w)[0] == ("Verso", 1, 2) and "«Estribillo»" in w.warnings[-1]
    w.sections._ask_bars = lambda s, nb: (1, 3)
    w.sections.adjust(0); assert secs(w)[0] == ("Verso", 1, 3)
    w.sections.delete(1); assert secs(w) == [("Verso", 1, 3)]
    w.undo(); assert secs(w) == [("Verso", 1, 3), ("Estribillo", 4, 5)]
    w.undo(); assert secs(w) == [("Verso", 1, 2), ("Estribillo", 4, 5)]
    w.undo(); w.undo(); assert secs(w) == [("Verso", 1, 2), ("Coro", 4, 5)]
    assert w.sections_panel.sections_table.topLevelItemCount() == 2              # la lista sigue al deshacer
    w.redo(); assert secs(w)[1][0] == "Estribillo"
    assert "renombrar" in w.history.undo_label


def test_creating_a_section_can_be_undone(win):
    w = win
    e, n = bars(w)
    w._reset_history()
    w.names.append("Intro"); loop(w, e[1], e[3]); w.sections.save_loop()
    assert secs(w) == [("Intro", 1, 2)]
    w.undo(); assert secs(w) == [] and w.sections_panel.sections_table.topLevelItemCount() == 0


def test_the_current_section_is_highlighted_while_playing(win):
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section("A", 1, 2), Section("B", 4, 5)]
    w.sections.refresh()
    w._advance(e[1] + 0.2)
    assert w.sections_panel.sections_table.currentItem().text(0) == "A" and w.timeline.cur_section == 0
    w._advance(e[3] + 0.2)                                                       # compás 3: hueco sin sección
    assert w.sections_panel.sections_table.currentItem() is None and w.timeline.cur_section == -1
    w._advance(e[4] + 0.2)
    assert w.sections_panel.sections_table.currentItem().text(0) == "B" and w.timeline.cur_section == 1


def test_changing_the_tempo_keeps_bar_numbers_and_trims_what_falls_off(win):
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section("Intro", 1, 2), Section("Final", n - 1, n)]
    w.sections.refresh()
    w.bpm.setValue(w.bpm.value() * 2)                                            # el doble de rápido = el doble de compases
    assert secs(w) == [("Intro", 1, 2), ("Final", n - 1, n)]                     # mismos números de compás: se mueven en el tiempo
    w.bpm.setValue(w.bpm.value() / 4)                                            # a la cuarta parte: muchos menos compases
    e2, n2 = bars(w)
    assert n2 < n
    assert all(s.last <= n2 for s in w.analysis.sections)
    assert "Secciones:" in w.status.text() and ("Final" in w.status.text())


def test_changing_beats_per_bar_leaves_the_sections_alone(win):
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section("Final", n - 1, n)]
    w.sections.refresh()
    w.bar.setValue(3)
    assert secs(w) == [("Final", n - 1, n)]


def test_old_files_open_without_sections_and_the_band_is_only_there_with_sections(win):
    w = win
    assert w.timeline.sections == [] and w.timeline._top() == 0
    w.analysis.sections = [Section("A", 1, 2)]
    w.sections.refresh()
    assert w.timeline._top() > 0
    w.timeline.grab()                                                            # se dibuja con franja sin errores
    w.analysis.sections = []; w.sections.refresh()
    assert w.timeline._top() == 0


def test_in_practice_choosing_a_section_makes_it_the_loop_and_restarts_the_ramp(win):
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section("A", 1, 2), Section("B", 3, 4)]
    w.sections.refresh()
    w.set_workmode("practica")
    assert w.practice.active
    restarted = []
    w.practice.restart_ramp = lambda: restarted.append(1)
    w.sections_panel.clicked.emit(1)                                             # un solo clic en la Práctica: ya es el bucle
    a, b = w.timeline.loop
    assert abs(a - e[3]) < 1e-6 and abs(b - e[5]) < 1e-6 and restarted
    assert w.practice.engine is not None
    w.sections.step(-1)                                                          # con bucle puesto, «anterior» mueve el bucle
    a, b = w.timeline.loop
    assert abs(a - e[1]) < 1e-6
    w.set_workmode("ver")
    w.sections_panel.clicked.emit(1)
    assert w.timeline.loop is not None                                           # fuera de la Práctica un clic solo salta (el bucle ya estaba)


def test_the_overlay_label_names_the_section_and_can_be_turned_off(win):
    import dataclasses
    from strumming.adapters.gui.overlay import overlay_text
    from strumming.adapters.gui.exporter import render_overlay_frame
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section("Estribillo", 2, 3)]
    w.sections.refresh()
    inside, outside = w._overlay_state(e[2] + 0.3)[0], w._overlay_state(e[5] + 0.3)[0]
    cfg = w.overlay_cfg
    assert overlay_text(cfg, inside, 2).startswith("Compás 2")                         # el nombre ya no va dentro del recuadro del metrónomo
    assert inside.section == "Estribillo" and outside.section is None
    off = dataclasses.replace(cfg, show_section=False)
    size = (640, 360)
    a = render_overlay_frame(size, cfg, inside, 4, 2, None, None)                     # el mismo dibujo que usa la exportación
    b = render_overlay_frame(size, off, inside, 4, 2, None, None)
    assert a != b
    solo = dataclasses.replace(cfg, enabled=False)                                     # sin metrónomo, la sección se dibuja igual
    assert render_overlay_frame(size, solo, inside, 4, 2, None, None) is not None
    assert render_overlay_frame(size, solo, outside, 4, 2, None, None) is None


def test_overlay_settings_have_a_tab_for_the_section(win):
    from strumming.adapters.gui.overlay import OverlayDialog
    w = win
    w.open_overlay_settings()
    d = w._overlay_dlg
    sw = w._settings_win
    assert [sw.titles[k] for k in sw.overlay_keys] == ["Metrónomo", "Acordes", "Velocidad", "Sección"]
    d.chk["show_section"].setChecked(False); assert not w.overlay_cfg.show_section
    d.sliders["section_size"].setValue(200); assert w.overlay_cfg.section_size == 200


def test_export_dialog_offers_one_section_as_the_range(win, monkeypatch, tmp_path):
    from strumming.adapters.gui.exporter import ExportDialog
    from strumming.domain.timecodes import VideoInfo
    import strumming.adapters.gui.exporter as ex
    monkeypatch.setattr(ex.bootstrap.services().probe, "info", lambda v: VideoInfo(320, 240, 30.0, 20.0, True, "", "", ""))
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section("Verso", 1, 2), Section("Estribillo", 3, 3), Section("Estribillo", 4, 5)]
    w.sections.refresh()
    choices = w.exporter._section_choices()
    assert [c[0] for c in choices] == ["Verso · compases 1–2", "Estribillo · compás 3", "Estribillo · compases 4–5"]
    assert [c[3] for c in choices] == ["Verso", "Estribillo compases 3", "Estribillo compases 4-5"]       # nombres repetidos: se distinguen
    d = ExportDialog(w.video, 100, None, w.overlay_cfg, True, False, w.settings, spans=w._spans, current=e[4] + 0.3, sections=choices)
    assert d.r_section.isEnabled() and d.cmb_section.currentIndex() == 2                                  # la sección en la que estás
    assert not d.r_section.isChecked() and d.start == 0.0                                                 # por defecto, todo el vídeo
    d.r_section.setChecked(True)
    assert abs(d.start - e[4]) < 1e-6 and abs(d.end - e[6]) < 1e-6 and d.label == "Estribillo compases 4-5"
    d.cmb_section.setCurrentIndex(0)
    assert abs(d.start - e[1]) < 1e-6 and d.label == "Verso" and "Durará" in d.lbl_summary.text()
    none = ExportDialog(w.video, 100, None, w.overlay_cfg, True, False, w.settings, spans=w._spans, current=0.0)
    assert not none.r_section.isEnabled() and "aún no hay" in none.r_section.text()


def test_exporting_a_section_gives_the_right_duration(tone_video, tmp_path):
    import subprocess
    from strumming.domain import quality as Q
    out = bootstrap.services().export_video.run(tone_video, tmp_path / "s.mp4", speed=1.0, start=1.0, end=3.0, quality=Q.FAST)
    d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)],
                             capture_output=True, text=True, check=True).stdout)
    assert abs(d - 2.0) < 0.2


def test_export_dialog_exports_several_sections_in_one_video_in_song_order(tmp_path, monkeypatch):
    from strumming.adapters.gui.exporter import ExportDialog
    from strumming.domain.timecodes import VideoInfo
    import strumming.adapters.gui.exporter as ex
    v = tmp_path / "v.mp4"; v.write_bytes(b"x")
    monkeypatch.setattr(ex.bootstrap.services().probe, "info", lambda _v: VideoInfo(320, 240, 30.0, 60.0, True, "", "", ""))
    from PySide6.QtCore import QSettings
    secs = [("Intro · 1-2", 0.0, 4.0, "Intro"), ("Verso · 3-4", 4.0, 8.0, "Verso"), ("Estribillo · 5-6", 8.0, 12.0, "Estribillo")]
    d = ExportDialog(v, 100, None, ex.OverlayConfig(), True, False, QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat), sections=secs)
    d.r_sections.setChecked(True)
    assert d.is_multi is False and d.pieces == [(0.0, 4.0, "Intro")]            # solo la de dónde estás
    d.section_chips[0].setChecked(False); assert not d.btn_ok.isEnabled()         # ninguna: no se puede exportar
    d.section_chips[2].setChecked(True); d.section_chips[1].setChecked(True)
    assert d.is_multi and d.pieces == [(4.0, 8.0, "Verso"), (8.0, 12.0, "Estribillo")] and d.label == "Verso+Estribillo"
    assert "8,0" in d.lbl_summary.text() or "0:08" in d.lbl_summary.text()
    d.spin_speed.setValue(50); assert "0:16" in d.lbl_summary.text()


def test_export_dialog_rereads_the_overlay_after_its_settings_change(tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings
    from strumming.adapters.gui.exporter import ExportDialog
    from strumming.domain.timecodes import VideoInfo
    import dataclasses
    import strumming.adapters.gui.exporter as ex
    v = tmp_path / "v.mp4"; v.write_bytes(b"x")
    monkeypatch.setattr(ex.bootstrap.services().probe, "info", lambda _v: VideoInfo(320, 240, 30.0, 60.0, True, "", "", ""))
    cfg = ex.OverlayConfig()
    d = ExportDialog(v, 100, None, cfg, True, True, QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat))
    d.sync_overlay(dataclasses.replace(cfg, enabled=False, chord_enabled=False, speed_enabled=True))
    assert not d.metro and not d.chords and d.speed_label


def test_a_saved_section_shows_up_at_once_in_the_letra_panel_and_unlocks_pasting(win):
    """Fallo visto en la ventana real: la sección existía en la línea de tiempo, pero «Letra» seguía diciendo que no había ninguna."""
    w = win
    e, n = bars(w)
    p = w.letra_panel
    assert p.cmb_lyrics_section.itemText(0) == "Toda la canción"
    loop(w, e[3] + 0.3, e[5] - 0.2)
    w.names.append("Intro")
    w.sections_panel.btn_save_section.click()
    assert p.cmb_lyrics_section.itemText(0).startswith("Intro") and p.cmb_lyrics_section.count() == 1
