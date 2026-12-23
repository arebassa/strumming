"""La «Ventana de la letra»: el panel «Letra» en una ventana aparte, sobre el mismo texto (ver CONTEXT.md)."""
from strumming.domain.models import Chord
from tests.test_practice_ui import make
from tests.test_sections_ui import win  # noqa: F401


def other(w):
    return w.lyrics.window.panel


def test_the_button_opens_it_and_brings_it_back_without_closing_it(win):
    w = win
    w.lyrics.load()
    assert w.btn_lyrics.isEnabled() and not w.lyrics.window.isVisible()
    w.btn_lyrics.click()
    assert w.lyrics.window.isVisible() and w.lyrics.window.parent() is None and w.workmode != "letra"
    w.btn_lyrics.click()
    assert w.lyrics.window.isVisible()
    w.close()
    assert not w.lyrics.window.isVisible()


def test_both_editors_show_the_same_text_and_what_is_written_is_saved_once(win):
    w = win
    w.lyrics.load()
    assert other(w).text() == w.letra_panel.text() != ""                 # la cabecera
    assert w.analysis.lyrics == ""                                        # cargar no es editar
    told = []
    w.letra_panel.textEdited.connect(told.append)
    other(w).lyrics_text.moveCursor(other(w).lyrics_text.textCursor().MoveOperation.End)
    other(w).lyrics_text.insertPlainText("desde la ventana")
    assert w.analysis.lyrics == w.letra_panel.text() and w.analysis.lyrics.endswith("desde la ventana") and len(told) == 1
    w.letra_panel.lyrics_text.insertPlainText(" y desde el modo")
    assert other(w).text() == w.analysis.lyrics


def test_paste_goes_to_the_editor_that_asked_and_settings_are_shared(win):
    w = win
    w.analysis.chords = [Chord(w.timeline.gt.bar_edges()[1], name="C")]
    w.lyrics.load()
    other(w).spin_per_line.setValue(3)
    assert w.letra_panel.spin_per_line.value() == 3
    cursor = other(w).lyrics_text.textCursor(); cursor.setPosition(0); other(w).lyrics_text.setTextCursor(cursor)
    before = w.letra_panel.text().splitlines()
    other(w).btn_paste_chords.click()
    after = w.letra_panel.text().splitlines()
    assert len(after) > len(before) and after[0] == before[0] and after[-1] == before[-1]      # bajo la línea de su cursor, no al final


def test_without_a_video_the_button_is_off(tmp_path):
    w, _ = make(tmp_path)
    w.video, w.analysis = None, None
    w.lyrics.load()
    assert not w.btn_lyrics.isEnabled()
    w.close()
