"""Tonalidad y grados (PRD 0019, fase 1): lectura de nombres de acorde, los siete modos y el grado de cada acorde. Lógica pura."""
import pytest

from strumming.domain.chords import COMMON
from strumming.domain.tonality import (MODES, SCALES, TONICS, Key, note_pc, parse_chord, degree, scale_position)


# ───────────────────────── notas y tonalidad

def test_the_17_tonics_cover_the_12_notes_and_both_spellings_are_the_same_note():
    assert len(TONICS) == 17
    assert {note_pc(t) for t in TONICS} == set(range(12))
    for sharp, flat in (("C♯", "D♭"), ("D♯", "E♭"), ("F♯", "G♭"), ("G♯", "A♭"), ("A♯", "B♭")):
        assert note_pc(sharp) == note_pc(flat)
    assert note_pc("F#") == note_pc("F♯") == 6 and note_pc("Bb") == note_pc("B♭") == 10


@pytest.mark.parametrize("text", ["", "H", "c", "Do", "C##", "F♯♯", "B/D", "1"])
def test_a_note_that_is_not_one_has_no_pitch(text):
    assert note_pc(text) is None


def test_the_seven_modes_have_their_scales():
    assert MODES == ("ionian", "dorian", "phrygian", "lydian", "mixolydian", "aeolian", "locrian")
    assert SCALES["ionian"] == (0, 2, 4, 5, 7, 9, 11)
    assert SCALES["aeolian"] == (0, 2, 3, 5, 7, 8, 10)
    # cada modo es la escala mayor empezando en otro grado
    major = SCALES["ionian"]
    for i, mode in enumerate(MODES):
        assert SCALES[mode] == tuple(sorted((x - major[i]) % 12 for x in major))


def test_a_key_keeps_its_tonic_spelling_and_names_itself():
    assert Key("F#", "aeolian") == Key("F♯", "aeolian")
    assert Key("Bb", "ionian").tonic == "B♭"
    assert Key("G", "ionian").label() == "G mayor"
    assert Key("A", "aeolian").label() == "A menor"
    assert Key("D", "dorian").label() == "D dórico"
    assert Key("E", "phrygian").label() == "E frigio" and Key("F", "lydian").label() == "F lidio"
    assert Key("G", "mixolydian").label() == "G mixolidio" and Key("B", "locrian").label() == "B locrio"
    assert Key("F♯", "aeolian").pc == 6


@pytest.mark.parametrize("tonic,mode", [("H", "ionian"), ("", "ionian"), ("C", "major"), ("C", ""), ("c", "ionian")])
def test_a_key_with_a_tonic_or_a_mode_that_does_not_exist_is_refused(tonic, mode):
    with pytest.raises(ValueError):
        Key(tonic, mode)


def test_a_key_goes_to_and_comes_from_a_dictionary():
    k = Key("F#", "aeolian")
    assert k.to_dict() == {"tonic": "F♯", "mode": "aeolian"}
    assert Key.from_dict(k.to_dict()) == k


@pytest.mark.parametrize("d", [None, {}, [], "G", {"tonic": "G"}, {"mode": "ionian"}, {"tonic": "H", "mode": "ionian"},
                               {"tonic": "G", "mode": "dórico"}, {"tonic": 7, "mode": "ionian"}, {"tonic": "G", "mode": None}])
def test_a_saved_key_that_does_not_make_sense_is_ignored(d):
    assert Key.from_dict(d) is None


# ───────────────────────── leer un nombre de acorde

def test_every_suggested_chord_name_is_readable_except_no_chord():
    for name in COMMON:
        assert (parse_chord(name) is None) == (name == "N.C."), name


@pytest.mark.parametrize("name,root,quality,tail,bass", [
    ("C", 0, "major", "", None), ("Am", 9, "minor", "", None), ("F#m", 6, "minor", "", None), ("Bb", 10, "major", "", None),
    ("B♭", 10, "major", "", None), ("G7", 7, "major", "7", None), ("Cmaj7", 0, "major", "maj7", None), ("CM7", 0, "major", "M7", None),
    ("Cm7", 0, "minor", "7", None), ("Cmin7", 0, "minor", "7", None), ("C-7", 0, "minor", "7", None),
    ("Cdim", 0, "dim", "", None), ("Cdim7", 0, "dim", "7", None), ("C°", 0, "dim", "", None), ("C°7", 0, "dim", "7", None),
    ("Caug", 0, "aug", "", None), ("C+", 0, "aug", "", None), ("Csus4", 0, "major", "sus4", None), ("Dsus2", 2, "major", "sus2", None),
    ("Cadd9", 0, "major", "add9", None), ("C6", 0, "major", "6", None), ("C9", 0, "major", "9", None), ("Cm9", 0, "minor", "9", None),
    ("C5", 0, "major", "5", None), ("C7sus4", 0, "major", "7sus4", None), ("Cm7b5", 0, "minor", "7b5", None),
    ("Bø7", 11, "minor", "ø7", None), ("C7(b9)", 0, "major", "7(b9)", None), ("Cm(maj7)", 0, "minor", "(maj7)", None),
    ("G/B", 7, "major", "", 11), ("D/F#", 2, "major", "", 6), ("Am/G", 9, "minor", "", 7), ("C7/Bb", 0, "major", "7", 10),
    ("E#", 5, "major", "", None), ("Cb", 11, "major", "", None),
])
def test_a_chord_name_is_read_into_root_quality_suffix_and_bass(name, root, quality, tail, bass):
    c = parse_chord(name)
    assert c is not None, name
    assert (c.root, c.quality, c.tail, c.bass) == (root, quality, tail, bass)


@pytest.mark.parametrize("name,spelling", [("C", "C"), ("F#m", "F♯"), ("Bb", "B♭"), ("G♯dim", "G♯"), ("A♭maj7", "A♭"), ("Eb/G", "E♭"), ("D/F#", "D")])
def test_the_root_keeps_the_way_it_was_written_with_flat_and_sharp_signs(name, spelling):
    assert parse_chord(name).spelling == spelling


@pytest.mark.parametrize("name,quality,tail", [("CMaj7", "major", "Maj7"), ("CMin7", "minor", "7"), ("CDim", "dim", ""), ("CAug", "aug", ""),
                                               ("CSus4", "major", "Sus4"), ("CAdd9", "major", "Add9"), ("Cmadd9", "minor", "add9"), ("CmM7", "minor", "M7")])
def test_the_words_of_a_chord_name_can_start_with_a_capital(name, quality, tail):
    c = parse_chord(name)
    assert c is not None and (c.quality, c.tail) == (quality, tail)


@pytest.mark.parametrize("value", [None, 3, 4.5, [], ("C",)])
def test_something_that_is_not_text_is_not_a_chord(value):
    assert parse_chord(value) is None


@pytest.mark.parametrize("name", ["N.C.", "NC", "Acorde 3", "Acorde", "antes del inicio", "", "  ", "Sol", "Do", "H", "X", "am", "Bajo",
                                  "C/", "C/9", "C//G", "C6/9", "Cfoo", "C 7", "G/b", "C(", "C)7(", "Am/Bm", "Co7", "Dom"])
def test_what_is_not_a_chord_is_not_read_and_does_not_fail(name):
    assert parse_chord(name) is None


def test_spaces_around_a_chord_name_do_not_matter():
    assert parse_chord("  Am7 ").root == 9


# ───────────────────────── el grado

# (tonalidad, [(acorde, grado esperado)]): a mano, de la teoría; la mayúscula o minúscula es la del acorde que se escribe
DEGREES = [
    (Key("C", "ionian"), [("C", "I"), ("Dm", "ii"), ("Em", "iii"), ("F", "IV"), ("G", "V"), ("Am", "vi"), ("Bdim", "vii°"),
                          ("D", "II"), ("E7", "III7"), ("A7", "VI7"), ("Bb", "♭VII"), ("Eb", "♭III"), ("Ab", "♭VI"), ("Db", "♭II"),
                          ("F#", "♯IV"), ("F#dim", "♯iv°"), ("F#m", "♯iv")]),
    (Key("G", "ionian"), [("G", "I"), ("Am", "ii"), ("Bm", "iii"), ("C", "IV"), ("D", "V"), ("Em", "vi"), ("F#dim", "vii°"),
                          ("D7", "V7"), ("C7", "IV7"), ("F", "♭VII")]),
    (Key("A", "aeolian"), [("Am", "i"), ("Bdim", "ii°"), ("C", "III"), ("Dm", "iv"), ("Em", "v"), ("F", "VI"), ("G", "VII"),
                           ("E", "V"), ("E7", "V7"), ("G7", "VII7"), ("Bb", "♭II"), ("C#", "♯III"), ("F#m", "♯vi"), ("G#dim", "♯vii°")]),
    (Key("D", "dorian"), [("Dm", "i"), ("Em", "ii"), ("F", "III"), ("G", "IV"), ("Am", "v"), ("Bdim", "vi°"), ("C", "VII"),
                          ("B", "VI"), ("Eb", "♭II"), ("F#", "♯III")]),
    (Key("E", "phrygian"), [("Em", "i"), ("F", "II"), ("G", "III"), ("Am", "iv"), ("Bdim", "v°"), ("C", "VI"), ("D", "VII"),
                            ("B", "V"), ("F#", "♯II"), ("G#", "♯III")]),
    (Key("F", "lydian"), [("F", "I"), ("G", "II"), ("Am", "iii"), ("Bdim", "iv°"), ("B", "IV"), ("C", "V"), ("Dm", "vi"), ("Em", "vii"),
                          ("Bb", "♭IV"), ("Ab", "♭III")]),
    (Key("G", "mixolydian"), [("G", "I"), ("Am", "ii"), ("Bdim", "iii°"), ("C", "IV"), ("Dm", "v"), ("Em", "vi"), ("F", "VII"),
                              ("Bb", "♭III"), ("Ab", "♭II"), ("Eb", "♭VI"), ("F#", "♯VII")]),
    (Key("B", "locrian"), [("Bdim", "i°"), ("C", "II"), ("Dm", "iii"), ("Em", "iv"), ("F", "V"), ("G", "VI"), ("Am", "vii"),
                           ("D", "III"), ("F#", "♯V"), ("C#", "♯II")]),
    (Key("F#", "ionian"), [("F#", "I"), ("G#m", "ii"), ("A#m", "iii"), ("B", "IV"), ("C#", "V"), ("D#m", "vi"), ("E#dim", "vii°"), ("E", "♭VII")]),
    (Key("Bb", "ionian"), [("Bb", "I"), ("Eb", "IV"), ("F", "V"), ("Gm", "vi"), ("Ab", "♭VII"), ("A", "VII")]),
]


@pytest.mark.parametrize("key,chords", DEGREES, ids=[k.label() for k, _ in DEGREES])
def test_the_degree_of_each_chord_is_its_place_in_the_scale_of_the_key(key, chords):
    got = [(name, degree(name, key)) for name, _ in chords]
    assert got == chords


def test_the_degree_of_a_chord_whose_root_is_not_in_the_scale_has_a_single_accidental_in_every_key_and_mode():
    names = ["C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
    for tonic in TONICS:
        for mode in MODES:
            for n in names:
                for suffix in ("", "m", "dim"):
                    g = degree(n + suffix, Key(tonic, mode))
                    assert g is not None
                    body = g.lstrip("♭♯")
                    assert len(g) - len(body) <= 1, (tonic, mode, n + suffix, g)
                    assert body[0] in "IiVv", (tonic, mode, n + suffix, g)


def test_the_degree_of_the_tonic_chord_is_one_in_every_key_and_mode():
    names = {0: "C", 1: "Db", 2: "D", 3: "Eb", 4: "E", 5: "F", 6: "F#", 7: "G", 8: "Ab", 9: "A", 10: "Bb", 11: "B"}
    for tonic in TONICS:
        for mode in MODES:
            assert degree(names[note_pc(tonic)], Key(tonic, mode)) == "I"
            assert degree(names[note_pc(tonic)] + "m", Key(tonic, mode)) == "i"


def test_the_same_progression_has_the_same_degrees_in_every_key():
    prog = [("C", "I"), ("Am", "vi"), ("F", "IV"), ("G7", "V7")]
    for tonic, names in (("C", ["C", "Am", "F", "G7"]), ("G", ["G", "Em", "C", "D7"]), ("Eb", ["Eb", "Cm", "Ab", "Bb7"]),
                         ("F#", ["F#", "D#m", "B", "C#7"])):
        assert [degree(n, Key(tonic, "ionian")) for n in names] == [d for _, d in prog]


@pytest.mark.parametrize("name,expected", [
    ("Am7", "vi7"), ("G7", "V7"), ("Cmaj7", "Imaj7"), ("CM7", "IM7"), ("Dm7", "ii7"), ("Bdim", "vii°"), ("Bdim7", "vii°7"), ("Dsus4", "IIsus4"),
    ("Dsus2", "IIsus2"), ("Caug", "I+"), ("C+", "I+"), ("Bm7b5", "vii7♭5"), ("Bø7", "viiø7"), ("Cadd9", "Iadd9"), ("C6", "I6"), ("C9", "I9"),
    ("Cm9", "i9"), ("C5", "I5"), ("G7sus4", "V7sus4"), ("C7(b9)", "I7(♭9)"), ("G7#9", "V7♯9"), ("Cm(maj7)", "i(maj7)"),
])
def test_the_rest_of_the_chord_name_is_kept_with_flats_and_sharps_as_symbols(name, expected):
    assert degree(name, Key("C", "ionian")) == expected


@pytest.mark.parametrize("key,name,expected", [
    (Key("C", "ionian"), "G/B", "V/7"), (Key("C", "ionian"), "C/G", "I/5"), (Key("C", "ionian"), "Am/G", "vi/5"),
    (Key("C", "ionian"), "F/A", "IV/6"), (Key("C", "ionian"), "C/E", "I/3"), (Key("C", "ionian"), "G/F", "V/4"), (Key("C", "ionian"), "C/Bb", "I/♭7"),
    (Key("D", "dorian"), "D/F#", "I/♯3"), (Key("A", "aeolian"), "Am/C", "i/3"), (Key("A", "aeolian"), "F/A", "VI/1"),
    (Key("G", "ionian"), "D/F#", "V/7"),
])
def test_a_bass_note_is_the_degree_of_that_note_in_figures(key, name, expected):
    assert degree(name, key) == expected


@pytest.mark.parametrize("name", ["N.C.", "Acorde 3", "", "antes del inicio", "Sol", "C/9"])
def test_a_name_that_is_not_a_chord_has_no_degree(name):
    assert degree(name, Key("C", "ionian")) is None


def test_every_note_has_a_place_in_the_scale_of_every_key_with_at_most_one_accidental():
    for tonic in TONICS:
        for mode in MODES:
            key = Key(tonic, mode)
            for pc in range(12):
                index, alteration = scale_position(pc, key)
                assert 0 <= index <= 6 and alteration in (-1, 0, 1), (tonic, mode, pc)
                assert (key.scale[index] + alteration) % 12 == (pc - key.pc) % 12            # y la alteración devuelve a la nota
                assert (alteration == 0) == ((pc - key.pc) % 12 in key.scale)                  # solo las notas de la escala van sin alteración


def test_the_degree_of_the_notes_of_a_scale_runs_from_one_to_seven_in_order():
    for tonic in ("C", "F♯", "B♭"):
        for mode in MODES:
            key = Key(tonic, mode)
            assert [scale_position((key.pc + o) % 12, key) for o in key.scale] == [(i, 0) for i in range(7)]
