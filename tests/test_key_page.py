"""La página «Tonalidad» de «Ajustes» y su entrada de menú (PRD 0019, fase 3): elegir, quitar, guardar, deshacer y seguir a la canción abierta."""
import json
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from strumming.adapters import json_store as store  # noqa: E402
from strumming.adapters.gui.key_page import KeyPage  # noqa: E402
from strumming.adapters.gui.main import MainWindow  # noqa: E402
from strumming.domain.models import DOWN, SONORO, UP, Analysis, Chord, Grid, Strum  # noqa: E402
from strumming.domain.tonality import MODE_NAMES, MODES, TONICS, Key  # noqa: E402

CHORDS = [Chord(0.1, "C"), Chord(2.2, "G"), Chord(3.1, "Am"), Chord(4.6, "F")]


def _app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _qt_app():
    return _app()                                                  # sin QApplication, crear un widget aborta el proceso


def make_window(tmp_path, key=None):
    _app()
    w = MainWindow(); w.resize(1200, 800)
    v = tmp_path / "v.mp4"; v.write_bytes(b"x"); w.video = v
    sts = [Strum(0.1 + 0.25 * i, SONORO, DOWN if i % 2 == 0 else UP) for i in range(60)]
    w.set_analysis(Analysis(str(v), 16.0, 30.0, sts, grid=Grid(120.0, 4, 0.1, 2, anchored=True), chords=list(CHORDS), start=0.1, key=key))
    w.orig_pos = lambda: 3.5
    return w


def _pick(combo, data):
    combo.setCurrentIndex(combo.findData(data))


def _chosen(page):
    got = []
    page.keyChosen.connect(got.append)
    return got


# ───────────────────────── la página sola

def test_the_page_lists_the_seventeen_tonics_and_the_seven_modes():
    p = KeyPage()
    assert [p.cmb_tonic.itemText(i) for i in range(p.cmb_tonic.count())] == ["—", *TONICS]
    assert len(TONICS) == 17
    assert [p.cmb_mode.itemText(i) for i in range(p.cmb_mode.count())] == [MODE_NAMES[m] for m in MODES]
    assert [p.cmb_mode.itemData(i) for i in range(p.cmb_mode.count())] == list(MODES)


def test_without_a_song_the_page_is_off_and_says_what_to_do():
    p = KeyPage()
    assert not p.cmb_tonic.isEnabled() and not p.cmb_mode.isEnabled() and p.lbl_clear.isHidden()
    assert "Abre un vídeo" in p.lbl_state.text()


def test_a_song_without_a_key_lets_you_choose_the_tonic_but_not_the_mode_yet():
    p = KeyPage()
    p.set_state(True, None)
    assert p.cmb_tonic.isEnabled() and p.cmb_tonic.currentText() == "—"
    assert not p.cmb_mode.isEnabled() and p.lbl_clear.isHidden()
    assert "Sin tonalidad" in p.lbl_state.text() and "grados" in p.lbl_state.text()


def test_a_song_with_a_key_shows_it_and_the_way_to_remove_it():
    p = KeyPage()
    p.set_state(True, Key("F#", "aeolian"))
    assert p.cmb_tonic.currentText() == "F♯" and p.cmb_mode.currentText() == "menor"
    assert p.cmb_tonic.isEnabled() and p.cmb_mode.isEnabled() and not p.lbl_clear.isHidden()
    assert "F♯ menor" in p.lbl_state.text()
    p.set_state(True, Key("B♭", "dorian"))
    assert p.cmb_tonic.currentText() == "B♭" and p.cmb_mode.currentText() == "dórico" and "B♭ dórico" in p.lbl_state.text()


def test_without_a_song_nothing_can_be_chosen_whatever_key_it_is_given():
    p = KeyPage()
    p.set_state(False, Key("D", "dorian"))
    assert not p.cmb_tonic.isEnabled() and not p.cmb_mode.isEnabled() and p.lbl_clear.isHidden()
    assert "Abre un vídeo" in p.lbl_state.text()


def test_showing_a_key_does_not_choose_anything():
    p = KeyPage(); got = _chosen(p)
    p.set_state(True, Key("G", "mixolydian")); p.set_state(True, None); p.set_state(False, None)
    assert got == []


def test_choosing_a_tonic_fixes_the_key_with_the_mode_that_is_shown():
    p = KeyPage(); got = _chosen(p)
    p.set_state(True, None)
    _pick(p.cmb_tonic, "D")
    assert got == [Key("D", "ionian")]                             # sin tonalidad, el modo que se ve es el mayor
    p.set_state(True, Key("D", "ionian"))
    _pick(p.cmb_tonic, "F♯")
    assert got[-1] == Key("F♯", "ionian")
    p.set_state(True, Key("A", "aeolian"))
    _pick(p.cmb_tonic, "E")
    assert got[-1] == Key("E", "aeolian")                          # cambiar la tónica conserva el modo


def test_choosing_a_mode_keeps_the_tonic():
    p = KeyPage(); got = _chosen(p)
    p.set_state(True, Key("D", "ionian"))
    _pick(p.cmb_mode, "dorian")
    assert got == [Key("D", "dorian")]


def test_choosing_the_dash_or_the_link_removes_the_key():
    p = KeyPage(); got = _chosen(p)
    p.set_state(True, Key("D", "dorian"))
    p.cmb_tonic.setCurrentIndex(0)                                  # la primera fila, «—»
    assert got == [None]
    p.set_state(True, Key("D", "dorian"))
    p.lbl_clear.linkActivated.emit("clear")
    assert got == [None, None]


# ───────────────────────── la ventana de ajustes y el menú

def test_the_settings_window_has_the_key_page_after_the_click_page(tmp_path):
    w = make_window(tmp_path); w.show()
    w.open_settings_window()
    win = w._settings_win
    assert [win.titles[k] for k in win.keys] == ["Metrónomo", "Acordes", "Velocidad", "Sección", "Clic", "Tonalidad", "Botonera sobre el vídeo"]
    win.close(); w.close()


def test_the_menu_entry_opens_the_settings_on_the_key_page_with_the_key_of_the_song(tmp_path):
    w = make_window(tmp_path, key=Key("A", "aeolian")); w.show()
    acts = {a.text(): a for m in w.menuBar().findChildren(type(w.menuBar().addMenu("x"))) for a in m.actions()}
    assert "Ajustes de la tonalidad…" in acts
    acts["Ajustes de la tonalidad…"].trigger()
    win = w._settings_win
    assert win.isVisible() and win.current_key() == "tonalidad"
    assert w._key_page.cmb_tonic.currentText() == "A" and w._key_page.cmb_mode.currentText() == "menor"
    win.close(); w.close()


def test_the_entry_is_in_the_view_menu_next_to_the_overlay_settings(tmp_path):
    w = make_window(tmp_path)
    view = next(m for m in w.menuBar().actions() if m.text() == "Visualización").menu()
    texts = [a.text() for a in view.actions()]
    assert texts.index("Ajustes de la tonalidad…") == texts.index("Ajustes de la superposición…") + 1
    w.close()


def test_choosing_a_key_in_the_page_fixes_it_saves_the_song_and_repaints_the_chord_box(tmp_path):
    w = make_window(tmp_path); w.show()
    w.open_key_settings()
    w._update_overlay()
    assert w.vv.chord_info.degree is None and w.analysis.key is None
    _pick(w._key_page.cmb_tonic, "C")
    assert w.analysis.key == Key("C", "ionian")
    assert w.vv.chord_info.degree == "vi" and w.vv.chord_info.next_degree == "IV"             # el cuadro ya lleva los grados
    _pick(w._key_page.cmb_mode, "aeolian")
    assert w.analysis.key == Key("C", "aeolian") and w.vv.chord_info.degree == "♯vi"          # La menor no es de Do menor (su sexto grado es La bemol)
    assert w._key_page.cmb_mode.currentText() == "menor" and w._key_page.lbl_state.text().endswith("C menor.")
    assert json.loads(store.sidecar_path(w.video).read_text())["key"] == {"tonic": "C", "mode": "aeolian"}      # se guardó con la canción
    assert store.load(w.video).key == Key("C", "aeolian")
    w._settings_win.close(); w.close()


def test_removing_the_key_from_the_page_takes_the_grades_away(tmp_path):
    w = make_window(tmp_path, key=Key("C", "ionian")); w.show()
    w.open_key_settings(); w._update_overlay()
    assert w.vv.chord_info.degree == "vi"
    w._key_page.lbl_clear.linkActivated.emit("clear")
    assert w.analysis.key is None and w.vv.chord_info.degree is None
    assert w._key_page.cmb_tonic.currentText() == "—" and not w._key_page.cmb_mode.isEnabled()
    w._settings_win.close(); w.close()


def test_choosing_the_same_key_again_does_nothing(tmp_path):
    w = make_window(tmp_path, key=Key("C", "ionian"))
    saves, before = [], len(w._undo)
    w._save = lambda *a, **k: saves.append(a)
    w._key_chosen(Key("C", "ionian"))
    assert saves == [] and len(w._undo) == before                       # ni se guarda la canción ni queda un paso en el historial
    w._key_chosen(Key("C", "dorian"))
    assert len(saves) == 1
    w.close()


def test_changing_the_key_can_be_undone_and_redone_and_the_page_follows(tmp_path):
    w = make_window(tmp_path, key=Key("C", "ionian")); w.show()
    w.open_key_settings(); w._reset_history()
    _pick(w._key_page.cmb_tonic, "G")
    assert w.analysis.key == Key("G", "ionian") and w.history.undo_label == "cambiar la tonalidad"
    w.undo()
    assert w.analysis.key == Key("C", "ionian") and w._key_page.cmb_tonic.currentText() == "C"
    assert w.history.redo_label == "cambiar la tonalidad"
    w.redo()
    assert w.analysis.key == Key("G", "ionian") and w._key_page.cmb_tonic.currentText() == "G"
    w.undo()
    assert w.analysis.key == Key("C", "ionian")
    w._settings_win.close(); w.close()


def test_going_to_the_key_page_from_another_page_shows_the_current_key(tmp_path):
    w = make_window(tmp_path); w.show()
    w.open_settings_window("superposicion")
    win = w._settings_win
    w.analysis.key = Key("D", "dorian")                                # cambiada por otro camino, sin pasar por la página
    win.show_tab("tonalidad")
    assert w._key_page.cmb_tonic.currentText() == "D" and w._key_page.cmb_mode.currentText() == "dórico"
    win.close(); w.close()


def test_the_page_follows_the_open_song_even_when_the_window_is_closed(tmp_path):
    w = make_window(tmp_path, key=Key("C", "ionian"))
    w._ensure_settings_window()
    w.set_analysis(Analysis(str(w.video), 16.0, 30.0, [], key=Key("E", "phrygian")))
    assert w._key_page.cmb_tonic.currentText() == "E" and w._key_page.cmb_mode.currentText() == "frigio"
    w.set_analysis(Analysis(str(w.video), 16.0, 30.0, []))
    assert w._key_page.cmb_tonic.currentText() == "—"
    w.close()


def test_without_a_song_the_page_opens_off_and_choosing_does_nothing(tmp_path):
    _app()
    w = MainWindow(); w.show()
    w.open_key_settings()
    assert w._settings_win.current_key() == "tonalidad" and not w._key_page.cmb_tonic.isEnabled()
    w._key_chosen(Key("C", "ionian"))                                 # sin canción abierta no hay dónde fijarla
    assert w.analysis is None
    w._settings_win.close(); w.close()
