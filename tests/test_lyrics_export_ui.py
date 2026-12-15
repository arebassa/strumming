"""Exportar la letra: el menú, la ventana y el guardado (sin pantalla)."""
from PySide6.QtWidgets import QApplication

import strumming.bootstrap as bs
from strumming.adapters.gui.lyrics_export import LyricsExportDialog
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


def action(w):
    return w._acts["Exportar letra…"]


def test_menu_entry_needs_an_open_song(tmp_path):
    QApplication.instance() or QApplication([])
    w = MainWindow()
    w.lyrics_export.refresh_action()
    assert not action(w).isEnabled() and "vídeo" in action(w).toolTip()
    w2 = make(tmp_path, chords=False, sections=False)
    w2.lyrics_export.refresh_action()
    assert action(w2).isEnabled()                                    # sin acordes ni letra: exporta solo la cabecera


def test_the_dialog_shows_exactly_the_text_that_is_copied_and_saved(tmp_path):
    from PySide6.QtGui import QGuiApplication
    saved = []
    d = LyricsExportDialog("t", lambda: "{title: X}\n[C]hola [G]mundo\n", lambda t: saved.append(t) or "x.cho")
    assert d.preview.toPlainText() == d.lyrics == "{title: X}\n[C]hola [G]mundo\n" and d.preview.isReadOnly()
    d.copy(); assert QGuiApplication.clipboard().text() == d.lyrics and "Copiado" in d.lbl_note.text()
    d.save(); assert saved == [d.lyrics] and "x.cho" in d.lbl_note.text()
    empty = LyricsExportDialog("t", lambda: "", lambda t: None)
    assert not empty.btn_copy.isEnabled() and not empty.btn_save.isEnabled() and "nada que escribir" in empty.preview.toPlainText()


def test_empty_lyrics_export_the_header_and_written_lyrics_are_exported_as_they_are(tmp_path):
    w = make(tmp_path)
    sheet = bs.services().lyrics_sheet
    assert sheet.text(w.analysis, "Quan").startswith("{title: Quan}\n{time: 4/4}\n{tempo: 120}")
    w.analysis.lyrics = "{title: Mío}\n[C]hola\n"
    assert sheet.text(w.analysis, "Quan") == "{title: Mío}\n[C]hola\n"
    w.analysis.grid = None
    assert sheet.header(w.analysis, "X") == "{title: X}\n"


def test_saving_writes_the_exact_text_with_the_proposed_name(tmp_path):
    sheet = bs.services().lyrics_sheet
    out = sheet.save(tmp_path / "sub" / "a.cho", "{title: X}\n")
    assert out.read_text(encoding="utf-8") == "{title: X}\n" and not (tmp_path / "sub" / "a.cho.part").exists()
    w = make(tmp_path)
    assert w.lyrics_export.default_path().name == "Quan - acordes.cho"


def test_reanalysing_keeps_the_lyrics(tmp_path):
    w = make(tmp_path)
    w.analysis.lyrics = "mi letra"
    from strumming.domain.merge import merge_keep_manual
    new = Analysis(str(w.video), 20.0, 30.0)
    assert merge_keep_manual(new, w.analysis).lyrics == "mi letra"
    out = bs.services().songs.integrate(Analysis(str(w.video), 20.0, 30.0), w.video, w.analysis, keep_manual=False)
    assert out.lyrics == "mi letra"
