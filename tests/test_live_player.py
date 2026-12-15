import numpy as np

from strumming.application.live_player import LivePlayer
from tests.fakes_practice import FakeStretcher, ramp_track

SR = 100          # frecuencia de muestreo pequeña: las pruebas son rápidas y los instantes, exactos


def make(seconds=20.0, latency=0, **kw):
    st = FakeStretcher(latency)
    p = LivePlayer(st, {"guitar": ramp_track(seconds, SR), "vocals": ramp_track(seconds, SR) * 0.5}, SR, **kw)
    p.set_gains({"guitar": 1.0})
    return p, st


def run(p, seconds):
    out = []
    for _ in range(int(seconds * SR / 50)):
        out.append(p.render(50))
    return np.concatenate(out)


def test_silent_until_played_and_position_follows_speed():
    p, _ = make()
    assert not p.render(50).any() and p.position == 0.0
    p.play(); p.set_speed(0.5)
    run(p, 4.0)                                      # 4 s reales a la mitad de velocidad = 2 s de canción
    assert abs(p.position - 2.0) < 0.05


def test_stretches_the_audio_not_just_the_clock():
    p, _ = make()
    p.set_speed(0.5); p.play()
    y = run(p, 4.0)[:, 0]
    assert abs(y[-1] - 2.0) < 0.1                    # a los 4 s de salida suena lo que hay en el segundo 2 de la canción
    assert abs(y[len(y) // 2] - 1.0) < 0.1


def test_speed_can_change_while_playing():
    p, _ = make()
    p.play(); p.set_speed(0.5); run(p, 2.0)          # 1 s de canción
    p.set_speed(1.0); run(p, 2.0)                    # +2 s
    assert abs(p.position - 3.0) < 0.1


def test_gains_mix_the_chosen_stems_only():
    p, _ = make()
    p.set_gains({"guitar": 0.0, "vocals": 1.0}); p.play()
    run(p, 1.0)                                      # deja pasar el pequeño ajuste de volumen
    y = run(p, 1.0)[:, 0]
    assert abs(y[-1] - 0.5 * p.position) < 0.2       # solo suena el stem de la voz (valor = mitad del instante)


def test_gain_change_is_smooth_not_a_step():
    p, _ = make()
    p.set_gains({"guitar": 0.0}); p.play(); run(p, 0.5)
    p.set_gains({"guitar": 1.0})
    y = p.render(50)[:, 0]
    d = np.diff(y)
    assert (d >= -1e-6).all() and y[0] < y[-1]       # sube de forma gradual dentro del bloque


def test_loop_wraps_and_counts_laps():
    p, _ = make(30.0)
    p.set_loop((5.0, 9.0)); p.seek(5.0); p.play()
    y = run(p, 13.0)[100:, 0]                          # (sin el primer instante, el del ajuste de volumen) 13 s a velocidad normal: 3 vueltas completas y un poco
    assert p.wraps == 3
    assert 5.0 <= p.position <= 9.0
    assert y.min() >= 4.9 and y.max() <= 9.05        # nunca suena fuera del bucle


def test_loop_wraps_at_other_speeds():
    p, _ = make(30.0)
    p.set_loop((2.0, 4.0)); p.set_speed(0.5); p.seek(2.0); p.play()
    run(p, 9.0)                                       # 9 s reales = 4,5 s de canción = 2 vueltas de 2 s y un cuarto
    assert p.wraps == 2


def test_seek_and_pause():
    p, _ = make()
    p.play(); run(p, 2.0)
    p.pause()
    assert not p.render(50).any()
    p.seek(10.0); p.play()
    y = run(p, 0.5)[:, 0]
    assert abs(y[10] - 10.0) < 0.3 and abs(p.position - 10.5) < 0.1


def test_end_of_song_stops():
    p, _ = make(3.0)
    p.play(); run(p, 5.0)
    assert p.ended and not p.playing and p.position == p.duration
    p.play()                                          # al volver a pulsar, empieza otra vez
    assert not p.ended and p.position == 0.0


def test_position_discounts_stretcher_latency():
    p, _ = make(latency=50)                           # 0,5 s de retraso
    p.play(); run(p, 3.0)
    assert abs(p.position - 2.5) < 0.1
    assert abs(p.latency_s - 0.5) < 1e-9


def _click_wave(sound):
    return np.ones(5, np.float32)


def test_clicks_fall_on_the_grid_at_any_speed():
    p, _ = make(20.0, click_wave=_click_wave)
    p.set_gains({"guitar": 0.0, "click": 1.0}); p.set_clicks([(1.0, "a", 100), (2.0, "a", 100), (3.0, "a", 100)])
    p.set_speed(0.5); p.play()
    y = run(p, 8.0)[:, 0]
    hits = np.flatnonzero(np.diff((y > 0.5).astype(int)) == 1) + 1
    assert [round(h / SR, 1) for h in hits] == [2.0, 4.0, 6.0]      # a la mitad de velocidad, el doble de separados


def test_clicks_off_when_their_gain_is_zero():
    p, _ = make(click_wave=_click_wave)
    p.set_gains({"guitar": 0.0, "click": 0.0}); p.set_clicks([(1.0, "a", 100)]); p.play()
    assert not run(p, 3.0).any()


def test_clicks_repeat_each_lap_of_the_loop():
    p, _ = make(20.0, click_wave=_click_wave)
    p.set_gains({"guitar": 0.0, "click": 1.0}); p.set_clicks([(6.0, "a", 100)])
    p.set_loop((5.0, 8.0)); p.seek(5.0); p.play()
    y = run(p, 9.0)[:, 0]
    hits = np.flatnonzero(np.diff((y > 0.5).astype(int)) == 1) + 1
    assert [round(h / SR) for h in hits] == [1, 4, 7]               # el clic del segundo 6 en cada vuelta


def test_count_in_plays_clicks_then_the_song_starts():
    p, _ = make(20.0, click_wave=_click_wave)
    p.set_gains({"guitar": 1.0}); p.seek(4.0)
    p.count_in([(0.0, "a", 100), (0.5, "a", 100), (1.0, "a", 100), (1.5, "a", 100)], 2.0); p.play()
    y = run(p, 4.0)[:, 0]
    assert abs(p.position - 6.0) < 0.1                              # 2 s de cuenta atrás + 2 s de canción desde el 4
    assert y[: 2 * SR].max() <= 1.0 + 1e-6 and y[: 2 * SR].min() >= 0            # solo clics (unos), sin la canción
    assert abs(y[3 * SR] - 5.0) < 0.3                                # luego suena el segundo 5 de la canción
    hits = np.flatnonzero(np.diff((y[:2 * SR] > 0.1).astype(int)) == 1) + 1
    assert [round(h / SR, 1) for h in hits] == [0.5, 1.0, 1.5]      # el primero cae en la muestra 0 (sin flanco)


def test_pause_cancels_the_count_in():
    p, _ = make(click_wave=_click_wave)
    p.count_in([(0.0, "a", 100)], 2.0); p.play(); p.pause()
    assert not p.render(50).any()
