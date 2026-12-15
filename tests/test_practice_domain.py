from strumming.domain.practice import (CLICK, MixState, StairPlan, Stairs, StemSet, present_stems, stem_label)
from pathlib import Path


def test_stems_with_sound_only_and_in_display_order():
    lv = {"drums": -85.0, "vocals": -25.4, "guitar": -19.5, "piano": -84.5, "bass": -86.0, "other": -87.6}
    assert present_stems(lv) == ["guitar", "vocals"]
    assert present_stems({"other": -30, "bass": -40, "guitar": -20}) == ["guitar", "bass", "other"]
    assert StemSet(Path("."), {}, lv).present == ["guitar", "vocals"]


def test_labels():
    assert stem_label("guitar") == "Guitarra" and stem_label(CLICK) == "Clic" and stem_label("x") == "X"


def test_default_mix_is_guitar_alone_and_click_off():
    m = MixState.default(["guitar", "vocals", "bass"])
    assert m.audible() == ["guitar"] and m.gain(CLICK) == 0.0
    assert MixState.default(["vocals", "bass"]).audible() == ["vocals", "bass"]      # sin guitarra: todo lo que haya


def test_switch_volume_and_solo():
    m = MixState.default(["guitar", "vocals"])
    m.set_on("vocals", True); m.set_volume("vocals", 35); m.set_volume("guitar", 140)
    assert m.gain("vocals") == 0.35 and m.gain("guitar") == 1.0
    m.toggle_solo("vocals")
    assert m.gains() == {"guitar": 0.0, "vocals": 0.35, CLICK: 0.0}
    m.toggle_solo("vocals")                                  # otro doble clic: restaura
    assert m.gain("guitar") == 1.0 and m.solo is None
    m.set_on("vocals", False)
    assert m.gain("vocals") == 0.0


def test_mix_roundtrip_ignores_unknown_and_survives_garbage():
    m = MixState.default(["guitar", "vocals"]); m.set_on("vocals", True); m.set_volume("vocals", 20); m.toggle_solo("guitar")
    r = MixState.from_dict(m.to_dict(), ["guitar", "vocals", "bass"])
    assert r.channels["vocals"].volume == 20 and r.solo == "guitar" and "bass" in r.channels
    r2 = MixState.from_dict({"channels": {"ghost": {"on": True}}, "solo": "ghost"}, ["guitar"])
    assert "ghost" not in r2.channels and r2.solo is None
    assert MixState.from_dict({"channels": 5}, ["guitar"]).audible() == ["guitar"]


def test_stair_steps():
    assert StairPlan(60, 100, 10).steps() == [60, 70, 80, 90, 100]
    assert StairPlan(60, 100, 15).steps() == [60, 75, 90, 100]          # el final siempre se incluye
    assert StairPlan(100, 80, 10).steps() == [100, 90, 80]               # también hacia abajo
    assert StairPlan(60, 60, 5).steps() == [60]


def test_stairs_advance_by_laps():
    s = Stairs(StairPlan(60, 80, 10, laps=2))
    seen = [s.pct]
    for _ in range(5):
        seen.append(s.lap_done())
    assert seen == [60, 60, 70, 70, 80, 80] and not s.finished
    s.lap_done()
    assert s.finished and s.pct == 80                                    # sigue en el último escalón


def test_stairs_skip_restart_and_label():
    s = Stairs(StairPlan(60, 100, 10, laps=4))
    s.lap_done(); s.lap_done()
    assert s.label() == "escalón 1 de 5 · vuelta 3 de 4 · después 70 %"
    assert s.skip() == 70 and s.lap == 1
    for _ in range(10):
        s.skip()
    assert s.pct == 100 and s.label().endswith("último escalón")
    assert s.restart() == 60 and s.lap == 1 and not s.finished
    assert s.schedule()[0] == (60, 4) and len(s.schedule()) == 5


def test_plan_roundtrip_and_clamps():
    p = StairPlan(5, 500, 0, 0)
    assert (p.start, p.end, p.step, p.laps) == (10, 200, 1, 1)
    assert StairPlan.from_dict(StairPlan(70, 90, 5, 3).to_dict()).steps() == [70, 75, 80, 85, 90]
    assert StairPlan.from_dict({"start": "x"}).steps() == StairPlan().steps()
