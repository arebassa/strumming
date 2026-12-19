"""La tonalidad vigente de una canción (PRD 0019, fase 4): los acordes con nombre de los que sale la propuesta, y la fijada frente a la propuesta."""
from strumming.domain import song_key
from strumming.domain.models import Analysis, Chord
from strumming.domain.song_key import effective_key, named_chords, proposal
from strumming.domain.tonality import Key


def song(chords, duration=16.0, start=None, key=None):
    return Analysis("v.mp4", duration, 30.0, [], chords=chords, start=start, key=key)


def c_major():
    """Acordes nuevos en cada prueba: una que renombra uno no debe cambiar los de las demás."""
    return [Chord(0.0, "C"), Chord(4.0, "F"), Chord(8.0, "G"), Chord(12.0, "C")]


# ───────────────────────── los acordes con nombre

def test_the_named_chords_are_the_name_and_how_long_each_lasts():
    a = song([Chord(1.0, "C"), Chord(3.0, "Am"), Chord(7.0, "G")], duration=10.0, start=1.0)
    assert named_chords(a) == (("C", 2.0), ("Am", 4.0), ("G", 3.0))            # el último llega al final del vídeo


def test_a_chord_without_a_name_is_left_out_but_its_time_is_not_given_to_the_one_before():
    a = song([Chord(0.0, "C"), Chord(2.0), Chord(5.0, "G")], duration=8.0, start=0.0)
    assert named_chords(a) == (("C", 2.0), ("G", 3.0))


def test_the_chords_before_the_start_of_the_song_do_not_count():
    a = song([Chord(0.0, "Am"), Chord(9.0, "C"), Chord(10.0, "F"), Chord(11.0, "G"), Chord(12.0, "C")], duration=14.0, start=9.0)
    assert named_chords(a) == (("C", 1.0), ("F", 1.0), ("G", 1.0), ("C", 2.0))
    assert proposal(a).key == Key("C", "ionian")                              # Am suena nueve segundos, pero antes de que empiece la canción


def test_the_chords_are_read_in_time_order_whatever_the_order_of_the_list():
    a = song([Chord(8.0, "G"), Chord(0.0, "C"), Chord(4.0, "F")], duration=12.0, start=0.0)
    assert named_chords(a) == (("C", 4.0), ("F", 4.0), ("G", 4.0))


def test_a_song_without_chords_has_no_named_chords():
    assert named_chords(song([])) == ()


# ───────────────────────── la propuesta de una canción

def test_the_proposal_of_a_song_comes_from_its_named_chords():
    p = proposal(song(c_major()))
    assert p is not None and p.key == Key("C", "ionian")


def test_no_song_no_proposal_and_not_enough_chords_no_proposal():
    assert proposal(None) is None
    assert proposal(song([])) is None
    assert proposal(song([Chord(0.0, "C"), Chord(4.0, "C")])) is None
    assert proposal(song([Chord(0.0, "C"), Chord(4.0)])) is None
    assert proposal(song([Chord(0.0, "C"), Chord(4.0, "N.C."), Chord(8.0, "Acorde 3")])) is None


def test_how_long_each_chord_lasts_matters():
    a = song([Chord(0.0, "Am"), Chord(1.0, "C"), Chord(11.0, "G"), Chord(12.0, "F")], duration=13.0, start=0.0)
    assert proposal(a).key == Key("C", "ionian")                              # Do suena diez de trece segundos
    b = song([Chord(0.0, "Am"), Chord(1.0, "C"), Chord(2.0, "G"), Chord(3.0, "F")], duration=4.0, start=0.0)
    assert proposal(b).key == Key("A", "aeolian")                             # con todos igual de largos, empezar en La menor pesa más


def test_the_proposal_follows_the_names_and_the_times_of_the_chords():
    a = song(c_major())
    assert proposal(a).key == Key("C", "ionian")
    a.chords[0].name, a.chords[1].name, a.chords[2].name, a.chords[3].name = "Am", "Dm", "E", "Am"
    assert proposal(a).key == Key("A", "aeolian")


def test_the_proposal_is_remembered_for_the_same_chords_even_in_another_song(monkeypatch):
    calls = []
    real = song_key.propose
    monkeypatch.setattr(song_key, "propose", lambda chords: calls.append(chords) or real(chords))
    song_key._proposal_for.cache_clear()
    first, second = song(c_major()), song(c_major())
    p1, p2, p3 = proposal(first), proposal(first), proposal(second)
    assert p1 == p2 == p3 and len(calls) == 1
    first.chords[3].name = "Am"
    proposal(first)
    assert len(calls) == 2                                                   # otros acordes, otro cálculo


# ───────────────────────── la tonalidad vigente

def test_the_key_the_person_fixed_always_wins_over_the_proposal():
    a = song(c_major(), key=Key("F♯", "aeolian"))
    assert effective_key(a) == Key("F♯", "aeolian")
    assert proposal(a).key == Key("C", "ionian")                              # la propuesta sigue ahí, para enseñarla


def test_without_a_fixed_key_it_is_the_proposal():
    assert effective_key(song(c_major())) == Key("C", "ionian")


def test_with_near_ties_the_key_is_the_proposed_one_and_not_one_of_the_alternatives():
    a = song([Chord(0.0, "C"), Chord(4.0, "G"), Chord(8.0, "C"), Chord(12.0, "G")])
    assert proposal(a).also_fit                                               # Do y Sol casi empatan…
    assert effective_key(a) == proposal(a).key == Key("C", "ionian")          # …y la vigente es la propuesta, no una de las que también encajan


def test_with_nothing_fixed_and_nothing_to_propose_there_is_no_key():
    assert effective_key(song([])) is None
    assert effective_key(song([Chord(0.0, "C")])) is None
    assert effective_key(None) is None


def test_a_fixed_key_is_used_even_when_there_are_no_chords_at_all():
    assert effective_key(song([], key=Key("D", "dorian"))) == Key("D", "dorian")
