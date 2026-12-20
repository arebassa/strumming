import subprocess
from pathlib import Path
import numpy as np
import pytest
import soundfile as sf


@pytest.fixture(scope="session")
def tone_video(tmp_path_factory):
    """Vídeo de 4 s a 30 fps con un tono de 440 Hz."""
    d = tmp_path_factory.mktemp("media")
    out = d / "tone.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
         "testsrc=size=320x240:rate=30:duration=4", "-f", "lavfi", "-i",
         "sine=frequency=440:duration=4:sample_rate=44100",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(out)],
        check=True)
    return out


@pytest.fixture(scope="session")
def strum_video(tmp_path_factory):
    """Vídeo sintético: una 'mano' (rectángulo con textura de piel) sube y baja
    con ciclos de 0,5 s; el audio suena en todas las bajadas y solo en las
    subidas de los ciclos pares. Devuelve (ruta, verdad).
    """
    import cv2
    d = tmp_path_factory.mktemp("strum")
    fps, W, H, dur, T = 30, 640, 360, 8.0, 0.5
    rng = np.random.default_rng(1)
    tex = rng.integers(-25, 25, (140, 140, 1)).astype(np.int16)
    base = np.array([150, 170, 225], dtype=np.int16)  # BGR tono piel
    hand = np.clip(base + tex, 0, 255).astype(np.uint8)
    silent = d / "silent.mp4"
    vw = cv2.VideoWriter(str(silent), cv2.VideoWriter_fourcc(*"mp4v"), fps, (W, H))
    bg = np.full((H, W, 3), 70, np.uint8)
    for i in range(int(dur * fps)):
        t = i / fps
        y = int(H / 2 + 90 * np.sin(2 * np.pi * t / T)) - 70
        f = bg.copy()
        f[y:y + 140, 250:390] = hand
        vw.write(f)
    vw.release()
    sr = 44100
    audio = np.zeros(int(dur * sr), dtype=np.float32)
    truth = []
    n = 0
    while n * T + T < dur - 0.2:
        tdown, tup = n * T, n * T + T / 2  # instantes de máxima velocidad
        for tt, direction, sounds in ((tdown, "down", True), (tup, "up", n % 2 == 0)):
            if tt < 0.3:
                continue
            truth.append((tt, direction, "sonoro" if sounds else "fantasma"))
            if sounds:
                i0 = int(tt * sr)
                m = int(0.12 * sr)
                audio[i0:i0 + m] += (rng.normal(0, 1, m) * np.exp(-np.arange(m) / (0.02 * sr))).astype(np.float32) * 0.8
        n += 1
    wav = d / "a.wav"
    sf.write(wav, audio, sr)
    out = d / "strum.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(silent), "-i", str(wav),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(out)], check=True)
    return out, truth


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch):
    """Los ajustes (QSettings) y las copias de seguridad de las pruebas no tocan los del usuario."""
    monkeypatch.setenv("STRUMMING_BACKUP_DIR", str(tmp_path / "backups"))
    try:
        from PySide6.QtCore import QSettings
        from PySide6.QtWidgets import QApplication
    except ImportError:
        yield
        return
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "cfg"))
    QApplication.setOrganizationName("strumming-test")
    QApplication.setApplicationName("t")
    yield


@pytest.fixture(autouse=True)
def no_real_audio_card(monkeypatch, request):
    """Ninguna prueba abre la tarjeta de audio de verdad (ni la cambia de sitio): sin tarjetas, salvo las del módulo que prueba el adaptador
    y las falsas que ponen las pruebas del modo «Pulso»."""
    if request.module.__name__.endswith("test_portaudio_duplex"):
        yield
        return
    from strumming.adapters import portaudio_duplex as pa
    from strumming.application.errors import AudioError

    def refuse(self, card, in_channel, callback):
        raise AudioError("En las pruebas no se abre ninguna tarjeta de audio de verdad.")

    monkeypatch.setattr(pa.PortAudioDuplex, "cards", lambda self: [])
    monkeypatch.setattr(pa.PortAudioDuplex, "open", refuse)
    yield


@pytest.fixture(autouse=True)
def no_real_take_folders(monkeypatch, tmp_path):
    """Las pruebas del modo «Pulso» no escriben tomas en la carpeta del usuario ni abren un diálogo para elegirla: la propuesta apunta a una
    carpeta de la prueba y preguntar es un error (la prueba que lo necesite lo sustituye)."""
    try:
        from strumming.adapters.gui import pulse
    except ImportError:
        yield
        return

    def refuse(*_a, **_k):
        raise AssertionError("La prueba abrió un diálogo para elegir la carpeta de tomas: tiene que decidirla antes (ajuste «pulso/takes_folder»).")

    def refuse_confirm(*_a, **_k):
        raise AssertionError("La prueba abrió un diálogo de confirmación: tiene que contestarlo ella (sustituye `PulseReview._confirm`).")

    def refuse_finder(*_a, **_k):
        raise AssertionError("La prueba abrió el Finder de verdad: tiene que sustituir `MacDesktop.reveal`.")

    from strumming.adapters import macos_desktop
    from strumming.adapters.gui import pulse_review
    monkeypatch.setattr(pulse, "default_folder", lambda: str(tmp_path / "Documentos" / "Strumming" / "Tomas"))
    monkeypatch.setattr(pulse.PulseController, "_ask_folder", refuse)
    monkeypatch.setattr(pulse.PulseController, "_choose_folder", refuse)
    monkeypatch.setattr(pulse_review.PulseReview, "_confirm", refuse_confirm)
    monkeypatch.setattr(macos_desktop.MacDesktop, "reveal", refuse_finder)
    yield
