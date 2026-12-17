"""Tras cambiar el vídeo del reproductor el fotograma no desaparece: se queda en pausa mostrando el de la posición (reproductor real)."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import time

from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtWidgets import QApplication

from strumming.adapters.gui.main import MainWindow
from support import slow_video


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        QApplication.processEvents(); time.sleep(0.01)


def window_with_video(tone_video):
    QApplication.instance() or QApplication([])
    w = MainWindow(); w.resize(900, 700); w.show()
    frames = []
    w.vv.video_item.videoSink().videoFrameChanged.connect(lambda f: frames.append((f.isValid(), f.startTime() / 1e6)))
    w.open_video(tone_video); pump(1.5)
    return w, frames


def test_changing_the_video_leaves_the_player_paused_showing_the_frame_of_that_position(tone_video):
    w, frames = window_with_video(tone_video)
    assert frames and frames[-1][0]                                              # al abrir ya hay un fotograma válido
    frames.clear()
    w.set_media(tone_video, 2000); pump(1.5)                                     # (lo que hacen el render lento, el 100 %, Práctica…)
    assert w.player.playbackState() == QMediaPlayer.PausedState
    assert frames and frames[-1][0] and abs(frames[-1][1] - 2.0) < 0.2           # un fotograma válido de ~2 s, no uno vacío (negro)
    w.close()


def test_switching_to_another_file_keeps_the_position_and_the_frame(tone_video, tmp_path):
    """Con otro archivo (el renderizado a 50 %, de 8 s) Qt descarta un `setPosition` hecho antes de que cargue: el vídeo empezaba en 0."""
    w, frames = window_with_video(tone_video)
    slow = slow_video(tone_video, 0.5, cache_dir=tmp_path / "cache")
    frames.clear()
    w.set_media(slow, 4000)
    assert w.player.mediaStatus() == QMediaPlayer.LoadingMedia and w.orig_pos() == 4.0 * w.media_speed       # mientras carga, el punto pedido
    pump(1.5)
    assert w.player.playbackState() == QMediaPlayer.PausedState and w.player.position() == 4000
    assert frames and frames[-1][0] and abs(frames[-1][1] - 4.0) < 0.2                                       # el fotograma de los 4 s, no el primero
    w.close()


def test_switching_to_another_file_can_keep_playing_from_that_position(tone_video, tmp_path):
    w, frames = window_with_video(tone_video)
    slow = slow_video(tone_video, 0.5, cache_dir=tmp_path / "cache")
    w.set_media(slow, 4000, play=True)
    end = time.time() + 5
    while not (w.player.playbackState() == QMediaPlayer.PlayingState and w.player.position() > 0) and time.time() < end:
        pump(0.01)
    assert w.player.playbackState() == QMediaPlayer.PlayingState and 3900 <= w.player.position() < 4600      # arranca en los 4 s, no en 0
    w.close()


def test_the_playhead_does_not_jump_to_the_start_while_the_new_file_loads(tone_video, tmp_path):
    w, frames = window_with_video(tone_video)
    slow = slow_video(tone_video, 0.5, cache_dir=tmp_path / "cache")
    w.player.setPosition(2000); pump(0.5)
    w._advance(2.0)                                                              # la línea de tiempo está en los 2 s
    seen = []
    orig = w.timeline.set_playhead
    w.timeline.set_playhead = lambda t, _o=orig: (seen.append(t), _o(t))         # antes de cambiar: `setSource` avisa de la posición 0 al instante
    w.media_speed = 0.5; w.set_media(slow, 4000)                                 # (como al elegir el 50 %)
    pump(1.5)
    assert seen and min(seen) > 1.5                                              # nunca pasó por 0 de camino a los 2 s
    w.close()


def test_opening_another_video_over_the_current_one_shows_its_first_frame(tone_video):
    w, frames = window_with_video(tone_video)
    frames.clear()
    w.open_video(tone_video); pump(1.5)
    assert frames and frames[-1][0]
    w.close()


def test_back_to_100_percent_keeps_the_position_and_the_frame(tone_video):
    w, frames = window_with_video(tone_video)
    w.orig_pos = lambda: 1.5
    w.speed.setValue(100); frames.clear()
    w.apply_speed(); pump(1.5)
    assert w.media_speed == 1.0 and frames and frames[-1][0] and abs(frames[-1][1] - 1.5) < 0.2
    w.close()


def test_when_the_video_ends_it_goes_back_to_the_first_frame_instead_of_black(tone_video):
    w, frames = window_with_video(tone_video)
    w.player.setPosition(3500); w.player.play(); frames.clear()
    end = time.time() + 6
    while w.player.playbackState() == QMediaPlayer.PlayingState and time.time() < end:
        pump(0.05)
    pump(1.0)
    assert w.player.playbackState() == QMediaPlayer.PausedState and w.player.position() < 300     # vuelve al principio, en pausa
    assert frames and frames[-1][0] and frames[-1][1] < 0.3                                       # y enseña el primer fotograma, no uno vacío
    w.close()
