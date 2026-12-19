"""La sesión del modo «Pulso» con una tarjeta de audio falsa: el metrónomo sale por la corriente en las posiciones exactas de su línea."""
import numpy as np
import pytest

from fakes_pulse import SR, FakeDuplex
from strumming.application.errors import AudioError
from strumming.application.pulse_session import LEAD_S, PulseSession
from strumming.domain.click import ClickSettings
from strumming.domain.metronome import ClickVoices, Meter, MetronomeLine, Plan, Segment, render_click


def line(bpm=120.0, count_in=False, beats=4, subs=2):
    return MetronomeLine(Meter(beats, subs), [Segment(bpm)], count_in)


def opened(**kw):
    fake = FakeDuplex(**kw)
    s = PulseSession(fake)
    s.open("Tarjeta falsa", None)
    return fake, s


def test_the_session_opens_the_card_it_is_told_and_exposes_its_clock_and_latency():
    fake, s = opened(latency=0.0123)
    assert fake.opened == [("Tarjeta falsa", None)] and s.is_open and not s.has_input and not s.running
    assert (s.sr, s.latency) == (SR, 0.0123) and fake.stream.started
    s.close()
    assert fake.stream.closed and not s.is_open
    s.close()                                                                            # dos veces no pasa nada


def test_a_card_that_fails_or_is_missing_gives_a_message_to_show_as_it_is():
    fake = FakeDuplex(); fake.fail = "No se pudo abrir la tarjeta de audio: ocupada"
    with pytest.raises(AudioError, match="ocupada"):
        PulseSession(fake).open(None, None)
    with pytest.raises(AudioError, match="Tarjeta ausente"):
        PulseSession(FakeDuplex()).open("Tarjeta ausente", None)
    with pytest.raises(AudioError):
        PulseSession(FakeDuplex()).start(line(), ClickSettings.default(4, 2))           # sin abrir la tarjeta no se puede


def test_the_metronome_starts_a_moment_after_asking_and_its_clicks_fall_on_the_slots_of_its_line():
    fake, s = opened()
    fake.stream.seconds(0.2)                                                              # la corriente ya iba: lo anterior es silencio
    ln, cs = line(120.0, count_in=True), ClickSettings.default(4, 2)
    s.start(ln, cs)
    assert s.running and s.origin == fake.stream.pos + int(LEAD_S * SR)
    fake.stream.seconds(5.0)
    out = fake.stream.output
    assert not np.any(out[:s.origin])                                                     # hasta ese momento, nada
    n = len(out) - s.origin
    expected = render_click(ln, s.settings, ClickVoices(SR), 0, n)
    assert np.array_equal(out[s.origin:], expected) and np.any(expected)
    first_pulse = s.origin + round(ln.slot_time(0) * SR)                                   # el primer pulso de la toma, tras la cuenta atrás
    assert round(ln.slot_time(0) * SR) == 2 * SR and np.any(out[first_pulse:first_pulse + 100])


def test_the_audio_is_the_same_whatever_the_size_of_the_blocks_the_card_asks_for():
    outs = []
    for block in (64, 480, 1024, 4096):
        fake, s = opened()
        s.start(line(100.0, count_in=True), ClickSettings.default(4, 2))
        fake.stream.run(SR * 6, block)
        outs.append(fake.stream.output[: SR * 6])
    assert all(np.array_equal(outs[0], o) for o in outs[1:])


def test_stopping_silences_the_metronome_and_leaves_the_card_open_for_the_next_time():
    fake, s = opened()
    s.start(line(), ClickSettings.default(4, 2))
    fake.stream.seconds(1.0)
    assert s.stop() is not None and not s.running and s.stop() is None
    before = len(fake.stream.output)
    fake.stream.seconds(1.0)
    assert not np.any(fake.stream.output[before:]) and s.is_open
    s.start(line(90.0), ClickSettings.default(4, 2))                                       # y vuelve a empezar sin reabrir nada
    assert s.running and len(fake.opened) == 1


def test_the_elapsed_time_counts_from_the_start_of_the_line_and_is_negative_until_it_begins():
    fake, s = opened()
    assert s.elapsed() == 0.0
    s.start(line(), ClickSettings.default(4, 2))
    assert s.elapsed() == pytest.approx(-LEAD_S, abs=1 / SR)
    fake.stream.seconds(1.1)
    assert s.elapsed() == pytest.approx(1.0, abs=1 / SR)


def test_changing_the_line_while_it_sounds_keeps_what_already_sounded():
    plan = Plan(60, 100, 5, 2)
    ln = MetronomeLine(Meter(4, 2), plan.segments())
    fake, s = opened()
    s.start(ln, ClickSettings.default(4, 2))
    fake.stream.seconds(3.0)
    c = ln.bar_line_after(s.elapsed() + 0.5)                                               # a un compás de distancia, por delante de lo ya entregado
    s.set_line(ln.with_future(c, plan.segments(from_step=2)))
    fake.stream.seconds(14.0)
    out, whole = fake.stream.output, render_click(ln, s.settings, ClickVoices(SR), 0, SR * 16)
    t_change = s.origin + round(ln.slot_time(c) * SR)
    assert np.array_equal(out[s.origin:t_change], whole[: t_change - s.origin])           # hasta el cambio, igual que antes
    assert not np.array_equal(out[t_change:t_change + SR * 6], whole[t_change - s.origin: t_change - s.origin + SR * 6])


def test_it_counts_the_cuts_the_system_warns_about():
    fake, s = opened()
    s._on_block(None, 480, True); s._on_block(None, 480, False)
    assert s.glitches == 1 and s.frames == 960


# ───────────────────────────── la guitarra que entra (fase 3) ─────────────────────────────
def with_guitar(source=None, **kw):
    fake = FakeDuplex(source=source, **kw)
    s = PulseSession(fake)
    s.open("Tarjeta falsa", 1)                                                          # la guitarra, en la segunda entrada
    return fake, s


def test_what_goes_out_and_what_comes_in_share_one_clock_position_by_position():
    """El bloque de guitarra que llega y el de clic que sale en cada llamada empiezan en la misma muestra de la corriente."""
    calls = []

    class Spy(FakeDuplex):
        def open(self, card, in_channel, callback):
            def wrapped(guitar, frames, glitch):
                out = callback(guitar, frames, glitch)
                calls.append((s.frames - frames, None if guitar is None else guitar.copy(), out.copy()))
                return out
            return super().open(card, in_channel, wrapped)

    source = lambda pos, n: ((np.arange(pos, pos + n) % 997) / 997.0).astype(np.float32)          # cada muestra dice en qué posición está
    fake = Spy(source=source)
    s = PulseSession(fake)
    s.open("Tarjeta falsa", 0)
    s.start(line(120.0, count_in=False), ClickSettings.default(4, 2))
    fake.stream.seconds(1.0, block=480)
    assert [c[0] for c in calls] == [i * 480 for i in range(len(calls))]                 # un bloque tras otro, sin huecos ni solapes
    for start, guitar, out in calls:
        assert np.array_equal(guitar, source(start, 480))                                # el de entrada es el de esa posición…
        a = start - s.origin
        voices, cs = ClickVoices(SR), s.settings
        want = np.zeros(480, np.float32)
        if a + 480 > 0:
            skip = max(0, -a); want[skip:] = render_click(s.line, cs, voices, a + skip, 480 - skip)
        assert np.array_equal(out, want)                                                 # …y el de salida, el de esa misma
    assert s.frames == fake.stream.pos == len(calls) * 480


def test_the_input_level_is_the_peak_since_the_last_time_it_was_asked_and_a_cut_is_counted():
    fake, s = with_guitar(lambda pos, n: np.full(n, 0.25, np.float32) * (1 if pos < 480 * 3 else -2))
    fake.stream.seconds(0.02)                                                           # 2 bloques de 480: 0,25
    assert s.take_peak() == pytest.approx(0.25) and s.take_peak() == 0.0
    fake.stream.seconds(0.03)                                                           # el bloque 3 y los siguientes valen −0,5
    assert s.take_peak() == pytest.approx(0.5)
    s._on_block(np.zeros(480, np.float32), 480, True)
    assert s.glitches == 1


def test_digital_silence_on_the_input_is_counted_in_seconds_and_any_signal_restarts_it():
    sig = {"on": False}
    fake, s = with_guitar(lambda pos, n: np.full(n, 0.1 if sig["on"] else 0.0, np.float32))
    assert s.silent_s == 0.0
    fake.stream.seconds(2.5)
    assert s.silent_s == pytest.approx(2.5, abs=0.02)
    sig["on"] = True
    fake.stream.seconds(0.01)
    assert s.silent_s == 0.0
    s.close()
    fake2, s2 = opened()                                                                # sin guitarra no hay nada que oír ni silencio que contar
    fake2.stream.seconds(5.0)
    assert s2.silent_s == 0.0 and s2.take_peak() == 0.0


def test_the_round_trip_is_what_the_card_declares_plus_the_correction_and_the_session_knows_if_the_card_went_away():
    fake, s = with_guitar(latency=0.0123)
    assert s.round_trip == pytest.approx(0.0123)
    s.correction = -0.004
    assert s.round_trip == pytest.approx(0.0083)
    assert s.alive
    fake.stream.unplug()
    assert not s.alive
    s.close()
    assert not s.alive                                                                  # (cerrada también deja de estar viva)
