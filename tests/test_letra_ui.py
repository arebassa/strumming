"""Panel «Letra» y exportar en ChordPro (sin pantalla)."""
import pytest
from PySide6.QtGui import QGuiApplication, QTextCursor

import strumming.bootstrap as bs
from test_lyrics_export_ui import make


def panel(w):
    return w.letra_panel


def test_a_song_without_lyrics_opens_with_the_header_as_plain_text(tmp_path):
    w = make(tmp_path)
    t = panel(w).text()
    assert t.startswith("{title: Quan}\n{time: 4/4}\n{tempo: 120}\n")
    assert w.analysis.lyrics == ""                      # no se guarda hasta que se edita


def test_typing_updates_the_song_and_is_saved_and_restored(tmp_path):
    w = make(tmp_path)
    panel(w).lyrics_text.appendPlainText("Camino por la orilla")
    assert "Camino por la orilla" in w.analysis.lyrics
    w.lyrics._flush()
    again = bs.services().repository.load(w.video)
    assert again is not None and "Camino por la orilla" in again.lyrics
    w.set_analysis(again, keep_history=True)
    assert "Camino por la orilla" in panel(w).text() and panel(w).text() == again.lyrics


def test_the_header_is_never_rewritten_by_the_app(tmp_path):
    w = make(tmp_path)
    panel(w).set_text("{title: Mío}\nhola\n"); panel(w).textEdited.emit(panel(w).text())
    w.analysis.grid.bpm = 90.0
    w._update_pattern()                                 # cambia algo de la canción: el texto no se toca
    assert panel(w).text() == "{title: Mío}\nhola\n" and w.analysis.lyrics == "{title: Mío}\nhola\n"


def test_clearing_the_text_does_not_bring_the_header_back_until_the_song_is_reloaded(tmp_path):
    w = make(tmp_path)
    panel(w).lyrics_text.clear()
    w._update_pattern()
    assert panel(w).text() == ""


def test_paste_chords_inserts_below_the_cursor_and_never_deletes(tmp_path):
    w = make(tmp_path)
    p = panel(w)
    p.set_text("Hola mundo\nsegunda línea")
    p.cmb_lyrics_section.setCurrentIndex(1)                         # Verso (compases 3-4)
    p.lyrics_text.moveCursor(QTextCursor.End); p.btn_paste_chords.click()
    t = p.text()
    assert t.startswith("Hola mundo\nsegunda línea\n\n{start_of_verse: Verso}\n[") and t.rstrip().endswith("{end_of_verse}")
    p.lyrics_text.selectAll(); p.btn_paste_chords.click()           # con todo seleccionado: no sustituye
    assert p.text().startswith("Hola mundo\nsegunda línea\n\n{start_of_verse: Verso}") and p.text().count("{start_of_verse: Verso}") == 2
    p.set_text("uno\ndos"); c = p.lyrics_text.textCursor(); c.setPosition(2); p.lyrics_text.setTextCursor(c)
    p.btn_paste_chords.click()
    assert p.text().startswith("uno\n\n{start_of_verse: Verso}") and p.text().endswith("{end_of_verse}\n\ndos")
    p.set_text(""); p.btn_paste_chords.click()
    assert p.text().startswith("{start_of_verse: Verso}")


def test_paste_as_grid_and_lines_of_four_bars(tmp_path):
    w = make(tmp_path)
    p = panel(w); p.set_text("")
    p.cmb_lyrics_section.setCurrentIndex(0); p.cmb_paste_mode.setCurrentText("rejilla"); p.spin_per_line.setValue(1)
    p.btn_paste_chords.click()
    assert p.text().startswith("{start_of_grid: Intro}\n| ") and p.text().count("\n| ") == 2 and "{end_of_grid}" in p.text()
    assert w.settings.value("letra/mode") == "rejilla" and int(w.settings.value("letra/per_line")) == 1
    p.cmb_paste_mode.setCurrentText("en línea"); p.spin_per_line.setValue(2)


def test_changing_the_section_selector_does_not_touch_the_text(tmp_path):
    w = make(tmp_path)
    p = panel(w); p.set_text("mi letra")
    p.cmb_lyrics_section.setCurrentIndex(1); p.cmb_lyrics_section.setCurrentIndex(0)
    assert p.text() == "mi letra"


def test_without_sections_the_whole_song_can_be_pasted(tmp_path):
    w = make(tmp_path, sections=False)
    p = panel(w)
    assert p.btn_paste_chords.isEnabled() and p.cmb_lyrics_section.count() == 1 and p.cmb_lyrics_section.itemText(0) == "Toda la canción"
    p.set_text(""); p.btn_paste_chords.click()
    assert p.text().startswith("{start_of_verse: Canción}") or p.text().startswith("{start_of_grid: Canción}")
    assert "[G]" in p.text() or "| G" in p.text()


def test_entering_letra_refreshes_sections_even_if_nobody_told_the_panel(tmp_path):
    from strumming.domain.sections import Section
    w = make(tmp_path, sections=False)
    w.analysis.sections.append(Section("Verso", 1, 2))              # cambio directo, sin pasar por el controlador de secciones
    w.set_workmode("letra")
    assert panel(w).cmb_lyrics_section.itemText(0).startswith("Verso")


def test_paste_is_disabled_with_a_reason_without_chords_or_grid(tmp_path):
    w2 = make(tmp_path, chords=False)
    assert not panel(w2).btn_paste_chords.isEnabled() and "acordes" in panel(w2).btn_paste_chords.toolTip()
    w3 = make(tmp_path)
    assert panel(w3).btn_paste_chords.isEnabled()
    w3.analysis.grid = None; w3._update_pattern()
    assert not panel(w3).btn_paste_chords.isEnabled() and "cuadrícula" in panel(w3).btn_paste_chords.toolTip()


def test_letra_is_its_own_mode_between_nombrar_and_practica_with_the_whole_panel(tmp_path):
    from strumming.adapters.gui.modes import WORK_MODES
    keys = [k for k, _l in WORK_MODES]
    assert keys.index("letra") == keys.index("nombrar") + 1 == keys.index("practica") - 1
    w = make(tmp_path)
    assert w._acts["Letra"].shortcuts()[0].toString() == "Ctrl+7" and w._acts["Práctica"].shortcuts()[0].toString() == "Ctrl+6"
    w.set_workmode("letra")
    assert w.letra_panel.isVisibleTo(w)
    shown = [f for f, modes in w._panels.items() if f.isVisibleTo(w)]
    assert len(shown) == 1                                           # en este modo el inspector es solo la letra
    for mode in ("ver", "ralentizar", "rasgueos", "marcar", "nombrar", "practica"):
        w.set_workmode(mode)
        assert not w.letra_panel.isVisibleTo(w), mode
