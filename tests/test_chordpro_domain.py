"""ChordPro: cabecera y bloques de acordes (dominio puro)."""
from strumming.domain import chordpro as cp
from strumming.domain.chord_bars import bar_runs
from strumming.domain.models import Analysis, Chord


def test_header_has_title_time_and_tempo_and_skips_what_is_unknown():
    assert cp.header("Quan Somrius", 144.88, 4) == "{title: Quan Somrius}\n{time: 4/4}\n{tempo: 145}\n"
    assert cp.header("X", None, None) == "{title: X}\n"
    assert cp.header("X", 90.0, 3) == "{title: X}\n{time: 3/4}\n{tempo: 90}\n"


def test_directive_kind_follows_the_section_name():
    assert cp.kind_of("Estribillo") == "chorus" and cp.kind_of("Coro 2") == "chorus" and cp.kind_of("Puente") == "bridge"
    assert cp.kind_of("Verso") == "verse" and cp.kind_of("Intro") == "verse" and cp.kind_of("") == "verse"


BARS = [["C"], ["G"], ["Am"], ["F"], ["C"], ["G"], ["F"], ["C", "G"]]


def test_inline_block_has_its_directive_and_a_line_per_two_bars():
    assert cp.block("Verso", BARS) == ("{start_of_verse: Verso}\n[C]  [G]\n[Am]  [F]\n[C]  [G]\n[F]  [C]  [G]\n{end_of_verse}\n")
    assert cp.block("Estribillo", [["F"], ["C"]]).startswith("{start_of_chorus: Estribillo}\n") and cp.block("Puente", [["F"]]).endswith("{end_of_bridge}\n")


def test_inline_block_does_not_repeat_a_chord_that_does_not_change_in_the_line():
    assert cp.block("Verso", [["F"], ["F"], ["C"], ["C"]], 4) == "{start_of_verse: Verso}\n[F]  [C]\n{end_of_verse}\n"
    assert cp.block("Verso", [["F"], ["F"], ["C"], ["C"]], 2) == "{start_of_verse: Verso}\n[F]\n[C]\n{end_of_verse}\n"       # cada línea empieza con su acorde


def test_lines_of_one_or_four_bars_and_a_short_last_line():
    assert cp.block("V", BARS, 4).splitlines()[1:-1] == ["[C]  [G]  [Am]  [F]", "[C]  [G]  [F]  [C]  [G]"]
    assert cp.block("V", [["C"], ["G"], ["Am"]], 1).splitlines()[1:-1] == ["[C]", "[G]", "[Am]"]


def test_grid_block_has_barlines_and_two_chords_in_a_bar():
    assert cp.block("Verso", BARS, 4, cp.GRID) == ("{start_of_grid: Verso}\n| C | G | Am | F |\n| C | G | F | C G |\n{end_of_grid}\n")


def test_no_chord_and_unnamed_chords_are_written_as_they_are():
    assert cp.block("V", [["N.C."], ["?"]], 2) == "{start_of_verse: V}\n[N.C.]  [?]\n{end_of_verse}\n"


def test_bar_runs_lists_each_chord_of_a_bar_once():
    bars = {i + 1: ([i * 2.0 + b * 0.5 for b in range(4)], (i + 1) * 2.0) for i in range(3)}
    runs = bar_runs(bars, [Chord(0.0, "G"), Chord(3.0, "C")], 6.0, None)
    assert runs == {1: ["G"], 2: ["G", "C"], 3: ["C"]}


def test_lyrics_are_saved_with_the_song_and_old_files_open_empty():
    a = Analysis("v", 10.0, 30.0, lyrics="{title: X}\nhola\n")
    assert Analysis.from_dict(a.to_dict()).lyrics == "{title: X}\nhola\n"
    d = a.to_dict(); d.pop("lyrics")
    assert Analysis.from_dict(d).lyrics == ""
