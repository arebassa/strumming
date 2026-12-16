"""Modo de repetición: sin repetir · repetir todo el vídeo · bucle de tramo."""
from PySide6.QtMultimedia import QMediaPlayer

from test_speed_indicator import make_window


def test_click_cycles_off_all_and_a_loop_takes_over_and_gives_back(tmp_path):
    w = make_window(tmp_path)
    assert w._repeat_mode() == "off" and "Sin repetir" in w.btn_repeat.toolTip()
    w.btn_repeat.click(); assert w._repeat_mode() == "all" and "todo el vídeo" in w.btn_repeat.toolTip()
    w.timeline.loop = (5.0, 9.0)                                   # crear un tramo: pasa solo a «bucle»
    assert w._repeat_mode() == "loop" and "repetir todo" in w.btn_repeat.toolTip()
    w.btn_repeat.click()                                           # quita el bucle y vuelve a «repetir todo»
    assert w.timeline.loop is None and w._repeat_mode() == "all"
    w.btn_repeat.click(); assert w._repeat_mode() == "off"
    w.close()


def test_key_L_clears_the_loop_and_keeps_the_previous_mode(tmp_path):
    w = make_window(tmp_path)
    w.repeat_all = True; w.timeline.loop = (1.0, 2.0)
    w._clear_loop()
    assert w._repeat_mode() == "all"
    w.close()


def test_end_of_video_restarts_only_when_repeating_all(tmp_path):
    w = make_window(tmp_path)
    calls = []
    w.player.setPosition = lambda ms: calls.append(("pos", ms)); w.player.play = lambda: calls.append("play")
    w.player.pause = lambda: calls.append("pause")
    w._media_status(QMediaPlayer.EndOfMedia); assert calls == [("pos", 0), "pause"]   # sin repetir: se para en el primer fotograma (no en negro)
    calls.clear()
    w.repeat_all = True
    w._media_status(QMediaPlayer.EndOfMedia); assert calls == [("pos", 0), "play"]    # repetir todo: vuelve a empezar
    calls.clear(); w.timeline.loop = (1.0, 2.0)
    w._media_status(QMediaPlayer.EndOfMedia); assert calls == []                      # con bucle manda el bucle
    w._media_status(QMediaPlayer.LoadedMedia); assert calls == []
    w.close()


def test_dots_show_the_mode(tmp_path):
    w = make_window(tmp_path)
    assert w.repeat_dots.text().count("●") == 3 and w.repeat_dots.text().count("#8d919b") == 1
    w.btn_repeat.click(); assert "#5b8def" in w.repeat_dots.text()
    w.timeline.loop = (1.0, 2.0); assert "#f0a020" in w.repeat_dots.text()
    w.close()
