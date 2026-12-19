"""Lo que suena al revisar una toma: la guitarra grabada y el clic regenerado, alineados como los oyó quien tocaba."""
import numpy as np
import pytest

from fakes_pulse import SR, FakeReader
from strumming.application.take_player import TakePlayer
from strumming.domain.click import ClickSettings
from strumming.domain.metronome import ClickVoices, Meter, MetronomeLine, Segment, render_click
from strumming.domain.take import Span, Take
from strumming.domain.pulse import Objective
from datetime import datetime


def make_take(bpm=120.0, count_in=True, latency_ms=12.0, correction_ms=0.0, duration=8.0, click=True):
    n = round(duration * bpm / 60.0 / 4)                                     # compases enteros que caben (4/4, corcheas)
    spans = [Span(None, bpm, 0.0, duration, duration * bpm / 240.0)]
    return Take(when=datetime(2026, 12, 20, 10, 31), duration=duration, sr=SR, card="x", channel=0, latency_ms=latency_ms, correction_ms=correction_ms,
                meter=Meter(4, 2), count_in=count_in, spans=spans, plan=None, objective=Objective(), click=ClickSettings.default(4, 2) if click else None, hits=[])


def guitar_with_hits_on_slots(take, slots, length_s=None, amp=0.5):
    """La guitarra grabada: un impulso por hueco, a las muestras en que la guitarra de alguien justo en el pulso llegaría a la entrada."""
    line = take.line()
    n = int(((length_s if length_s is not None else take.duration + line.lead) + 1.0) * SR)
    y = np.zeros(n, np.float32)
    for k in slots:
        y[int(round((line.slot_time(k) + take.round_trip) * SR))] = amp
    return y


def play_all(p, block=480):
    p.playing = True
    out = []
    while p.playing:
        out.append(p.render(block))
    return np.concatenate(out)


def first_nonzero(x, start=0, thr=1e-4):
    idx = np.flatnonzero(np.abs(x[start:]) > thr)
    return int(idx[0]) + start if len(idx) else None


def test_a_player_that_is_not_playing_gives_silence_and_does_not_move():
    t = make_take()
    p = TakePlayer(t, FakeReader(guitar_with_hits_on_slots(t, [0, 2])))
    assert not p.render(480).any() and p.pos == 0 and not p.playing


def test_it_plays_up_to_the_end_of_the_take_and_stops_by_itself():
    t = make_take(duration=3.0)
    p = TakePlayer(t, FakeReader(guitar_with_hits_on_slots(t, [])))
    out = play_all(p)
    assert len(out) >= p.end and not p.playing and p.finished and p.pos == p.end == int(round((3.0 + t.line().lead) * SR))
    assert out.shape[1] == 2 and out.dtype == np.float32 and not p.render(480).any()
    assert p.seconds == pytest.approx(3.0)                                    # «segundo de la toma»: 0 es el primer pulso, sin la cuenta atrás


def test_the_guitar_and_the_click_land_together_for_someone_who_played_exactly_on_the_pulse():
    t = make_take(bpm=100.0, latency_ms=12.0, correction_ms=3.0)
    slots = [0, 2, 4, 6, 8]
    g = TakePlayer(t, FakeReader(guitar_with_hits_on_slots(t, slots)))
    g.click = False
    guitar_only = play_all(g)[:, 0]
    c = TakePlayer(t, FakeReader(np.zeros(10, np.float32)))
    c.guitar = False
    click_only = play_all(c)[:, 0]
    line = t.line()
    for k in slots:
        at = int(round(line.slot_time(k) * SR))
        gi = at + first_nonzero(guitar_only[at - 20: at + 20], 0, 0.1) - 20
        ci = at + first_nonzero(click_only[at - 20: at + 20], 0, 1e-3) - 20
        assert abs(gi - at) <= 1 and abs(ci - at) <= 6, (k, gi, ci, at)


def test_a_strum_played_before_the_pulse_is_heard_before_the_click():
    t = make_take(bpm=100.0)
    line = t.line()
    y = np.zeros(int((t.duration + line.lead + 1) * SR), np.float32)
    y[int(round((line.slot_time(4) + t.round_trip - 0.030) * SR))] = 0.5                  # 30 ms antes del pulso
    p = TakePlayer(t, FakeReader(y)); p.click = False
    out = play_all(p)[:, 0]
    gi = first_nonzero(out, 0, 0.1)
    assert (line.slot_time(4) * SR - gi) / SR * 1000 == pytest.approx(30.0, abs=0.1)


def test_a_negative_total_latency_still_aligns_and_does_not_read_before_the_start():
    t = make_take(bpm=100.0, latency_ms=12.0, correction_ms=-50.0)                       # −38 ms en total: la guitarra se oye 38 ms después de la que se grabó
    assert t.round_trip == pytest.approx(-0.038)
    line = t.line()
    y = np.zeros(int((t.duration + line.lead + 1) * SR), np.float32)
    y[0] = 0.5                                                                            # la primera muestra grabada…
    y[int(round((line.slot_time(2) + t.round_trip) * SR))] = 0.5                          # …y la de alguien justo en el pulso del hueco 2
    p = TakePlayer(t, FakeReader(y)); p.click = False
    out = play_all(p, block=480)[:, 0]
    hits = np.flatnonzero(np.abs(out) > 0.1)
    assert list(hits) == [int(round(0.038 * SR)), int(round(line.slot_time(2) * SR))]      # la primera sale a los 38 ms (nada se lee antes del principio)


def test_the_guitar_and_click_boxes_decide_what_is_heard():
    t = make_take()
    g = guitar_with_hits_on_slots(t, [2, 4])
    both = play_all(_player(t, g, True, True))
    only_g = play_all(_player(t, g, True, False))
    only_c = play_all(_player(t, g, False, True))
    none = play_all(_player(t, g, False, False))
    assert not none.any() and only_g.any() and only_c.any()
    n = min(len(both), len(only_g), len(only_c))
    assert np.allclose(both[:n], np.clip(only_g[:n] + only_c[:n], -1, 1), atol=1e-6)                  # el clic va encima, sin tocar la guitarra
    assert np.max(np.abs(only_g)) == pytest.approx(0.5, abs=1e-6)                                      # la guitarra suena tal como se grabó


def _player(t, y, guitar, click):
    p = TakePlayer(t, FakeReader(y))
    p.guitar, p.click = guitar, click
    return p


def test_seeking_puts_the_player_at_that_second_of_the_take_inside_its_limits():
    t = make_take(bpm=120.0, count_in=True, duration=8.0)
    p = TakePlayer(t, FakeReader(guitar_with_hits_on_slots(t, [])))
    lead = t.line().lead
    assert lead == pytest.approx(2.0)                                                    # 8 huecos de 0,25 s
    p.seek(5.0)
    assert p.pos == int(round((5.0 + lead) * SR)) and p.seconds == pytest.approx(5.0)
    p.seek(-100.0); assert p.pos == 0 and p.seconds == pytest.approx(-lead)
    p.seek(1e6); assert p.pos == p.end and p.finished
    p.seek(2.0); p.playing = True
    first = p.render(480)
    assert p.pos == int(round((2.0 + lead) * SR)) + 480 and first.shape == (480, 2)


def test_playing_from_the_middle_gives_the_same_sound_as_that_part_of_playing_from_the_start():
    t = make_take(bpm=100.0, duration=6.0)
    y = guitar_with_hits_on_slots(t, range(0, 20, 2))
    whole = play_all(_player(t, y, True, True))
    p = _player(t, y, True, True)
    p.seek(2.0)
    part = play_all(p, block=1000)
    start = int(round((2.0 + t.line().lead) * SR))
    n = min(len(part), len(whole) - start)
    assert np.array_equal(part[:n], whole[start: start + n])


def test_the_size_of_the_blocks_the_sound_card_asks_for_does_not_change_the_sound():
    t = make_take(bpm=90.0, duration=5.0)
    y = guitar_with_hits_on_slots(t, range(0, 12, 3))
    a, b = play_all(_player(t, y, True, True), 441), play_all(_player(t, y, True, True), 4096)
    n = min(len(a), len(b))
    assert np.array_equal(a[:n], b[:n])


def test_a_take_without_audio_can_only_be_heard_as_a_click_and_the_player_says_so():
    t = make_take(duration=3.0)
    p = TakePlayer(t, None)
    assert p.reader is None and p.sr == SR
    out = play_all(p)
    assert out.any()                                                                      # el clic suena; la guitarra no está
    ref = render_click(t.line(), p.settings, ClickVoices(SR), 0, 480)
    assert np.allclose(out[:480, 0], np.clip(ref, -1, 1), atol=1e-6)


def test_a_take_saved_without_click_settings_is_regenerated_with_the_default_ones():
    t = make_take(click=False)
    p = TakePlayer(t, FakeReader(np.zeros(10, np.float32)))
    assert p.settings == ClickSettings.default(4, 2)
