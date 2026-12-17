"""La pastilla de velocidad como desplegable (PRD 0005): el original y las velocidades que el vídeo ya tiene en la caché; elegir una la aplica al
momento, en el mismo punto de la canción y sonando si sonaba (sin pantalla; el menú se abre y se elige sin ratón)."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import time
from pathlib import Path

import pytest
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtWidgets import QApplication, QToolButton

import strumming.application.slow_video as slow_module
from strumming import bootstrap
from strumming.adapters.gui.main import MODE_FAST, MainWindow
from strumming.domain import quality as Q
from strumming.domain.models import DOWN, SONORO, Analysis, Grid, Strum
from support import slow_video

OTHER = "Otra velocidad…"


@pytest.fixture
def cache(tmp_path, monkeypatch):
    """La caché de renderizados de la prueba, no la del usuario."""
    c = tmp_path / "cache"; c.mkdir()
    monkeypatch.setattr(slow_module, "DEFAULT_CACHE", c)
    return c


def render(w, speed, quality=None):
    """Deja en la caché un renderizado falso del vídeo abierto a esa velocidad (con la calidad de la ventana, salvo que se diga otra)."""
    f = bootstrap.services().slow_video.cache_file(w.video, speed, quality=quality or w.quality)
    f.write_bytes(b"x")
    return f


@pytest.fixture
def win(tmp_path, cache, monkeypatch):
    """Una ventana con un vídeo falso y un análisis; `set_media` solo anota lo que se le pide: (archivo, milisegundos, ¿sonando?)."""
    QApplication.instance() or QApplication([])
    w = MainWindow(); w.resize(1000, 800)
    v = tmp_path / "v.mp4"; v.write_bytes(b"x"); w.video = v
    sts = [Strum(1.0 + 0.25 * i, SONORO, DOWN) for i in range(40)]
    w.set_analysis(Analysis(str(v), 16.0, 30.0, sts, grid=Grid(120.0, 4, 1.0, 2, anchored=True)))
    w.orig_pos = lambda: 3.0
    w.loaded = []
    monkeypatch.setattr(w, "set_media", lambda path, ms=0, play=False: w.loaded.append((Path(path), ms, play)))
    w.show()
    w._update_speed_ui()
    yield w
    w.cutter.cuts = None                                                       # sin recortes sin aplicar: si no, cerrar pregunta si se descartan
    w.close()


def entries(w):
    """Lo que enseña el desplegable al abrirse: (texto, marcada) de cada entrada."""
    w.speed_menu.menu.aboutToShow.emit()
    return [(a.text(), a.isChecked()) for a in w.speed_menu.menu.actions() if not a.isSeparator()]


def pick(w, text):
    next(a for a in w.speed_menu.menu.actions() if a.text() == text).trigger()


# ---------------------------------------------------------------- qué ofrece
def test_in_quality_mode_with_a_video_the_pill_opens_a_menu(win):
    assert win.speed_pill.menu() is win.speed_menu.menu and win.speed_pill.popupMode() == QToolButton.InstantPopup
    assert "renderizada" in win.speed_pill.toolTip() and "Ralentizar" in win.speed_pill.toolTip()


def test_the_menu_offers_100_and_the_cached_speeds_from_fastest_to_slowest_and_ends_with_other_speed(win):
    for s in (0.6, 0.75, 1.25):
        render(win, s)
    assert entries(win) == [("125 %", False), ("100 %", True), ("75 %", False), ("60 %", False), (OTHER, False)]
    assert win.speed_menu.menu.actions()[-2].isSeparator()                    # «Otra velocidad…» va aparte, al final


def test_the_checked_entry_is_the_speed_playing_now_even_if_it_is_no_longer_in_the_cache(win):
    win.media_speed = 0.6; win._update_speed_ui()                              # suena el 60 % pero la caché se vació
    assert entries(win) == [("100 %", False), ("60 %", True), (OTHER, False)]


def test_the_list_is_read_every_time_the_menu_opens(win):
    assert entries(win) == [("100 %", True), (OTHER, False)]
    f = render(win, 0.5)
    assert ("50 %", False) in entries(win)
    f.unlink()
    assert ("50 %", False) not in entries(win)


def test_only_renders_with_the_current_quality_are_offered(win):
    other = Q.BALANCED if win.quality != Q.BALANCED else Q.FAST
    render(win, 0.5, other); render(win, 0.8)
    assert [t for t, _c in entries(win)] == ["100 %", "80 %", OTHER]             # «Aplicar» renderizaría el 50 % otra vez con esta calidad


# ---------------------------------------------------------------- elegir
def test_choosing_a_cached_speed_loads_that_render_at_the_same_point_and_the_box_follows(win):
    f = render(win, 0.6)
    win.speed.setValue(75)                                                     # una velocidad pedida sin aplicar…
    assert win._pending_speed() == 0.75
    entries(win); pick(win, "60 %")
    assert win.loaded == [(f, int(3.0 / 0.6 * 1000), False)]                   # 3 s del original son 5 s del archivo a 60 %
    assert win.media_speed == 0.6 and win.speed.value() == 60 and win._pending_speed() is None      # …ya no está pendiente
    assert win.speed_pill.text() == "60 %" and win.status.text() == "Reproduciendo a 60 % (tono conservado)"


def test_choosing_100_goes_back_to_the_original_file(win):
    render(win, 0.6)
    entries(win); pick(win, "60 %")
    win.loaded.clear()
    entries(win); pick(win, "100 %")
    assert win.loaded == [(win.video, 3000, False)]
    assert win.media_speed == 1.0 and win.speed.value() == 100 and win.speed_pill.text() == "100 %"
    assert win.status.text() == "Reproduciendo a 100 % (el vídeo original)"


@pytest.mark.parametrize("state, keeps_playing", [(QMediaPlayer.PlayingState, True), (QMediaPlayer.PausedState, False), (QMediaPlayer.StoppedState, False)])
def test_it_keeps_playing_if_it_was_playing_and_stays_paused_otherwise(win, state, keeps_playing):
    render(win, 0.6)
    win.player.playbackState = lambda: state
    entries(win); pick(win, "60 %")
    assert [play for _p, _ms, play in win.loaded] == [keeps_playing]


def test_choosing_the_speed_that_is_already_playing_does_nothing(win):
    entries(win); pick(win, "100 %")
    assert win.loaded == [] and win.media_speed == 1.0


def test_other_speed_goes_to_slowdown(win):
    win.set_workmode("marcar")
    entries(win); pick(win, OTHER)
    assert win.workmode == "ralentizar" and win.loaded == []


def test_if_the_render_is_gone_when_chosen_it_says_so_and_changes_nothing(win):
    f = render(win, 0.6)
    entries(win); f.unlink()                                                   # alguien vació la caché con el menú abierto
    pick(win, "60 %")
    assert win.loaded == [] and win.media_speed == 1.0 and "ya no está en la caché" in win.status.text()


def test_with_a_task_running_nothing_changes(win):
    render(win, 0.6)
    entries(win)
    win.tasks.active = True                                                    # empezó una tarea con el menú abierto
    pick(win, "60 %")
    assert win.loaded == [] and win.media_speed == 1.0 and "tarea en curso" in win.status.text()


# ---------------------------------------------------------------- cuándo no se despliega
@pytest.mark.parametrize("state", ["fast", "practice", "task", "cuts", "no video"])
def test_when_the_speed_cannot_be_changed_this_way_the_pill_goes_to_slowdown_as_before(win, monkeypatch, state):
    if state == "fast":
        win.mode.setCurrentIndex(MODE_FAST)
    elif state == "practice":
        monkeypatch.setattr(win.practice, "active", True)
    elif state == "task":
        monkeypatch.setattr(win.tasks, "active", True)
    elif state == "cuts":
        assert win.cutter.ensure() and win.cutter.cuts.split(10.0) and win.cutter.cuts.set_removed(1, True)       # dos segmentos y el segundo eliminado
        win.cutter.refresh()
        assert win.cutter.pending
    else:
        win.video = None
    win._update_speed_ui()
    assert win.speed_pill.menu() is None and win.speed_pill.popupMode() != QToolButton.InstantPopup
    assert "Clic: ir a Ralentizar" in win.speed_pill.toolTip() and "renderizada" not in win.speed_pill.toolTip()
    win.speed_pill.click()
    assert win.workmode == ("recortar" if state == "cuts" else "ralentizar")    # con recortes sin aplicar solo se puede recortar


def test_the_pill_changes_back_into_a_menu_when_the_obstacle_goes_away(win):
    win.mode.setCurrentIndex(MODE_FAST)
    assert win.speed_pill.menu() is None
    win.mode.setCurrentIndex(0)
    assert win.speed_pill.menu() is win.speed_menu.menu


def test_a_long_task_turns_the_pill_back_into_a_link_while_it_runs(win):
    win._busy("Renderizando…", "Renderizando")
    assert win.speed_pill.menu() is None
    win._idle()
    assert win.speed_pill.menu() is win.speed_menu.menu


# ---------------------------------------------------------------- con el reproductor de verdad
def pump_until(cond, seconds=8):
    end = time.time() + seconds
    while not cond() and time.time() < end:
        QApplication.processEvents(); time.sleep(0.01)
    return cond()


@pytest.fixture
def real(tone_video, cache):
    """Una ventana con el vídeo de prueba abierto de verdad y su render al 50 % en la caché."""
    QApplication.instance() or QApplication([])
    render_50 = slow_video(tone_video, 0.5, cache_dir=cache)
    w = MainWindow(); w.resize(900, 700); w.show()
    w.open_video(tone_video)
    assert pump_until(lambda: w.player.duration() > 3000)
    yield w, render_50
    w.close()


def loaded(w, path):
    """¿Ya está `path` cargado en el reproductor (y medido)?"""
    ready = (QMediaPlayer.LoadedMedia, QMediaPlayer.BufferingMedia, QMediaPlayer.BufferedMedia)             # (en pausa o sonando pasa a «buffered»)
    return w.player.source().toLocalFile() == str(path) and w.player.mediaStatus() in ready and w.player.duration() > 3000


def test_with_the_real_player_a_playing_video_keeps_playing_from_the_same_point(real):
    w, render_50 = real
    w.player.setPosition(1000); w.player.play()
    assert pump_until(lambda: w.player.position() > 1300)
    t = w.orig_pos()
    w.speed_menu.menu.aboutToShow.emit(); pick(w, "50 %")
    assert w.media_speed == 0.5 and w.speed.value() == 50
    assert pump_until(lambda: w.player.source().toLocalFile() == str(render_50) and w.player.playbackState() == QMediaPlayer.PlayingState and w.player.position() > 0)
    assert t - 0.1 < w.orig_pos() < t + 0.8                                    # suena desde el mismo punto de la canción, no desde el principio
    assert w.timeline.duration == pytest.approx(w.duration, abs=0.1) and 3.5 < w.duration < 4.5          # y la canción sigue durando lo de siempre


def test_with_the_real_player_a_paused_video_stays_paused_at_the_same_point(real):
    w, render_50 = real
    w.player.setPosition(2000); w.player.pause()
    assert pump_until(lambda: w.player.position() >= 1900)
    t = w.orig_pos()
    w.speed_menu.menu.aboutToShow.emit(); pick(w, "50 %")
    assert pump_until(lambda: loaded(w, render_50))
    QApplication.processEvents(); time.sleep(0.3); QApplication.processEvents()
    assert w.player.playbackState() == QMediaPlayer.PausedState and abs(w.orig_pos() - t) < 0.15


def test_with_the_real_player_going_back_to_100_keeps_the_same_point(real):
    w, render_50 = real
    w.player.setPosition(2000); w.player.pause()
    assert pump_until(lambda: w.player.position() >= 1900)
    t = w.orig_pos()
    w.speed_menu.menu.aboutToShow.emit(); pick(w, "50 %")
    assert pump_until(lambda: loaded(w, render_50))
    w.speed_menu.menu.aboutToShow.emit(); pick(w, "100 %")
    assert pump_until(lambda: loaded(w, w.video))
    QApplication.processEvents(); time.sleep(0.3); QApplication.processEvents()
    assert w.media_speed == 1.0 and abs(w.orig_pos() - t) < 0.15


def test_with_the_real_player_two_quick_choices_still_end_at_the_same_point(real):
    """Elegir otra mientras la primera aún carga: el punto no se pierde (el reproductor dice 0 hasta que carga)."""
    w, render_50 = real
    w.player.setPosition(2000); w.player.pause()
    assert pump_until(lambda: w.player.position() >= 1900)
    t = w.orig_pos()
    w.speed_menu.menu.aboutToShow.emit(); pick(w, "50 %")
    assert w.player.mediaStatus() == QMediaPlayer.LoadingMedia                 # la primera todavía carga…
    w.speed_menu.menu.aboutToShow.emit(); pick(w, "100 %")                     # …y ya se elige la segunda
    assert pump_until(lambda: loaded(w, w.video))
    QApplication.processEvents(); time.sleep(0.3); QApplication.processEvents()
    assert w.media_speed == 1.0 and abs(w.orig_pos() - t) < 0.15


def test_with_the_real_player_apply_speed_keeps_the_same_point_too(real):
    """El mismo arreglo vale para «Aplicar velocidad»: al acabar el render el vídeo seguía el punto de antes solo si no cambiaba de archivo."""
    w, render_50 = real
    w.player.setPosition(2000); w.player.pause()
    assert pump_until(lambda: w.player.position() >= 1900)
    t = w.orig_pos()
    w._slow_done(str(render_50), 0.5)
    assert pump_until(lambda: loaded(w, render_50))
    QApplication.processEvents(); time.sleep(0.3); QApplication.processEvents()
    assert w.media_speed == 0.5 and abs(w.orig_pos() - t) < 0.15 and w.player.playbackState() == QMediaPlayer.PausedState


def test_slow_done_still_pauses_after_a_render_as_before(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    w = MainWindow(); w.resize(900, 700)
    v = tmp_path / "v.mp4"; v.write_bytes(b"x"); w.video = v
    calls = []
    monkeypatch.setattr(w, "set_media", lambda path, ms=0, play=False: calls.append(play))
    w.player.playbackState = lambda: QMediaPlayer.PlayingState                 # aunque sonara, el resultado de un render no arranca solo
    w._slow_done(str(tmp_path / "r.mp4"), 0.6)
    assert calls == [False]
    w.close()
