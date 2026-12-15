"""El archivo ralentizado queda alineado con el original (imagen y sonido), para marcar acordes a cualquier velocidad."""
import subprocess

import cv2
import numpy as np
import pytest
import soundfile as sf

from strumming.slowdown import slow_video

SR = 44100
EVENTS = [1.0, 2.5, 4.0]          # destello de imagen y clic de audio en el mismo instante
TOL = 0.030                        # 30 ms en tiempo original: sobra para marcar cambios de acorde


def _make(path, wav):
    y = np.zeros(6 * SR, dtype=np.float32)
    for t in EVENTS:
        n = int(0.01 * SR); i = int(t * SR)
        y[i:i + n] = 0.8 * np.sin(2 * np.pi * 1500 * np.arange(n) / SR)
    sf.write(wav, y, SR)
    expr = "+".join(f"between(T,{t:.4f},{t + 0.0334:.4f})" for t in EVENTS)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=160x120:r=30:d=6",
                    "-i", str(wav), "-vf", f"geq=lum='if({expr},255,0)':cb=128:cr=128", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)], check=True)


def _events(path, tmp_path):
    cap = cv2.VideoCapture(str(path)); lum = []; times = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        times.append(cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0 - 0.0)      # instante real del fotograma (el archivo puede ser de fps variable)
        lum.append(f.mean())
    lum = np.array(lum)
    video = [times[i] for i in range(len(lum)) if lum[i] > 128 and (i == 0 or lum[i - 1] <= 128)]
    wav = tmp_path / "o.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(SR), str(wav)], check=True)
    y, _ = sf.read(wav)
    e = np.abs(y); audio = []; i = 0
    while i < len(e):
        if e[i] > 0.3:
            audio.append(i / SR); i += int(0.15 * SR)
        else:
            i += 1
    return video, audio


@pytest.mark.parametrize("speed", [0.5, 0.75])
def test_slowed_file_stays_aligned_with_original(tmp_path, speed):
    src = tmp_path / "src.mp4"
    _make(src, tmp_path / "a.wav")
    out = slow_video(src, speed, cache_dir=tmp_path / "cache")
    video, audio = _events(out, tmp_path)
    assert len(video) == len(audio) == len(EVENTS)
    for t, v, a in zip(EVENTS, video, audio):
        assert abs(v * speed - t) < TOL        # la imagen vuelve a su instante original
        assert abs(a * speed - t) < TOL        # y el sonido también
