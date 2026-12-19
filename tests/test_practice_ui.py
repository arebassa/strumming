"""Modo Práctica en la ventana, con el motor de audio y la salida de sonido falsos (sin sonido ni PyTorch)."""
import numpy as np
import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from strumming.adapters.gui.main import MainWindow
from strumming.application.live_player import LivePlayer
from strumming.domain.models import DOWN, SONORO, UP, Analysis, Grid, Strum
from strumming.domain.practice import StemSet
from fakes_practice import FakeStretcher, ramp_track

SR = 100


class FakeSink:
    def __init__(self, engine, sr):
        self.engine, self.running, self.volume, self.closed = engine, False, 1.0, False

    def start(self): self.running = True
    def stop(self): self.running = False
    def close(self): self.running, self.closed = False, True
    def set_volume(self, v): self.volume = v
    def buffered_s(self): return 0.0


class FakeSeparated:
    """Los servicios que necesita la Práctica: Rubber Band disponible, stems en caché y nada que instalar."""
    def __init__(self, cached=True, installed=True):
        self.live = type("L", (), {"available": staticmethod(lambda: True)})()
        self.stems = type("S", (), {"cached": lambda s, v: self.set if cached else None})()
        self.stem_installer = type("I", (), {"installed": lambda s: installed, "size_hint": lambda s: "700 MB"})()
        self.set = StemSet(__import__("pathlib").Path("."), {"guitar": None, "vocals": None, "bass": None},
                           {"guitar": -19.0, "vocals": -25.0, "bass": -30.0, "drums": -85.0, "piano": -84.0})


def make(tmp_path, cached=True, installed=True):
    QApplication.instance() or QApplication([])
    w = MainWindow(); w.resize(1000, 800)
    v = tmp_path / "v.mp4"; v.write_bytes(b"x"); w.video = v
    sts = [Strum(1.0 + 0.25 * i, SONORO, DOWN if i % 2 == 0 else UP) for i in range(60)]
    w.set_analysis(Analysis(str(v), 20.0, 30.0, sts, grid=Grid(120.0, 4, 1.0, 2, anchored=True)))
    pr = w.practice
    svc = FakeSeparated(cached, installed)
    pr._services = lambda: svc
    pr._load_tracks = lambda names: ({n: ramp_track(20.0, SR) * (i + 1) for i, n in enumerate(names)}, SR)
    pr._make_player = lambda tracks, sr: LivePlayer(FakeStretcher(), tracks, sr, click_wave=lambda s: np.ones(4, np.float32))
    pr._make_sink = lambda engine, sr: FakeSink(engine, sr)
    w.show()
    return w, svc


def advance(w, seconds):
    e = w.practice.engine
    for _ in range(int(seconds * SR / 50)):
        e.render(50)
    w.practice._tick()


def test_practice_is_the_sixth_mode_and_needs_a_video(tmp_path):
    QApplication.instance() or QApplication([])
    w = MainWindow()
    assert list(w.mode_buttons)[-2:] == ["practica", "pulso"] and w._acts["Práctica"].shortcuts()[0].toString() == "Ctrl+6"
    w.set_workmode("practica")
    assert not w.practice.active and "Abre un vídeo" in w.practice_panel.prep_text.text()
    w.close()


def test_entering_with_cached_stems_shows_only_the_stems_that_sound(tmp_path):
    w, _ = make(tmp_path)
    w.set_workmode("practica")
    pr = w.practice
    assert pr.active and w.practice_panel.body.isVisibleTo(w.practice_panel)
    assert list(w.practice_panel.rows) == ["guitar", "vocals", "bass", "click"]     # sin batería ni piano (a -85 dB)
    assert pr.mix.audible() == ["guitar"]                                            # empieza con la guitarra sola
    assert w.audio.isMuted()                                                         # el reproductor de Qt calla: suena el motor propio
    w.close()


def test_without_stems_or_dependencies_it_offers_to_install(tmp_path):
    w, svc = make(tmp_path, cached=False, installed=False)
    w.set_workmode("practica")
    assert not w.practice.active and "700 MB" in w.practice_panel.prep_text.text()
    assert w.practice_panel.btn_prepare.text() == "Instalar y separar…"
    asked, started = [], []
    w.practice._separate = lambda install: started.append(install)
    QMessageBox.question = staticmethod(lambda *a, **k: asked.append(a) or QMessageBox.No)
    w.practice.prepare()
    assert asked and not started                                                    # si dice que no, no se instala nada
    QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
    w.practice.prepare()
    assert started == [True]
    w.close()


def test_installed_but_not_separated_starts_separating_by_itself(tmp_path):
    w, _ = make(tmp_path, cached=False, installed=True)
    started = []
    w.practice._separate = lambda install: started.append(install)
    w.set_workmode("practica")
    assert started == [False]
    w.close()


def test_the_audio_is_the_clock_for_position_play_and_seek(tmp_path):
    w, _ = make(tmp_path)
    w.set_workmode("practica"); pr = w.practice
    w.speed_label = None
    pr._apply_speed(100)
    w.toggle_play()
    assert pr.engine.playing and pr.sink.running
    advance(w, 3.0)
    assert w.orig_pos() == pytest.approx(3.0, abs=0.1) and "0:03" in w.lbl_time.text()
    w.seek_orig(10.0)
    assert w.orig_pos() == pytest.approx(10.0, abs=0.1)
    w.toggle_play()
    assert not pr.engine.playing and not pr.sink.running
    w.close()


def test_speed_in_practice_is_live_and_shown_on_the_pill(tmp_path):
    w, _ = make(tmp_path)
    w.set_workmode("practica"); pr = w.practice
    w.practice_panel.practice_speed.setValue(60)
    assert pr.engine.speed == 0.6 and w._real_speed() == 0.6 and w.speed_pill.text() == "60 %"
    assert w._pending_speed() is None and w._factor() == 1.0
    pr.engine.play(); advance(w, 5.0)
    assert w.orig_pos() == pytest.approx(3.0, abs=0.2)                              # 5 s reales al 60 % = 3 s de canción
    w.close()


def test_mixer_switch_volume_and_solo_reach_the_engine(tmp_path):
    w, _ = make(tmp_path)
    w.set_workmode("practica"); pr = w.practice; rows = w.practice_panel.rows
    rows["vocals"].check.setChecked(True); rows["vocals"].slider.setValue(35)
    assert pr.engine._target["vocals"] == pytest.approx(0.35) and pr.engine._target["guitar"] == 1.0
    rows["guitar"].check.setChecked(False)
    assert pr.engine._target["guitar"] == 0.0 and not rows["guitar"].slider.isEnabled()
    rows["vocals"].soloRequested.emit("vocals")
    assert pr.engine._target["bass"] == 0.0 and pr.mix.solo == "vocals" and "Solo suena" in w.practice_panel.mix_hint.text()
    rows["vocals"].soloRequested.emit("vocals")
    assert pr.mix.solo is None and pr.engine._target["vocals"] == pytest.approx(0.35)
    rows["click"].check.setChecked(True)
    assert pr.engine.click_gain == pytest.approx(0.7)
    w.close()


def test_mix_is_remembered_per_song(tmp_path):
    w, _ = make(tmp_path)
    w.set_workmode("practica")
    w.practice_panel.rows["bass"].check.setChecked(True); w.practice_panel.rows["bass"].slider.setValue(40)
    w.practice.leave(); w.practice.stems = None
    w.set_workmode("ver"); w.set_workmode("practica")
    assert w.practice.mix.channels["bass"].on and w.practice.mix.channels["bass"].volume == 40
    w.close()


def test_clicks_come_from_the_song_grid(tmp_path):
    w, _ = make(tmp_path)
    w.set_workmode("practica")
    ev = w.practice.engine._events
    assert len(ev) > 20 and abs((ev[1][0] - ev[0][0]) - 0.5) < 0.05                # un clic por pulso a 120 bpm
    w.close()


def test_ramp_goes_up_a_step_each_time_the_laps_are_done(tmp_path):
    w, _ = make(tmp_path)
    w.set_workmode("practica"); pr = w.practice; p = w.practice_panel
    p.plan_start.setValue(60); p.plan_end.setValue(80); p.plan_step.setValue(10); p.plan_laps.setValue(2)
    w.timeline.loop = (2.0, 4.0); w._loop_changed(w.timeline.loop)
    assert pr.engine.loop == (2.0, 4.0)
    p.btn_ramp.click()
    assert pr.ramp and p.btn_ramp.text().startswith("■") and pr.speed_pct() == 60 and pr.engine.playing
    assert "escalón 1 de 3 · vuelta 1 de 2" in p.plan_text.text()
    seen = []
    for _ in range(80):                                                             # vueltas de 2 s de canción
        advance(w, 1.0)
        seen.append(pr.speed_pct())
        if pr.stairs.finished:
            break
    assert seen[0] == 60 and 70 in seen and seen[-1] == 80
    assert seen.index(70) > 0 and "último" in p.plan_text.text()
    assert w.vv.speed_info.note == "escalón 3/3"                                     # y también sobre el vídeo
    p.btn_ramp.click()                                                              # el mismo botón la para
    assert not pr.ramp and w.vv.speed_info.note is None
    w.close()


def test_ramp_without_a_loop_uses_the_whole_song_and_skip_restart_work(tmp_path):
    w, _ = make(tmp_path)
    w.set_workmode("practica"); pr = w.practice; p = w.practice_panel
    p.plan_start.setValue(60); p.plan_end.setValue(100); p.plan_step.setValue(10); p.plan_laps.setValue(4)
    p.btn_ramp.click()
    assert pr.engine.loop == (0.0, 20.0)                                            # sin bucle, la vuelta es la canción entera
    p.btn_skip.click()
    assert pr.speed_pct() == 70 and "escalón 2 de 5 · vuelta 1 de 4" in p.plan_text.text()
    p.btn_restart.click()
    assert pr.speed_pct() == 60 and pr.engine.position < 0.5
    p.practice_speed.setValue(85)                                                   # tocar la velocidad a mano deja la subida
    assert not pr.ramp and pr.engine.speed == 0.85
    w.close()


def test_count_in_plays_before_the_song_when_asked(tmp_path):
    w, _ = make(tmp_path)
    w.set_workmode("practica"); pr = w.practice
    pr._apply_speed(100)
    w.practice_panel.chk_count_in.setChecked(True)
    w.toggle_play()
    assert pr.engine.counting                                                       # 4 pulsos a 120 bpm = 2 s de clics
    advance(w, 2.5)
    assert not pr.engine.counting and pr.engine.position > 0.3
    w.close()


def test_video_can_be_hidden_and_stops_decoding(tmp_path):
    w, _ = make(tmp_path)
    w.set_workmode("practica"); pr = w.practice
    assert w.vv.video_item.isVisible()
    w.practice_panel.chk_practice_video.setChecked(False)
    assert not pr.show_video and not w.vv.video_item.isVisible()
    from PySide6.QtMultimedia import QMediaPlayer
    pr.engine.play(); advance(w, 1.0)
    assert w.player.playbackState() != QMediaPlayer.PlayingState                    # sin vídeo no se decodifica nada
    w.practice_panel.chk_practice_video.setChecked(True)
    assert w.vv.video_item.isVisible()
    w.close()


def test_leaving_practice_gives_the_normal_player_back_at_the_same_place(tmp_path):
    w, _ = make(tmp_path)
    w.set_workmode("practica"); pr = w.practice
    pr.engine.seek(7.0)
    sink = pr.sink
    w.set_workmode("ver")
    assert not pr.active and sink.closed and not w.audio.isMuted()
    assert w.vv.video_item.isVisible() and w._factor() in (1.0, w.media_speed)
    w.close()


def test_opening_another_video_ends_the_practice_and_prepares_the_new_one(tmp_path):
    w, _ = make(tmp_path)
    w.set_workmode("practica")
    assert w.practice.active
    w.practice.before_video_change()
    assert not w.practice.active and w.practice.stems is None
    w.practice.after_video_change()
    assert w.practice.active                                                        # el modo seguía elegido: se prepara otra vez
    w.close()


def test_loop_change_moves_the_audio_into_the_loop(tmp_path):
    w, _ = make(tmp_path)
    w.set_workmode("practica"); pr = w.practice
    pr.engine.seek(15.0)
    w.timeline.loop = (2.0, 4.0); w._loop_changed(w.timeline.loop)
    assert pr.engine.loop == (2.0, 4.0) and 2.0 <= w.orig_pos() < 4.0
    w._clear_loop()
    assert pr.engine.loop is None
    w.close()


def test_export_dialog_offers_the_practice_mix_and_the_ramp(tmp_path, monkeypatch):
    from pathlib import Path
    from strumming.adapters.gui.exporter import ExportDialog
    from strumming.domain.practice import StairPlan
    w, svc = make(tmp_path)
    svc.set.tracks = {"guitar": Path("g.wav"), "vocals": Path("v.wav"), "bass": Path("b.wav")}
    sel = w.practice.export_selection()                           # sin estar en la Práctica, con los stems ya en caché
    assert sel[0] == {Path("g.wav"): 1.0} and sel[1] == "Guitarra 100 %"
    w.set_workmode("practica"); w.practice_panel.rows["vocals"].check.setChecked(True); w.practice_panel.rows["vocals"].slider.setValue(35)
    gains, label = w.practice.export_selection()
    assert gains == {Path("g.wav"): 1.0, Path("v.wav"): 0.35} and label == "Guitarra 100 %, Voz 35 %"
    w.video.write_bytes(b"x")
    import strumming.adapters.gui.exporter as ex
    from strumming.domain.timecodes import VideoInfo
    monkeypatch.setattr(ex.bootstrap.services().probe, "info", lambda v: VideoInfo(320, 240, 30.0, 20.0, True, "", "", ""))
    plan = StairPlan(60, 100, 10, 4)
    d = ExportDialog(w.video, 100, None, w.overlay_cfg, True, False, w.settings, spans={}, stems_summary=label, ramp_plan=plan)
    assert d.chk_stems.isEnabled() and "Voz 35 %" in d.chk_stems.toolTip() and not d.ramp
    d.chk_ramp.setChecked(True)
    assert d.ramp and not d.spin_speed.isEnabled() and "5 escalones" in d.lbl_summary.text()
    # 20 s a 60, 70, 80, 90 y 100 %, 4 vueltas cada uno
    total = sum(4 * 20 / (v / 100) for v in plan.steps())
    from strumming.domain.timecodes import format_time
    assert format_time(total) in d.lbl_summary.text()
    d2 = ExportDialog(w.video, 100, None, w.overlay_cfg, True, False, w.settings, spans={})
    assert not d2.chk_stems.isEnabled() and not d2.chk_ramp.isEnabled()          # sin stems ni plan, ninguna de las dos
    w.close()


def test_silence_threshold_in_advanced_decides_which_stems_are_shown(tmp_path):
    from pathlib import Path
    w, svc = make(tmp_path)
    svc.set.tracks = {"guitar": Path("g.wav"), "vocals": Path("v.wav"), "bass": Path("b.wav")}
    svc.set.levels_db = {"guitar": -20.0, "vocals": -26.0, "bass": -70.0}
    w.set_workmode("practica")
    p = w.practice_panel
    assert list(p.rows) == ["guitar", "vocals", "click"] and not p.advanced.isVisibleTo(p)
    p.btn_advanced.setChecked(True)
    assert p.advanced.isVisibleTo(p)
    p.spin_silence.setValue(-75); p._silence_timer.timeout.emit()                 # el bajo casi vacío entra
    assert w.practice.active and list(p.rows) == ["guitar", "vocals", "bass", "click"]
    assert w.settings.value("practice/silence_db", type=int) == -75
    p.spin_silence.setValue(-40); p._silence_timer.timeout.emit()
    assert "Bajo: <b>-70 dB</b> <span style='color:#d99a3d'>(oculto)</span>" in p.lbl_levels.text() and "Guitarra: <b>-20 dB</b>" in p.lbl_levels.text()
    assert "Batería" in p.lbl_levels.text() and "Nivel medio del stem: -20 dB" in p.rows["guitar"].check.toolTip()
    assert list(p.rows) == ["guitar", "vocals", "click"]
    sel = w.practice.export_selection()
    assert sel and Path("b.wav") not in sel[0]
    w.close()


def test_preparing_the_audio_shows_the_overlay_with_the_real_percent_and_cancel_stops_it(tmp_path, monkeypatch):
    import threading
    import time
    from strumming.adapters.gui import practice as practice_mod
    w, svc = make(tmp_path, cached=False, installed=True)
    started = threading.Event()
    svc.stems = type("S", (), {"cached": lambda s, v: None,
                               "run": lambda s, video, progress, cancel: (progress("Separando", 0.5), started.set(), cancel.wait(5), (_ for _ in ()).throw(__import__("strumming.application.errors", fromlist=["Cancelled"]).Cancelled()))[-1]})()
    monkeypatch.setattr(w.tasks, "DELAY_MS", 0)
    w.set_workmode("practica")
    w.practice._separate(install=False)
    started.wait(5)
    end = time.time() + 3
    while not (w.tasks.overlay.isVisibleTo(w.vv.viewport()) and w.tasks.overlay.fraction) and time.time() < end:
        QApplication.processEvents(); time.sleep(0.01)
    ov = w.tasks.overlay
    assert ov.percent_text() == "50 %" and "audio" in ov.title                              # el mismo overlay, aunque el vídeo esté oculto en Práctica
    assert not hasattr(w.practice_panel, "prep_bar") and not hasattr(w.practice_panel, "btn_cancel")     # sin barra ni «Cancelar» propios
    ov.btn_cancel.click()
    end = time.time() + 5
    while w.practice._worker is not None and time.time() < end:
        QApplication.processEvents(); time.sleep(0.01)
    assert w.practice._worker is None and not w.tasks.active
    w.close()
