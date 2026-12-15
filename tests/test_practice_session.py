"""Reglas de la sesión de Práctica, sin ventana ni sonido: motor con estirador falso."""
from pathlib import Path

from strumming.application.live_player import LivePlayer
from strumming.application.practice_session import DEFAULT_SPEED, PracticeSession
from strumming.domain.practice import CLICK, StairPlan, StemSet, export_mix
from tests.fakes_practice import FakeStretcher, ramp_track

SR = 100


def make(seconds=10.0, saved=None):
    stems = StemSet(Path("."), {"guitar": Path("g.wav"), "vocals": Path("v.wav")}, {"guitar": -20.0, "vocals": -25.0})
    eng = LivePlayer(FakeStretcher(), {"guitar": ramp_track(seconds, SR), "vocals": ramp_track(seconds, SR)}, SR)
    s = PracticeSession(eng, stems, saved)
    s.start(0.0, 100, None, [])
    return s, eng


def run(eng, seconds):
    for _ in range(int(seconds * SR / 50)):
        eng.render(50)


def test_starts_at_70_percent_from_normal_speed_and_keeps_a_slowed_one():
    s, _ = make()
    assert s.speed_pct == int(DEFAULT_SPEED * 100)
    s.start(0.0, 55, None, [])
    assert s.speed_pct == 55


def test_the_mix_starts_with_the_guitar_and_remembers_what_the_user_chose():
    s, eng = make()
    assert s.mix.audible() == ["guitar"]
    assert s.set_stem("vocals", True, 40) and not s.set_stem("drums", True, 40)
    again, _ = make(saved=s.state())
    assert again.mix.gains() == s.mix.gains() and again.plan == s.plan


def test_ramp_goes_up_one_step_per_lap_of_the_whole_song_without_a_loop():
    s, eng = make(seconds=2.0)
    s.set_plan(StairPlan(60, 80, 10, 1))
    s.begin_ramp(None)
    assert s.ramp and s.speed_pct == 60 and s.effective_loop(None) == (0.0, 2.0) and s.ramp_note() == "escalón 1/3"
    eng.play()
    seen = [s.speed_pct]
    for _ in range(200):
        eng.render(50)
        if s.tick().stepped:
            seen.append(s.speed_pct)
    assert seen[:3] == [60, 70, 80]
    assert s.stairs.finished


def test_a_marked_loop_is_the_lap_and_editing_the_speed_leaves_the_ramp():
    s, eng = make()
    s.begin_ramp((2.0, 4.0))
    assert s.effective_loop((2.0, 4.0)) == (2.0, 4.0) and abs(eng.position - 2.0) < 0.01
    s.edit_speed(90)
    assert not s.ramp and s.speed_pct == 90 and s.ramp_note() is None


def test_skip_and_restart_only_work_during_the_ramp():
    s, eng = make()
    assert not s.skip() and not s.restart(None)
    s.begin_ramp((1.0, 3.0))
    assert s.skip() and s.speed_pct == s.plan.steps()[1]
    assert s.restart((1.0, 3.0)) and s.speed_pct == s.plan.steps()[0] and abs(eng.position - 1.0) < 0.01


def test_play_outside_the_loop_goes_back_to_its_start():
    s, eng = make()
    s.engine.seek(8.0)
    s.play((2.0, 4.0))
    assert abs(eng.position - 2.0) < 0.01 and s.playing


def test_position_subtracts_what_is_still_queued_in_the_output():
    s, eng = make()
    s.engine.seek(5.0)
    s.apply_speed(50)
    assert abs(s.position(0.2) - (5.0 - 0.2 * 0.5)) < 1e-6


def test_count_in_is_one_bar_at_the_current_speed():
    s, _ = make()
    s.apply_speed(50)
    clicks, bar = s.count_in(120.0, 4, lambda k: "clic")
    assert bar == 4.0 and [round(c[0], 2) for c in clicks] == [0.0, 1.0, 2.0, 3.0] and clicks[0][2] > clicks[1][2]


def test_export_mix_lists_only_chosen_stems_with_their_volumes():
    s, _ = make()
    s.set_stem("vocals", True, 35)
    gains, label = export_mix(s.stems, s.mix)
    assert gains == {Path("g.wav"): 1.0, Path("v.wav"): 0.35} and label == "Guitarra 100 %, Voz 35 %"
    s.set_stem("guitar", False, 100); s.set_stem("vocals", False, 35)
    assert export_mix(s.stems, s.mix) is None
