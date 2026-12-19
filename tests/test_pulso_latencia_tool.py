"""El guion de comprobación de la latencia con un cable (tools/pulso_latencia.py), con la tarjeta falsa que devuelve la salida a la entrada."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest

from fakes_pulse import SR, FakeDuplex

_spec = importlib.util.spec_from_file_location("pulso_latencia", Path(__file__).resolve().parents[1] / "tools" / "pulso_latencia.py")
tool = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(tool)


def loopback(delay_samples, jitter=None):
    """Una tarjeta cuya entrada es su salida de `delay_samples` muestras antes (el cable)."""
    fake = FakeDuplex(latency=0.012)

    def source(pos, n):
        out = fake.stream.output
        idx = np.arange(pos, pos + n) - delay_samples
        got = np.zeros(n, np.float32)
        ok = (idx >= 0) & (idx < len(out))
        got[ok] = out[idx[ok]]
        return got

    fake.source = source
    return fake


def measure(fake, delay_ms_runs=1):
    return tool.run_once(fake, "Tarjeta falsa", 0, wait=lambda st, s: st.seconds(s, block=256))


def test_the_delay_of_every_beep_is_found_to_the_sample_and_a_silent_cable_gives_none():
    sr, rec = SR, np.zeros(SR * 2, np.float32)
    w = tool.burst(sr)
    starts = [int(0.4 * sr), int(0.9 * sr)]
    for s in starts[:1]:
        rec[s + 600: s + 600 + len(w)] += w                                            # 600 muestras = 12,5 ms
    got = tool.delays_ms(rec, starts, sr)
    assert got[0] == pytest.approx(600 / sr * 1000, abs=0.05) and got[1] is None


def test_with_a_cable_the_measured_latency_is_the_delay_of_the_loop_and_is_compared_with_the_declared():
    fake = loopback(int(0.0135 * SR))                                                  # 13,5 ms de verdad; la tarjeta declara 12 ms
    declared, delays = measure(fake)
    assert declared == pytest.approx(12.0) and len(delays) == tool.IMPULSES and None not in delays
    assert np.median(delays) == pytest.approx(13.5, abs=0.1) and max(delays) - min(delays) < 0.1
    text = tool.report("Tarjeta falsa", 0, declared, [delays, delays], SR)
    assert "Declarada (ida y vuelta): 12.00 ms" in text and "Arranque 2:" in text and "basta" in text


def test_the_verdict_says_enough_set_this_correction_or_calibrate_with_a_cable():
    assert "basta" in tool.verdict(12.0, [[12.5, 12.6], [12.4, 12.5]])
    v = tool.verdict(12.0, [[16.0, 16.0], [16.0, 16.0]])
    assert "+4.0" in v and "«Corrección (ms)»" in v
    v = tool.verdict(12.0, [[12.0, 12.0], [15.0, 15.0]])
    assert "Calibrar con cable" in v
