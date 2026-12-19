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


def chords():
    """Acordes nuevos en cada prueba: una prueba que renombra uno no debe cambiar los de las demás."""
    return [Chord(0.1, "C"), Chord(2.2, "G"), Chord(3.1, "Am"), Chord(4.6, "F"), Chord(6.0), Chord(7.1, "N.C."), Chord(8.1, "Bb")]


def song():
    return [Chord(0.1, "C"), Chord(2.2, "F"), Chord(3.1, "G"), Chord(4.6, "C")]


def test_the_key_of_the_song_is_the_one_the_person_fixed_or_else_the_one_the_app_proposes():
    a = Analysis("v.mp4", 8.0, 30.0, [], chords=[Chord(0.1, "C"), Chord(2.0, "F"), Chord(4.0, "G"), Chord(6.0, "C")], start=0.1)
    assert effective_key(a) == Key("C", "ionian")                       # sin fijar, la que propone la app
    a.key = Key("F♯", "aeolian")
    assert effective_key(a) == Key("F♯", "aeolian")                     # la fijada gana siempre
    a.key = None
    a.chords = [Chord(0.1, "C"), Chord(2.0, "C")]
    assert effective_key(a) is None                                     # con un solo acorde distinto no hay propuesta
    assert effective_key(None) is None
    assert effective_key(Analysis("v.mp4", 10.0, 30.0, [])) is None


# ───────────────────────── la información del cuadro

def test_the_chord_info_carries_the_degrees_of_the_current_next_and_bar_chords(tmp_path):
    w = _window(tmp_path, chords(), key=C_MAJOR)
    info = w._chord_info(3.5)                                         # compás 2: suenan G y luego Am; después viene F
    assert info.label == "Am" and info.degree == "vi"
    assert info.next_label == "F" and info.next_degree == "IV"
    assert [lab for lab, *_ in info.bar] == ["G", "Am"] and info.bar_degrees == ["V", "vi"]


def test_a_chord_without_a_degree_has_none_and_the_others_keep_theirs(tmp_path):
    w = _window(tmp_path, chords(), key=C_MAJOR)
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


def test_with_no_key_and_nothing_to_propose_there_are_no_degrees_and_the_rest_of_the_info_is_what_it_was(tmp_path):
    w = _window(tmp_path, [Chord(0.1, "Am"), Chord(2.2, "Am"), Chord(3.1, "Am"), Chord(4.6, "Am")])         # un solo acorde distinto: no hay propuesta
    info = w._chord_info(3.5)
    assert info.label == "Am" and info.degree is None and info.next_label == "Am" and info.next_degree is None
    assert info.bar_degrees == [None, None] and len(info.bar) == 2


def test_the_degrees_follow_the_key(tmp_path):
    w = _window(tmp_path, [Chord(0.1, "C"), Chord(2.2, "G"), Chord(3.1, "Am")], key=C_MAJOR)
    assert w._chord_info(3.5).degree == "vi"
    w.analysis.key = Key("A", "aeolian")
    assert w._chord_info(3.5).degree == "i" and w._chord_info(2.5).degree == "VII"
    w.analysis.key = Key("G", "mixolydian")
    assert w._chord_info(3.5).degree == "ii" and w._chord_info(2.5).degree == "I"
    w.analysis.key = None                                              # sin fijar, la tonalidad es la que propone la app (aquí La menor: Am suena casi todo el vídeo)
    assert w._chord_info(3.5).degree == "i" and w._chord_info(2.5).degree == "VII"


def test_the_degrees_follow_a_renamed_chord(tmp_path):
    w = _window(tmp_path, [Chord(0.1, "C"), Chord(2.2, "G"), Chord(3.1, "Am")], key=C_MAJOR)
    w.orig_pos = lambda: 3.5
    w._update_overlay()
    assert w.vv.chord_info.degree == "vi"
    w.analysis.chords[2].name = "Dm"
    w._chords_edited()                                                 # lo que se llama al nombrar o mover acordes
    assert w.vv.chord_info.label == "Dm" and w.vv.chord_info.degree == "ii"


# ───────────────────────── sin fijar: la propuesta de la app


def test_without_a_fixed_key_the_degrees_are_those_of_the_proposal(tmp_path):
    w = _window(tmp_path, song())
    assert w.analysis.key is None
    info = w._chord_info(2.5)                                          # compás 2: suena F y luego G; después, Do
    assert info.degree == "IV" and info.next_degree == "V" and info.bar_degrees == ["IV", "V"]


def test_the_degrees_follow_the_chords_while_the_key_is_not_fixed(tmp_path):
    w = _window(tmp_path, song())
    w.orig_pos = lambda: 2.5
    w._update_overlay()
    assert w.vv.chord_info.degree == "IV"
    for chord, name in zip(w.analysis.chords, ("Am", "Dm", "E", "Am")):
        chord.name = name
    w._chords_edited()                                                 # lo que se llama al nombrar o mover acordes
    assert w.vv.chord_info.label == "Dm" and w.vv.chord_info.degree == "iv"        # ahora la propuesta es La menor


def test_a_fixed_key_does_not_move_when_the_chords_change(tmp_path):
    w = _window(tmp_path, song(), key=C_MAJOR)
    w.orig_pos = lambda: 2.5
    for chord, name in zip(w.analysis.chords, ("Am", "Dm", "E", "Am")):
        chord.name = name
    w._chords_edited()
    assert w.vv.chord_info.label == "Dm" and w.vv.chord_info.degree == "ii"        # sigue contando desde Do mayor


def test_the_proposal_is_computed_once_for_the_same_chords(tmp_path, monkeypatch):
    from strumming.domain import song_key
    calls = []
    real = song_key.propose
    monkeypatch.setattr(song_key, "propose", lambda chords: calls.append(chords) or real(chords))
    song_key._proposal_for.cache_clear()
    w = _window(tmp_path, song())
    calls.clear(); song_key._proposal_for.cache_clear()
    for t in (0.5, 1.0, 2.5, 3.5, 5.0, 2.5, 3.5):
        w._chord_info(t)
    assert len(calls) == 1                                             # el cuadro la pide en cada fotograma y solo se calcula una vez
    w.analysis.chords[1].name = "Dm"
    w._chord_info(2.5)
    assert len(calls) == 2                                             # con otros acordes, otra propuesta


def test_no_proposal_is_computed_when_the_key_is_fixed(tmp_path, monkeypatch):
    from strumming.domain import song_key
    calls = []
    monkeypatch.setattr(song_key, "propose", lambda chords: calls.append(chords))
    song_key._proposal_for.cache_clear()
    w = _window(tmp_path, song(), key=C_MAJOR)
    for t in (0.5, 2.5, 3.5):
        w._chord_info(t)
    assert calls == []


def test_the_exported_states_use_the_proposal_too(tmp_path):
    w = _window(tmp_path, song())
    states = [w._overlay_state(t)[1] for t in (0.5, 2.5, 3.5, 5.0)]               # lo que calcula la exportación antes de dibujar
    assert [s.degree for s in states] == ["I", "IV", "V", "I"]


def test_the_screen_gets_the_degree_of_the_current_chord(tmp_path):
    w = _window(tmp_path, chords(), key=C_MAJOR)
    w.orig_pos = lambda: 3.5
    w._update_overlay()
    assert w.vv.chord_info.degree == "vi" and w.vv.chord_info.next_degree == "IV"


# ───────────────────────── la pantalla y el vídeo exportado dibujan lo mismo

def _frame(cfg, info):
    from strumming.domain.grid import BeatPosition
    pos = BeatPosition(bar=2, beat=1, sub=0, k=8, since=0.02, phase=0.1)
    return render_overlay_frame((640, 360), cfg, pos, 4, 2, info)


def test_the_exported_frame_writes_the_degree_where_the_template_says(tmp_path):
    w = _window(tmp_path, chords(), key=C_MAJOR)
    info = w._overlay_state(3.5)[1]                                    # el estado que usa la exportación para cada fotograma
    assert info.degree == "vi"
    grade_only = _frame(OverlayConfig(chord_template="{grade}", chord_flash=False), info)
    stand_in = _frame(OverlayConfig(chord_flash=False), ChordInfo(label="vi", since=info.since))      # lo mismo que un acorde que se llamase «vi»
    assert grade_only is not None and grade_only == stand_in
    name_only = _frame(OverlayConfig(chord_flash=False), info)
    assert name_only != grade_only                                     # con la plantilla inicial sigue escribiendo el nombre


def test_the_exported_frame_does_not_change_with_a_key_unless_the_template_uses_the_degree(tmp_path):
    with_key = _window(tmp_path, chords(), key=C_MAJOR)._overlay_state(3.5)[1]
    without = _window(tmp_path, chords())._overlay_state(3.5)[1]
    for template in ("{current}", "{current}->{next}"):
        cfg = OverlayConfig(chord_template=template, chord_flash=False)
        assert _frame(cfg, with_key) == _frame(cfg, without)
    cfg = OverlayConfig(chord_template="{current}->{next} // {grade}", chord_flash=False)
    assert _frame(cfg, with_key) != _frame(cfg, without)


def test_the_exported_frame_of_an_unnamed_chord_with_only_the_grade_writes_its_name(tmp_path):
    info = _window(tmp_path, chords(), key=C_MAJOR)._overlay_state(6.5)[1]       # «Acorde 5»: no tiene grado
    assert info.degree is None
    only_grade = _frame(OverlayConfig(chord_template="{grade}", chord_flash=False), info)
    assert only_grade == _frame(OverlayConfig(chord_flash=False), info)                  # se escribe el nombre, no queda vacío


def test_the_exported_frame_leaves_out_the_parts_between_brackets_that_have_no_value(tmp_path):
    w = _window(tmp_path, song())
    cfg = OverlayConfig(chord_template="{current}[->{next}][ // {grade}]", chord_flash=False)
    middle = w._overlay_state(2.5)[1]                                              # F, con G detrás
    assert (middle.label, middle.next_label, middle.degree) == ("F", "G", "IV")
    assert _frame(cfg, middle) == _frame(OverlayConfig(chord_flash=False), ChordInfo(label="F->G // IV", since=middle.since))
    last = w._overlay_state(5.0)[1]                                                # el último: tiene grado y no tiene siguiente
    assert (last.label, last.next_label, last.degree) == ("C", None, "I")
    assert _frame(cfg, last) == _frame(OverlayConfig(chord_flash=False), ChordInfo(label="C // I", since=last.since))      # sin «->» colgando
    old = OverlayConfig(chord_template="{current}->{next} // {grade}", chord_flash=False)
    assert _frame(old, last) == _frame(OverlayConfig(chord_flash=False), ChordInfo(label="C-> // I", since=last.since))     # sin corchetes, como antes
