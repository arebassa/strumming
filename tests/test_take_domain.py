"""La toma del modo «Pulso»: nombre, descarte, mediana, y el archivo de análisis (guardar, abrir, versiones)."""
import json
from datetime import datetime

import pytest

from strumming.domain.click import ClickSettings
from strumming.domain.metronome import Meter, Plan, Segment
from strumming.domain.pulse import Hit, Objective
from strumming.domain.take import MIN_TAKE_S, TAKE_VERSION, Span, Take, discard_reason, fmt_clock, medians, take_name

WHEN = datetime(2026, 12, 20, 10, 31, 7)


def hit(t, slot, dev, step=0, bpm=60.0, per=8):
    return Hit(t=t, slot=slot, dev_ms=dev, in_bar=slot % per, bar=slot // per, step=step, bpm=bpm)


def plan_take(**kw):
    """Una toma con un plan de tres escalones (60, 65 y 70 BPM, dos compases cada uno), parada a mitad del tercero."""
    spans = [Span(0, 60.0, 0.0, 8.0, 2.0), Span(1, 65.0, 8.0, 15.385, 2.0), Span(2, 70.0, 15.385, 20.0, 1.346)]
    hits = [hit(0.01, 0, -12.0), hit(0.5, 1, 4.5, bpm=60.0), hit(8.02, 16, 30.0, step=1, bpm=65.0), hit(16.0, 33, -3.0, step=2, bpm=70.0)]
    d = dict(when=WHEN, duration=20.0, sr=48000, card="Scarlett 2i2", channel=1, latency_ms=12.0, correction_ms=-2.5, meter=Meter(4, 2),
             count_in=True, spans=spans, plan=Plan(60, 70, 5, 2), objective=Objective("antes", -30, 15), click=ClickSettings.default(4, 2),
             hits=hits, audio="Toma 2026-12-20 10.31.flac", note="")
    d.update(kw)
    return Take(**d)


def test_the_name_is_the_word_take_and_the_date_down_to_the_minute():
    assert take_name(WHEN) == "Toma 2026-12-20 10.31"
    assert take_name(datetime(2027, 1, 5, 9, 4, 59)) == "Toma 2027-01-05 09.04"


def test_durations_are_written_as_minutes_and_seconds_and_hours_when_needed():
    assert [fmt_clock(x) for x in (0, 9.4, 9.6, 59.6, 312.2, 3599, 3600, 3725)] == ["0:00", "0:09", "0:10", "1:00", "5:12", "59:59", "1:00:00", "1:02:05"]


def test_a_take_shorter_than_ten_seconds_or_without_strums_is_not_worth_saving_and_says_so():
    assert MIN_TAKE_S == 10.0
    assert discard_reason(9.9, 30) == "La toma dura menos de 10 s: no se ha guardado."
    assert discard_reason(10.0, 0) == "La toma no tiene ningún rasgueo: no se ha guardado."
    assert discard_reason(3.0, 0).startswith("La toma dura menos")                           # la primera razón manda
    assert discard_reason(10.0, 1) == "" and discard_reason(600.0, 500) == ""


def test_the_median_of_each_four_seconds_ignores_the_odd_strum_and_skips_empty_stretches():
    hits = [hit(0.5, 0, -10), hit(1.0, 1, -12), hit(3.9, 2, 90.0),                       # 0–4 s: mediana −10 (el 90 no la mueve)
            hit(9.0, 3, 5.0), hit(10.0, 4, 7.0)]                                          # 8–12 s: mediana 6; el tramo de 4 a 8 s está vacío
    m = medians(hits)
    assert [(c, round(v, 2), n) for c, v, n in m] == [(2.0, -10.0, 3), (10.0, 6.0, 2)]
    assert medians([]) == [] and medians(hits, window=2.0)[0][0] == 1.0
    assert medians([hit(-0.03, 0, -30.0)]) == [(2.0, -30.0, 1)]                           # un rasgueo justo antes del primer pulso cuenta en el primer tramo


def test_the_analysis_survives_a_round_trip_through_json():
    t = plan_take()
    back = Take.from_dict(json.loads(json.dumps(t.to_dict())))
    assert back is not None
    assert (back.when, back.duration, back.sr, back.card, back.channel) == (WHEN, 20.0, 48000, "Scarlett 2i2", 1)
    assert (back.latency_ms, back.correction_ms, back.round_trip) == (12.0, -2.5, pytest.approx(0.0095))
    assert (back.meter, back.count_in, back.plan, back.objective, back.audio) == (Meter(4, 2), True, Plan(60, 70, 5, 2), Objective("antes", -30, 15), "Toma 2026-12-20 10.31.flac")
    assert back.click == ClickSettings.default(4, 2)
    assert back.spans == t.spans
    assert [(h.t, h.slot, h.dev_ms) for h in back.hits] == [(0.01, 0, -12.0), (0.5, 1, 4.5), (8.02, 16, 30.0), (16.0, 33, -3.0)]
    assert [(h.in_bar, h.bar, h.step, h.bpm) for h in back.hits] == [(0, 0, 0, 60.0), (1, 0, 0, 60.0), (0, 2, 1, 65.0), (1, 4, 2, 70.0)]


def test_the_file_keeps_the_segments_of_every_step_with_their_tempo_and_bars():
    d = plan_take().to_dict()
    assert d["version"] == TAKE_VERSION == 1 and d["date"] == "2026-12-20T10:31:07"
    assert [(s["step"], s["bpm"], s["bars"]) for s in d["segments"]] == [(0, 60.0, 2.0), (1, 65.0, 2.0), (2, 70.0, 1.346)]
    assert d["segments"][1]["start"] == 8.0 and d["segments"][2]["end"] == 20.0
    assert d["summary"] == {"strums": 4, "in_zone": 0, "mean_ms": 4.88, "std_ms": 15.64}               # desvíos −12, 4,5, 30 y −3 con la zona de −45 a −15
    assert d["plan"] == {"start": 60, "end": 70, "step": 5, "bars": 2} and d["objective"] == {"kind": "antes", "offset_ms": -30, "margin_ms": 15}
    assert d["hits"][0] == [0.01, 0, -12.0] and d["meter"] == {"beats": 4, "subs": 2} and d["sample_rate"] == 48000


def test_the_line_of_a_take_is_rebuilt_as_it_sounded():
    t = plan_take()
    line = t.line()
    assert [(s.bpm, s.bars, s.step) for s in line.segments] == [(60.0, 2, 0), (65.0, 2, 1), (70.0, None, 2)]
    assert line.count_in and line.meter == Meter(4, 2)
    got = line.spans(t.duration)
    assert [(g["step"], g["bpm"]) for g in got] == [(0, 60.0), (1, 65.0), (2, 70.0)] and got[2]["bars"] == pytest.approx(1.346, abs=0.01)
    assert got[1]["start"] == pytest.approx(8.0, abs=0.01) and got[2]["start"] == pytest.approx(15.385, abs=0.01)
    fixed = plan_take(spans=[Span(None, 80.0, 0.0, 30.0, 10.0)], plan=None)
    assert [(s.bpm, s.bars, s.step) for s in fixed.line().segments] == [(80.0, None, None)]
    assert fixed.tempo_text() == "80 BPM" and t.tempo_text() == "60 → 70 BPM"


def test_a_fixed_tempo_take_round_trips_with_no_plan_and_no_audio():
    t = plan_take(spans=[Span(None, 80.0, 0.0, 30.0, 10.0)], plan=None, audio="", hits=[hit(1.0, 2, 8.0, bpm=80.0)], click=None, note="La tarjeta se desconectó.")
    back = Take.from_dict(json.loads(json.dumps(t.to_dict())))
    assert back.plan is None and back.audio == "" and back.click is None and back.note == "La tarjeta se desconectó."
    assert back.spans == [Span(None, 80.0, 0.0, 30.0, 10.0)] and back.hits[0].step == 0 and back.hits[0].bpm == 80.0


def test_what_is_extra_in_the_file_is_ignored_and_what_is_missing_gets_a_default():
    d = plan_take().to_dict()
    d["something_new"] = {"a": 1}
    d["objective"]["colour"] = "red"
    d["segments"][0]["notes"] = "x"
    back = Take.from_dict(d)
    assert back is not None and back.objective == Objective("antes", -30, 15) and len(back.spans) == 3
    for key in ("card", "channel", "latency_ms", "correction_ms", "audio", "click", "plan", "note", "summary", "objective"):
        d2 = plan_take().to_dict(); del d2[key]
        assert Take.from_dict(d2) is not None, key
    d3 = plan_take().to_dict(); del d3["objective"]
    assert Take.from_dict(d3).objective == Objective("sobre", 0, 15)


def test_a_file_from_a_future_version_or_a_broken_one_is_ignored_without_error():
    d = plan_take().to_dict()
    for bad in ({**d, "version": TAKE_VERSION + 1}, {**d, "version": 99}, {**d, "version": 0}, {**d, "version": "1"}, {**d, "version": True},
                {k: v for k, v in d.items() if k != "version"}, {**d, "date": "ayer"}, {**d, "duration": "mucho"}, {**d, "sample_rate": 0},
                {**d, "meter": None}, {k: v for k, v in d.items() if k != "meter"}, [], "toma", None, 3):
        assert Take.from_dict(bad) is None, bad


def test_hits_that_cannot_be_read_are_skipped_and_the_rest_are_kept():
    d = plan_take().to_dict()
    d["hits"] = [[0.5, 1, 4.0], [1.0], "x", None, [2.0, "a", 1.0], [3.0, 5, -7.5, 99]]
    back = Take.from_dict(d)
    assert [(h.t, h.slot, h.dev_ms) for h in back.hits] == [(0.5, 1, 4.0), (3.0, 5, -7.5)]
    d["hits"] = None; d["segments"] = [{"bpm": "x"}, 4]
    odd = Take.from_dict(d)
    assert odd is not None and odd.hits == [] and odd.spans == [] and [s.bpm for s in odd.line().segments] == [80.0]


# ───────────────────────────── revisar una toma (fase 6) ─────────────────────────────
from strumming.domain.take import GapColumns, StepRow, hits_between, selection_text, slot_columns, step_rows, when_text  # noqa: E402


def test_the_date_of_a_take_is_said_the_way_people_say_it():
    now = datetime(2026, 12, 20, 18, 50)
    assert when_text(datetime(2026, 12, 20, 18, 47), now) == "Hoy 18:47"
    assert when_text(datetime(2026, 12, 19, 21, 2), now) == "Ayer 21:02"
    assert when_text(datetime(2026, 12, 18, 9, 5), now) == "18 dic 09:05"
    assert when_text(datetime(2026, 1, 3, 9, 5), now) == "3 ene 09:05"
    assert when_text(datetime(2025, 12, 31, 23, 59), now) == "31 dic 2025 23:59"
    assert when_text(datetime(2026, 12, 21, 8, 0), now) == "21 dic 08:00"                      # una toma «del futuro» (reloj cambiado) no rompe nada


def test_hits_between_keeps_the_ones_inside_the_selection_and_everything_without_one():
    hits = [hit(1.0, 2, 0.0), hit(5.0, 10, 0.0), hit(9.0, 18, 0.0)]
    assert [h.t for h in hits_between(hits, 4.0, 9.0)] == [5.0, 9.0] and len(hits_between(hits, None, None)) == 3 and hits_between(hits, 6.0, 7.0) == []


def varied_take():
    """Tres escalones (60, 65, 70 BPM, compases de 8 huecos, objetivo antes −30 ± 15) con rasgueos en cada uno."""
    line_hits = []
    t = take_with_spans()
    line = t.line()
    per = t.meter.per_bar
    for slot, dev in [(2, -30.0), (4, -20.0), (6, 10.0),                                   # escalón 0 (60 BPM, huecos de 0,5 s): 2 de 3 en zona
                      (18, -40.0), (20, -44.0),                                            # escalón 1 (huecos de 0,4615 s): 2 de 2
                      (34, 20.0), (36, 30.0), (38, -50.0), (40, 0.0)]:                     # escalón 2 (huecos de 0,4286 s): 0 de 4
        line_hits.append(Hit(t=line.slot_time(slot) - line.lead + dev / 1000, slot=slot, dev_ms=dev, in_bar=slot % per, bar=slot // per, step=0, bpm=60.0))
    t.hits = line_hits
    return t


def take_with_spans():
    return plan_take(hits=[], count_in=False, spans=[Span(0, 60.0, 0.0, 8.0, 2.0), Span(1, 65.0, 8.0, 15.385, 2.0), Span(2, 70.0, 15.385, 24.0, 2.51)])


def test_the_table_by_step_counts_what_happened_while_each_tempo_sounded():
    t = varied_take()
    rows = step_rows(t)
    assert [(r.step, r.bpm, r.bars, r.strums, r.in_zone) for r in rows] == [(0, 60.0, 2.0, 3, 2), (1, 65.0, 2.0, 2, 2), (2, 70.0, 2.51, 4, 0)]
    assert [round(r.percent) for r in rows] == [67, 100, 0] and rows[0].mean_ms == pytest.approx(-13.33, abs=0.01) and rows[2].mean_ms == pytest.approx(0.0)
    assert not any(r.selected for r in rows)
    assert [r.selected for r in step_rows(t, (9.0, 16.0))] == [False, True, True]            # un tramo que cruza el segundo y el tercero
    assert [r.selected for r in step_rows(t, (0.0, 3.0))] == [True, False, False]
    assert step_rows(plan_take(spans=[], hits=[])) == []


def test_a_fixed_tempo_take_has_a_single_row_with_everything_and_a_late_strum_stays_in_its_step():
    t = plan_take(spans=[Span(None, 80.0, 0.0, 30.0, 10.0)], plan=None, hits=[hit(1.0, 2, -30.0), hit(29.9, 79, -3.0)], count_in=False)
    (row,) = step_rows(t)
    assert (row.step, row.bpm, row.strums, row.in_zone) == (None, 80.0, 2, 1)
    t2 = varied_take()
    t2.hits.append(Hit(t=23.99, slot=52, dev_ms=5.0, in_bar=4, bar=6, step=2, bpm=70.0))   # el hueco más cercano cae justo después del final de la toma
    assert step_rows(t2)[2].strums == 5


def test_the_selection_says_from_when_to_when_which_steps_and_how_many_bars():
    t = varied_take()
    assert selection_text(t, 9.0, 16.0) == "Selección 0:09 – 0:16 · escalones 2 y 3 · 2 compases"
    assert selection_text(t, 0.0, 8.0) == "Selección 0:00 – 0:08 · escalón 1 · 2 compases"
    assert selection_text(t, 0.0, 23.0).endswith("escalones 1 a 3 · 6 compases")
    fixed = plan_take(spans=[Span(None, 120.0, 0.0, 30.0, 15.0)], plan=None, count_in=False, hits=[])
    assert selection_text(fixed, 2.0, 4.0) == "Selección 0:02 – 0:04 · 1 compás"


def test_the_columns_of_the_gaps_collect_every_bar_of_each_slot_and_say_which_were_not_played():
    hits = [Hit(0.0, 0, -10.0, 0, 0, 0, 80.0), Hit(3.0, 8, -14.0, 0, 1, 0, 80.0), Hit(0.75, 2, 5.0, 2, 0, 0, 80.0), Hit(3.75, 10, 9.0, 2, 1, 0, 80.0),
            Hit(1.5, 4, 0.0, 4, 0, 0, 80.0)]
    cols = slot_columns(hits, 8)
    assert isinstance(cols, GapColumns) and len(cols.devs) == len(cols.means) == 8
    assert cols.devs[0] == (-10.0, -14.0) and cols.devs[2] == (5.0, 9.0) and cols.devs[4] == (0.0,) and cols.devs[1] == ()
    assert cols.means[0] == -12.0 and cols.means[2] == 7.0 and cols.means[4] == 0.0 and cols.means[1] is None and cols.means[7] is None
    assert slot_columns([], 4) == GapColumns(((), (), (), ()), (None, None, None, None))


def test_a_take_in_the_list_has_a_title_and_a_subtitle_that_say_what_it_was():
    from strumming.domain.take import list_subtitle, list_title, plan_text
    now = datetime(2026, 12, 20, 19, 0)
    t = varied_take()
    t.when, t.duration = datetime(2026, 12, 20, 18, 47), 221.0
    t.plan, t.objective = Plan(60, 100, 5, 8), Objective("antes", -30, 15)
    assert list_title(t, now) == "Hoy 18:47 · 3:41"
    assert list_subtitle(t) == "60 → 100 BPM · Antes −30 · 44 %" and plan_text(t) == "60 → 100 BPM · cada 8 compases · Antes −30 ± 15 ms"
    fixed = plan_take(spans=[Span(None, 80.0, 0.0, 30.0, 10.0)], plan=None, hits=[], count_in=False, objective=Objective())
    assert list_subtitle(fixed) == "80 BPM · Sobre 0 · sin rasgueos" and plan_text(fixed) == "80 BPM · Sobre 0 ± 15 ms"


def test_the_tempo_at_a_moment_is_the_one_of_the_step_that_was_sounding():
    from strumming.domain.take import bpm_at
    t = varied_take()
    assert [bpm_at(t, x) for x in (-2.0, 0.0, 7.9, 8.0, 15.0, 15.4, 23.9, 999.0)] == [60.0, 60.0, 60.0, 65.0, 65.0, 70.0, 70.0, 70.0]
    assert bpm_at(plan_take(spans=[]), 3.0) == 0.0
