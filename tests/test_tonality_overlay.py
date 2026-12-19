"""El grado en el cuadro de acordes de la superposición (PRD 0019, fase 3): lo que la ventana le dice al cuadro con la tonalidad fijada, y que la
pantalla y el vídeo exportado lo dibujan igual."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from strumming.adapters.gui.exporter import render_overlay_frame  # noqa: E402
from strumming.adapters.gui.main import MainWindow  # noqa: E402
from strumming.adapters.gui.overlay import OverlayConfig  # noqa: E402
from strumming.domain.chord_reading import ChordInfo  # noqa: E402
from strumming.domain.models import DOWN, SONORO, UP, Analysis, Chord, Grid, Strum  # noqa: E402
from strumming.domain.song_key import effective_key  # noqa: E402
from strumming.domain.tonality import Key  # noqa: E402


def _window(tmp_path, chords, key=None):
    QApplication.instance() or QApplication([])
    w = MainWindow(); w.resize(1200, 800)
    v = tmp_path / "v.mp4"; v.write_bytes(b"x"); w.video = v
    sts = [Strum(0.1 + 0.25 * i, SONORO, DOWN if i % 2 == 0 else UP) for i in range(60)]
    a = Analysis(str(v), 16.0, 30.0, sts, grid=Grid(120.0, 4, 0.1, 2, anchored=True), chords=chords, start=0.1, key=key)
    w.set_analysis(a)
    return w


C_MAJOR = Key("C", "ionian")
CHORDS = [Chord(0.1, "C"), Chord(2.2, "G"), Chord(3.1, "Am"), Chord(4.6, "F"), Chord(6.0), Chord(7.1, "N.C."), Chord(8.1, "Bb")]


def test_the_key_of_the_song_is_the_one_the_person_fixed():
    a = Analysis("v.mp4", 10.0, 30.0, [], key=Key("F♯", "aeolian"))
    assert effective_key(a) == Key("F♯", "aeolian")
    assert effective_key(Analysis("v.mp4", 10.0, 30.0, [])) is None
    assert effective_key(None) is None


# ───────────────────────── la información del cuadro

def test_the_chord_info_carries_the_degrees_of_the_current_next_and_bar_chords(tmp_path):
    w = _window(tmp_path, list(CHORDS), key=C_MAJOR)
    info = w._chord_info(3.5)                                         # compás 2: suenan G y luego Am; después viene F
    assert info.label == "Am" and info.degree == "vi"
    assert info.next_label == "F" and info.next_degree == "IV"
    assert [lab for lab, *_ in info.bar] == ["G", "Am"] and info.bar_degrees == ["V", "vi"]


def test_a_chord_without_a_degree_has_none_and_the_others_keep_theirs(tmp_path):
    w = _window(tmp_path, list(CHORDS), key=C_MAJOR)
    info = w._chord_info(5.0)                                         # suena F; después, un tramo sin nombre
    assert info.label == "F" and info.degree == "IV" and info.next_label == "Acorde 5" and info.next_degree is None
    unnamed = w._chord_info(6.5)
    assert unnamed.label == "Acorde 5" and unnamed.degree is None
    assert unnamed.next_label == "N.C." and unnamed.next_degree is None
    nc = w._chord_info(7.5)
    assert nc.label == "N.C." and nc.degree is None and nc.next_degree == "♭VII"          # Si bemol en Do mayor
    assert w._chord_info(8.5).degree == "♭VII"
    assert w._chord_info(0.05) is None                                 # antes de empezar la canción no hay nada


def test_an_unnamed_or_unreadable_chord_in_the_bar_row_has_no_degree_and_the_others_do(tmp_path):
    w = _window(tmp_path, [Chord(0.1, "C"), Chord(2.2, "G"), Chord(3.1), Chord(4.6, "Hmm")], key=C_MAJOR)
    info = w._chord_info(3.6)                                          # compás 2: G y luego un tramo sin nombre
    assert [lab for lab, *_ in info.bar] == ["G", "Acorde 3"] and info.bar_degrees == ["V", None]
    assert w._chord_info(5.0).label == "Hmm" and w._chord_info(5.0).degree is None


def test_with_no_key_there_are_no_degrees_and_the_rest_of_the_info_is_what_it_was(tmp_path):
    w = _window(tmp_path, list(CHORDS))
    info = w._chord_info(3.5)
    assert info.label == "Am" and info.degree is None and info.next_label == "F" and info.next_degree is None
    assert info.bar_degrees == [None, None] and len(info.bar) == 2


def test_the_degrees_follow_the_key(tmp_path):
    w = _window(tmp_path, [Chord(0.1, "C"), Chord(2.2, "G"), Chord(3.1, "Am")], key=C_MAJOR)
    assert w._chord_info(3.5).degree == "vi"
    w.analysis.key = Key("A", "aeolian")
    assert w._chord_info(3.5).degree == "i" and w._chord_info(2.5).degree == "VII"
    w.analysis.key = Key("G", "mixolydian")
    assert w._chord_info(3.5).degree == "ii" and w._chord_info(2.5).degree == "I"
    w.analysis.key = None
    assert w._chord_info(3.5).degree is None


def test_the_degrees_follow_a_renamed_chord(tmp_path):
    w = _window(tmp_path, [Chord(0.1, "C"), Chord(2.2, "G"), Chord(3.1, "Am")], key=C_MAJOR)
    w.orig_pos = lambda: 3.5
    w._update_overlay()
    assert w.vv.chord_info.degree == "vi"
    w.analysis.chords[2].name = "Dm"
    w._chords_edited()                                                 # lo que se llama al nombrar o mover acordes
    assert w.vv.chord_info.label == "Dm" and w.vv.chord_info.degree == "ii"


def test_the_screen_gets_the_degree_of_the_current_chord(tmp_path):
    w = _window(tmp_path, list(CHORDS), key=C_MAJOR)
    w.orig_pos = lambda: 3.5
    w._update_overlay()
    assert w.vv.chord_info.degree == "vi" and w.vv.chord_info.next_degree == "IV"


# ───────────────────────── la pantalla y el vídeo exportado dibujan lo mismo

def _frame(cfg, info):
    from strumming.domain.grid import BeatPosition
    pos = BeatPosition(bar=2, beat=1, sub=0, k=8, since=0.02, phase=0.1)
    return render_overlay_frame((640, 360), cfg, pos, 4, 2, info)


def test_the_exported_frame_writes_the_degree_where_the_template_says(tmp_path):
    w = _window(tmp_path, list(CHORDS), key=C_MAJOR)
    info = w._overlay_state(3.5)[1]                                    # el estado que usa la exportación para cada fotograma
    assert info.degree == "vi"
    grade_only = _frame(OverlayConfig(chord_template="{grade}", chord_flash=False), info)
    stand_in = _frame(OverlayConfig(chord_flash=False), ChordInfo(label="vi", since=info.since))      # lo mismo que un acorde que se llamase «vi»
    assert grade_only is not None and grade_only == stand_in
    name_only = _frame(OverlayConfig(chord_flash=False), info)
    assert name_only != grade_only                                     # con la plantilla inicial sigue escribiendo el nombre


def test_the_exported_frame_does_not_change_with_a_key_unless_the_template_uses_the_degree(tmp_path):
    with_key = _window(tmp_path, list(CHORDS), key=C_MAJOR)._overlay_state(3.5)[1]
    without = _window(tmp_path, list(CHORDS))._overlay_state(3.5)[1]
    for template in ("{current}", "{current}->{next}"):
        cfg = OverlayConfig(chord_template=template, chord_flash=False)
        assert _frame(cfg, with_key) == _frame(cfg, without)
    cfg = OverlayConfig(chord_template="{current}->{next} // {grade}", chord_flash=False)
    assert _frame(cfg, with_key) != _frame(cfg, without)


def test_the_exported_frame_of_an_unnamed_chord_with_only_the_grade_writes_its_name(tmp_path):
    info = _window(tmp_path, list(CHORDS), key=C_MAJOR)._overlay_state(6.5)[1]       # «Acorde 5»: no tiene grado
    assert info.degree is None
    only_grade = _frame(OverlayConfig(chord_template="{grade}", chord_flash=False), info)
    assert only_grade == _frame(OverlayConfig(chord_flash=False), info)                  # se escribe el nombre, no queda vacío
