import subprocess
import numpy as np
import soundfile as sf
from strumming.slowdown import slow_video


def duration(p):
    return float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(p)], capture_output=True, text=True).stdout)


def dominant_freq(video, tmp_path):
    wav = tmp_path / "x.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vn", str(wav)], check=True)
    y, sr = sf.read(wav)
    if y.ndim > 1:
        y = y.mean(axis=1)
    y = y[sr:-sr]
    spec = np.abs(np.fft.rfft(y * np.hanning(len(y))))
    return np.argmax(spec) * sr / len(y)


def test_slowdown_duration_and_pitch(tone_video, tmp_path):
    out = slow_video(tone_video, 0.5, cache_dir=tmp_path / "c")
    assert abs(duration(out) - 8.0) < 0.3
    assert abs(dominant_freq(out, tmp_path) - 440) < 5


def test_cache_reused(tone_video, tmp_path):
    c = tmp_path / "c"
    a = slow_video(tone_video, 0.7, cache_dir=c)
    m = a.stat().st_mtime_ns
    b = slow_video(tone_video, 0.7, cache_dir=c)
    assert a == b and b.stat().st_mtime_ns == m

