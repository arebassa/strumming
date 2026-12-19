"""La app propone la tonalidad de la canción a partir de los acordes con nombre (PRD 0019, fase 4): las notas de un acorde y la propuesta."""
import pytest

from strumming.domain.key_proposal import (FIRST, LAST, MAX_ALSO, MIN_DISTINCT, PRIOR, TIE, TONIC_QUALITY, TONIC_TIME, Proposal, chord_tones, default_tonic,
                                            propose, score, tonic_spelling)
from strumming.domain.tonality import MODES, Key, parse_chord


def pcs(name):
    return sorted(chord_tones(parse_chord(name)))


def seq(*pairs, each=4.0):
    """Los acordes como los da la canción: (nombre, duración). Un nombre solo = `each` segundos."""
    return [(p, each) if isinstance(p, str) else p for p in pairs]


def key(tonic, mode):
    return Key(tonic, mode)


# ───────────────────────── las notas de un acorde (alturas absolutas: Do = 0)

@pytest.mark.parametrize("name,expected", [
    ("C", [0, 4, 7]), ("Am", [0, 4, 9]), ("G7", [2, 5, 7, 11]), ("Cmaj7", [0, 4, 7, 11]), ("CM7", [0, 4, 7, 11]), ("Cm7", [0, 3, 7, 10]),
    ("Bdim", [2, 5, 11]), ("Bdim7", [2, 5, 8, 11]), ("Bm7b5", [2, 5, 9, 11]), ("Bø", [2, 5, 9, 11]), ("Caug", [0, 4, 8]), ("C+", [0, 4, 8]),
    ("Csus4", [0, 5, 7]), ("Csus2", [0, 2, 7]), ("C7sus4", [0, 5, 7, 10]), ("Csus", [0, 5, 7]),
    ("Cadd9", [0, 2, 4, 7]), ("C6", [0, 4, 7, 9]), ("Am6", [0, 4, 6, 9]), ("C9", [0, 2, 4, 7, 10]), ("Cmaj9", [0, 2, 4, 7, 11]),
    ("C7b9", [0, 1, 4, 7, 10]), ("C7#9", [0, 3, 4, 7, 10]), ("C7b5", [0, 4, 6, 10]), ("C7#5", [0, 4, 8, 10]), ("C11", [0, 4, 5, 7, 10]),
    ("C13", [0, 4, 7, 9, 10]), ("Cmin", [0, 3, 7]), ("C-", [0, 3, 7]), ("C°", [0, 3, 6]), ("C7♭9", [0, 1, 4, 7, 10]), ("C7♯9", [0, 3, 4, 7, 10]),
    ("C7♯5", [0, 4, 8, 10]), ("C7♭5", [0, 4, 6, 10]), ("Cadd2", [0, 2, 4, 7]), ("Cadd4", [0, 4, 5, 7]), ("Cadd6", [0, 4, 7, 9]), ("Cadd11", [0, 4, 5, 7]),
    ("Cadd13", [0, 4, 7, 9]), ("Cmsus4", [0, 5, 7]), ("Cmsus2", [0, 2, 7]), ("Bdim9", [1, 2, 5, 8, 11]), ("Cmaj13", [0, 4, 7, 9, 11]),
    ("F#m", [1, 6, 9]), ("B♭", [2, 5, 10]), ("Eb7", [1, 3, 7, 10]),
])
def test_the_notes_of_a_chord(name, expected):
    assert pcs(name) == expected


@pytest.mark.parametrize("name,expected", [("C/E", [0, 4, 7]), ("C/D", [0, 2, 4, 7]), ("G/B", [2, 7, 11]), ("Am/G", [0, 4, 7, 9])])
def test_the_bass_of_a_chord_counts_as_one_of_its_notes(name, expected):
    assert pcs(name) == expected


def test_the_notes_are_a_set_of_pitch_classes():
    notes = chord_tones(parse_chord("B13"))
    assert isinstance(notes, frozenset) and all(0 <= n < 12 for n in notes)


# ───────────────────────── la propuesta con progresiones típicas

def test_the_notes_of_a_chord_are_worked_out_once_per_chord():
    chord_tones.cache_clear()
    name = parse_chord("Am7")
    first, second = chord_tones(name), chord_tones(name)
    assert first == second and chord_tones.cache_info().misses == 1 and chord_tones.cache_info().hits == 1


def test_the_constants_of_the_rule():
    assert (TIE, MAX_ALSO, MIN_DISTINCT) == (0.05, 3, 2)
    assert (TONIC_TIME, FIRST, LAST) == (0.5, 0.2, 0.2)
    assert PRIOR == {"ionian": 0.05, "aeolian": 0.05}
    assert TONIC_QUALITY == {"ionian": "major", "lydian": "major", "mixolydian": "major", "dorian": "minor", "phrygian": "minor", "aeolian": "minor", "locrian": "dim"}


# ───────────────────────── los puntos de una tonalidad (a mano)

@pytest.mark.parametrize("chords,tonic,mode,expected", [
    # C, G7 (4 s cada uno): todo cuadra en Do mayor (8/8), Do suena la mitad (+0,25), empieza en él (+0,2) y la preferencia por mayor (+0,05)
    ([("C", 4), ("G7", 4)], "C", "ionian", 1.0 + 0.25 + 0.2 + 0.05),
    # en Sol mayor, el Fa de G7 no es de la escala (el acorde cuenta 3/4); G7 suena la mitad, acaba en él y la preferencia por mayor
    ([("C", 4), ("G7", 4)], "G", "ionian", (4 + 4 * 0.75 + 0.5 * 4) / 8 + 0.2 + 0.05),
    # en Sol mixolidio sí cuadra todo, sin preferencia por el modo
    ([("C", 4), ("G7", 4)], "G", "mixolydian", 1.0 + 0.25 + 0.2),
    # locrio: su acorde de tónica es el disminuido
    ([("Bdim", 4), ("C", 4)], "B", "locrian", 1.0 + 0.25 + 0.2),
    # lo que dura cada acorde pesa: Do suena 6 de 8 segundos
    ([("C", 6), ("G", 2)], "C", "ionian", 1.0 + 0.5 * 6 / 8 + 0.2 + 0.05),
    # un acorde con una nota fuera de la escala cuenta por la fracción que cae dentro (E: mi, sol#, si → 2/3 en La menor)
    ([("E", 4), ("Am", 4)], "A", "aeolian", (4 * 2 / 3 + 4 + 0.5 * 4) / 8 + 0.2 + 0.05),
    # ni empieza ni acaba en la tónica: solo cuenta el ajuste, el tiempo sobre ella y la preferencia
    ([("F", 4), ("C", 4), ("G", 4)], "C", "ionian", 1.0 + 0.5 * 4 / 12 + 0.05),
    # solo cuenta como acorde de tónica el de la calidad del modo: La mayor sobre la tónica de La menor no (el do sostenido tampoco es de la escala: 2/3)
    ([("A", 4), ("Am", 4)], "A", "aeolian", (4 * 2 / 3 + 4 + 0.5 * 4) / 8 + 0.2 + 0.05),
    # empieza y acaba en ella
    ([("C", 4), ("F", 4), ("C", 4)], "C", "ionian", 1.0 + 0.5 * 8 / 12 + 0.4 + 0.05),
    # Re mayor en Do mayor: el fa sostenido no es de la escala, así que el acorde cuenta 2/3
    ([("C", 4), ("D", 4)], "C", "ionian", (4 + 4 * 2 / 3 + 0.5 * 4) / 8 + 0.2 + 0.05),
    # un acorde del todo fuera de la escala no suma ajuste (Fa sostenido mayor en Do mayor)
    ([("C", 4), ("F#", 4)], "C", "ionian", (4 + 0 + 0.5 * 4) / 8 + 0.2 + 0.05),
])
def test_the_points_of_a_key_for_a_song(chords, tonic, mode, expected):
    assert score(chords, Key(tonic, mode)) == pytest.approx(expected)


def test_without_readable_chords_a_key_scores_nothing():
    assert score([], Key("C", "ionian")) == 0.0
    assert score([("N.C.", 4.0), ("Hmm", 4.0)], Key("C", "ionian")) == 0.0


def test_i_iv_v_in_a_major_key():
    assert propose(seq("C", "F", "G", "C")) == Proposal(key("C", "ionian"), ())


def test_i_vi_iv_v_in_a_major_key_with_another_tonic():
    assert propose(seq("G", "Em", "C", "D", "G")).key == key("G", "ionian")


def test_a_minor_progression_is_minor_even_with_a_major_dominant():
    assert propose(seq("Am", "G", "F", "E")).key == key("A", "aeolian")             # i VII VI V (la dominante lleva un sol sostenido)


def test_a_dominant_seventh_points_to_the_key_it_resolves_to():
    assert propose(seq("Am", "Dm", "E7", "Am")).key == key("A", "aeolian")
    assert propose(seq("C", "Am", "Dm", "G7", "C")).key == key("C", "ionian")


def test_a_mixolydian_vamp_is_not_taken_for_its_major_key():
    assert propose(seq("G", "F", "C", "G")).key == key("G", "mixolydian")           # I ♭VII IV I


def test_a_dorian_vamp_wins_with_its_tonic_chord_first_and_most_of_the_time():
    assert propose(seq(("Dm", 12.0), ("G", 4.0), ("Dm", 12.0), ("G", 4.0))).key == key("D", "dorian")


def test_a_lydian_vamp():
    assert propose(seq(("F", 12.0), ("G", 4.0), ("F", 12.0), ("G", 4.0))).key == key("F", "lydian")     # I II: el Si natural delata el cuarto grado elevado


def test_a_locrian_vamp_has_the_diminished_chord_as_its_tonic():
    assert propose(seq(("Bdim", 8.0), ("C", 4.0), ("Dm", 4.0), ("Bdim", 8.0))).key == key("B", "locrian")


def test_the_tonic_chord_that_sounds_a_little_longer_wins_even_by_a_small_margin():
    p = propose([("C", 4.0), ("G", 4.05), ("C", 4.0), ("G", 4.05)])
    assert p.key == key("G", "ionian") and key("C", "ionian") in p.also_fit


def test_the_tonic_chord_with_more_time_wins_over_the_relative_key():
    assert propose(seq(("Am", 1.0), ("C", 10.0), ("G", 1.0), ("F", 1.0))).key == key("C", "ionian")
    assert propose(seq(("Am", 10.0), ("C", 1.0), ("G", 1.0), ("F", 1.0))).key == key("A", "aeolian")


def test_the_first_and_the_last_chord_break_a_tie_between_relatives():
    assert propose(seq("C", "F", "G", "Am", "C")).key == key("C", "ionian")
    assert propose(seq("Am", "Dm", "G", "C", "Am")).key == key("A", "aeolian")


def test_the_proposal_does_not_depend_on_what_the_names_look_like():
    assert propose(seq("Cmaj7", "Fmaj7", "G7", "Cmaj7")).key == key("C", "ionian")
    assert propose(seq("Am7", "Dm7", "G7", "Cmaj7", "Am7")).key == key("A", "aeolian")


# ───────────────────────── cómo se escribe la tónica

def test_the_spelling_of_the_tonic_is_the_one_of_its_chord_in_the_song():
    assert propose(seq("F#m", "D", "A", "E", "F#m")).key == key("F♯", "aeolian")
    assert propose(seq("Gbm", "D", "A", "E", "Gbm")).key == key("G♭", "aeolian")      # la misma tonalidad, escrita como la escribió la persona


def weighted(*pairs):
    return [(parse_chord(name), weight) for name, weight in pairs]


@pytest.mark.parametrize("pc,mode,chords,expected", [
    (6, "aeolian", [("F#m", 4.0)], "F♯"), (6, "aeolian", [("Gbm", 4.0)], "G♭"), (10, "ionian", [("Bb", 4.0), ("F", 4.0)], "B♭"),
    (6, "aeolian", [("Gb", 10.0), ("F#m", 1.0)], "F♯"),             # gana el acorde que es la tónica de ese modo (menor), aunque suene menos
    (6, "ionian", [("Gb", 10.0), ("F#", 1.0)], "G♭"),               # y entre los de su calidad, el que más suena
    (6, "ionian", [("F#", 1.0), ("Gb", 10.0)], "G♭"),               # (también si el que más suena aparece después)
    (6, "ionian", [("F#", 2.0), ("Gb", 3.0), ("F#", 2.0)], "F♯"),   # el mismo acorde escrito igual se suma
    (6, "ionian", [("Gb7", 4.0), ("F#", 1.0)], "G♭"),               # con sufijo también vale: es un acorde mayor sobre esa nota
    (11, "ionian", [("Cb", 4.0)], "B"),                            # «C♭» no es una de las diecisiete tónicas: se usa la de siempre
    (1, "ionian", [("C", 4.0)], "D♭"), (1, "aeolian", [("C", 4.0)], "C♯"),    # ningún acorde sobre esa nota: la grafía por defecto del modo
    (1, "aeolian", [], "C♯"),
])
def test_the_spelling_of_a_tonic(pc, mode, chords, expected):
    assert tonic_spelling(pc, mode, weighted(*chords)) == expected


def test_a_tonic_written_in_a_way_that_is_not_one_of_the_seventeen_is_proposed_with_the_default_spelling():
    assert propose(seq("Cb", "Fb", "Gb", "Cb")).key == key("B", "ionian")          # Do bemol mayor


def test_the_default_spelling_depends_on_the_family_of_the_mode():
    assert [default_tonic(pc, "ionian") for pc in range(12)] == ["C", "D♭", "D", "E♭", "E", "F", "F♯", "G", "A♭", "A", "B♭", "B"]
    assert [default_tonic(pc, "aeolian") for pc in range(12)] == ["C", "C♯", "D", "E♭", "E", "F", "F♯", "G", "G♯", "A", "B♭", "B"]
    assert default_tonic(1, "mixolydian") == "D♭" and default_tonic(1, "lydian") == "D♭"
    assert default_tonic(1, "dorian") == "C♯" and default_tonic(8, "phrygian") == "G♯" and default_tonic(1, "locrian") == "C♯"


def test_every_default_spelling_is_a_valid_key_on_its_own_note():
    for pc in range(12):
        for mode in MODES:
            assert Key(default_tonic(pc, mode), mode).pc == pc


# ───────────────────────── lo que no cuenta

def test_it_needs_at_least_two_different_readable_chords():
    assert propose([]) is None
    assert propose(seq("C")) is None
    assert propose(seq("C", "C", "C")) is None                      # el mismo acorde, aunque se repita
    assert propose(seq("C", "G")) is not None


def test_unreadable_names_do_not_count_but_do_not_break_it():
    assert propose(seq("Hmm", "C")) is None
    assert propose(seq("N.C.", "C", "Acorde 3", "G")) is not None
    assert propose(seq("Do", "Sol", "C")) is None                   # los nombres en solfeo no se leen
    assert propose(seq("C", "Hmm", "F", "G", "C")).key == key("C", "ionian")


def test_the_same_chord_written_two_ways_counts_once():
    assert propose(seq("F#m", "F♯m", "Gbm")) is None                # las tres son la misma nota y la misma calidad


def test_chords_of_zero_length_do_not_break_it():
    assert propose([("C", 0.0), ("G", 0.0)]) is not None
    assert propose([("C", 0.0), ("G", 4.0), ("F", 4.0), ("C", 4.0)]).key == key("C", "ionian")


def test_a_negative_duration_counts_as_zero():
    assert propose([("G", -20.0), ("C", 4.0), ("F", 4.0), ("G", 4.0), ("C", 4.0)]).key == key("C", "ionian")
    assert score([("G", -20.0), ("C", 4.0)], Key("C", "ionian")) == pytest.approx(score([("G", 0.0), ("C", 4.0)], Key("C", "ionian")))


def test_chords_that_differ_only_in_their_quality_extension_or_bass_are_different_chords():
    for pair in (("C", "Cm"), ("C", "C7"), ("C", "C/E"), ("Am", "Am7"), ("C", "Csus4"), ("C", "Cmaj7")):
        assert propose(seq(*pair)) is not None, pair


# ───────────────────────── los casi empates

def test_a_clear_winner_has_no_alternatives():
    assert propose(seq("C", "F", "G", "C")).also_fit == ()
    assert propose(seq("Am", "G", "F", "E")).also_fit == ()


def test_two_tonics_with_the_same_notes_are_listed_as_alternatives_in_order_of_score():
    p = propose(seq("C", "G", "C", "G"))                            # tanto Do como Sol: las dos cuadran igual
    assert p.key == key("C", "ionian")
    assert p.also_fit == (key("G", "ionian"), key("C", "lydian"), key("G", "mixolydian"))


def test_the_alternatives_never_include_the_winner_and_are_at_most_three():
    for chords in (seq("C", "G", "C", "G"), seq("C", "Am", "C", "Am"), seq("Em", "G", "Em", "G"), seq("Dm", "G", "Dm", "G")):
        p = propose(chords)
        assert p.key not in p.also_fit and len(p.also_fit) <= MAX_ALSO and len(set(p.also_fit)) == len(p.also_fit)


def test_the_relative_minor_is_an_alternative_when_it_nearly_ties():
    p = propose(seq("C", "Am", "C", "Am"))
    assert p.key == key("C", "ionian") and key("A", "aeolian") in p.also_fit


def test_an_alternative_must_be_within_the_tie_margin():
    p = propose(seq("C", "F", "G", "Am", "C"))
    assert p.also_fit == ()                                         # la relativa menor queda muy por debajo


def test_a_tie_is_broken_the_same_way_whatever_the_order_of_the_input_candidates():
    assert propose(seq("C", "G", "C", "G")) == propose(seq("C", "G", "C", "G"))
    assert propose(seq("Dm", "G", "Dm", "G")).key == key("D", "dorian")      # el modo de menor índice gana el empate…
    assert key("G", "mixolydian") in propose(seq("Dm", "G", "Dm", "G")).also_fit    # …y el otro queda como alternativa
