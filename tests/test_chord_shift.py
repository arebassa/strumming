"""Mover un cambio de acorde al pulso anterior/siguiente, solo o en cascada (lógica pura)."""
import numpy as np

from strumming.domain.chords import shift_by_beats
from strumming.domain.models import Chord

BT = np.arange(0.0, 20.0, 0.5)             # pulsos cada 0,5 s


def ch(*times):
    return [Chord(t) for t in times]


def test_between_beats_goes_to_the_nearest_beat_in_that_direction():
    cs = ch(0.0, 2.2, 6.0)
    assert shift_by_beats(cs, 1, -1, False, BT, 20.0)[1] == 2.0          # 2,2 -> 2,0 (el pulso de la izquierda)
    assert shift_by_beats(cs, 1, +1, False, BT, 20.0)[1] == 2.5          # 2,2 -> 2,5


def test_on_a_beat_goes_to_the_neighbour_beat():
    cs = ch(0.0, 2.0, 6.0)
    assert shift_by_beats(cs, 1, -1, False, BT, 20.0)[1] == 1.5
    assert shift_by_beats(cs, 1, +1, False, BT, 20.0)[1] == 2.5


def test_only_that_change_moves_without_cascade():
    out = shift_by_beats(ch(0.0, 2.0, 6.0, 9.0), 1, +1, False, BT, 20.0)
    assert out == [0.0, 2.5, 6.0, 9.0]


def test_cascade_moves_all_later_changes_the_same_amount_keeping_fractions():
    out = shift_by_beats(ch(0.0, 2.2, 6.0, 9.3), 1, -1, True, BT, 20.0)   # 2,2 -> 2,0: -0,2 s = -0,4 pulsos
    assert out[0] == 0.0 and abs(out[1] - 2.0) < 1e-9
    assert abs(out[2] - 5.8) < 1e-9 and abs(out[3] - 9.1) < 1e-9


def test_cannot_cross_the_neighbour_or_leave_the_video():
    assert shift_by_beats(ch(0.0, 2.0, 2.5), 1, +1, False, BT, 20.0) is None   # chocaría con el siguiente
    assert shift_by_beats(ch(0.0, 0.2), 1, -1, True, BT, 20.0) is None        # caería encima del anterior
    assert shift_by_beats(ch(0.0, 0.7), 1, -1, True, BT, 20.0)[1] == 0.5
    assert shift_by_beats(ch(0.0, 19.0, 19.4), 1, +1, True, BT, 19.5) is None  # el último saldría del vídeo
    assert shift_by_beats(ch(0.0, 2.0), 1, +1, False, [], 20.0) is None        # sin cuadrícula
