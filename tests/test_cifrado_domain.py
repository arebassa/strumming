"""El cifrado de acordes: qué texto sale para cada caso (dominio puro)."""
import pytest

from strumming.domain.cifrado import CifradoOptions, can_write, cifrado
from strumming.domain.models import Chord
from strumming.domain.sections import Section

BEAT = 0.5      # 120 bpm: un compás de 4 pulsos dura 2 s


def make_bars(n):
    return {i + 1: ([i * 2.0 + b * BEAT for b in range(4)], (i + 1) * 2.0) for i in range(n)}


def chords(*marks):
    return [Chord(t, name) for t, name in marks]


def text(marks, n=4, sections=(), start=None, **opts):
    return cifrado(make_bars(n), chords(*marks), n * 2.0, start, list(sections), CifradoOptions(**opts))


def test_one_chord_per_bar_repeats_the_name_when_it_does_not_change():
    assert text([(0.0, "G"), (2.0, "C"), (4.0, "F"), (6.0, "F")]) == "| G | C | F | F |\n"
    assert text([(0.0, "G")]) == "| G | G | G | G |\n"


def test_a_bar_with_two_chords_lists_them_in_order():
    assert text([(0.0, "G"), (2.0, "C"), (4.0, "F"), (6.0, "G"), (7.0, "C")]) == "| G | C | F | G C |\n"


def test_beats_option_marks_where_each_chord_enters():
    marks = [(0.0, "G"), (2.0, "C"), (4.0, "F"), (6.0, "G"), (7.0, "C")]
    assert text(marks, show_beats=True) == "| G | C | F | G . C . |\n"
    assert text([(0.0, "G"), (1.5, "C")], n=1, show_beats=True) == "| G . . C |\n"
    assert text([(0.0, "G"), (1.5, "C")], n=1) == "| G C |\n"


def test_a_change_marked_a_little_late_counts_at_the_start_of_the_bar():
    assert text([(0.0, "G"), (2.1, "C")], n=2) == "| G | C |\n"           # 0,1 s después del pulso 1
    assert text([(0.0, "G"), (1.9, "C")], n=2) == "| G | C |\n"           # un poco antes también redondea al pulso 1 del siguiente


def test_a_chord_shorter_than_a_beat_does_not_appear():
    assert text([(0.0, "G"), (2.1, "D"), (2.2, "C")], n=2) == "| G | C |\n"


def test_two_changes_in_the_same_beat_keep_the_last_one():
    assert text([(0.0, "G"), (2.05, "D"), (2.15, "C")], n=2) == "| G | C |\n"


def test_changes_between_beats_round_to_the_nearest_beat():
    assert text([(0.0, "G"), (1.3, "C")], n=1, show_beats=True) == "| G . . C |\n"       # 1,3 s: más cerca del pulso 4 (1,5) que del 3 (1,0)
    assert text([(0.0, "G"), (1.2, "C")], n=1, show_beats=True) == "| G . C . |\n"       # 1,2 s: más cerca del 3


def test_no_chord_and_unnamed_chords():
    marks = [(0.0, "G"), (2.0, "N.C."), (4.0, None), (6.0, "C")]
    assert text(marks) == "| G | N.C. | ? | C |\n"
    assert text([(2.0, "G")], n=2) == "| N.C. | G |\n"                               # antes del primer cambio: sin acorde


def test_chords_before_the_start_of_the_song_are_ignored():
    out = text([(0.0, "Am"), (2.0, "G")], n=3, start=2.0)
    assert "Am" not in out and out.endswith("G | G |\n")


def test_lines_of_two_four_six_or_eight_bars():
    marks = [(0.0, "G")]
    assert text(marks, n=5, per_line=2) == "| G | G |\n| G | G |\n| G |\n"
    assert text(marks, n=5, per_line=4) == "| G | G | G | G |\n| G |\n"


SECS = [Section("Intro", 1, 2), Section("Verso", 3, 5), Section("Verso", 7, 8)]


def test_sections_are_titles_and_lines_do_not_cross_them():
    out = text([(0.0, "Am"), (4.0, "C")], n=8, sections=SECS)
    assert out == ("Intro\n| Am | Am |\n\n"
                   "Verso\n| C | C | C |\n\n"
                   "| C |\n\n"                                       # el compás 6 queda fuera de toda sección
                   "Verso\n| C | C |\n")


def test_only_the_chosen_sections_are_written_and_the_gaps_are_left_out():
    out = text([(0.0, "Am"), (4.0, "C")], n=8, sections=SECS, chosen={1})
    assert out == "Verso\n| C | C | C |\n"
    assert text([(0.0, "Am")], n=8, sections=SECS, chosen=set()) == ""


def test_without_sections_there_are_no_titles():
    assert text([(0.0, "G")], n=2) == "| G | G |\n"


def test_can_write_needs_a_grid_and_a_named_chord():
    ok, why = can_write(chords((0.0, "G")), None, 10.0, True); assert ok and not why
    ok, why = can_write(chords((0.0, "G")), None, 10.0, False); assert not ok and "cuadrícula" in why
    ok, why = can_write(chords((0.0, None), (2.0, None)), None, 10.0, True); assert not ok and "acordes" in why
    ok, why = can_write([], None, 10.0, True); assert not ok
