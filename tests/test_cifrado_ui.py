"""Exportar letra y cifrado: la ventana, el menú y el guardado (sin pantalla)."""
import pytest
from PySide6.QtWidgets import QApplication

from strumming.adapters.gui.chord_sheet import ChordSheetDialog
from strumming.adapters.gui.main import MainWindow
from strumming.domain.models import DOWN, SONORO, Analysis, Chord, Grid, Strum
from strumming.domain.sections import Section


def make(tmp_path, chords=True, grid=True, sections=True):
    QApplication.instance() or QApplication([])
    w = MainWindow(); w.resize(1000, 800)
    v = tmp_path / "Quan.mp4"; v.write_bytes(b"x"); w.video = v
    sts = [Strum(1.0 + 0.25 * i, SONORO, DOWN) for i in range(60)]
    a = Analysis(str(v), 20.0, 30.0, sts, grid=Grid(120.0, 4, 1.0, 2, anchored=True))
    if chords:
        a.chords = [Chord(1.0, "G"), Chord(3.0, "C"), Chord(5.0, "F"), Chord(7.0, "G"), Chord(8.0, "C")]
    if sections:
        a.sections = [Section("Intro", 1, 2), Section("Verso", 3, 4)]
    w.set_analysis(a, keep_history=True)
    return w


def tool(w):
    return w._acts["Exportar letra…"]


def test_menu_entry_is_disabled_with_a_reason_without_grid_or_named_chords(tmp_path):
    w = make(tmp_path, chords=False)
    w.chord_sheet.refresh_action()
    assert not tool(w).isEnabled() and "acordes" in tool(w).toolTip()
    w.analysis.chords = [Chord(1.0, "G")]; w.chord_sheet.refresh_action()
    assert tool(w).isEnabled()
    w.analysis.grid = None; w.chord_sheet.refresh_action()
    assert not tool(w).isEnabled() and "cuadrícula" in tool(w).toolTip()


def test_dialog_shows_the_sheet_and_follows_the_options(tmp_path):
    w = make(tmp_path)
    sheet = __import__("strumming.bootstrap", fromlist=["x"]).services().chord_sheet
    a = w.analysis
    d = ChordSheetDialog("t", sheet.sections(a), lambda o: sheet.render(a, o), lambda t, e: None, w.settings)
    assert d.cifrado.startswith("Intro\n| ") and "Verso\n| " in d.cifrado
    assert d.cmb_per.currentData() == 4 and not d.chk_beats.isChecked()
    d.chips[0].setChecked(False)
    assert "Intro" not in d.cifrado and "Verso" in d.cifrado
    d.chips[1].setChecked(False)
    assert d.cifrado == "" and not d.btn_copy.isEnabled() and not d.btn_save.isEnabled() and "al menos una sección" in d.text.toPlainText()
    d.chips[0].setChecked(True); d.chips[1].setChecked(True)
    d.cmb_per.setCurrentIndex(d.cmb_per.findData(2))
    assert all(len(l.split("|")) <= 4 for l in d.cifrado.splitlines() if l.startswith("|"))


def test_beats_option_changes_bars_with_two_chords(tmp_path):
    w = make(tmp_path, sections=False)
    sheet = __import__("strumming.bootstrap", fromlist=["x"]).services().chord_sheet
    a = w.analysis
    d = ChordSheetDialog("t", [], lambda o: sheet.render(a, o), lambda t, e: None, w.settings)
    assert " G C " in d.cifrado or "| G C |" in d.cifrado
    d.chk_beats.setChecked(True)
    assert "G . C ." in d.cifrado and " G C " not in d.cifrado


def test_copy_puts_the_text_on_the_clipboard_and_save_goes_through_the_callback(tmp_path):
    from PySide6.QtGui import QGuiApplication
    w = make(tmp_path)
    saved = []
    d = ChordSheetDialog("t", [], lambda o: "| G |\n", lambda t, e: saved.append((t, e)) or "x.txt", w.settings)
    d.copy()
    assert QGuiApplication.clipboard().text() == "| G |\n"
    d.save(); assert saved == [("| G |\n", "txt")] and "x.txt" in d.lbl_note.text()


def test_options_are_remembered(tmp_path):
    w = make(tmp_path)
    d = ChordSheetDialog("t", [], lambda o: "| G |\n", lambda t, e: None, w.settings)
    d.cmb_per.setCurrentIndex(d.cmb_per.findData(6)); d.chk_beats.setChecked(True)
    d2 = ChordSheetDialog("t", [], lambda o: "| G |\n", lambda t, e: None, w.settings)
    assert d2.cmb_per.currentData() == 6 and d2.chk_beats.isChecked()
    d2.cmb_per.setCurrentIndex(d2.cmb_per.findData(4)); d2.chk_beats.setChecked(False)


def test_saving_writes_the_exact_text_to_the_file(tmp_path):
    import strumming.bootstrap as bs
    sheet = bs.services().chord_sheet
    out = sheet.save(tmp_path / "sub" / "a.txt", "| G | C |\n")
    assert out.read_text(encoding="utf-8") == "| G | C |\n" and not (tmp_path / "sub" / "a.txt.part").exists()
    w = make(tmp_path)
    assert w.chord_sheet.default_path().name == "Quan - acordes.txt"
