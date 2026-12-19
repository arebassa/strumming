import pytest
import numpy as np
from strumming.domain.grid import (estimate_grid, quantize, bar_pattern, dominant_pattern,
                            format_pattern, slot_label)
from strumming.domain.models import Strum, Grid, SONORO, FANTASMA, DOWN, UP

# patrón de 8 corcheas a 120 bpm: ↓ · ↓ ↑ · ↑ ↓ ↑ ; la posición 4 es un fantasma
PATTERN = [(0, DOWN, SONORO), (1, UP, FANTASMA), (2, DOWN, SONORO), (3, UP, SONORO),
           (4, DOWN, FANTASMA), (5, UP, SONORO), (6, DOWN, SONORO), (7, UP, SONORO)]


def make(bars=8, bpm=120, first=0.37, jitter=0.0, seed=0):
    rng = np.random.default_rng(seed)
    step = 60 / bpm / 2
    out = []
    for b in range(bars):
        for pos, d, k in PATTERN:
            out.append(Strum(first + (b * 8 + pos) * step + rng.normal(0, jitter), k, d))
    return out


def test_estimate_grid_recovers_tempo_and_downbeat():
    g = estimate_grid(make(jitter=0.008))
    assert abs(g.bpm - 120) < 1.5
    assert g.subdivisions == 2
    beat = 60 / g.bpm
    # el primer pulso coincide con el "1" del compás (módulo un compás)
    assert abs(((g.first_beat - 0.37 + 2 * beat) % (4 * beat)) - 2 * beat) < 0.03


def test_quantize_and_pattern():
    g = Grid(120, 4, 0.37, 2)
    slots = quantize(make(jitter=0.01), g)
    row = bar_pattern(slots, g, 3)
    assert [(s.direction, s.kind) for s in row] == [(d, k) for _, d, k in PATTERN]
    dom = dominant_pattern(slots, g)
    assert [s.kind for s in dom] == [k for _, _, k in PATTERN]
    top, bottom = format_pattern(dom, g)
    assert top.split() == ["1", "y", "2", "y", "3", "y", "4", "y"]
    assert bottom.split() == ["↓", "(↑)", "↓", "↑", "(↓)", "↑", "↓", "↑"]


def test_fast_tempo_uses_sixteenths():
    g = estimate_grid(make(bpm=200, jitter=0.004))
    assert g.subdivisions == 4 and abs(g.bpm - 100) < 2


def test_too_few_strums():
    assert estimate_grid([Strum(0.1)]) is None


def test_labels():
    assert [slot_label(Grid(100, 4, 0, 4), i) for i in range(4)] == ["1", "e", "y", "a"]


def test_quantize_follows_tempo_drift():
    """Con el tempo derivando ~10 %, la paridad abajo/arriba debe seguir bloqueada."""
    step0 = 0.25
    times, t = [], 0.4
    for i in range(8 * 12):
        times.append(t)
        t += step0 * (1 + 0.10 * np.sin(i / 25))
    strums = [Strum(tt, SONORO, DOWN if i % 2 == 0 else UP) for i, tt in enumerate(times)]
    g = Grid(120, 4, 0.4, 2)
    slots = quantize(strums, g)
    assert all((sl.pos % 2 == 0) == (sl.strum.direction == DOWN) for sl in slots)


def test_bar_spans_and_bar_at():
    from strumming.domain.grid import bar_spans, bar_at
    g = Grid(120, 4, 0.37, 2)
    slots = quantize(make(bars=6, jitter=0.005), g)
    spans = bar_spans(slots, g)
    assert sorted(spans) == list(range(6))
    for b, (a, e) in spans.items():
        assert abs(a - (0.37 + b * 4.0 * 0.5)) < 0.03   # 4 pulsos a 120 bpm = 2 s
        assert abs((e - a) - 2.0) < 0.05
    assert bar_at(spans, 0.37 + 2.0 * 3 + 0.5) == 3
    assert bar_at(spans, 100.0) == 5


def test_bar_spans_never_negative():
    from strumming.domain.grid import bar_spans
    g = Grid(120, 4, 0.37, 2)
    slots = quantize([s for s in make(bars=3) if s.time > 1.2], g)  # el vídeo empieza a mitad de compás
    assert all(a >= 0 and e > a for a, e in bar_spans(slots, g).values())


def test_slot_timeline_follows_drift():
    """Con tempo derivando, las posiciones de la cuadrícula caen sobre los rasgueos."""
    from strumming.domain.grid import slot_timeline, assign_slots
    step0, t, times = 0.25, 0.4, []
    for i in range(200):
        times.append(t)
        t += step0 * (1 - 0.06 * min(i, 120) / 120)   # acelera ~6 % a lo largo del vídeo
    strums = [Strum(tt, SONORO, DOWN if i % 2 == 0 else UP) for i, tt in enumerate(times)]
    g = Grid(120, 4, 0.4, 2)
    kmin, kt = slot_timeline(strums, g, times[-1] + 1)
    idx = assign_slots(strums, g)
    err = max(abs(kt[k - kmin] - s.time) for k, s in zip(idx, strums))
    assert err < 0.03, err
    assert (np.diff(kt) > 0).all()
    # una cuadrícula a tempo fijo se habría desalineado más de medio paso al final
    assert abs((g.first_beat + idx[-1] * 0.25) - strums[-1].time) > 0.5


def test_period_not_split_in_half():
    """Rasgueos cada 0,25 s: la rejilla es 0,25 s, no su mitad (subarmónico)."""
    from strumming.domain.grid import _fit_period
    rng = np.random.default_rng(3)
    times = 0.4 + 0.25 * np.arange(120) + rng.normal(0, 0.006, 120)
    P, _ = _fit_period(times)
    assert abs(P - 0.25) < 0.004, P
    g = estimate_grid([Strum(t, SONORO, DOWN if i % 2 == 0 else UP) for i, t in enumerate(times)])
    assert g.subdivisions == 2 and abs(g.bpm - 120) < 2


def test_split_stroke_does_not_shift_following_slots():
    """Un movimiento partido en dos (misma dirección, muy seguido) no desplaza el resto."""
    from strumming.domain.grid import assign_slots
    g = Grid(120, 4, 0.0, 2)  # paso 0,25 s
    strums = [Strum(0.25 * i, SONORO, DOWN if i % 2 == 0 else UP) for i in range(16)]
    base = assign_slots(strums, g)
    strums.insert(5, Strum(0.25 * 4 + 0.11, "fantasma", strums[4].direction))  # duplicado espurio
    idx = assign_slots(strums, g)
    assert idx[5] == idx[4]                      # comparte posición
    assert idx[:5] + idx[6:] == base             # el resto no se mueve


@pytest.mark.parametrize("missing", [1, 2, 3])
@pytest.mark.parametrize("hole", [0, 1, 7, 15])
def test_strokes_without_direction_do_not_break_the_up_down_parity(hole, missing):
    """El vídeo no vio algún golpe (solo se oyó, sin dirección) y los vecinos pueden tener la misma dirección: los huecos siguen de uno en uno."""
    from strumming.domain.grid import assign_slots
    g = Grid(87, 4, 0.0, 4)                                                   # semicorcheas de ~172 ms
    strums = [Strum(0.16 * i + 0.01 * ((i * 7) % 3), SONORO, DOWN if i % 2 == 0 else UP) for i in range(24)]
    for j in range(hole, hole + missing):
        strums[j] = Strum(strums[j].time, SONORO, None)                       # el golpe que el vídeo no vio
    idx = assign_slots(strums, g)
    assert idx == list(range(idx[0], idx[0] + len(strums))), (hole, missing, idx)


@pytest.mark.parametrize("seed", range(12))
def test_slots_are_recovered_when_some_strokes_have_no_direction_and_some_are_missing(seed):
    """Golpes en huecos conocidos (alguno sin dirección, algún hueco vacío): se recuperan los huecos, no una posición de más o de menos."""
    from strumming.domain.grid import assign_slots
    rng = np.random.default_rng(seed)
    g = Grid(87, 4, 0.0, 4)
    step = g.beat_s / g.subdivisions
    slots = [k for k in range(40) if k < 3 or rng.random() < 0.8]            # algunos huecos sin ningún golpe
    strums = [Strum(k * step + rng.normal(0, 0.008), SONORO, (DOWN if k % 2 == 0 else UP) if rng.random() < 0.65 else None)
              for k in slots]
    assert assign_slots(strums, g) == slots


def test_the_parity_still_counts_from_the_last_stroke_with_a_direction():
    """Con golpes sin dirección entre medias, dos golpes con la misma dirección siguen cayendo a un número par de huecos."""
    from strumming.domain.grid import assign_slots
    g = Grid(87, 4, 0.0, 4)
    dirs = [DOWN, UP, DOWN, None, DOWN, UP, DOWN, UP, None, None, UP, DOWN, UP, DOWN, UP, DOWN]
    strums = [Strum(0.16 * i, SONORO, d) for i, d in enumerate(dirs)]        # tras cada None falta un golpe de la dirección contraria al siguiente
    idx = assign_slots(strums, g)
    known = [(k, s.direction) for k, s in zip(idx, strums) if s.direction]
    for (k0, d0), (k1, d1) in zip(known[:-1], known[1:]):
        assert (k1 - k0) % 2 == (0 if d0 == d1 else 1), (k0, d0, k1, d1)


def test_running_median_matches_scipy_median_filter():
    from scipy.ndimage import median_filter
    from strumming.domain.grid import running_median
    rng = np.random.default_rng(3)
    for n in (1, 3, 8, 9, 40):
        x = rng.normal(size=n)
        assert np.allclose(running_median(x, 9), median_filter(x, size=9, mode="nearest"))
