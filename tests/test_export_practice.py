"""Exportar con los stems elegidos (fase 8) y la subida progresiva completa (fase 9), con ffmpeg y rubberband de verdad."""
import json
import subprocess
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from strumming import bootstrap
from strumming.application.export_practice import ExportPractice, RampStep
from strumming.domain import quality as Q

SR = 44100


def sine_wav(path, freq, seconds, amp=0.4):
    t = np.arange(int(seconds * SR)) / SR
    x = (amp * np.sin(2 * np.pi * freq * t)).astype(np.float32)
    sf.write(str(path), np.stack([x, x], 1), SR)
    return path


def freq_of(x):
    x = x[:, 0] if x.ndim > 1 else x
    return np.abs(np.fft.rfft(x * np.hanning(len(x)))).argmax() * SR / len(x)


def streams(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    return {s["codec_type"]: float(s.get("duration") or 0) for s in json.loads(out)["streams"]}


def decode(path, tmp):
    wav = tmp / "d.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(path), "-vn", "-ac", "2", "-ar", str(SR), str(wav)], check=True)
    return sf.read(str(wav), dtype="float32")[0]


@pytest.fixture()
def song(tmp_path):
    v = tmp_path / "song.mp4"                       # imagen y un tono de 220 Hz (la «mezcla original»)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=160x120:rate=30:duration=6", "-f", "lavfi", "-i",
                    "sine=frequency=220:duration=6:sample_rate=44100", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(v)], check=True)
    return v


def test_export_uses_only_the_chosen_stems_at_their_volumes(song, tmp_path):
    guitar, voice = sine_wav(tmp_path / "guitar.wav", 440, 6), sine_wav(tmp_path / "vocals.wav", 880, 6)
    sv = bootstrap.services()
    out = sv.export_video.run(song, tmp_path / "o.mp4", speed=1.0, start=1.0, end=4.0, stem_mix={guitar: 1.0, voice: 0.0}, quality=Q.FAST)
    x = decode(out, tmp_path)
    assert abs(freq_of(x[SR // 2: SR * 2]) - 440) < 10                      # suena el stem de guitarra, no la mezcla original (220 Hz)
    out2 = sv.export_video.run(song, tmp_path / "o2.mp4", speed=1.0, start=1.0, end=4.0, stem_mix={guitar: 0.2, voice: 1.0}, quality=Q.FAST)
    y = decode(out2, tmp_path)[SR // 2: SR * 2]
    assert abs(freq_of(y) - 880) < 10 and 0.15 < np.abs(y).max() < 0.55      # la voz manda; el volumen de la guitarra pesa menos


def test_export_with_stems_is_slowed_keeping_the_pitch(song, tmp_path):
    guitar = sine_wav(tmp_path / "guitar.wav", 440, 6)
    out = bootstrap.services().export_video.run(song, tmp_path / "o.mp4", speed=0.5, start=0.0, end=2.0, stem_mix={guitar: 1.0}, quality=Q.FAST)
    s = streams(out)
    assert abs(s["video"] - 4.0) < 0.15 and abs(s["audio"] - 4.0) < 0.15      # 2 s del original a la mitad de velocidad
    assert abs(freq_of(decode(out, tmp_path)[SR: SR * 3]) - 440) < 10        # el tono no baja


def test_export_without_stems_is_unchanged(song, tmp_path):
    out = bootstrap.services().export_video.run(song, tmp_path / "o.mp4", speed=1.0, start=0.0, end=2.0, quality=Q.FAST)
    assert abs(freq_of(decode(out, tmp_path)[SR // 2: SR * 2]) - 220) < 10


def test_ramp_export_repeats_each_step_its_laps_with_continuous_audio(song, tmp_path):
    guitar = sine_wav(tmp_path / "guitar.wav", 440, 6)
    steps = [RampStep(100, 2), RampStep(50, 1)]
    seen = []
    out = bootstrap.services().export_practice.run(song, tmp_path / "ramp.mp4", steps, start=0.0, end=2.0, stem_mix={guitar: 1.0},
                                                   quality=Q.FAST, progress=lambda f, m: seen.append((f, m)))
    expected = ExportPractice.duration(steps, 2.0)                           # 2 vueltas de 2 s + 1 vuelta de 4 s
    assert expected == pytest.approx(8.0)
    s = streams(out)
    assert abs(s["video"] - expected) < 0.2 and abs(s["audio"] - expected) < 0.2
    assert abs(s["video"] - s["audio"]) < 0.1                                # imagen y sonido terminan juntos
    x = decode(out, tmp_path)
    assert abs(freq_of(x[SR // 2: SR * 3]) - 440) < 10                       # a 100 % suena el stem
    assert abs(freq_of(x[SR * 5: SR * 7]) - 440) < 10                        # y el tono se mantiene a la mitad de velocidad
    assert max(f for f, _ in seen) == 1.0 and any("Escalón 2 de 2 (50 %)" in m for _, m in seen)
    assert not list(tmp_path.glob("*.part.mp4"))


def test_ramp_export_draws_the_layer_of_each_step_and_mixes_the_click(song, tmp_path):
    called = {100: 0, 50: 0}

    def layer(pct):
        def render(i, t):
            called[pct] += 1
            return None
        return render
    steps = [RampStep(100, 1, layer(100)), RampStep(50, 1, layer(50))]
    out = bootstrap.services().export_practice.run(song, tmp_path / "ramp.mp4", steps, start=0.0, end=1.0, click=[(0.5, "clic", 100)],
                                                   quality=Q.FAST)
    assert called[100] == 30 and called[50] == 60                            # 1 s a 30 fps; a la mitad de velocidad, el doble de fotogramas
    assert abs(streams(out)["video"] - 3.0) < 0.2
    x = decode(out, tmp_path)
    assert np.abs(x).max() > 0.05                                            # suena el audio original y el clic encima


def test_ramp_export_needs_steps_and_a_real_span(song, tmp_path):
    sv = bootstrap.services()
    with pytest.raises(ValueError):
        sv.export_practice.run(song, tmp_path / "x.mp4", [], start=0.0, end=1.0)
    with pytest.raises(ValueError):
        sv.export_practice.run(song, tmp_path / "x.mp4", [RampStep(100, 1)], start=3.0, end=3.0)


def test_ramp_export_can_be_cancelled(song, tmp_path):
    import threading
    from strumming.application.errors import Cancelled
    ev = threading.Event(); ev.set()
    with pytest.raises(Cancelled):
        bootstrap.services().export_practice.run(song, tmp_path / "x.mp4", [RampStep(100, 1)], start=0.0, end=1.0, cancel=ev, quality=Q.FAST)
    assert not (tmp_path / "x.mp4").exists()


def test_several_pieces_play_in_order_each_with_its_own_span_and_speed(song, tmp_path):
    from strumming.application.export_practice import Piece
    guitar = sine_wav(tmp_path / "guitar.wav", 440, 6)
    seen = []
    pieces = [Piece(0.0, 1.0, 100, 1, None, "Verso"), Piece(2.0, 4.0, 50, 1, None, "Estribillo"), Piece(0.0, 1.0, 100, 2, None, "Verso")]
    expected = ExportPractice.pieces_duration(pieces)                        # 1 + 4 + 2 s
    assert expected == pytest.approx(7.0)
    out = bootstrap.services().export_practice.run_pieces(song, tmp_path / "multi.mp4", pieces, stem_mix={guitar: 1.0}, quality=Q.FAST,
                                                          progress=lambda f, m: seen.append(m))
    s = streams(out)
    assert abs(s["video"] - expected) < 0.2 and abs(s["audio"] - expected) < 0.2 and abs(s["video"] - s["audio"]) < 0.1
    assert any(m.startswith("Estribillo") for m in seen) and any(m.startswith("Verso") for m in seen)
    assert abs(freq_of(decode(out, tmp_path)[SR * 2: SR * 4]) - 440) < 10      # el tono se mantiene también en la parte ralentizada


def test_pieces_need_something_to_export(song, tmp_path):
    from strumming.application.export_practice import Piece
    sv = bootstrap.services()
    with pytest.raises(ValueError):
        sv.export_practice.run_pieces(song, tmp_path / "x.mp4", [])
    with pytest.raises(ValueError):
        sv.export_practice.run_pieces(song, tmp_path / "x.mp4", [Piece(2.0, 2.0)])
