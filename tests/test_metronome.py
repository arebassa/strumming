"""La línea temporal del metrónomo del modo «Pulso»: dónde cae cada hueco, los cambios de tempo y el audio del clic."""
from fractions import Fraction

import numpy as np
import pytest

from strumming.domain.click import SILENCE, Cell, ClickSettings, synth
from strumming.domain.metronome import (ClickVoices, MetronomeLine, Meter, Plan, Segment, clamp_bpm, render_click)

SR = 48000


def fixed(bpm=120.0, beats=4, subs=2, count_in=False) -> MetronomeLine:
    return MetronomeLine(Meter(beats, subs), [Segment(bpm)], count_in)


# ───────────────────────────── el compás y el plan ─────────────────────────────
def test_the_meter_is_kept_inside_the_ranges_of_the_grid_panel():
    assert (Meter(0, 9).beats, Meter(0, 9).subs) == (1, 4) and (Meter(30, 0).beats, Meter(30, 0).subs) == (12, 1)
    assert Meter(3, 2).per_bar == 6
    assert clamp_bpm(10) == 30.0 and clamp_bpm(1000) == 300.0 and clamp_bpm(97.26) == 97.3


def test_a_plan_from_60_to_100_by_5_has_nine_steps_and_says_how_long_it_lasts():
    p = Plan(60, 100, 5, 8)
    assert p.steps() == [60, 65, 70, 75, 80, 85, 90, 95, 100]
    assert p.describe(4) == "9 escalones: 60 → 100 BPM · 3,7 min en 4/4"
    assert [s.step for s in p.segments()] == list(range(9)) and [s.bars for s in p.segments()] == [8] * 8 + [None]   # el último dura hasta que se pare
    assert Plan(80, 80, 5, 4).describe(3) == "1 escalón: 80 → 80 BPM · 3 s en 3/4".replace("3 s", "9 s")           # 4 compases de 3 pulsos a 80: 9 s


def test_a_plan_that_goes_down_goes_down_and_ends_on_the_last_value_when_the_jump_does_not_fit():
    assert Plan(100, 60, 5, 8).steps() == [100, 95, 90, 85, 80, 75, 70, 65, 60]
    assert Plan(60, 100, 7, 8).steps() == [60, 67, 74, 81, 88, 95, 100]
    assert Plan(100, 60, 7, 8).steps()[-1] == 60 and Plan(100, 60, 7, 8).steps()[0] == 100


def test_the_plan_is_kept_inside_its_ranges_and_survives_a_round_trip():
    p = Plan(10, 999, 0, 500)
    assert (p.start, p.end, p.step, p.bars) == (30, 300, 1, 99)
    assert Plan.from_dict(Plan(70, 90, 4, 6).to_dict()) == Plan(70, 90, 4, 6)
    assert Plan.from_dict({"start": "x"}) == Plan() and Plan.from_dict(None) == Plan()


# ───────────────────────────── los huecos en el tiempo ─────────────────────────────
@pytest.mark.parametrize("bpm,subs", [(120.0, 2), (97.3, 3), (45.5, 4), (300.0, 1)])
def test_a_slot_falls_where_the_tempo_says_with_less_than_one_sample_of_error_after_ten_minutes(bpm, subs):
    line = fixed(bpm, 4, subs)
    exact = lambda k: Fraction(600, int(round(bpm * 10)) * subs) * k             # un hueco dura 60 / (bpm · subs) s
    last = int(Fraction(600) / exact(1))
    for k in (0, 1, 7, 100, last // 2, last):
        assert abs(Fraction(line.slot_time(k)) - exact(k)) * SR < 1, k
    assert line.slot_time(last) <= 600.0 + 1e-9


def test_the_count_in_is_one_bar_before_the_first_pulse_with_negative_slot_numbers():
    line = fixed(120.0, 4, 2, count_in=True)
    assert line.first_slot == -8 and line.lead == pytest.approx(2.0)             # 4 pulsos a 120 BPM
    assert line.slot_time(-8) == 0.0 and line.slot_time(0) == pytest.approx(2.0) and line.slot_time(-1) == pytest.approx(1.75)
    assert [k for k, _ in line.slots_between(0.0, 2.0)] == list(range(-8, 0))
    assert fixed().first_slot == 0 and fixed().lead == 0.0


def test_slot_at_is_the_inverse_of_slot_time_and_the_nearest_slot_is_the_closest_in_time():
    line = MetronomeLine(Meter(4, 2), [Segment(120.0, 2, 0), Segment(60.0, None, 1)], count_in=True)
    for k in (-8, -3, 0, 5, 15, 16, 17, 40):
        assert line.slot_at(line.slot_time(k)) == pytest.approx(k)
    t16 = line.slot_time(16)                                                      # el primer hueco del segundo tramo
    assert line.nearest_slot(t16 - 0.01) == 16 and line.nearest_slot(t16 + 0.01) == 16
    # entre el hueco 15 (a 0,25 s del 16) y el 16, con el segundo tramo a la mitad de tempo, manda el tiempo y no el número
    assert line.nearest_slot(t16 - 0.14) == 15 and line.nearest_slot(t16 - 0.10) == 16
    assert line.nearest_slot(0.0 - 5) == -8                                       # nunca un hueco que no existe


def test_the_tempo_changes_exactly_on_the_bar_line_with_no_gap_and_no_jump():
    line = MetronomeLine(Meter(4, 2), Plan(60, 100, 5, 8).segments())
    assert line.slot_time(64) == pytest.approx(32.0)                              # 8 compases de 4 pulsos a 60 BPM = 32 s
    assert line.slot_time(63) == pytest.approx(31.5) and line.slot_time(65) == pytest.approx(32.0 + 60 / 65 / 2)
    assert (line.step_at(63), line.step_at(64)) == (0, 1) and (line.bpm_at(63), line.bpm_at(64)) == (60.0, 65.0)
    assert line.bar_in_segment(64) == 1 and line.bar_in_segment(71) == 1 and line.bar_in_segment(72) == 2
    steps = [line.slot_time(k + 1) - line.slot_time(k) for k in range(0, 600)]
    assert min(steps) > 0 and max(steps) <= 0.5 + 1e-12                            # sin saltos hacia atrás ni huecos de más
    assert line.slot_time(64 * 9) == pytest.approx(sum(8 * 4 * 60 / b for b in range(60, 105, 5)))        # nueve escalones, el último a 100 BPM


def test_the_last_segment_goes_on_at_its_tempo_until_the_end_of_time():
    line = MetronomeLine(Meter(4, 1), [Segment(120.0, 1, 0), Segment(60.0, None, 1)])
    assert line.slot_time(4) == pytest.approx(2.0) and line.slot_time(4 + 100) == pytest.approx(2.0 + 100.0)
    with pytest.raises(ValueError):
        MetronomeLine(Meter(), [Segment(100.0, None), Segment(90.0, None)])


def test_the_bar_line_after_an_instant_is_the_next_one_of_the_take_never_one_of_the_count_in():
    line = fixed(120.0, 4, 2, count_in=True)
    assert line.bar_line_after(0.5) == 0                                          # en la cuenta atrás: el primer compás de la toma
    assert line.bar_line_after(2.0) == 0 and line.bar_line_after(2.01) == 8 and line.bar_line_after(3.9) == 8 and line.bar_line_after(4.01) == 16


def test_with_future_keeps_what_already_sounded_and_replaces_what_comes_after():
    plan = Plan(60, 100, 5, 8)
    line = MetronomeLine(Meter(4, 2), plan.segments())
    new = line.with_future(24, plan.segments(from_step=2))                        # a mitad del primer escalón saltamos al tercero
    assert [new.slot_time(k) for k in range(25)] == [line.slot_time(k) for k in range(25)]
    assert new.bpm_at(23) == 60.0 and new.bpm_at(24) == 70.0 and (new.step_at(23), new.step_at(24)) == (0, 2)
    assert new.segments[0].bars == 3                                               # el escalón se cortó en el compás 3
    again = new.with_future(40, plan.segments())                                   # y reiniciar vuelve al primero
    assert again.bpm_at(39) == 70.0 and again.bpm_at(40) == 60.0 and again.step_at(40) == 0
    for bad in (0, 3, -8):
        with pytest.raises(ValueError):
            line.with_future(bad, plan.segments())


def test_the_spans_of_a_take_say_how_many_bars_each_tempo_lasted():
    line = MetronomeLine(Meter(4, 1), Plan(60, 70, 5, 2).segments(), count_in=True)   # 2 compases de 4 s a 60, 2 de 3,69 s a 65, y 70 sin fin
    spans = line.spans(20.0)
    assert [s["step"] for s in spans] == [0, 1, 2] and [s["bpm"] for s in spans] == [60.0, 65.0, 70.0]
    assert spans[0]["start"] == 0.0 and spans[0]["end"] == pytest.approx(8.0) and spans[0]["bars"] == pytest.approx(2.0)
    assert spans[1]["start"] == pytest.approx(8.0) and spans[1]["bars"] == pytest.approx(2.0)
    assert spans[2]["end"] == pytest.approx(20.0) and spans[2]["bars"] == pytest.approx((20.0 - spans[2]["start"]) / (4 * 60 / 70))
    assert [s["step"] for s in line.spans(5.0)] == [0]                                 # la toma acabó dentro del primer escalón


# ───────────────────────────── el audio del clic ─────────────────────────────
def test_the_sounds_are_made_at_the_sample_rate_of_the_card_without_resampling():
    assert len(synth("clic", 48000)) == int(0.03 * 48000) and len(synth("clic")) == int(0.03 * 44100)
    assert len(synth("cencerro", 96000)) == int(0.22 * 96000) and len(synth(SILENCE, 48000)) == 0
    assert ClickVoices(48000).max_len == len(synth("cencerro", 48000))


def test_a_click_starts_on_the_sample_of_its_slot_and_the_silent_slots_do_not_sound():
    line, voices = fixed(120.0, 4, 2), ClickVoices(SR)
    audio = render_click(line, ClickSettings.default(4, 2), voices, 0, SR * 2)       # compás entero: clic en los pulsos, silencio en las «y»
    wave = voices.wave("clic") * 0.8                                                  # el volumen de un pulso de fábrica es el 80 %
    for k, start in ((0, 0), (2, SR // 2), (4, SR), (6, SR * 3 // 2)):
        assert round(line.slot_time(k) * SR) == start
        assert np.allclose(audio[start:start + len(wave)], wave), k
    gap = audio[SR // 4: SR // 4 + SR // 8]                                              # donde caería una «y»
    assert not np.any(gap)


def test_the_volume_and_the_sound_of_each_slot_are_the_ones_of_its_cell():
    s = ClickSettings.default(4, 2)
    s.cells[0] = Cell("madera", 100); s.cells[2] = Cell("clic", 50); s.cells[1] = Cell("pitido", 0)
    line, voices = fixed(120.0, 4, 2), ClickVoices(SR)
    audio = render_click(line, s, voices, 0, SR)
    wood = voices.wave("madera")
    assert np.allclose(audio[:len(wood)], wood) and np.allclose(audio[SR // 2: SR // 2 + 20], voices.wave("clic")[:20] * 0.5)
    assert not np.any(audio[SR // 4: SR // 4 + 100])                                     # volumen 0: no suena


def test_the_audio_is_the_same_whatever_way_it_is_cut_into_blocks():
    line = MetronomeLine(Meter(4, 2), Plan(60, 100, 5, 1).segments(), count_in=True)
    s = ClickSettings.default(4, 2)
    for i in range(0, 8, 2):
        s.cells[i] = Cell("cencerro", 70)                                                 # sonidos largos que cruzan varios bloques
    voices, total = ClickVoices(SR), SR * 12
    whole = render_click(line, s, voices, 0, total)
    for block in (64, 480, 1000, 4096):
        pieces = np.concatenate([render_click(line, s, voices, a, min(block, total - a)) for a in range(0, total, block)])
        assert np.array_equal(pieces, whole), block
    assert np.any(whole[SR * 9:])                                                          # y sigue sonando tras el cambio de tempo


def test_the_count_in_sounds_before_the_first_pulse_and_an_empty_range_gives_nothing():
    line, voices = fixed(120.0, 4, 2, count_in=True), ClickVoices(SR)
    assert np.any(render_click(line, ClickSettings.default(4, 2), voices, 0, SR))
    assert len(render_click(line, ClickSettings.default(4, 2), voices, 0, 0)) == 0
    quiet = fixed(120.0, 4, 2)
    assert not np.any(render_click(quiet, ClickSettings.default(4, 2), voices, -SR, SR))   # antes de empezar la línea no suena nada
