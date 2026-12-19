"""La página «Tonalidad» de «Ajustes» y su entrada de menú (PRD 0019, fases 3 y 4): elegir, fijar la propuesta, volver a ella, guardar, deshacer y
seguir a la canción abierta y a sus acordes."""
import json
import os
import re

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QTextDocument  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from strumming.adapters import json_store as store  # noqa: E402
from strumming.adapters.gui.key_page import KeyPage  # noqa: E402
from strumming.adapters.gui.main import MainWindow  # noqa: E402
from strumming.domain.key_proposal import Proposal  # noqa: E402
from strumming.domain.models import DOWN, SONORO, UP, Analysis, Chord, Grid, Strum  # noqa: E402
from strumming.domain.tonality import MODE_NAMES, MODES, TONICS, Key  # noqa: E402


def _app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _qt_app():
    return _app()                                                  # sin QApplication, crear un widget aborta el proceso


def chords():
    """Acordes nuevos en cada prueba (una que renombra uno no debe cambiar los de las demás). La app propone Do mayor."""
    return [Chord(0.1, "C"), Chord(2.2, "G"), Chord(3.1, "Am"), Chord(4.6, "F"), Chord(6.0, "C")]


def make_window(tmp_path, key=None, chord_list=None):
    _app()
    w = MainWindow(); w.resize(1200, 800)
    v = tmp_path / "v.mp4"; v.write_bytes(b"x"); w.video = v
    sts = [Strum(0.1 + 0.25 * i, SONORO, DOWN if i % 2 == 0 else UP) for i in range(60)]
    w.set_analysis(Analysis(str(v), 16.0, 30.0, sts, grid=Grid(120.0, 4, 0.1, 2, anchored=True),
                            chords=chords() if chord_list is None else chord_list, start=0.1, key=key))
    w.orig_pos = lambda: 3.5
    return w


def _pick(combo, data):
    combo.setCurrentIndex(combo.findData(data))


def _chosen(page):
    got = []
    page.keyChosen.connect(got.append)
    return got


def _click(label):
    label.linkActivated.emit("x")


def _plain(label) -> str:
    """Lo que se lee en una etiqueta de texto enriquecido, sin las marcas y con los espacios y los saltos de línea reducidos a un espacio."""
    doc = QTextDocument(); doc.setHtml(label.text())
    return " ".join(doc.toPlainText().split())


C_MAJOR, G_MAJOR = Key("C", "ionian"), Key("G", "ionian")
PROPOSAL = Proposal(G_MAJOR, (Key("C", "ionian"), Key("G", "mixolydian")))
GRADES = (("C", "I"), ("Am", "vi"), ("G7", "V7"), ("N.C.", None))


# ───────────────────────── la página sola

def test_the_page_lists_the_seventeen_tonics_and_the_seven_modes():
    p = KeyPage()
    assert [p.cmb_tonic.itemText(i) for i in range(p.cmb_tonic.count())] == ["—", *TONICS]
    assert len(TONICS) == 17
    assert [p.cmb_mode.itemText(i) for i in range(p.cmb_mode.count())] == [MODE_NAMES[m] for m in MODES]
    assert [p.cmb_mode.itemData(i) for i in range(p.cmb_mode.count())] == list(MODES)


def test_without_a_song_the_page_is_off_and_says_what_to_do():
    p = KeyPage()
    assert not p.cmb_tonic.isEnabled() and not p.cmb_mode.isEnabled() and p.lbl_action.isHidden()
    assert "Abre un vídeo" in p.lbl_state.text()


def test_without_a_song_nothing_can_be_chosen_whatever_it_is_given():
    p = KeyPage()
    p.set_state(False, Key("D", "dorian"), PROPOSAL)
    assert not p.cmb_tonic.isEnabled() and not p.cmb_mode.isEnabled() and p.lbl_action.isHidden()
    assert "Abre un vídeo" in p.lbl_state.text() and "También encajan" not in p.lbl_state.text()


def test_a_song_with_nothing_to_show_lets_you_choose_the_tonic_but_not_the_mode_yet():
    p = KeyPage()
    p.set_state(True, None, None)
    assert p.cmb_tonic.isEnabled() and p.cmb_tonic.currentText() == "—"
    assert not p.cmb_mode.isEnabled() and p.lbl_action.isHidden()
    assert "Sin tonalidad" in p.lbl_state.text() and "al menos dos acordes" in p.lbl_state.text()


def test_the_proposal_is_shown_in_the_lists_and_can_be_fixed_with_a_click():
    p = KeyPage(); got = _chosen(p)
    p.set_state(True, None, PROPOSAL)
    assert p.cmb_tonic.currentText() == "G" and p.cmb_mode.currentText() == "mayor" and p.cmb_mode.isEnabled()
    assert "La app propone <b>G mayor</b>" in p.lbl_state.text() and "Fijada por ti" not in p.lbl_state.text()
    assert not p.lbl_action.isHidden() and "Fijar G mayor" in p.lbl_action.text()
    _click(p.lbl_action)
    assert got == [G_MAJOR]                                         # se fija lo que propone


def test_the_near_ties_are_links_that_fix_that_key():
    p = KeyPage(); got = _chosen(p)
    p.set_state(True, None, PROPOSAL)
    text = p.lbl_state.text()
    assert "También encajan" in text and "C mayor" in text and "G mixolidio" in text
    p.lbl_state.linkActivated.emit("1")
    p.lbl_state.linkActivated.emit("0")
    assert got == [Key("G", "mixolydian"), Key("C", "ionian")]       # el enlace 0 es el primero de la lista


def test_each_near_tie_link_carries_its_own_position():
    p = KeyPage()
    p.set_state(True, None, PROPOSAL)
    links = re.findall(r'<a href="(\d+)"[^>]*>([^<]+)</a>', p.lbl_state.text())
    assert links == [("0", "C mayor"), ("1", "G mixolidio")]


def test_the_near_ties_go_on_their_own_line_under_the_proposal():
    p = KeyPage()
    p.set_state(True, None, PROPOSAL)
    first, second = p.lbl_state.text().split("<br>")
    assert "La app propone" in first and "También encajan" not in first
    assert second.startswith("También encajan: ")


def test_a_proposal_without_near_ties_lists_no_alternatives():
    p = KeyPage()
    p.set_state(True, None, Proposal(G_MAJOR, ()))
    assert "También encajan" not in p.lbl_state.text()


def test_a_fixed_key_is_shown_with_the_way_back_to_the_proposal():
    p = KeyPage(); got = _chosen(p)
    p.set_state(True, Key("F#", "aeolian"), PROPOSAL)
    assert p.cmb_tonic.currentText() == "F♯" and p.cmb_mode.currentText() == "menor" and p.cmb_tonic.isEnabled() and p.cmb_mode.isEnabled()
    assert "Fijada por ti: <b>F♯ menor</b>" in p.lbl_state.text() and "La app propone G mayor" in p.lbl_state.text()
    assert "Volver a la propuesta" in p.lbl_action.text() and not p.lbl_action.isHidden()
    _click(p.lbl_action)
    assert got == [None]                                            # None = vuelve a la propuesta


def test_a_fixed_key_with_no_proposal_can_only_be_removed():
    p = KeyPage(); got = _chosen(p)
    p.set_state(True, Key("D", "dorian"), None)
    assert "Quitar la tonalidad" in p.lbl_action.text() and "La app propone" not in p.lbl_state.text()
    _click(p.lbl_action)
    assert got == [None]


def test_a_fixed_key_equal_to_the_proposal_does_not_repeat_it_and_the_alternatives_leave_it_out():
    p = KeyPage()
    p.set_state(True, G_MAJOR, Proposal(G_MAJOR, (Key("C", "ionian"), G_MAJOR, Key("G", "mixolydian"))))
    text = p.lbl_state.text()
    assert "La app propone" not in text and "Fijada por ti: <b>G mayor</b>" in text
    assert "C mayor" in text and "G mixolidio" in text and text.count("G mayor") == 1
    p.set_state(True, Key("C", "ionian"), PROPOSAL)
    text = p.lbl_state.text()
    assert "También encajan: " in text and "G mixolidio" in text and "C mayor</a>" not in text


def test_showing_things_does_not_choose_anything():
    p = KeyPage(); got = _chosen(p)
    p.set_state(True, Key("G", "mixolydian"), PROPOSAL); p.set_state(True, None, PROPOSAL); p.set_state(True, None, None); p.set_state(False, None, None)
    assert got == []


def test_choosing_a_tonic_fixes_the_key_with_the_mode_that_is_shown():
    p = KeyPage(); got = _chosen(p)
    p.set_state(True, None, None)
    _pick(p.cmb_tonic, "D")
    assert got == [Key("D", "ionian")]                             # sin nada que mostrar, el modo que se ve es el mayor
    p.set_state(True, Key("A", "aeolian"), None)
    _pick(p.cmb_tonic, "E")
    assert got[-1] == Key("E", "aeolian")                          # cambiar la tónica conserva el modo


def test_choosing_a_mode_or_a_tonic_while_the_proposal_is_shown_fixes_it_with_the_change():
    p = KeyPage(); got = _chosen(p)
    p.set_state(True, None, PROPOSAL)                              # se ve Sol mayor
    _pick(p.cmb_mode, "mixolydian")
    assert got == [Key("G", "mixolydian")]
    p.set_state(True, None, PROPOSAL)
    _pick(p.cmb_tonic, "D")
    assert got[-1] == Key("D", "ionian")


def test_choosing_the_dash_asks_to_go_back_to_the_proposal():
    p = KeyPage(); got = _chosen(p)
    p.set_state(True, Key("D", "dorian"), None)
    p.cmb_tonic.setCurrentIndex(0)                                  # la primera fila, «—»
    assert got == [None]


# ───────────────────────── la lista de los acordes con su grado

def test_the_page_lists_the_chords_of_the_song_with_their_grade_in_order():
    p = KeyPage()
    p.set_state(True, None, PROPOSAL, GRADES)
    assert not p.lbl_chords_title.isHidden() and not p.lbl_chords.isHidden()
    assert p.lbl_chords_title.text() == "ACORDES DE LA CANCIÓN"
    assert _plain(p.lbl_chords) == "C → I Am → vi G7 → V7 N.C. → —"                 # un guion donde no hay grado


def test_a_song_with_no_named_chords_says_so_instead_of_an_empty_list():
    p = KeyPage()
    p.set_state(True, None, None, ())
    assert not p.lbl_chords.isHidden() and _plain(p.lbl_chords) == "Aún no hay acordes con nombre."


def test_without_a_song_there_is_no_list_at_all():
    p = KeyPage()
    p.set_state(True, None, PROPOSAL, GRADES)
    p.set_state(False, None, None, GRADES)                         # aunque se le diera algo, sin canción no hay lista
    assert p.lbl_chords_title.isHidden() and p.lbl_chords.isHidden() and "<table" not in p.lbl_chords.text()
    fresh = KeyPage()
    assert fresh.lbl_chords_title.isHidden() and fresh.lbl_chords.isHidden()


def test_the_names_are_shown_as_they_were_typed_even_if_they_look_like_markup():
    p = KeyPage()
    p.set_state(True, None, None, (("A<b>", None), ("Am&7", "i"), ("X", "<i>"), ("Y", "")))
    assert _plain(p.lbl_chords) == "A<b> → — Am&7 → i X → <i> Y → —"                 # (un grado vacío es como ninguno)


def test_the_list_is_not_a_set_of_links_and_choosing_nothing_happens_when_it_is_shown():
    p = KeyPage(); got = _chosen(p)
    p.set_state(True, None, PROPOSAL, GRADES)
    assert "<a " not in p.lbl_chords.text() and got == []


def test_the_list_is_formatted_text_and_comes_last_under_its_own_title():
    p = KeyPage()
    p.set_state(True, None, PROPOSAL, GRADES)
    assert p.lbl_chords.textFormat() == Qt.RichText                  # si no, se vería el HTML
    p.resize(700, 600); p.show()
    for _ in range(5):
        _app().processEvents()
    ys = [w.geometry().y() for w in (p.cmb_tonic, p.cmb_mode, p.lbl_state, p.lbl_action, p.lbl_chords_title, p.lbl_chords)]
    assert ys == sorted(ys) and len(set(ys)) == len(ys)
    p.close()


def test_the_list_goes_in_rows_of_four_pairs_and_keeps_the_order():
    names = ["C", "Dm", "Em", "F", "G", "Am", "Bdim", "C7", "D"]
    p = KeyPage()
    for count, rows in ((1, 1), (4, 1), (5, 2), (8, 2), (9, 3)):
        p.set_state(True, None, None, tuple((n, "x") for n in names[:count]))
        assert p.lbl_chords.text().count("<tr>") == rows, count
    p.set_state(True, None, None, tuple((n, str(i)) for i, n in enumerate(names)))
    assert _plain(p.lbl_chords) == " ".join(f"{n} → {i}" for i, n in enumerate(names))


def test_the_list_is_replaced_not_added_to_when_the_state_changes():
    p = KeyPage()
    p.set_state(True, None, PROPOSAL, GRADES)
    p.set_state(True, None, PROPOSAL, (("F", "IV"),))
    assert _plain(p.lbl_chords) == "F → IV"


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


def test_the_page_shows_what_the_app_proposes_for_the_song(tmp_path):
    w = make_window(tmp_path); w.show()
    w.open_key_settings()
    page = w._key_page
    assert w.analysis.key is None
    assert page.cmb_tonic.currentText() == "C" and page.cmb_mode.currentText() == "mayor"
    assert "La app propone <b>C mayor</b>" in page.lbl_state.text() and "Fijar C mayor" in page.lbl_action.text()
    w._settings_win.close(); w.close()


def test_a_song_with_fewer_than_two_named_chords_has_no_proposal_and_the_page_says_so(tmp_path):
    w = make_window(tmp_path, chord_list=[Chord(0.1, "C"), Chord(2.0)]); w.show()
    w.open_key_settings()
    page = w._key_page
    assert page.cmb_tonic.currentText() == "—" and "al menos dos acordes" in page.lbl_state.text() and page.lbl_action.isHidden()
    w._settings_win.close(); w.close()


def test_the_page_follows_the_chords_while_the_key_is_not_fixed(tmp_path):
    w = make_window(tmp_path); w.show()
    w.open_key_settings()
    assert w._key_page.cmb_tonic.currentText() == "C"
    for chord, name in zip(w.analysis.chords, ("Am", "Dm", "E7", "Am", "Am")):
        chord.name = name
    w._chords_edited()                                              # nombrar o mover acordes: la propuesta se recalcula sola
    assert w._key_page.cmb_tonic.currentText() == "A" and w._key_page.cmb_mode.currentText() == "menor"
    w._settings_win.close(); w.close()


def test_choosing_a_key_in_the_page_fixes_it_saves_the_song_and_repaints_the_chord_box(tmp_path):
    w = make_window(tmp_path); w.show()
    w.open_key_settings()
    w._update_overlay()
    assert w.vv.chord_info.degree == "vi" and w.analysis.key is None            # sin fijar: los grados de la propuesta (Do mayor)
    _pick(w._key_page.cmb_tonic, "A")
    assert w.analysis.key == Key("A", "ionian")
    assert (w.vv.chord_info.degree, w.vv.chord_info.next_degree) == ("i", "♭VI")          # en La mayor, Am es la tónica (menor) y Fa no es de la escala
    _pick(w._key_page.cmb_mode, "aeolian")
    assert w.analysis.key == Key("A", "aeolian")
    assert (w.vv.chord_info.degree, w.vv.chord_info.next_degree) == ("i", "VI")           # en La menor, Fa es el sexto grado
    assert w._key_page.cmb_mode.currentText() == "menor" and "Fijada por ti: <b>A menor</b>" in w._key_page.lbl_state.text()
    assert json.loads(store.sidecar_path(w.video).read_text())["key"] == {"tonic": "A", "mode": "aeolian"}      # se guardó con la canción
    assert store.load(w.video).key == Key("A", "aeolian")
    w._settings_win.close(); w.close()


def test_the_page_lists_the_chords_of_the_song_with_the_grades_of_the_key_in_force(tmp_path):
    w = make_window(tmp_path); w.show()
    w.open_key_settings()
    assert _plain(w._key_page.lbl_chords) == "C → I G → V Am → vi F → IV"                    # los de la propuesta (Do mayor), una vez cada uno
    _pick(w._key_page.cmb_tonic, "A"); _pick(w._key_page.cmb_mode, "aeolian")
    assert _plain(w._key_page.lbl_chords) == "C → III G → VII Am → i F → VI"                # y al fijar otra, los de la fijada
    w._key_page.keyChosen.emit(None)
    assert _plain(w._key_page.lbl_chords) == "C → I G → V Am → vi F → IV"                    # y al volver a la propuesta, otra vez los suyos
    w._settings_win.close(); w.close()


def test_the_list_follows_the_names_of_the_chords_and_what_undo_does_to_them(tmp_path):
    w = make_window(tmp_path); w.show()
    w.open_key_settings()
    w.analysis.chords[1].name = "Dm"
    w._chords_edited()
    assert _plain(w._key_page.lbl_chords) == "C → I Dm → ii Am → vi F → IV"
    w.undo()
    assert _plain(w._key_page.lbl_chords) == "C → I G → V Am → vi F → IV"
    w.redo()
    assert _plain(w._key_page.lbl_chords) == "C → I Dm → ii Am → vi F → IV"
    w._settings_win.close(); w.close()


def test_without_a_song_open_the_page_has_no_list(tmp_path):
    _app()
    w = MainWindow(); w.show()
    w.open_key_settings()
    assert w._key_page.lbl_chords.isHidden() and w._key_page.lbl_chords_title.isHidden()
    w._settings_win.close(); w.close()


def test_undoing_a_chord_edit_brings_back_the_proposal_the_page_and_the_grades_of_before(tmp_path):
    w = make_window(tmp_path); w.show()
    w.open_key_settings(); w._update_overlay()
    assert w._key_page.cmb_tonic.currentText() == "C" and w.vv.chord_info.degree == "vi"
    for chord, name in zip(w.analysis.chords, ("Am", "Dm", "E7", "Am", "Am")):
        chord.name = name
    w._chords_edited()
    assert w._key_page.cmb_tonic.currentText() == "A" and w.vv.chord_info.degree == "V7"      # la propuesta pasó a La menor y el acorde de ahora es E7
    w.undo()
    assert [c.name for c in w.analysis.chords] == ["C", "G", "Am", "F", "C"]
    assert w._key_page.cmb_tonic.currentText() == "C" and w._key_page.cmb_mode.currentText() == "mayor"
    assert w.vv.chord_info.degree == "vi" and w.analysis.key is None
    w.redo()
    assert w._key_page.cmb_tonic.currentText() == "A" and w.vv.chord_info.degree == "V7"
    w._settings_win.close(); w.close()


def test_fixing_the_proposal_keeps_it_when_the_chords_change(tmp_path):
    w = make_window(tmp_path); w.show()
    w.open_key_settings()
    _click(w._key_page.lbl_action)                                  # «Fijar C mayor»
    assert w.analysis.key == C_MAJOR and "Volver a la propuesta" in w._key_page.lbl_action.text()
    for chord, name in zip(w.analysis.chords, ("Am", "Dm", "E7", "Am", "Am")):
        chord.name = name
    w._chords_edited()
    assert w.analysis.key == C_MAJOR and w._key_page.cmb_tonic.currentText() == "C"          # la propuesta pasaría a ser La menor, pero lo fijado no se mueve
    assert "La app propone A menor" in w._key_page.lbl_state.text()
    w._settings_win.close(); w.close()


def test_going_back_to_the_proposal_unfixes_the_key_and_the_grades_follow_the_chords_again(tmp_path):
    w = make_window(tmp_path, key=Key("D", "dorian")); w.show()
    w.open_key_settings(); w._update_overlay()
    assert "Volver a la propuesta" in w._key_page.lbl_action.text()
    _click(w._key_page.lbl_action)
    assert w.analysis.key is None
    assert w._key_page.cmb_tonic.currentText() == "C" and "Fijar C mayor" in w._key_page.lbl_action.text()
    assert w.vv.chord_info.degree == "vi"                           # otra vez los grados de la propuesta
    assert json.loads(store.sidecar_path(w.video).read_text())["key"] is None
    w._settings_win.close(); w.close()


def test_removing_a_key_when_there_is_nothing_to_propose_takes_the_grades_away(tmp_path):
    w = make_window(tmp_path, key=C_MAJOR, chord_list=[Chord(0.1), Chord(3.1, "Am")]); w.show()                  # un solo acorde con nombre: nada que proponer
    w.open_key_settings(); w._update_overlay()
    assert w.vv.chord_info.degree == "vi" and "Quitar la tonalidad" in w._key_page.lbl_action.text()
    _click(w._key_page.lbl_action)
    assert w.analysis.key is None and w.vv.chord_info.degree is None
    assert w._key_page.cmb_tonic.currentText() == "—" and not w._key_page.cmb_mode.isEnabled()
    w._settings_win.close(); w.close()


def test_the_proposal_is_never_saved_with_the_song(tmp_path):
    w = make_window(tmp_path)
    w._save("probar")
    assert json.loads(store.sidecar_path(w.video).read_text())["key"] is None
    assert store.load(w.video).key is None and w.analysis.key is None
    w.close()


def test_choosing_the_same_key_again_does_nothing(tmp_path):
    w = make_window(tmp_path, key=Key("C", "ionian"))
    saves, before = [], len(w._undo)
    w._save = lambda *a, **k: saves.append(a)
    w._key_chosen(Key("C", "ionian"))
    assert saves == [] and len(w._undo) == before                       # ni se guarda la canción ni queda un paso en el historial
    w._key_chosen(Key("C", "dorian"))
    assert len(saves) == 1
    w.close()


def test_picking_the_dash_while_the_proposal_is_shown_changes_nothing_and_the_page_goes_back_to_it(tmp_path):
    w = make_window(tmp_path); w.show()
    w.open_key_settings()
    saves = []
    w._save = lambda *a, **k: saves.append(a)
    w._key_page.cmb_tonic.setCurrentIndex(0)                           # «—»: no hay nada que quitar (no hay tonalidad fijada)
    assert saves == [] and w.analysis.key is None
    assert w._key_page.cmb_tonic.currentText() == "C"                  # la página vuelve a enseñar la propuesta
    w._settings_win.close(); w.close()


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


def test_undoing_the_fixing_of_the_proposal_goes_back_to_following_it(tmp_path):
    w = make_window(tmp_path); w.show()
    w.open_key_settings(); w._reset_history()
    _click(w._key_page.lbl_action)
    assert w.analysis.key == C_MAJOR
    w.undo()
    assert w.analysis.key is None and "Fijar C mayor" in w._key_page.lbl_action.text()
    w._settings_win.close(); w.close()


def test_going_to_the_key_page_from_another_page_shows_the_current_key(tmp_path):
    w = make_window(tmp_path); w.show()
    w.open_settings_window("superposicion")
    win = w._settings_win
    w.analysis.key = Key("D", "dorian")                                # cambiada por otro camino, sin pasar por la página
    win.show_tab("tonalidad")
    assert w._key_page.cmb_tonic.currentText() == "D" and w._key_page.cmb_mode.currentText() == "dórico"
    win.close(); w.close()


def test_opening_the_settings_window_always_shows_what_the_song_has_on_the_key_page(tmp_path):
    w = make_window(tmp_path, key=Key("A", "aeolian")); w.show()
    w.open_settings_window("tonalidad")
    win = w._settings_win
    win.hide()
    w._key_page.set_state(False, None, None)                           # la página se quedó con otra cosa mientras estaba cerrada…
    w.open_settings_window("tonalidad")                                # …y ya estaba en esa página, así que cambiar de página no la repone
    assert w._key_page.cmb_tonic.currentText() == "A" and w._key_page.cmb_tonic.isEnabled()
    win.close(); w.close()


def test_opening_the_settings_from_the_export_dialog_also_shows_what_the_song_has_on_the_key_page(tmp_path, monkeypatch):
    w = make_window(tmp_path, key=Key("A", "aeolian")); w.show()
    w._ensure_settings_window()
    w._key_page.set_state(False, None, None)
    seen = []
    monkeypatch.setattr(type(w._settings_win), "exec", lambda self: seen.append(w._key_page.cmb_tonic.currentText()))
    w.open_overlay_settings_modal()
    assert seen == ["A"]
    w._settings_win.close(); w.close()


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
