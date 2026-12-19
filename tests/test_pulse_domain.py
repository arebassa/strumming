"""El objetivo, la asignación de cada rasgueo a un hueco, su veredicto y los resúmenes (lo que enseñan la franja y los huecos del compás)."""
import pytest

from strumming.domain.metronome import Meter, MetronomeLine, Plan, Segment
from strumming.domain.pulse import (LAST_MEAN, LAST_STRIP, Hit, Objective, assign, fmt_ms, gap_table, live_stats, summarize)


def line(bpm=120.0, count_in=True, beats=4, subs=2):
    return MetronomeLine(Meter(beats, subs), [Segment(bpm)], count_in)


def hit(dev, bar=0, in_bar=0, step=0):
    return Hit(t=0.0, slot=bar * 8 + in_bar, dev_ms=dev, in_bar=in_bar, bar=bar, step=step, bpm=120.0)


# ───────────────────────────── el objetivo ─────────────────────────────
def test_the_three_objectives_start_with_their_own_offset_and_margin():
    assert [(o.kind, o.offset_ms, o.margin_ms) for o in map(Objective.preset, ("sobre", "antes", "despues"))] == [
        ("sobre", 0, 15), ("antes", -30, 15), ("despues", 30, 15)]
    assert Objective.preset("antes").label() == "Antes −30 ± 15 ms" and Objective.preset("despues").label() == "Después +30 ± 15 ms"
    assert Objective.preset("sobre").label() == "Sobre 0 ± 15 ms"


def test_offset_goes_from_minus_100_to_100_and_margin_from_1_to_50():
    o = Objective("antes", -250, 0.2)
    assert (o.offset_ms, o.margin_ms) == (-100, 1)
    o = Objective("despues", 250, 99)
    assert (o.offset_ms, o.margin_ms) == (100, 50)
    assert Objective("raro").kind == "sobre"


def test_the_zone_is_offset_plus_or_minus_margin_with_its_edges_inside():
    o = Objective.preset("antes")                                                   # de −45 a −15
    assert o.in_zone(-30) and o.in_zone(-45) and o.in_zone(-15) and not o.in_zone(-14.9) and not o.in_zone(-45.1)


def test_the_verdict_says_in_zone_or_how_far_and_on_which_side():
    o = Objective.preset("antes")
    assert o.verdict(-28) == "en zona"
    assert o.verdict(10) == "fuera de la zona: 25 ms tarde"                          # la zona acaba en −15
    assert o.verdict(-60) == "fuera de la zona: 15 ms pronto"                        # empieza en −45
    assert Objective("sobre", 0, 15).verdict(40) == "fuera de la zona: 25 ms tarde"
    assert Objective("sobre", 0, 15).miss_ms(-16.5) == pytest.approx(-1.5) and Objective("sobre", 0, 15).verdict(-16.5) == "fuera de la zona: 2 ms pronto"
    assert Objective("sobre", 0, 15).verdict(15.2) == "fuera de la zona: 1 ms tarde"                                 # nunca «0 ms» si está fuera


def test_the_objective_round_trips_through_a_dict():
    o = Objective("despues", 42.5, 7)
    assert Objective.from_dict(o.to_dict()) == o and Objective.from_dict(None) == Objective()


def test_milliseconds_are_written_with_a_real_minus_sign_and_only_the_decimals_that_are_needed():
    assert [fmt_ms(v) for v in (-5, 0, 0.02, 12.0, 12.5, -0.97)] == ["−5", "0", "0", "12", "12,5", "−1"]
    assert [fmt_ms(v, whole=True) for v in (-5.4, 38.4, 12.5, -0.3, 0.4, 22.6)] == ["−5", "38", "13", "0", "0", "23"]
    assert fmt_ms(30, sign=True) == "+30" and fmt_ms(-30, sign=True) == "−30" and fmt_ms(0, sign=True) == "0"


# ───────────────────────────── asignar cada rasgueo a un hueco ─────────────────────────────
def test_a_strum_goes_to_the_nearest_slot_whether_or_not_that_slot_sounds_and_its_deviation_is_in_ms():
    l = line(120.0, count_in=False)                                                  # huecos cada 250 ms
    h = assign(l, 1.0 - 0.030, 0.0)                                                  # a los 970 ms: el hueco 4 (1,000 s), 30 ms antes
    assert (h.slot, h.in_bar, h.bar) == (4, 4, 0) and h.dev_ms == pytest.approx(-30.0) and h.bpm == 120.0 and h.step == 0
    h = assign(l, 1.140, 0.0)                                                        # 140 ms después del hueco 4: está más cerca del 5 (1,250) → −110
    assert h.slot == 5 and h.in_bar == 5 and h.dev_ms == pytest.approx(-110.0)
    h = assign(l, 2.0 + 0.04, 0.0)                                                   # el primer pulso del segundo compás, 40 ms tarde
    assert (h.slot, h.in_bar, h.bar) == (8, 0, 1) and h.dev_ms == pytest.approx(40.0)


def test_the_round_trip_latency_is_taken_off_so_a_strum_on_the_pulse_has_deviation_zero():
    l = line(120.0, count_in=False)
    assert assign(l, 1.0 + 0.0123, 0.0123).dev_ms == pytest.approx(0.0, abs=1e-9)
    assert assign(l, 1.0 + 0.0123 - 0.030, 0.0123).dev_ms == pytest.approx(-30.0)
    assert assign(l, 1.0 + 0.0123 - 0.030, 0.0123 + 0.005).dev_ms == pytest.approx(-35.0)       # la corrección la suma


def test_what_is_played_in_the_count_in_does_not_count_and_time_is_counted_from_the_first_pulse():
    l = line(120.0, count_in=True)                                                   # el primer pulso, a los 2 s de la línea
    assert l.lead == pytest.approx(2.0)
    assert assign(l, 0.5, 0.0) is None and assign(l, 1.7, 0.0) is None and assign(l, 1.87, 0.0) is None     # (1,87 s está más cerca del hueco −1 que del 0)
    h = assign(l, 2.0 - 0.03, 0.0)                                                   # 30 ms antes del primer pulso: cuenta, con desvío −30
    assert h.slot == 0 and h.dev_ms == pytest.approx(-30.0) and h.t == pytest.approx(-0.03)
    assert assign(l, 2.5, 0.0).t == pytest.approx(0.5)


def test_the_step_and_the_tempo_come_from_the_plan_at_that_slot():
    plan = Plan(100, 120, 10, 2)
    l = MetronomeLine(Meter(4, 2), plan.segments(), count_in=False)
    per = 8
    h = assign(l, l.slot_time(2 * per + 3) + 0.01, 0.0)                              # en el segundo escalón (110 BPM)
    assert (h.step, h.bpm, h.bar, h.in_bar) == (1, 110.0, 2, 3) and h.dev_ms == pytest.approx(10.0)
    h = assign(l, l.slot_time(5 * per), 0.0)                                         # y pasado el último, a ese tempo
    assert (h.step, h.bpm) == (2, 120.0)


# ───────────────────────────── los resúmenes ─────────────────────────────
def test_the_summary_counts_the_ones_in_zone_and_gives_mean_and_dispersion():
    o = Objective.preset("sobre")
    s = summarize([hit(-10), hit(0), hit(10), hit(30)], o)
    assert (s.count, s.in_zone, s.percent) == (4, 3, 75.0) and s.mean_ms == pytest.approx(7.5) and s.std_ms == pytest.approx(14.790, abs=1e-3)
    e = summarize([], o)
    assert (e.count, e.in_zone, e.mean_ms, e.std_ms, e.percent) == (0, 0, None, None, None)


def test_the_live_stats_use_the_last_16_for_the_count_and_the_dispersion_and_the_last_8_for_the_mean():
    o = Objective.preset("sobre")
    hits = [hit(100.0)] * 4 + [hit(0.0)] * 12 + [hit(20.0)] * 4                      # 20 rasgueos: los 4 primeros ya no cuentan
    s = live_stats(hits, o)
    assert s.n16 == LAST_STRIP == 16 and s.in_zone16 == 12 and len(s.strip) == 16 and s.last is hits[-1]
    assert s.mean8 == pytest.approx((4 * 20 + 4 * 0) / LAST_MEAN) and s.std16 == pytest.approx(8.66, abs=0.01)
    few = live_stats([hit(5.0), hit(-5.0)], o)
    assert (few.n16, few.in_zone16, few.mean8) == (2, 2, 0.0)
    none = live_stats([], o)
    assert none.last is None and none.strip == () and none.mean8 is None


# ───────────────────────────── los huecos del compás ─────────────────────────────
def test_the_gap_table_has_a_row_per_bar_a_cell_per_slot_and_none_where_nothing_was_played():
    hits = [hit(-10, bar=0, in_bar=0), hit(-20, bar=0, in_bar=0), hit(5, bar=0, in_bar=2), hit(30, bar=1, in_bar=0), hit(12, bar=1, in_bar=3)]
    t = gap_table(hits, per_bar=8, current_bar=1)
    assert [b for b, _ in t.rows] == [0, 1]
    assert t.rows[0][1][0] == pytest.approx(-15.0) and t.rows[0][1][2] == 5 and t.rows[0][1][1] is None            # dos en el mismo hueco: la media
    assert t.rows[1][1][0] == 30 and t.rows[1][1][3] == 12
    assert t.means[0] == pytest.approx(7.5) and t.means[2] == 5 and t.means[3] == 12 and t.means[1] is None and t.means[7] is None


def test_the_gap_table_keeps_the_last_eight_bars_and_shows_the_current_one_even_if_empty():
    hits = [hit(1.0 * b, bar=b, in_bar=0) for b in range(12)]
    t = gap_table(hits, per_bar=4, current_bar=13)                                   # el compás 13 aún no tiene nada
    assert [b for b, _ in t.rows] == list(range(6, 14)) and t.rows[-1][1] == (None, None, None, None)
    assert t.means[0] == pytest.approx(sum(range(6, 12)) / 6) and t.means[1] is None
    assert [b for b, _ in gap_table([], per_bar=4, current_bar=2).rows] == [0, 1, 2]
