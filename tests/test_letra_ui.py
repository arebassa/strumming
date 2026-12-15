"""Panel «Letra» y exportar en ChordPro (sin pantalla)."""
import pytest
from PySide6.QtGui import QGuiApplication, QTextCursor

from strumming.adapters.gui.chord_sheet import ChordSheetDialog
import strumming.bootstrap as bs
from test_cifrado_ui import make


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


def test_paste_is_disabled_with_a_reason_without_sections_chords_or_grid(tmp_path):
    w = make(tmp_path, sections=False)
    assert not panel(w).btn_paste_chords.isEnabled() and "secciones" in panel(w).btn_paste_chords.toolTip()
    w2 = make(tmp_path, chords=False)
    assert not panel(w2).btn_paste_chords.isEnabled() and "acordes" in panel(w2).btn_paste_chords.toolTip()
    w3 = make(tmp_path)
    assert panel(w3).btn_paste_chords.isEnabled()
    w3.analysis.grid = None; w3._update_pattern()
    assert not panel(w3).btn_paste_chords.isEnabled() and "cuadrícula" in panel(w3).btn_paste_chords.toolTip()


def test_export_dialog_chordpro_shows_exactly_the_lyrics_and_saves_a_cho(tmp_path):
    w = make(tmp_path)
    w.analysis.lyrics = "{title: X}\n[C]hola [G]mundo\n"
    sheet = bs.services().chord_sheet
    a = w.analysis
    saved = []
    d = ChordSheetDialog("t", sheet.sections(a), lambda o: sheet.render(a, o), lambda t, e: saved.append((t, e)) or "x.cho", w.settings,
                         chordpro=lambda: sheet.chordpro(a, "Quan"))
    w.settings.remove("cifrado/format")
    d = ChordSheetDialog("t", sheet.sections(a), lambda o: sheet.render(a, o), lambda t, e: saved.append((t, e)) or "x.cho", w.settings,
                         chordpro=lambda: sheet.chordpro(a, "Quan"))
    assert d.is_chordpro and not d.opts.isVisibleTo(d)                  # ChordPro es el formato por defecto
    assert d.cifrado == "{title: X}\n[C]hola [G]mundo\n"
    d.btn_cifrado.setChecked(True); assert not d.is_chordpro and d.opts.isVisibleTo(d)
    d.btn_chordpro.setChecked(True)
    d.save(); assert saved == [("{title: X}\n[C]hola [G]mundo\n", "cho")]
    d2 = ChordSheetDialog("t", sheet.sections(a), lambda o: sheet.render(a, o), lambda t, e: None, w.settings, chordpro=lambda: sheet.chordpro(a, "Quan"))
    assert d2.is_chordpro                                            # el formato se recuerda
    d2.btn_cifrado.setChecked(True)
    d3 = ChordSheetDialog("t", sheet.sections(a), lambda o: sheet.render(a, o), lambda t, e: None, w.settings, chordpro=lambda: sheet.chordpro(a, "Quan"))
    assert not d3.is_chordpro                                          # y se recuerda también el cifrado
    d3.btn_chordpro.setChecked(True)


def test_empty_lyrics_export_the_header_and_the_menu_allows_lyrics_without_a_grid(tmp_path):
    w = make(tmp_path)
    sheet = bs.services().chord_sheet
    assert sheet.chordpro(w.analysis, "Quan").startswith("{title: Quan}\n{time: 4/4}")
    w2 = make(tmp_path, chords=False, grid=False)
    w2.analysis.grid = None; w2.analysis.lyrics = "hola"
    w2.chord_sheet.refresh_action()
    assert w2._acts["Exportar letra…"].isEnabled()
    w2.analysis.lyrics = ""; w2.chord_sheet.refresh_action()
    assert not w2._acts["Exportar letra…"].isEnabled()
    assert sheet.chordpro_header(w2.analysis, "X") == "{title: X}\n"


def test_reanalysing_keeps_the_lyrics(tmp_path):
    w = make(tmp_path)
    w.analysis.lyrics = "mi letra"
    from strumming.domain.merge import merge_keep_manual
    from strumming.domain.models import Analysis
    new = Analysis(str(w.video), 20.0, 30.0)
    assert merge_keep_manual(new, w.analysis).lyrics == "mi letra"
    new2 = Analysis(str(w.video), 20.0, 30.0)
    out = bs.services().songs.integrate(new2, w.video, w.analysis, keep_manual=False)
    assert out.lyrics == "mi letra"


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
