"""Los acordes de cada compás: redondeo al pulso más cercano y tolerancia (dominio puro)."""
from strumming.domain.chord_bars import bar_runs, can_paste
from strumming.domain.models import Chord

BEAT = 0.5      # 120 bpm: un compás de 4 pulsos dura 2 s


def make_bars(n):
    return {i + 1: ([i * 2.0 + b * BEAT for b in range(4)], (i + 1) * 2.0) for i in range(n)}


def runs(marks, n=4, start=None):
    return bar_runs(make_bars(n), [Chord(t, name) for t, name in marks], n * 2.0, start)


def test_one_chord_per_bar_repeats_in_the_bars_where_it_does_not_change():
    assert runs([(0.0, "G"), (2.0, "C"), (4.0, "F"), (6.0, "F")]) == {1: ["G"], 2: ["C"], 3: ["F"], 4: ["F"]}
    assert runs([(0.0, "G")]) == {1: ["G"], 2: ["G"], 3: ["G"], 4: ["G"]}


def test_a_bar_with_two_chords_lists_them_in_order():
    assert runs([(0.0, "G"), (2.0, "C"), (4.0, "F"), (6.0, "G"), (7.0, "C")])[4] == ["G", "C"]


def test_a_change_marked_a_little_late_counts_at_the_start_of_the_bar():
    assert runs([(0.0, "G"), (2.1, "C")], n=2) == {1: ["G"], 2: ["C"]}           # 0,1 s después del pulso 1
    assert runs([(0.0, "G"), (1.9, "C")], n=2) == {1: ["G"], 2: ["C"]}           # un poco antes también redondea al pulso 1 del siguiente


def test_a_chord_shorter_than_a_beat_does_not_appear():
    assert runs([(0.0, "G"), (2.1, "D"), (2.2, "C")], n=2) == {1: ["G"], 2: ["C"]}


def test_two_changes_in_the_same_beat_keep_the_last_one():
    assert runs([(0.0, "G"), (2.05, "D"), (2.15, "C")], n=2) == {1: ["G"], 2: ["C"]}


def test_changes_between_beats_round_to_the_nearest_beat():
    # 1,3 s: más cerca del pulso 4 (1,5) que del 3 (1,0) → el G dura tres pulsos y el C solo el último; 1,2 s: más cerca del 3
    assert runs([(0.0, "G"), (1.3, "C")], n=1) == {1: ["G", "C"]}
    assert runs([(0.0, "G"), (1.2, "C")], n=1) == {1: ["G", "C"]}
    assert runs([(0.0, "G"), (0.1, "C")], n=1) == {1: ["C"]}                      # dentro del primer medio pulso: ya es C en el pulso 1


def test_no_chord_and_unnamed_chords():
    marks = [(0.0, "G"), (2.0, "N.C."), (4.0, None), (6.0, "C")]
    assert runs(marks) == {1: ["G"], 2: ["N.C."], 3: ["?"], 4: ["C"]}
    assert runs([(2.0, "G")], n=2) == {1: ["N.C."], 2: ["G"]}                      # antes del primer cambio: sin acorde


def test_chords_before_the_start_of_the_song_are_ignored():
    out = runs([(0.0, "Am"), (2.0, "G")], n=3, start=2.0)
    assert all("Am" not in v for v in out.values()) and out[3] == ["G"]


def test_can_paste_needs_a_grid_and_a_named_chord():
    ok, why = can_paste([Chord(0.0, "G")], None, 10.0, True); assert ok and not why
    ok, why = can_paste([Chord(0.0, "G")], None, 10.0, False); assert not ok and "cuadrícula" in why
    ok, why = can_paste([Chord(0.0, None), Chord(2.0, None)], None, 10.0, True); assert not ok and "acordes" in why
    ok, why = can_paste([], None, 10.0, True); assert not ok
