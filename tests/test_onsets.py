"""El detector de ataques con rasgueos sintéticos de instante conocido (tests/synth_strums.py): lo que importa es dónde marca y qué no marca."""
from dataclasses import replace

import numpy as np
import pytest

from strumming.domain.onsets import DetectorParams, OnsetDetector
from synth_strums import make


def run(y, sr, params=None, block=480, refractory=None):
    d = OnsetDetector(sr, params, refractory_s=refractory)
    out = []
    for a in range(0, len(y), block):
        out += d.process(y[a: a + block], a)
    return np.array(out)


def match(det, truth, sr, tol=0.05):
    """(errores en ms de los ataques encontrados, cuántos de la verdad no se encontraron, cuántas marcas sobran)."""
    errs, missed = [], 0
    for t in truth:
        j = int(np.argmin(np.abs(det - t))) if len(det) else None
        if j is not None and abs(det[j] - t) <= tol * sr:
            errs.append((det[j] - t) / sr * 1000)
        else:
            missed += 1
    extra = sum(1 for d in det if np.min(np.abs(truth - d)) > tol * sr)
    return np.array(errs), missed, extra


def burst(sr, at_s, tau_ms=3.0, amp=0.4, seed=0):
    """Un chasquido de ruido de banda ancha que se apaga en unos ms (un ataque suelto, sin cuerda que siga sonando)."""
    rng = np.random.default_rng(seed)
    n = int(sr * 0.03); t = np.arange(n) / sr
    x = (rng.normal(0, 1, n) * np.exp(-t / (tau_ms / 1000))).astype(np.float32)
    return x / np.abs(x).max() * amp, int(round(at_s * sr))


def with_bursts(sr, times, total_s=3.0, noise_db=-70.0, **kw):
    y = np.random.default_rng(5).normal(0, 10 ** (noise_db / 20), int(sr * total_s)).astype(np.float32)
    for k, t in enumerate(times):
        b, o = burst(sr, t, seed=k + 1, **kw)
        y[o: o + len(b)] += b
    return y


@pytest.mark.parametrize("sr", [44100, 48000])
def test_strums_with_six_strings_spread_in_a_few_ms_are_marked_where_they_start_within_three_ms(sr):
    y, truth = make(60, sr, delay_s=0.006)
    errs, missed, extra = match(run(y, sr), truth, sr)
    assert (missed, extra) == (0, 0)
    assert np.abs(errs).max() < 3.0 and abs(errs.mean()) < 0.5 and errs.std() < 1.0


@pytest.mark.parametrize("delay_ms", [3, 10])
def test_the_spread_of_the_strings_between_15_and_50_ms_does_not_split_a_strum_nor_move_its_start_more_than_a_few_ms(delay_ms):
    y, truth = make(60, 48000, delay_s=delay_ms / 1000)
    errs, missed, extra = match(run(y, 48000), truth, 48000)
    assert missed == 0 and extra == 0
    assert np.percentile(np.abs(errs), 95) < 3.0


def test_down_and_up_strums_a_chord_still_ringing_and_quiet_playing_are_all_found():
    for decay in (0.996, 0.99):                                                        # cuerdas que se apagan despacio o más deprisa
        y, truth = make(60, 48000, decay=decay)
        errs, missed, extra = match(run(y, 48000), truth, 48000)
        assert (missed, extra) == (0, 0), decay
    y, truth = make(60, 48000, gain=0.1)                                              # tocando flojo (−20 dB)
    errs, missed, extra = match(run(y, 48000), truth, 48000)
    assert missed <= 2 and extra == 0 and np.abs(errs).max() < 3.0
    y, truth = make(60, 48000, noise_db=-40.0)                                        # con ruido de fondo
    errs, missed, extra = match(run(y, 48000), truth, 48000)
    assert missed <= 2 and extra == 0 and np.abs(errs).max() < 3.0


def test_the_result_does_not_depend_on_the_size_of_the_blocks_the_card_delivers():
    y, _ = make(20, 48000)
    ref = run(y, 48000, block=480)
    for block in (32, 128, 1024, 4096, 7001):
        assert np.array_equal(run(y, 48000, block=block), ref), block


def test_noise_hum_and_silence_are_not_strums():
    sr = 48000
    rng = np.random.default_rng(3)
    t = np.arange(sr * 20) / sr
    for y in (rng.normal(0, 10 ** (-40 / 20), len(t)), rng.normal(0, 10 ** (-30 / 20), len(t)),
              0.1 * np.sin(2 * np.pi * 50 * t) + 0.05 * np.sin(2 * np.pi * 100 * t), np.zeros(len(t))):
        assert len(run(y.astype(np.float32), sr)) == 0


def test_two_attacks_closer_than_the_rest_time_count_as_one_and_farther_count_as_two():
    sr = 48000
    assert len(run(with_bursts(sr, [1.0, 1.040]), sr)) == 1
    two = run(with_bursts(sr, [1.0, 1.080]), sr)
    assert len(two) == 2 and (two[1] - two[0]) / sr * 1000 == pytest.approx(80, abs=2)


def test_on_a_fast_grid_the_rest_time_is_cut_to_half_a_slot_so_close_attacks_are_two():
    sr = 48000
    y = with_bursts(sr, [1.0, 1.045])
    assert len(run(y, sr)) == 1                                                       # con los 60 ms de siempre, uno
    assert len(run(y, sr, refractory=0.040)) == 2                                     # huecos de 80 ms → reposo de 40 ms: dos
    assert len(run(y, sr, refractory=0.5)) == 1                                       # un hueco largo no alarga el reposo más de 60 ms


def test_what_sounds_when_the_stream_opens_is_not_an_attack_but_a_strum_a_moment_later_is():
    sr = 48000
    y = with_bursts(sr, [0.0, 0.2])                                                   # un ruido justo al abrir y un rasgueo 0,2 s después
    det = run(y, sr)
    assert len(det) == 1 and det[0] / sr == pytest.approx(0.2, abs=0.003)


def test_an_attack_quieter_than_the_floor_is_ignored_and_the_floor_can_be_lowered():
    sr = 48000
    y = with_bursts(sr, [1.0, 2.0], amp=0.003)                                        # ataques de 3 milésimas de la escala
    assert len(run(y, sr)) == 0
    assert len(run(y, sr, replace(DetectorParams(), floor=0.0002))) == 2


def test_the_bias_parameter_moves_every_mark_by_that_much():
    sr = 48000
    y, _ = make(10, sr)
    base = run(y, sr)
    moved = run(y, sr, replace(DetectorParams(), bias_s=0.002))
    assert np.array_equal(base - moved, np.full(len(base), 96))


def test_a_lost_block_is_filled_with_silence_and_the_detector_keeps_working():
    sr = 48000
    y = with_bursts(sr, [1.0, 2.0])
    d = OnsetDetector(sr)
    out = []
    for a in range(0, len(y), 480):
        if a == 480 * 40:                                                             # se pierde un bloque
            continue
        out += d.process(y[a: a + 480], a)
    assert len(out) == 2
