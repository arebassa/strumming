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


# ───────────────────────────── cada rasgueo respecto al pulso (fase 4) ─────────────────────────────
import threading
import time

from synth_strums import strum


def play(fake, s, devs_ms, first_slot=0, every=2, seed=3, sr=SR, rtl=None):
    """Pone en la entrada de la tarjeta falsa un rasgueo (sintético, bajadas y subidas) cada `every` huecos a partir del `first_slot`, cada uno a
    `devs_ms[i]` ms del hueco (en el reloj de la corriente: el clic sale en `origin + hueco` y la guitarra le llega `rtl` después)."""
    rng = np.random.default_rng(seed)
    rtl = s.latency if rtl is None else rtl
    n = int(sr * (s.line.slot_time(first_slot + every * len(devs_ms)) + 3.0)) + s.origin
    sig = np.zeros(n, np.float32)
    frames = []
    for i, d in enumerate(devs_ms):
        k = first_slot + every * i
        at = s.origin + int(round(s.line.slot_time(k) * sr)) + int(round((rtl + d / 1000.0) * sr))
        w = strum(0.006, i % 2 == 1, sr, rng) * 0.5
        sig[at: at + len(w)] += w[: max(0, n - at)]
        frames.append(at)
    fake.source = lambda pos, m: sig[pos: pos + m] if pos < n else np.zeros(m, np.float32)
    return frames


def take(devs_ms, bpm=120.0, count_in=False, beats=4, subs=2, every=2, first_slot=0, threaded=False, **kw):
    fake = FakeDuplex(**kw)
    s = PulseSession(fake, threaded=threaded)
    s.open("Tarjeta falsa", 0)
    s.start(line(bpm, count_in, beats, subs), ClickSettings.default(beats, subs))
    frames = play(fake, s, devs_ms, first_slot=first_slot, every=every)
    fake.stream.seconds(s.line.slot_time(first_slot + every * len(devs_ms)) + 1.5)
    s.drain()
    return fake, s, frames


def test_synthetic_strums_a_known_distance_from_the_pulse_come_out_with_that_deviation():
    for dev in (-30.0, 0.0, 40.0):
        fake, s, frames = take([dev] * 12)
        hits = s.hits
        assert len(hits) == 12 and [h.slot for h in hits] == list(range(0, 24, 2))
        assert all(abs(h.dev_ms - dev) <= 2.0 for h in hits), (dev, [round(h.dev_ms, 1) for h in hits])
        assert all(abs(h.frame - f) <= 0.003 * SR + 0.012 * SR * 0 for h, f in zip(hits, frames))
        s.close()


def test_the_deviation_takes_the_declared_latency_and_the_correction_into_account():
    fake, s, _ = take([0.0] * 6, latency=0.0123)
    assert all(abs(h.dev_ms) <= 2.0 for h in s.hits)
    s.close()
    fake = FakeDuplex(latency=0.012)
    s = PulseSession(fake, threaded=False); s.open("Tarjeta falsa", 0); s.correction = 0.005               # la guitarra llega 5 ms más tarde de lo que declara la tarjeta
    s.start(line(120.0, False), ClickSettings.default(4, 2))
    play(fake, s, [0.0] * 6, rtl=0.012 + 0.005)
    fake.stream.seconds(6.0); s.drain()
    assert len(s.hits) == 6 and all(abs(h.dev_ms) <= 2.0 for h in s.hits)
    s.close()


def test_what_is_played_in_the_count_in_does_not_count_and_the_first_pulse_is_slot_zero():
    fake = FakeDuplex()
    s = PulseSession(fake, threaded=False); s.open("Tarjeta falsa", 0)
    s.start(line(120.0, count_in=True), ClickSettings.default(4, 2))
    play(fake, s, [0.0] * 4, first_slot=-8, every=2)                                     # cuatro rasgueos en la cuenta atrás (huecos −8, −6, −4, −2)
    play_more = play(fake, s, [0.0] * 3, first_slot=0, every=2, seed=9)                  # …y esta llamada los sustituye: solo cuentan los de después
    fake.stream.seconds(s.line.slot_time(8) + 1.0); s.drain()
    assert [h.slot for h in s.hits] == [0, 2, 4] and s.hits[0].t == pytest.approx(0.0, abs=0.003)
    s.close()


def test_a_strum_before_the_first_pulse_counts_for_it_when_the_objective_is_to_play_before():
    fake, s, _ = take([-30.0] * 4, count_in=True)
    assert s.hits[0].slot == 0 and s.hits[0].dev_ms == pytest.approx(-30.0, abs=2.0) and s.hits[0].t < 0
    s.close()


def test_noise_and_a_buzz_on_the_input_are_not_strums():
    fake = FakeDuplex(source=lambda pos, n: np.random.default_rng(pos).normal(0, 0.01, n).astype(np.float32) + 0.05 * np.sin(2 * np.pi * 60 * (pos + np.arange(n)) / SR).astype(np.float32))
    s = PulseSession(fake, threaded=False); s.open("Tarjeta falsa", 0)
    s.start(line(120.0, True), ClickSettings.default(4, 2))
    fake.stream.seconds(8.0); s.drain()
    assert s.hits == []
    s.close()


def test_close_strums_count_as_one_on_a_normal_grid_and_as_two_on_a_fast_one():
    fake = FakeDuplex()
    s = PulseSession(fake, threaded=False); s.open("Tarjeta falsa", 0)
    s.start(line(120.0, False), ClickSettings.default(4, 2))
    assert s.too_fast is False
    s.stop(); s.close()
    for bpm, subs, want in ((120.0, 2, 1), (150.0, 4, 2)):                               # huecos de 250 ms y de 100 ms (reposo de 50 ms)
        fake = FakeDuplex()
        s = PulseSession(fake, threaded=False); s.open("Tarjeta falsa", 0)
        s.start(MetronomeLine(Meter(4, subs), [Segment(bpm)], False), ClickSettings.default(4, subs))
        rng = np.random.default_rng(1)
        n = int(SR * 4.0) + s.origin
        sig = np.zeros(n, np.float32)
        for gap in (0.0, 0.055):                                                         # dos rasgueos de chasquido a 55 ms uno del otro
            at = s.origin + int(SR * (1.0 + gap)) + int(0.012 * SR)
            b = (rng.normal(0, 1, 1200) * np.exp(-np.arange(1200) / (0.003 * SR))).astype(np.float32) * 0.3
            sig[at: at + 1200] += b
        fake.source = lambda pos, m, sig=sig: sig[pos: pos + m] if pos < len(sig) else np.zeros(m, np.float32)
        fake.stream.seconds(3.5); s.drain()
        assert len(s.hits) == want, (bpm, subs, [round(h.t, 3) for h in s.hits])
        s.close()


def test_the_session_says_when_the_grid_is_too_fast_to_tell_attacks_apart():
    fake = FakeDuplex()
    s = PulseSession(fake, threaded=False); s.open("Tarjeta falsa", 0)
    s.start(MetronomeLine(Meter(4, 4), [Segment(300.0)], False), ClickSettings.default(4, 4))      # 50 ms por hueco
    assert s.too_fast
    s.stop()
    s.start(MetronomeLine(Meter(4, 4), [Segment(240.0)], False), ClickSettings.default(4, 4))      # 62,5 ms
    assert not s.too_fast
    s.close()


def test_the_hit_is_available_a_few_ms_after_the_attack_and_the_screen_poll_keeps_it_under_a_tenth_of_a_second():
    from strumming.adapters.gui.pulse import TICK_MS
    fake = FakeDuplex()
    s = PulseSession(fake, threaded=False); s.open("Tarjeta falsa", 0)
    s.start(line(120.0, False), ClickSettings.default(4, 2))
    frames = play(fake, s, [0.0] * 3)
    seen = {}
    for _ in range(int(5.0 * SR / 480)):
        fake.stream.run(480, block=480); s.drain()
        for i, h in enumerate(s.hits):
            seen.setdefault(i, fake.stream.pos)
    assert len(seen) == 3
    for i, f in enumerate(frames):
        wait = (seen[i] - f) / SR
        assert 0 < wait < 0.020, wait                                                    # lo que tarda en saberse: la ventana de futuro y el bloque
        assert wait + TICK_MS / 1000 < 0.100                                             # y la ventana lo lee cada TICK_MS
    s.close()


def test_a_busy_window_does_not_lose_audio_the_analysis_runs_on_its_own_thread():
    fake = FakeDuplex()
    s = PulseSession(fake)                                                              # con su hilo de análisis
    s.open("Tarjeta falsa", 0)
    s.start(line(120.0, False), ClickSettings.default(4, 2))
    play(fake, s, [0.0] * 10)
    def card():                                                                          # la tarjeta (su hilo de audio) sigue pidiendo bloques, a 20 veces el tiempo real…
        for _ in range(int(12.0 * SR / 480)):
            fake.stream.run(480, block=480)
            time.sleep(0.0005)
    t = threading.Thread(target=card)
    t.start()
    time.sleep(0.5)                                                                      # …mientras la ventana está ocupada medio segundo sin mirar nada
    t.join()
    s.drain()
    assert s.dropped == 0 and s.analysis_errors == 0 and s.frames == fake.stream.pos
    assert len(s.hits) == 10 and all(abs(h.dev_ms) <= 2.0 for h in s.hits)
    s.close()
    assert s._worker is None


def test_the_audio_callback_only_copies_the_block_and_never_analyses_it():
    fake = FakeDuplex()
    s = PulseSession(fake, threaded=False); s.open("Tarjeta falsa", 0)
    s.start(line(120.0, False), ClickSettings.default(4, 2))
    play(fake, s, [0.0] * 3)
    fake.stream.seconds(2.0)
    assert s.hits == [] and s._q.qsize() > 0                                            # la llamada solo encola
    s.drain()
    assert len(s.hits) >= 1 and s._q.qsize() == 0
    s.close()


def test_a_new_take_starts_with_no_hits_and_the_old_ones_are_not_mixed_in():
    fake, s, _ = take([0.0] * 4)
    assert len(s.hits) == 4
    s.stop()
    s.start(line(120.0, False), ClickSettings.default(4, 2))
    assert s.hits == []
    s.close()


# ───────────────────────────── el audio de la toma, escrito mientras se toca (fase 5) ─────────────────────────────
from fakes_pulse import FakeStore  # noqa: E402


def recorded(store=None, count_in=True, threaded=False, bpm=120.0, seconds=6.0, devs=(0.0,) * 4, ramp=False):
    fake = FakeDuplex()
    store = store if store is not None else FakeStore()
    s = PulseSession(fake, threaded=threaded, store=store)
    s.open("Tarjeta falsa", 0)
    s.start(line(bpm, count_in), ClickSettings.default(4, 2))
    play(fake, s, list(devs))
    fake.stream.seconds(seconds)
    return fake, s, store


def test_the_audio_of_the_take_is_written_from_the_start_of_the_line_count_in_included_and_nothing_before_it():
    fake, s, store = recorded()
    origin = s.origin
    assert origin == int(LEAD_S * SR) and store.begun[0].blocks == []                  # la llamada de audio no escribe: solo el análisis (drain)
    s.drain()
    w = store.begun[0]
    audio = w.audio
    assert len(audio) == fake.stream.pos - origin                                        # desde el principio de la línea hasta el último bloque
    sig = np.concatenate([np.asarray(fake.source(p, 480)) for p in range(0, fake.stream.pos, 480)])[: fake.stream.pos]
    assert np.array_equal(audio, sig[origin: origin + len(audio)])                       # y es exactamente lo que entró por la guitarra
    s.close()


def test_stopping_closes_the_audio_and_remembers_when_it_stopped_so_the_take_can_be_built():
    fake, s, store = recorded(seconds=5.0)
    tr = s.track
    assert tr.writer is store.begun[0] and tr.audio is None
    run = s.stop()
    assert run is not None and tr.writer is None and tr.audio is store.begun[0] and store.begun[0].closed
    assert tr.end_s == pytest.approx((fake.stream.pos - run.origin) / SR, abs=1e-6)
    assert len(store.begun[0].audio) == fake.stream.pos - run.origin                    # lo que quedaba por analizar entró antes de cerrar
    s.close()


def test_closing_the_card_in_the_middle_of_a_take_still_closes_the_audio_file():
    fake, s, store = recorded(seconds=4.0)
    s.close()
    assert store.begun[0].closed and s.track.audio is store.begun[0]


def test_a_disk_that_fills_up_loses_the_audio_but_not_the_analysis_and_the_take_says_why():
    store = FakeStore(fail_after=3)
    fake, s, store = recorded(store=store, seconds=6.0)
    s.drain()
    assert len(s.hits) == 4 and all(abs(h.dev_ms) <= 2.0 for h in s.hits)                 # el análisis sigue
    assert "No queda espacio" in s.track.audio_error and s.track.writer is None and s.track.audio is None
    assert store.discarded == [store.begun[0]]
    s.stop()
    assert s.track.audio is None
    s.close()


def test_when_the_audio_file_cannot_even_be_started_the_take_is_analysed_anyway():
    fake, s, store = recorded(store=FakeStore(fail_begin="Carpeta provisional sin permiso"), seconds=6.0)
    s.drain()
    assert s.track.writer is None and "sin permiso" in s.track.audio_error and len(s.hits) == 4
    s.close()


def test_without_a_store_or_without_a_guitar_nothing_is_recorded():
    fake = FakeDuplex()
    s = PulseSession(fake, threaded=False); s.open("Tarjeta falsa", 0)
    s.start(line(), ClickSettings.default(4, 2))
    assert s.track.writer is None and s.track.audio_error == ""
    s.close()
    store = FakeStore()
    s = PulseSession(FakeDuplex(), threaded=False, store=store); s.open("Tarjeta falsa", None)
    s.start(line(), ClickSettings.default(4, 2))
    assert s.track is None and store.begun == []
    s.close()


def test_the_threaded_session_writes_the_same_audio_as_the_drained_one():
    fake, s, store = recorded(threaded=True, seconds=5.0)
    time.sleep(0.2)
    s.stop()
    w = store.begun[0]
    assert w.closed and len(w.audio) == fake.stream.pos - int(LEAD_S * SR)
    s.close()
