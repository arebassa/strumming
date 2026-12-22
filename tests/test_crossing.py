"""El cruce de audio y mano: el desfase que estima `estimate_offset` es el que `cross` sabe deshacer (issue 0022)."""
import numpy as np
import pytest

from strumming.domain.crossing import cross, estimate_offset
from strumming.domain.models import FANTASMA, SONORO
from strumming.domain.strokes import Stroke

DT = 0.01


def envelope(attacks, length=6.0):
    times = np.arange(0, length, DT)
    env = np.zeros_like(times)
    for a in attacks:
        env[int(round(a / DT))] = 1.0
    return env, times


def run(attacks, hand):
    strokes = [Stroke(t, "down" if i % 2 == 0 else "up", 1.0) for i, t in enumerate(hand)]
    env, times = envelope(attacks)
    onsets = np.array(attacks)
    return cross(env, times, strokes, onsets, estimate_offset(onsets, strokes))


@pytest.mark.parametrize("delta", [0.0, -0.08, 0.08, -0.15, 0.15])
def test_un_desfase_constante_da_un_golpe_sonoro_con_direccion_por_movimiento(delta):
    attacks = [1.0, 2.0, 3.0, 4.0]
    out = run(attacks, [a + delta for a in attacks])
    assert [s.kind for s in out] == [SONORO] * 4
    assert [s.direction for s in out] == ["down", "up", "down", "up"]
    assert [s.time for s in out] == pytest.approx(attacks, abs=DT)          # el instante es el del audio


@pytest.mark.parametrize("delta", [-0.08, 0.0, 0.08])
def test_un_movimiento_silencioso_sigue_siendo_fantasma(delta):
    attacks = [1.0, 2.0, 4.0]
    out = run(attacks, [t + delta for t in (1.0, 2.0, 3.0, 4.0)])
    assert [s.kind for s in out] == [SONORO, SONORO, FANTASMA, SONORO]
    assert out[2].time == pytest.approx(3.0, abs=DT)
