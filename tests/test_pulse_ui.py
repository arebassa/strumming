"""El modo «Pulso» en la ventana principal, sin pantalla y con una tarjeta de audio falsa (fase 1: el modo y su metrónomo)."""
import os
import tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import re
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from fakes_pulse import SR, FakeDuplex
from strumming.adapters.gui import pulse as pulse_mod
from strumming.adapters.gui.main import MainWindow
from strumming.adapters.gui.pulse import PulseController
from strumming.adapters.gui.modes import WORK_MODES
from strumming.application.pulse_session import PulseSession as _PulseSession
from strumming.domain.click import SILENCE, ClickSettings
from strumming.domain.models import DOWN, SONORO, UP, Analysis, Grid, Strum


CARD = {"fake": None}                                       # la tarjeta falsa de la prueba en marcha


@pytest.fixture(autouse=True)
def _fake_card(monkeypatch, tmp_path):
    """Todas las ventanas de estas pruebas (también la que arranca ya en el modo) encuentran la tarjeta falsa, no la de verdad, y el audio
    provisional de las tomas va a una carpeta de la prueba."""
    CARD["fake"] = FakeDuplex()
    monkeypatch.setattr(PulseController, "_audio", lambda self: CARD["fake"])
    monkeypatch.setattr(pulse_mod, "PulseSession", lambda audio, **kw: _PulseSession(audio, threaded=False, **kw))      # el análisis lo mueve la prueba (`drain`)
    (tmp_path / "tmp").mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "tmp"))


def make(tmp_path=None, video=False, fake=None):
    """Una ventana con la tarjeta falsa. Con `video`, con un análisis cargado como si se hubiera abierto un vídeo."""
    QApplication.instance() or QApplication([])
    fake = CARD["fake"] = fake or CARD["fake"]
    w = MainWindow(); w.resize(1320, 880)
    if video:
        v = tmp_path / "v.mp4"; v.write_bytes(b"x"); w.video = v
        sts = [Strum(1.0 + 0.25 * i, SONORO, DOWN if i % 2 == 0 else UP) for i in range(40)]
        w.set_analysis(Analysis(str(v), 16.0, 30.0, sts, grid=Grid(120.0, 4, 1.0, 2, anchored=True)))
        w.cutter.apply_lock()
    w.show()
    return w, fake


def space(w):
    w._acts["Reproducir / Pausa"].trigger()


# ───────────────────────────── el modo en la barra ─────────────────────────────
def test_pulso_is_the_last_mode_with_ctrl_9_in_the_bar_and_in_the_menu():
    w, _ = make()
    assert [k for k, _l in WORK_MODES][-1] == "pulso" and list(w.mode_buttons)[-1] == "pulso"
    assert w.mode_buttons["pulso"].text() == "Pulso" and w.mode_actions["pulso"].shortcut().toString() == "Ctrl+9"
    assert w.mode_buttons["pulso"].toolTip().endswith("(⌘9)")
    w.close()


def test_without_a_video_pulso_is_the_only_mode_that_can_be_used():
    w, _ = make()
    assert [k for k, b in w.mode_buttons.items() if b.isEnabled()] == ["pulso"]
    assert [k for k, a in w.mode_actions.items() if a.isEnabled()] == ["pulso"]
    w.mode_buttons["pulso"].click()
    assert w.workmode == "pulso" and w.pulse.entered and w.mode_actions["pulso"].isChecked()
    w.close()


def test_entering_puts_the_screen_of_the_mode_where_the_video_the_transport_and_the_timeline_were_and_leaving_brings_them_back(tmp_path):
    w, _ = make(tmp_path, video=True)
    vis = lambda x: x.isVisibleTo(w)
    w.set_workmode("rasgueos")
    assert vis(w.vv) and vis(w.transport) and vis(w.timeline) and vis(w.zoom_row) and not vis(w.pulse_screen) and not vis(w.pulse_transport)
    w.set_workmode("pulso")
    assert vis(w.pulse_screen) and vis(w.pulse_transport) and vis(w.pulse_metronome) and vis(w.inspector)         # el panel de opciones sigue a la derecha
    assert not (vis(w.vv) or vis(w.transport) or vis(w.timeline) or vis(w.grip) or vis(w.zoom_row))
    assert not w.btn_timeline.isEnabled() and not w._acts["Mostrar la línea de tiempo"].isEnabled()
    shown = [f for f, modes in w._panels.items() if f.isVisibleTo(w)]
    assert [f.property("titulo") for f in shown] == ["Tarjeta de audio", "Metrónomo", "Objetivo", "Plan de práctica", "Tomas"]
    w.set_workmode("ver")
    assert vis(w.vv) and vis(w.transport) and vis(w.timeline) and vis(w.zoom_row) and not vis(w.pulse_screen) and not vis(w.pulse_transport)
    assert w.btn_timeline.isEnabled() and w._acts["Mostrar la línea de tiempo"].isEnabled()
    w.close()


def test_leaving_keeps_a_timeline_that_the_person_had_hidden_hidden(tmp_path):
    w, _ = make(tmp_path, video=True)
    w.set_workmode("ver"); w.btn_timeline.setChecked(False)
    assert not w.timeline.isVisibleTo(w)
    w.set_workmode("pulso"); w.set_workmode("ver")
    assert not w.timeline.isVisibleTo(w) and not w.zoom_row.isVisibleTo(w) and w.transport.isVisibleTo(w)
    w.close()


def test_entering_and_leaving_does_not_touch_the_open_video(tmp_path):
    w, _ = make(tmp_path, video=True)
    w.set_workmode("practica"); w.set_workmode("ver")
    w.timeline.loop = (1.0, 2.0)
    w.speed.setValue(80)
    before = (w.player.position(), w.timeline.loop, w.speed.value(), w.video, w.analysis)
    w.set_workmode("pulso"); w.set_workmode("ver")
    assert (w.player.position(), w.timeline.loop, w.speed.value(), w.video, w.analysis) == before
    w.close()


def test_entering_stops_the_practice_if_it_was_sounding(tmp_path):
    import test_practice_ui as pu
    w, _ = pu.make(tmp_path)
    w.pulse._audio = lambda: FakeDuplex()
    w.set_workmode("practica")
    assert w.practice.active
    w.set_workmode("pulso")
    assert not w.practice.active and w.pulse.entered
    w.close()


# ───────────────────────────── las teclas ─────────────────────────────
def test_the_space_bar_starts_and_stops_the_metronome_and_the_keys_of_the_video_do_nothing(tmp_path):
    w, fake = make(tmp_path, video=True)
    w.set_workmode("pulso")
    for name in ("Rasgueo anterior", "Rasgueo siguiente", "Ir al principio", "Quitar el bucle", "Sección siguiente", "Avanzar 1 s",
                 "Retroceder 5 s", "Acercar el vídeo", "Ver todo el vídeo en la línea de tiempo", "La canción empieza aquí"):
        assert not w._acts[name].isEnabled(), name
    assert w._acts["Reproducir / Pausa"].isEnabled() and w._acts["Reproducir / Pausa"].shortcut().toString() == "Space"
    assert not w.pulse.running
    space(w)
    assert w.pulse.running and fake.stream.started and w.transport.isHidden() and w.pulse_transport.btn_record.toolTip().startswith("Parar")
    space(w)
    assert not w.pulse.running and w.pulse_transport.btn_record.toolTip().startswith("Empezar") and not fake.stream.closed       # la tarjeta sigue abierta
    w.set_workmode("ver")
    assert all(w._acts[n].isEnabled() for n in ("Rasgueo anterior", "Rasgueo siguiente", "Ir al principio", "Avanzar 1 s", "Acercar el vídeo"))
    w.close()


def test_the_space_bar_in_another_mode_still_plays_the_video(tmp_path):
    w, fake = make(tmp_path, video=True)
    w.set_workmode("ver")
    space(w)
    assert not w.pulse.running and not fake.opened
    w.close()


# ───────────────────────────── el metrónomo ─────────────────────────────
def test_the_metronome_starts_with_four_beats_two_subdivisions_and_a_count_in_and_keeps_its_ranges():
    w, _ = make()
    m = w.pulse_metronome
    assert (m.spin_bpm.value(), m.spin_beats.value(), m.spin_subs.value(), m.chk_count_in.isChecked()) == (80.0, 4, 2, True)
    assert (m.spin_bpm.minimum(), m.spin_bpm.maximum(), m.spin_bpm.decimals()) == (30.0, 300.0, 1)
    assert (m.spin_beats.minimum(), m.spin_beats.maximum(), m.spin_subs.minimum(), m.spin_subs.maximum()) == (1, 12, 1, 4)
    cs = w.pulse.click_settings()                                                       # clic en los pulsos y silencio en las «y»
    assert [c.sound for c in cs.cells] == ["clic", SILENCE] * 4
    w.close()


def test_the_metronome_sounds_through_the_card_at_the_tempo_with_a_bar_of_count_in():
    w, fake = make()
    w.set_workmode("pulso")
    m = w.pulse_metronome
    m.spin_bpm.setValue(120.0)
    space(w)
    s = w.pulse.session
    assert s.line.lead == pytest.approx(2.0) and s.line.meter.per_bar == 8 and s.line.segments[0].bpm == 120.0
    fake.stream.seconds(4.2)
    out = fake.stream.output
    clicks = [i for i in np.flatnonzero(np.abs(out) > 0.01) if i == 0 or abs(out[i - 1]) <= 0.01]
    firsts = [c for k, c in enumerate(clicks) if k == 0 or c - clicks[k - 1] > SR // 10]
    assert [round((c - s.origin) / SR, 2) for c in firsts[:6]] == [0.0, 0.5, 1.0, 1.5, 2.0, 2.5]                   # los cuatro de la cuenta atrás y, desde el 2,0, el primer pulso
    w.close()


def test_without_the_count_in_the_first_pulse_is_the_first_sound():
    w, fake = make()
    w.set_workmode("pulso")
    w.pulse_metronome.chk_count_in.setChecked(False)
    space(w)
    assert w.pulse.session.line.lead == 0.0 and w.pulse.session.line.first_slot == 0
    w.close()


def test_tempo_and_meter_cannot_be_changed_while_it_sounds_and_can_be_changed_when_it_stops():
    w, _ = make()
    w.set_workmode("pulso")
    m = w.pulse_metronome
    space(w)
    assert not any(x.isEnabled() for x in (m.spin_bpm, m.spin_beats, m.spin_subs, m.chk_count_in, m.lbl_sounds))
    space(w)
    assert all(x.isEnabled() for x in (m.spin_bpm, m.spin_beats, m.spin_subs, m.chk_count_in, m.lbl_sounds))
    w.close()


def test_the_beat_dots_follow_the_line_and_the_count_in_is_marked():
    w, fake = make()
    w.set_workmode("pulso")
    w.pulse_metronome.spin_bpm.setValue(120.0)
    space(w)
    fake.stream.seconds(0.1 + 1.5)
    w.pulse._tick()
    d = w.pulse_screen.dots
    assert d.counting and d.current == 5 and (d.beats, d.subs) == (4, 2)                      # a 1,5 s: el hueco 6 de la cuenta atrás (el sexto de ocho)
    fake.stream.seconds(1.0)
    w.pulse._tick()
    assert not d.counting and d.current == 1 and w.pulse_transport.lbl_status.text() == "Compás 1"
    w.close()


# ───────────────────────────── mientras suena ─────────────────────────────
def test_while_it_sounds_the_other_modes_open_and_new_are_locked_with_their_reason_and_they_come_back_when_it_stops(tmp_path):
    w, _ = make(tmp_path, video=True)
    w.set_workmode("pulso")
    assert all(b.isEnabled() for b in w.mode_buttons.values()) and w._acts["Abrir…"].isEnabled()
    space(w)
    assert [k for k, b in w.mode_buttons.items() if b.isEnabled()] == ["pulso"]
    assert [k for k, a in w.mode_actions.items() if a.isEnabled()] == ["pulso"]
    assert not w._acts["Abrir…"].isEnabled() and not w._acts["Nuevo…"].isEnabled() and not w.btn_open.isEnabled() and not w.menu_recent.isEnabled()
    assert "Pulso" in w.mode_buttons["rasgueos"].toolTip() and "Pulso" in w.btn_open.toolTip()                      # el motivo, en la ayuda
    space(w)
    assert all(b.isEnabled() for b in w.mode_buttons.values()) and w._acts["Abrir…"].isEnabled() and w._acts["Nuevo…"].isEnabled()
    assert w.btn_open.isEnabled() and "Pulso" not in w.mode_buttons["rasgueos"].toolTip() and "Pulso" not in w.btn_open.toolTip()
    w.close()


def test_while_it_sounds_a_video_dropped_on_the_window_is_ignored(tmp_path):
    from PySide6.QtCore import QMimeData, QPoint, QUrl, Qt
    from PySide6.QtGui import QDropEvent
    w, _ = make(tmp_path, video=True)
    w.set_workmode("pulso"); space(w)
    opened = []
    w.projects.request_open = lambda p: opened.append(p)
    md = QMimeData(); md.setUrls([QUrl.fromLocalFile(str(tmp_path / "otro.mp4"))])
    w.dropEvent(QDropEvent(QPoint(5, 5), Qt.CopyAction, md, Qt.LeftButton, Qt.NoModifier))
    assert not opened
    space(w)
    w.dropEvent(QDropEvent(QPoint(5, 5), Qt.CopyAction, md, Qt.LeftButton, Qt.NoModifier))
    assert opened
    w.close()


def test_closing_the_window_stops_the_metronome_and_lets_go_of_the_card():
    w, fake = make()
    w.set_workmode("pulso"); space(w)
    s = fake.stream
    w.close()
    assert s.closed and not w.pulse.running


# ───────────────────────────── los sonidos del clic ─────────────────────────────
def test_the_sounds_of_the_click_are_the_modes_own_and_do_not_touch_those_of_the_songs(tmp_path):
    w, _ = make(tmp_path, video=True)
    w.analysis.click = ClickSettings.default(4, 2); song_before = w.analysis.click.to_dict()
    w.set_workmode("pulso")
    w.pulse_metronome.soundsRequested.emit()
    d = w.pulse._dlg
    assert d is not None and d.isVisible() and d.windowTitle() == "Sonidos del clic (Pulso)" and d.btn_default.isHidden()
    d.cmb_sound.setCurrentIndex(d.cmb_sound.findData("madera")); d.spin_vol.setValue(60)              # el hueco elegido es el primer pulso
    mine = w.pulse.click_settings()
    assert (mine.cells[0].sound, mine.cells[0].volume) == ("madera", 60)
    assert w.analysis.click.to_dict() == song_before and w.click_player.global_settings is None        # ni la canción ni la preferencia global
    d.btn_reset.click()
    assert w.pulse.click_settings().cells[0].sound == "clic"
    w.close()


def test_the_sounds_follow_the_meter_keeping_what_still_exists():
    w, _ = make()
    w.set_workmode("pulso")
    w.pulse._click_edited(_with_cell0(w, "cencerro", 100))
    w.pulse_metronome.spin_beats.setValue(3)
    cs = w.pulse.click_settings()
    assert (cs.beats, cs.subs, len(cs.cells)) == (3, 2, 6) and cs.cells[0].sound == "cencerro"
    w.pulse_metronome.spin_subs.setValue(1)
    assert len(w.pulse.click_settings().cells) == 3 and w.pulse.click_settings().cells[0].sound == "cencerro"
    w.close()


def _with_cell0(w, sound, volume):
    s = w.pulse.click_settings().copy(); s.cells[0].sound, s.cells[0].volume = sound, volume
    return s


def test_the_sounds_cannot_be_edited_while_it_sounds():
    w, _ = make()
    w.set_workmode("pulso"); space(w)
    w.pulse.open_sounds()
    assert w.pulse._dlg is None or not w.pulse._dlg.isVisible()
    w.close()


# ───────────────────────────── lo que se recuerda ─────────────────────────────
def test_tempo_meter_count_in_and_sounds_are_remembered_between_sessions():
    w, _ = make()
    w.set_workmode("pulso")
    m = w.pulse_metronome
    m.spin_bpm.setValue(97.5); m.spin_beats.setValue(6); m.spin_subs.setValue(3); m.chk_count_in.setChecked(False)
    w.pulse._click_edited(_with_cell0(w, "pitido", 33))
    w.close()
    w2, _ = make()
    m2 = w2.pulse_metronome
    assert (m2.spin_bpm.value(), m2.spin_beats.value(), m2.spin_subs.value(), m2.chk_count_in.isChecked()) == (97.5, 6, 3, False)
    assert len(w2.pulse.click_settings().cells) == 18 and (w2.pulse.click_settings().cells[0].sound, w2.pulse.click_settings().cells[0].volume) == ("pitido", 33)
    w2.close()


def test_if_it_was_the_last_mode_used_the_app_starts_in_it_without_a_video_and_opening_one_keeps_the_mode(tmp_path):
    w, _ = make()
    w.set_workmode("pulso")
    w.close()
    w2, _ = make()
    assert w2.workmode == "pulso" and w2.pulse.entered and w2.pulse_screen.isVisibleTo(w2)
    assert [k for k, b in w2.mode_buttons.items() if b.isEnabled()] == ["pulso"]
    v = tmp_path / "v.mp4"; v.write_bytes(b"x")
    w2.video = v; w2.cutter.apply_lock()
    assert w2.workmode == "pulso" and all(b.isEnabled() for b in w2.mode_buttons.values())
    w2.close()


def test_a_session_that_ended_in_another_mode_still_starts_the_old_way_without_a_video():
    w, _ = make()
    w.set_workmode("pulso"); w.close()
    w1, _ = make()
    w1.settings.setValue("workmode", "rasgueos"); w1.close()
    w2, _ = make()
    assert w2.workmode == "ver" and not w2.pulse.entered and w2._mode_after_open == "rasgueos"
    w2.close()


# ───────────────────────────── el plan de subida (fase 2) ─────────────────────────────
from strumming.application.pulse_session import LEAD_S
from strumming.domain.metronome import Plan


def at(fake, line_seconds):
    """Hace sonar la tarjeta falsa hasta que la línea (cuenta atrás incluida) va por el segundo `line_seconds`."""
    target = LEAD_S + line_seconds
    fake.stream.seconds(max(0.0, target - fake.stream.pos / SR))


def run_to(fake, s, line_seconds):
    """Como `at`, pero contando desde donde empezó la línea de la sesión `s` (sirve para la segunda toma de una prueba)."""
    fake.stream.seconds(max(0.0, s.origin / SR + line_seconds - fake.stream.pos / SR))


def leftovers():
    """El audio provisional de tomas que quedó sin guardar ni tirar."""
    return list(Path(tempfile.gettempdir()).glob("strumming-toma-*"))


def ramp(w, start=100, end=120, step=10, bars=2, count_in=True):
    """Pone un plan corto (con compases de 2,4 s a 100 BPM) y empieza con la subida."""
    p = w.pulse_plan
    for sp, v in ((p.plan_start, start), (p.plan_end, end), (p.plan_step, step), (p.plan_bars, bars)):
        sp.setValue(v)
    w.pulse_metronome.chk_count_in.setChecked(count_in)
    p.btn_ramp.click()
    return w.pulse.session


def bpms(session, bars):
    """El tempo de cada uno de los primeros `bars` compases de la línea (desde el primer pulso)."""
    line, per = session.line, session.line.meter.per_bar
    return [line.bpm_at(b * per) for b in range(bars)]


def test_the_plan_section_comes_after_the_metronome_with_the_default_plan_described():
    w, _ = make()
    w.set_workmode("pulso")
    p = w.pulse_plan
    assert (p.plan_start.value(), p.plan_end.value(), p.plan_step.value(), p.plan_bars.value()) == (60, 100, 5, 8)
    assert p.plan_text.text() == "9 escalones: 60 → 100 BPM · 3,7 min en 4/4"
    assert p.stairs.speeds == [60, 65, 70, 75, 80, 85, 90, 95, 100] and p.stairs.index == -1
    assert p.btn_ramp.text() == "▶ Empezar con subida" and not p.btn_skip.isEnabled() and not p.btn_restart.isEnabled()
    assert (p.plan_start.minimum(), p.plan_start.maximum(), p.plan_step.maximum(), p.plan_bars.maximum()) == (30, 300, 100, 99)
    w.close()


def test_the_description_follows_the_plan_and_the_beats_of_the_bar_and_the_plan_is_remembered():
    w, _ = make()
    w.set_workmode("pulso")
    p = w.pulse_plan
    p.plan_start.setValue(120); p.plan_end.setValue(60); p.plan_step.setValue(20); p.plan_bars.setValue(4)
    assert p.stairs.speeds == [120, 100, 80, 60] and p.plan_text.text().startswith("4 escalones: 120 → 60 BPM")           # bajando
    before = p.plan_text.text()
    w.pulse_metronome.spin_beats.setValue(3)
    assert p.plan_text.text() != before and p.plan_text.text().endswith("en 3/4")                                     # lo que dura depende de los pulsos del compás
    w.close()
    w2, _ = make()
    q = w2.pulse_plan
    assert (q.plan_start.value(), q.plan_end.value(), q.plan_step.value(), q.plan_bars.value()) == (120, 60, 20, 4)
    w2.close()


def test_starting_with_the_ramp_plays_the_plan_with_a_tempo_change_on_each_bar_line_and_keeps_going_at_the_last():
    w, fake = make()
    w.set_workmode("pulso")
    s = ramp(w)
    assert w.pulse.running and w.pulse.ramp and s.line.lead == pytest.approx(2.4)
    assert bpms(s, 8) == [100, 100, 110, 110, 120, 120, 120, 120]               # y desde el último, a ese tempo hasta que se pare
    per, lead = s.line.meter.per_bar, s.line.lead
    assert s.line.slot_time(2 * per) == pytest.approx(lead + 2 * 2.4)            # el segundo escalón empieza donde acaban los dos compases del primero
    assert s.line.slot_time(4 * per) == pytest.approx(lead + 2 * 2.4 + 2 * 60 / 110 * 4)
    w.close()


def test_while_the_ramp_runs_the_bpm_field_shows_the_step_and_everything_is_locked_and_when_it_stops_the_fixed_tempo_comes_back():
    w, fake = make()
    w.set_workmode("pulso")
    w.pulse_metronome.spin_bpm.setValue(85.0)
    s = ramp(w)
    p, m = w.pulse_plan, w.pulse_metronome
    assert not any(x.isEnabled() for x in (p.plan_start, p.plan_end, p.plan_step, p.plan_bars, m.spin_bpm, m.spin_beats, m.spin_subs))
    assert p.btn_ramp.text() == "■ Parar" and p.btn_ramp.isEnabled() and p.btn_skip.isEnabled() and p.btn_restart.isEnabled()
    at(fake, 2.4 + 2 * 2.4 + 0.5)                                                   # la cuenta atrás, los dos compases del primer escalón y medio del segundo
    w.pulse._tick()
    assert m.spin_bpm.value() == 110.0 and p.stairs.index == 1
    assert w.pulse_transport.lbl_bpm.text().startswith("110")
    assert "escalón 2 de 3 · compás 1 de 2 · después 120 BPM" in w.pulse_transport.lbl_status.text()
    p.btn_ramp.click()                                                              # el mismo botón la para
    assert not w.pulse.running and m.spin_bpm.value() == 85.0 and p.stairs.index == -1
    assert all(x.isEnabled() for x in (p.plan_start, p.plan_end, p.plan_step, p.plan_bars, m.spin_bpm, m.spin_beats, m.spin_subs))
    assert p.btn_ramp.text() == "▶ Empezar con subida" and not p.btn_skip.isEnabled() and not p.btn_restart.isEnabled()
    assert w.settings.value("pulso/bpm", type=float) == 85.0                       # lo que se recuerda es el tempo fijo, no el último escalón
    w.close()


def test_with_a_fixed_tempo_the_plan_is_left_alone_and_cannot_be_started_or_skipped():
    w, _ = make()
    w.set_workmode("pulso")
    space(w)
    p = w.pulse_plan
    assert not w.pulse.ramp and not any(x.isEnabled() for x in (p.plan_start, p.plan_end, p.plan_step, p.plan_bars, p.btn_ramp, p.btn_skip, p.btn_restart))
    assert p.stairs.index == -1
    w.pulse.skip(); w.pulse.restart()                                                # (no hacen nada)
    assert [c.bpm for c in w.pulse.session.line.segments] == [80.0]
    w.close()


def test_the_status_says_the_step_the_bar_and_what_comes_next_and_the_last_step_says_so():
    w, fake = make()
    w.set_workmode("pulso")
    ramp(w)
    at(fake, 2.4 + 0.1)
    w.pulse._tick()
    assert w.pulse_transport.lbl_status.text() == "escalón 1 de 3 · compás 1 de 2 · después 110 BPM"
    at(fake, 2.4 + 2 * 2.4 + 2 * 60 / 110 * 4 + 0.1)
    w.pulse._tick()
    assert w.pulse_transport.lbl_status.text() == "escalón 3 de 3 · compás 1 · último escalón" and w.pulse_plan.stairs.index == 2
    w.close()


def test_skip_goes_to_the_next_step_at_the_next_bar_line_and_pressing_again_before_it_arrives_skips_one_more():
    w, fake = make()
    w.set_workmode("pulso")
    s = ramp(w, start=100, end=140, step=10, bars=4)                               # 100, 110, 120, 130, 140
    per, lead = s.line.meter.per_bar, s.line.lead
    at(fake, lead + 2.4 + 0.6)                                                      # en el segundo compás del primer escalón
    w.pulse_plan.btn_skip.click()
    assert bpms(s, 4) == [100, 100, 110, 110]                                       # el compás en curso acaba a 100 y el siguiente ya es del segundo escalón
    assert s.line.slot_time(2 * per) == pytest.approx(lead + 2 * 2.4)               # (la línea del compás no se mueve)
    w.pulse_plan.btn_skip.click()                                                   # otra vez, antes de que llegue ese compás: un escalón más
    assert bpms(s, 6) == [100, 100, 120, 120, 120, 120]
    w.close()


def test_a_skip_pressed_after_its_bar_line_went_by_counts_from_the_step_that_is_playing_then():
    w, fake = make()
    w.set_workmode("pulso")
    s = ramp(w, start=100, end=140, step=10, bars=4)
    lead = s.line.lead
    at(fake, lead + 2.4 + 0.6); w.pulse.skip()                                      # 110 desde el compás 3 (a los 7,2 s de la línea)
    at(fake, lead + 4.8 + 0.7); w.pulse.skip()                                      # ya sonando el 110: el siguiente salto lleva al 120, en su compás
    assert [g.bpm for g in s.line.segments if g.step is not None][:4] == [100, 110, 120, 130]
    per = s.line.meter.per_bar
    c = next(k for k in range(3 * per, 12 * per, per) if s.line.bpm_at(k) == 120)
    assert s.line.bpm_at(c - 1) == 110 and s.line.bpm_at(c - 3 * per) == 100
    w.close()


def test_skip_does_nothing_in_the_count_in_nor_on_the_last_step():
    w, fake = make()
    w.set_workmode("pulso")
    s = ramp(w, start=100, end=110, step=10, bars=2)                               # 100, 110
    before = [(g.bpm, g.bars) for g in s.line.segments]
    at(fake, 0.4)
    w.pulse.skip(); w.pulse.restart()                                              # en la cuenta atrás
    assert [(g.bpm, g.bars) for g in s.line.segments] == before
    at(fake, 2.4 + 2 * 2.4 + 1.0)                                                  # ya en el último escalón
    after = [(g.bpm, g.bars) for g in s.line.segments]
    w.pulse.skip()
    assert [(g.bpm, g.bars) for g in s.line.segments] == after
    w.close()


def test_restart_goes_back_to_the_first_step_at_the_next_bar_line_and_climbs_again():
    w, fake = make()
    w.set_workmode("pulso")
    s = ramp(w, start=100, end=120, step=10, bars=2)
    per = s.line.meter.per_bar
    at(fake, 2.4 + 2 * 2.4 + 2 * 60 / 110 * 4 + 0.5)                               # en el tercer escalón (el último)
    now = s.elapsed()
    w.pulse_plan.btn_restart.click()
    c = next(k for k in range(per, 60 * per, per) if s.line.bpm_at(k) == 100 and s.line.bpm_at(k - 1) == 120)
    assert s.line.slot_time(c) >= now + 0.3 - 1e-6 and s.line.slot_time(c) < now + 0.3 + 2.1                 # el primer compás que empieza algo después de lo ya entregado
    assert s.line.bpm_at(c + 2 * per) == 110 and s.line.bpm_at(c + 4 * per) == 120
    w.close()


def test_the_audio_of_a_skip_has_the_new_tempo_from_the_bar_line():
    w, fake = make()
    w.set_workmode("pulso")
    s = ramp(w, start=100, end=140, step=40, bars=4)                               # 100 y 140
    per = s.line.meter.per_bar
    at(fake, 2.4 + 1.0)
    w.pulse_plan.btn_skip.click()
    c = next(k for k in range(per, 10 * per, per) if s.line.bpm_at(k) == 140)
    t_change = s.line.slot_time(c)
    at(fake, t_change + 2.0)
    out = fake.stream.output
    hits = [i for i in range(int(s.origin + (t_change - 0.01) * SR), int(s.origin + (t_change + 0.01) * SR)) if abs(out[i]) > 0.01 and abs(out[i - 1]) <= 0.01]
    assert hits and abs((hits[0] - s.origin) / SR - t_change) < 0.002              # el clic del primer pulso del compás nuevo cae en su sitio
    w.close()


def test_closing_the_window_with_the_ramp_running_stops_it(tmp_path):
    w, _ = make(tmp_path, video=True)
    w.set_workmode("pulso"); ramp(w)
    w.close()
    assert not w.pulse.running


# ───────────────────────────── la tarjeta de audio (fase 3) ─────────────────────────────
from PySide6.QtWidgets import QPushButton  # noqa: E402
from strumming.adapters.gui.pulse import NO_CARDS, PICK_CARD  # noqa: E402
from strumming.adapters.gui.pulse_view import LevelMeter  # noqa: E402
from strumming.application.ports import AudioCard  # noqa: E402


def two_cards():
    return FakeDuplex(cards=[AudioCard("Interfaz A", 2, 2, SR), AudioCard("Interfaz B", 4, 2, SR)])


def pick_card(w, name):
    cb = w.pulse_card.cmb_card
    i = cb.findData(name); cb.setCurrentIndex(i); cb.activated.emit(i)


def pick_channel(w, i):
    cb = w.pulse_card.cmb_channel
    cb.setCurrentIndex(i); cb.activated.emit(i)


def sine(amp):
    return lambda pos, n: (amp * np.sin(2 * np.pi * 440 * (pos + np.arange(n)) / SR)).astype(np.float32)


def test_with_a_single_card_it_is_the_one_and_it_is_opened_on_entering_with_the_first_input_and_the_latency_it_declares():
    w, fake = make()
    cp = w.pulse_card
    assert not fake.opened                                                          # fuera del modo no se toca la tarjeta
    w.set_workmode("pulso")
    assert fake.opened == [("Tarjeta falsa", 0)] and fake.stream.started
    assert cp.cmb_card.currentData() == "Tarjeta falsa" and [cp.cmb_channel.itemText(i) for i in range(cp.cmb_channel.count())] == ["Entrada 1", "Entrada 2"]
    assert "12,0 ms" in cp.lbl_latency.text() and cp.lbl_note.isHidden() and w.pulse.problem == ""
    assert w.pulse_transport.btn_record.isEnabled() and w.pulse_plan.btn_ramp.isEnabled()
    w.close()


def test_with_several_cards_none_is_chosen_until_the_person_picks_and_the_pick_and_the_input_are_remembered():
    w, fake = make(fake=two_cards())
    w.set_workmode("pulso")
    cp = w.pulse_card
    assert cp.cmb_card.currentData() == "" and [cp.cmb_card.itemData(i) for i in range(cp.cmb_card.count())] == ["", "Interfaz A", "Interfaz B"]
    assert not fake.opened and w.pulse.problem == PICK_CARD and cp.lbl_note.text() == PICK_CARD
    assert not w.pulse_transport.btn_record.isEnabled() and w.pulse_transport.btn_record.toolTip() == PICK_CARD
    assert not w.pulse_plan.btn_ramp.isEnabled() and w.pulse_plan.btn_ramp.toolTip() == PICK_CARD
    space(w)
    assert not w.pulse.running and w.status.text() == PICK_CARD
    pick_card(w, "Interfaz B")
    assert fake.opened == [("Interfaz B", 0)] and cp.cmb_channel.count() == 4 and w.pulse.problem == "" and cp.lbl_note.isHidden()
    assert w.pulse_transport.btn_record.isEnabled() and w.pulse_transport.btn_record.toolTip().startswith("Empezar")
    first = fake.stream
    pick_channel(w, 2)
    assert fake.opened[-1] == ("Interfaz B", 2) and first.closed and fake.stream is not first and fake.stream.started
    w.close()
    w2, fake2 = make(fake=two_cards())
    w2.set_workmode("pulso")
    assert fake2.opened == [("Interfaz B", 2)] and w2.pulse_card.cmb_card.currentData() == "Interfaz B" and w2.pulse_card.cmb_channel.currentData() == 2
    w2.close()


def test_a_remembered_card_that_is_gone_says_so_and_shows_the_list_without_choosing_for_the_person():
    w, fake = make(fake=two_cards())
    w.set_workmode("pulso"); pick_card(w, "Interfaz B"); w.close()
    w2, fake2 = make(fake=FakeDuplex(cards=[AudioCard("Interfaz A", 2, 2, SR)]))
    w2.set_workmode("pulso")
    cp = w2.pulse_card
    assert "«Interfaz B» ya no está conectada" in cp.lbl_note.text() and cp.lbl_note.isVisibleTo(w2)
    assert cp.cmb_card.currentData() == "" and cp.cmb_card.findData("Interfaz A") >= 0 and not fake2.opened
    assert not w2.pulse_transport.btn_record.isEnabled()
    pick_card(w2, "Interfaz A")
    assert fake2.opened == [("Interfaz A", 0)] and cp.lbl_note.isHidden() and w2.pulse_transport.btn_record.isEnabled()
    w2.close()


def test_without_any_card_the_start_says_why_and_looking_again_finds_the_one_plugged_in_later():
    w, fake = make(fake=FakeDuplex(cards=[]))
    w.set_workmode("pulso")
    cp = w.pulse_card
    assert w.pulse.problem == NO_CARDS and cp.lbl_note.text() == NO_CARDS and not cp.cmb_card.isEnabled() and not cp.cmb_channel.isEnabled()
    assert not w.pulse_transport.btn_record.isEnabled() and w.pulse_transport.btn_record.toolTip() == NO_CARDS
    assert w.pulse_screen.lbl_state.text() == NO_CARDS                              # y la pantalla del modo dice lo mismo en lugar de «pulsa para empezar»
    space(w)
    assert not w.pulse.running and w.status.text() == NO_CARDS and not fake.opened
    fake.card_list.append(AudioCard("Recién conectada", 2, 2, SR))
    cp.refreshRequested.emit()                                                      # «Buscar tarjetas»
    assert cp.cmb_card.currentData() == "Recién conectada" and w.pulse.problem == "" and w.pulse_transport.btn_record.isEnabled()
    space(w)
    assert w.pulse.running
    w.close()


def test_a_card_that_cannot_be_opened_says_why_in_the_panel_and_the_start_and_nothing_hangs():
    fake = FakeDuplex(); fake.fail = "No se pudo abrir la tarjeta de audio: ocupada"
    w, _ = make(fake=fake)
    w.set_workmode("pulso")
    assert w.pulse.problem == fake.fail and w.pulse_card.lbl_note.text() == fake.fail and not w.pulse_transport.btn_record.isEnabled()
    space(w)
    assert not w.pulse.running and "ocupada" in w.status.text()
    fake.fail = None
    w.pulse_card.refreshRequested.emit()
    assert w.pulse.problem == "" and w.pulse_transport.btn_record.isEnabled()
    space(w)
    assert w.pulse.running
    w.close()


def test_the_level_meter_follows_the_input_and_goes_red_near_clipping():
    w, fake = make()
    w.set_workmode("pulso")
    m = w.pulse_card.level
    fake.source = sine(0.5)
    fake.stream.seconds(0.1); w.pulse._tick()
    assert m.db == pytest.approx(20 * np.log10(0.5), abs=0.1) and m.fraction == pytest.approx(0.9, abs=0.01) and not m.clipping
    fake.source = sine(0.99)
    fake.stream.seconds(0.1); w.pulse._tick()
    assert m.clipping and m.fraction > 0.99
    fake.source = None                                                              # la guitarra calla: el nivel baja solo
    fake.stream.seconds(0.1)
    levels = []
    for _ in range(12):
        w.pulse._tick(); levels.append(m.level)
    assert levels == sorted(levels, reverse=True) and levels[-1] < 0.1 * 0.99
    w.close()


def test_the_level_meter_draws_green_amber_and_red_zones():
    m = LevelMeter(); m.resize(200, 10)
    px = lambda x: (lambda c: (c.red(), c.green(), c.blue()))(m.grab().toImage().pixelColor(x, 5))
    m.set_level(10 ** (-30 / 20))                                                  # −30 dB: solo verde
    assert px(60)[1] > px(60)[0] and px(190) == (0x1d, 0x1f, 0x24)
    m.reset(); m.set_level(10 ** (-6 / 20))                                        # −6 dB: verde y ámbar
    assert px(60)[1] > px(60)[0] and px(165)[0] > 200 and 120 < px(165)[1] < 200
    m.reset(); m.set_level(0.99)                                                   # saturando: llega al rojo
    r, g, b = px(196)
    assert r > 200 and g < 110 and b < 110


def test_the_correction_goes_from_minus_fifty_to_plus_fifty_adds_to_the_declared_latency_and_is_remembered():
    w, fake = make()
    w.set_workmode("pulso")
    sp, cp = w.pulse_card.spin_correction, w.pulse_card
    assert (sp.minimum(), sp.maximum(), sp.decimals()) == (-50.0, 50.0, 1) and sp.value() == 0.0 and "con la corrección" not in cp.lbl_latency.text()
    sp.setValue(-30.5)
    assert sp.value() == -30.5 and w.pulse.session.correction == pytest.approx(-0.0305) and w.pulse.session.round_trip == pytest.approx(0.012 - 0.0305)
    assert "con la corrección, -18,5 ms" in cp.lbl_latency.text()
    sp.setValue(80)
    assert sp.value() == 50.0 and "con la corrección, 62,0 ms" in cp.lbl_latency.text()
    w.close()
    w2, _ = make()
    assert w2.pulse_card.spin_correction.value() == 50.0
    w2.set_workmode("pulso")
    assert w2.pulse.session.correction == pytest.approx(0.05)
    w2.close()


def test_while_it_sounds_the_card_the_input_and_the_correction_are_locked_and_free_again_when_it_stops():
    w, _ = make(fake=two_cards())
    w.set_workmode("pulso"); pick_card(w, "Interfaz B")
    cp = w.pulse_card
    assert all(x.isEnabled() for x in (cp.cmb_card, cp.cmb_channel, cp.spin_correction, cp.lbl_refresh))
    space(w)
    assert not any(x.isEnabled() for x in (cp.cmb_card, cp.cmb_channel, cp.spin_correction, cp.lbl_refresh))
    space(w)
    assert all(x.isEnabled() for x in (cp.cmb_card, cp.cmb_channel, cp.spin_correction, cp.lbl_refresh))
    w.close()


def test_a_card_that_goes_away_while_idle_closes_it_says_so_and_can_be_found_again():
    w, fake = make()
    w.set_workmode("pulso")
    gone = fake.stream
    gone.unplug(); fake.card_list = []                                              # (y el sistema ya no la lista)
    w.pulse._tick()
    cp = w.pulse_card
    assert gone.closed and w.pulse.session is None and "«Tarjeta falsa» se ha desconectado" in cp.lbl_note.text()
    assert "se ha desconectado" in w.status.text() and not w.pulse_transport.btn_record.isEnabled() and w.pulse.problem != ""
    fake.card_list = [AudioCard("Tarjeta falsa", 2, 2, SR)]
    cp.refreshRequested.emit()
    assert w.pulse.session is not None and fake.stream is not gone and fake.stream.started and w.pulse_transport.btn_record.isEnabled()
    w.close()


def test_a_card_that_goes_away_while_it_sounds_stops_the_metronome_and_gives_back_the_window(tmp_path):
    w, fake = make(tmp_path, video=True)
    w.set_workmode("pulso"); space(w)
    assert w.pulse.running and not w.mode_buttons["rasgueos"].isEnabled()
    fake.stream.unplug(); fake.card_list = []
    w.pulse._tick()
    assert not w.pulse.running and "se ha desconectado" in w.status.text() and w.pulse_card.lbl_note.isVisibleTo(w)
    assert all(b.isEnabled() for b in w.mode_buttons.values()) and w._acts["Abrir…"].isEnabled()
    assert w.pulse_metronome.spin_bpm.isEnabled() and w.pulse_card.spin_correction.isEnabled()
    w.close()


def test_no_signal_for_a_few_seconds_suggests_checking_the_microphone_permission_and_clears_when_the_signal_comes():
    w, fake = make()
    w.set_workmode("pulso")
    cp = w.pulse_card
    fake.stream.seconds(2.0); w.pulse._tick()
    assert cp.lbl_note.isHidden()                                                   # todavía no: un silencio corto no es raro
    fake.stream.seconds(1.2); w.pulse._tick()
    assert cp.lbl_note.isVisibleTo(w) and "entrada 1" in cp.lbl_note.text() and "Privacidad y seguridad → Micrófono" in cp.lbl_note.text()
    assert w.pulse_transport.btn_record.isEnabled()                                 # (es un aviso: se puede empezar igualmente)
    fake.source = sine(0.2)
    fake.stream.seconds(0.1); w.pulse._tick()
    assert cp.lbl_note.isHidden()
    w.close()


def test_the_card_stays_open_while_idle_in_the_mode_and_is_let_go_when_leaving_it(tmp_path):
    w, fake = make(tmp_path, video=True)
    w.set_workmode("pulso")
    first = fake.stream
    w.pulse._tick(); w.pulse._tick()
    assert first.started and not first.closed and len(fake.opened) == 1
    w.set_workmode("ver")
    assert first.closed and w.pulse.session is None
    w.set_workmode("pulso")
    assert len(fake.opened) == 2 and fake.stream is not first and fake.stream.started
    w.close()
    assert fake.stream.closed


# ───────────────────────────── cada rasgueo respecto al pulso, en vivo (fase 4) ─────────────────────────────
from test_pulse_session import play  # noqa: E402
from strumming.adapters.gui.pulse_view import DeviationStrip, GapsView  # noqa: E402
from strumming.domain.metronome import FAST_SLOT_S  # noqa: E402
from strumming.domain.pulse import Objective, gap_table  # noqa: E402


def pick_kind(w, i):
    w.pulse_objective.buttons[i].click()


def tocar(w, fake, devs, count_in=False, bpm=120.0, every=2, extra_s=0.6):
    """Empieza (a tempo fijo, sin cuenta atrás salvo que se pida) y hace que la guitarra falsa toque un rasgueo cada `every` huecos con esos desvíos."""
    w.pulse_metronome.spin_bpm.setValue(bpm); w.pulse_metronome.chk_count_in.setChecked(count_in)
    space(w)
    s = w.pulse.session
    play(fake, s, devs, every=every)
    at(fake, s.line.slot_time(every * len(devs)) + extra_s)
    s.drain(); w.pulse._tick()
    return s


def test_the_objective_has_three_choices_each_one_with_its_own_offset_and_margin_that_are_remembered():
    w, _ = make()
    w.set_workmode("pulso")
    o = w.pulse_objective
    assert o.objective() == Objective("sobre", 0, 15) and o.lbl_zone.text() == "0 ± 15 ms"
    assert (o.spin_offset.minimum(), o.spin_offset.maximum(), o.spin_margin.minimum(), o.spin_margin.maximum()) == (-100, 100, 1, 50)
    pick_kind(w, 1)
    assert o.objective() == Objective("antes", -30, 15) and o.lbl_zone.text() == "−30 ± 15 ms"
    o.spin_offset.setValue(-45); o.spin_margin.setValue(10)
    assert o.objective() == Objective("antes", -45, 10) and o.lbl_zone.text() == "−45 ± 10 ms"
    pick_kind(w, 2)
    assert o.objective() == Objective("despues", 30, 15) and o.lbl_zone.text() == "+30 ± 15 ms"
    pick_kind(w, 1)
    assert o.objective() == Objective("antes", -45, 10)                                # cada uno recuerda lo suyo
    assert w.pulse_screen.lbl_objective.text() == "Antes −45 ± 10 ms"
    w.close()
    w2, _ = make()
    o2 = w2.pulse_objective
    assert o2.objective() == Objective("antes", -45, 10)
    pick_kind(w2, 0)
    assert o2.objective() == Objective("sobre", 0, 15) and w2.pulse_screen.lbl_objective.text() == "Sobre 0 ± 15 ms"
    w2.close()


def test_the_objective_is_locked_while_it_sounds():
    w, _ = make()
    w.set_workmode("pulso")
    o = w.pulse_objective
    space(w)
    assert not any(x.isEnabled() for x in (*o.buttons, o.spin_offset, o.spin_margin))
    space(w)
    assert all(x.isEnabled() for x in (*o.buttons, o.spin_offset, o.spin_margin))
    w.close()


def test_strums_thirty_ms_before_the_pulse_land_at_minus_thirty_on_the_strip_and_are_green_for_the_objective_before_minus_thirty():
    w, fake = make()
    w.set_workmode("pulso"); pick_kind(w, 1)
    tocar(w, fake, [-30.0] * 20)
    sc = w.pulse_screen
    assert len(sc.strip.devs) == 16 and all(abs(d + 30) <= 2 for d in sc.strip.devs)
    assert sc.lbl_last.text() in {f"−{n} ms" for n in (28, 29, 30, 31, 32)} and sc.lbl_verdict.text() == "en zona"
    assert sc.lbl_count.text() == "últimos 16: 16 en zona (100 %)" and "dispersión" in sc.lbl_trend.text() and sc.lbl_trend.text().startswith("media de los 8 últimos −")
    assert "color:#4fbf7a" in sc.lbl_last.styleSheet()
    sc.strip.resize(800, 400)
    img = sc.strip.grab().toImage()
    x, y = sc.strip.x_of(-30), sc.strip.y_of(0)                                                                    # el último rasgueo, abajo
    c = img.pixelColor(int(x), int(y))
    assert (c.red(), c.green(), c.blue()) == (0x4f, 0xbf, 0x7a)                                                    # verde
    w.close()


def test_strums_forty_ms_late_are_orange_and_the_text_says_how_far_out_of_the_zone_and_on_which_side():
    w, fake = make()
    w.set_workmode("pulso"); pick_kind(w, 1)                                                                       # antes: la zona va de −45 a −15
    tocar(w, fake, [40.0] * 6)
    sc = w.pulse_screen
    assert all(abs(d - 40) <= 2 for d in sc.strip.devs)
    assert sc.lbl_verdict.text() in {f"fuera de la zona: {n} ms tarde" for n in (53, 54, 55, 56, 57)} and "color:#f0a020" in sc.lbl_last.styleSheet()
    sc.strip.resize(800, 400)
    c = sc.strip.grab().toImage().pixelColor(int(sc.strip.x_of(40)), int(sc.strip.y_of(0)))
    assert (c.red(), c.green(), c.blue()) == (0xf0, 0xa0, 0x20)                                                    # naranja
    w.close()
    w2, fake2 = make()
    w2.set_workmode("pulso"); pick_kind(w2, 2)                                                                     # después: la zona va de +15 a +45
    tocar(w2, fake2, [-20.0] * 4)
    assert w2.pulse_screen.lbl_verdict.text() in {f"fuera de la zona: {n} ms pronto" for n in (33, 34, 35, 36, 37)}
    w2.close()


def test_the_counts_the_mean_of_the_last_eight_and_the_dispersion_follow_the_last_sixteen():
    w, fake = make()
    w.set_workmode("pulso")                                                                                        # sobre el pulso: de −15 a +15
    devs = [0.0] * 8 + [40.0] * 4 + [-10.0] * 8                                                                    # 20 rasgueos
    tocar(w, fake, devs)
    sc = w.pulse_screen
    last16 = devs[-16:]
    in_zone = sum(1 for d in last16 if abs(d) <= 15)
    assert sc.lbl_count.text() == f"últimos 16: {in_zone} en zona ({round(100 * in_zone / 16)} %)"
    mean8 = sum(devs[-8:]) / 8
    shown = re.search(r"media de los 8 últimos ([−+]?\d+(?:,\d)?) ms · dispersión (\d+(?:,\d)?) ms", sc.lbl_trend.text())
    assert shown and float(shown.group(1).replace("−", "-").replace(",", ".")) == pytest.approx(mean8, abs=2.0)
    spread = (sum((d - sum(last16) / 16) ** 2 for d in last16) / 16) ** 0.5
    assert float(shown.group(2).replace(",", ".")) == pytest.approx(spread, abs=2.5)
    assert w.pulse_screen.strip.mean == pytest.approx(mean8, abs=2.0)
    w.close()


def test_the_older_dots_fade_and_the_strip_keeps_only_the_last_sixteen():
    w, fake = make()
    w.set_workmode("pulso"); pick_kind(w, 1)                                                                       # «antes −30»: los puntos (a −30) caen lejos de la raya del pulso
    tocar(w, fake, [-30.0] * 20)
    sc = w.pulse_screen.strip
    sc.resize(800, 400)
    img = sc.grab().toImage()
    assert len(sc.devs) == 16
    new = img.pixelColor(int(sc.x_of(sc.devs[-1])), int(sc.y_of(0)))                                              # el último, abajo: verde pleno
    old = img.pixelColor(int(sc.x_of(sc.devs[0])), int(sc.y_of(15)))                                              # el más viejo, arriba: casi transparente, se funde con el fondo
    assert (new.red(), new.green(), new.blue()) == (0x4f, 0xbf, 0x7a)
    assert 0x17 < old.green() < new.green() - 0x30
    w.close()


def test_a_strum_beyond_the_hundred_ms_of_the_scale_is_pinned_to_the_edge_as_a_ring():
    st = DeviationStrip(); st.resize(800, 400)
    st.set_data([250.0, -250.0], Objective(), None)                                                                # el último (abajo) a 250 ms antes del pulso
    img = st.grab().toImage()
    assert st.x_of(250.0) == st.x_of(100.0) and st.x_of(-250.0) == st.x_of(-100.0)
    cx, cy = int(st.x_of(-250.0)), int(st.y_of(0))
    ring = [img.pixelColor(cx + dx, cy) for dx in (-8, -7, -6)] + [img.pixelColor(cx + dx, cy) for dx in (6, 7, 8)]
    assert any(c.red() > 0xd0 and 0x70 < c.green() < 0xc0 and c.blue() < 0x70 for c in ring)                      # el aro es naranja (fuera de la zona)
    centre = img.pixelColor(cx, cy)
    assert centre.red() < 0x60 and centre.green() < 0x60                                                           # y por dentro está hueco: no es un punto lleno


def test_what_is_played_in_the_count_in_does_not_appear_on_the_strip():
    w, fake = make()
    w.set_workmode("pulso")
    w.pulse_metronome.spin_bpm.setValue(120.0); w.pulse_metronome.chk_count_in.setChecked(True)
    space(w)
    s = w.pulse.session
    play(fake, s, [0.0] * 4, first_slot=-8, every=2)                                                               # los cuatro de la cuenta atrás
    at(fake, s.line.slot_time(4) + 0.3); s.drain(); w.pulse._tick()
    assert w.pulse_screen.lbl_last.text() == "—" and w.pulse_screen.lbl_count.text() == "Aún no hay rasgueos" and s.hits == []
    w.close()


def test_the_gaps_of_the_bar_show_the_last_eight_bars_hole_by_hole_with_the_mean_of_each_and_no_play_where_nothing_was_played():
    w, fake = make()
    w.set_workmode("pulso")
    tocar(w, fake, [-10.0, 12.0, 0.0, 30.0] * 5, every=2, extra_s=0.3)                                            # un rasgueo en cada pulso, no en las «y»
    sc = w.pulse_screen
    sc.btn_gaps.click()
    w.pulse._tick()
    g = sc.gaps
    assert sc.view() == "huecos" and g.names == ["1", "y", "2", "y", "3", "y", "4", "y"]
    assert len(g.table.rows) <= 8 and g.table.rows[-1][0] == len(g.table.rows) - 1 + g.table.rows[0][0]
    means = g.table.means
    assert all(means[i] is None for i in (1, 3, 5, 7)) and all(means[i] is not None for i in (0, 2, 4, 6))
    assert means[0] == pytest.approx(-10.0, abs=2.5) and means[2] == pytest.approx(12.0, abs=2.5)
    g.resize(800, 400)
    img = g.grab().toImage()
    cell = g.mean_center(2)
    area = [img.pixelColor(int(cell.x()) + dx, int(cell.y()) + dy) for dx in range(-14, 15, 2) for dy in range(-6, 7, 2)]
    assert any(c.green() > 0x80 or c.red() > 0xb0 for c in area)                                                  # el número de la media de ese hueco está pintado
    w.close()


def test_the_gap_table_is_drawn_with_numbers_when_there_is_room_and_dots_when_there_is_not():
    g = GapsView(); g.resize(900, 400)
    names = ["1", "y", "2", "y"]
    t = gap_table([], 4, 1)
    from strumming.domain.pulse import Hit
    hits = [Hit(0, 0, -12.0, 0, 0, 0, 120.0), Hit(0, 2, 30.0, 2, 1, 0, 120.0)]
    t = gap_table(hits, 4, 1)
    g.set_data(t, Objective(), names, 0)
    img = g.grab().toImage()
    c = g.cell_center(0, 0)
    assert any(img.pixelColor(int(c.x()) + dx, int(c.y()) + dy).green() > 0x80 for dx in range(-12, 13) for dy in range(-6, 7))
    wide = ["1", "y"] * 24                                                                                        # 12 pulsos × 4: columnas estrechas
    t = gap_table([Hit(0, 0, -12.0, 0, 0, 0, 120.0)], 48, 0)
    g.set_data(t, Objective(), wide, -1); g.resize(700, 300)
    c = g.cell_center(0, 0)
    img = g.grab().toImage()
    assert img.pixelColor(int(c.x()), int(c.y())).green() > 0x80                                                  # un punto de color, sin número


def test_the_view_chosen_is_remembered_and_the_gaps_follow_the_clock_even_with_no_new_hits():
    w, fake = make()
    w.set_workmode("pulso")
    w.pulse_screen.btn_gaps.click()
    w.close()
    w2, fake2 = make()
    w2.set_workmode("pulso")
    assert w2.pulse_screen.view() == "huecos" and w2.pulse_screen.btn_gaps.isChecked()
    w2.pulse_metronome.chk_count_in.setChecked(False)
    space(w2)
    s = w2.pulse.session
    at(fake2, 0.3); w2.pulse._tick()
    assert w2.pulse_screen.gaps.current == 0
    at(fake2, 0.55); w2.pulse._tick()                                                                              # a 80 BPM los huecos duran 0,375 s: de 0,375 a 0,75 s es el segundo
    assert w2.pulse_screen.gaps.current == 1
    at(fake2, 0.85); w2.pulse._tick()
    assert w2.pulse_screen.gaps.current == 2
    w2.close()


def test_a_grid_too_fast_to_tell_the_attacks_apart_warns_before_and_while_it_sounds():
    w, fake = make()
    w.set_workmode("pulso")
    m = w.pulse_metronome
    m.spin_subs.setValue(4); m.spin_bpm.setValue(240.0)                                                           # 62,5 ms por hueco
    assert m.lbl_warning.isHidden() and "Pulsa" in w.pulse_screen.lbl_state.text()
    m.spin_bpm.setValue(300.0)                                                                                    # 50 ms
    assert m.lbl_warning.isVisibleTo(w) and "menos de 60 ms" in m.lbl_warning.text() and 60 / 300 / 4 < FAST_SLOT_S
    space(w)
    at(fake, 4.0); w.pulse._tick()
    assert "menos de 60 ms" in w.pulse_screen.lbl_state.text()
    space(w)
    m.spin_bpm.setValue(100.0)
    assert m.lbl_warning.isHidden()
    p = w.pulse_plan
    p.plan_start.setValue(100); p.plan_end.setValue(300)
    assert "⚠" in p.plan_text.text()
    w.close()


def test_when_it_stops_what_happened_stays_on_screen_and_a_new_start_clears_it():
    w, fake = make()
    w.set_workmode("pulso")
    tocar(w, fake, [0.0] * 6)
    assert w.pulse_screen.lbl_last.text() != "—"
    space(w)
    assert not w.pulse.running and w.pulse_screen.lbl_last.text() != "—" and len(w.pulse_screen.strip.devs) == 6
    assert w.pulse_screen.lbl_count.text() == "últimos 6: 6 en zona (100 %)"
    pick_kind(w, 1)                                                                                               # cambiar el objetivo vuelve a medir lo mismo con la zona nueva (de −45 a −15)
    sc = w.pulse_screen
    assert sc.lbl_objective.text() == "Antes −30 ± 15 ms" and len(sc.strip.devs) == 6
    assert sc.lbl_count.text() == "últimos 6: 0 en zona (0 %)" and sc.lbl_verdict.text() in {f"fuera de la zona: {n} ms tarde" for n in (13, 14, 15, 16, 17)}
    assert sc.strip.objective == Objective("antes", -30, 15)
    space(w)
    assert w.pulse_screen.lbl_last.text() == "—" and w.pulse_screen.strip.devs == ()
    w.close()


# ───────────────────────────── la toma: la línea, parar y guardar (fase 5) ─────────────────────────────
import json  # noqa: E402
from datetime import datetime  # noqa: E402

import soundfile as sf  # noqa: E402

from strumming.adapters.gui.pulse import PENDING_TIP, TAKE_RUNNING, TAKE_RUNNING_ASK  # noqa: E402
from strumming.adapters.gui.pulse_view import TakeLine, tick_step  # noqa: E402
from strumming.application.pulse_session import LEAD_S  # noqa: E402
from strumming.domain.take import Span, Take  # noqa: E402

NOW = datetime(2026, 12, 20, 10, 31, 7)


def with_folder(w, tmp_path, name="Tomas"):
    """Deja la carpeta de tomas elegida (como si ya se hubiera preguntado) y la hora de la prueba fija."""
    folder = tmp_path / name
    w.pulse._set_folder(str(folder))
    w.pulse._now = lambda: NOW
    return folder


def plan_take_run(w, fake, devs=None, seconds=20.0, stop=True, count_in=True):
    """Una toma con el plan 60 → 70 BPM de dos compases por escalón (tres escalones), tocando un rasgueo cada dos huecos, parada `seconds` s
    después del primer pulso. Devuelve la sesión."""
    p = w.pulse_plan
    p.plan_start.setValue(60); p.plan_end.setValue(70); p.plan_step.setValue(5); p.plan_bars.setValue(2)
    w.pulse_metronome.chk_count_in.setChecked(count_in)
    w.pulse_objective.buttons[1].click()                                                                           # antes −30 ± 15
    assert w.pulse.start(ramp=True)
    s = w.pulse.session
    play(fake, s, devs if devs is not None else [-30.0] * 40, every=2)
    run_to(fake, s, s.line.lead + seconds)
    s.drain(); w.pulse._tick()
    if stop:
        w.pulse.stop()
    return s


def fixed_take_run(w, fake, devs, seconds, bpm=120.0, count_in=False):
    w.pulse_metronome.spin_bpm.setValue(bpm); w.pulse_metronome.chk_count_in.setChecked(count_in)
    assert w.pulse.start()
    s = w.pulse.session
    if devs:
        play(fake, s, devs, every=2)
    run_to(fake, s, s.line.lead + seconds)
    s.drain(); w.pulse._tick()
    return s


def test_the_take_line_grows_while_playing_with_now_at_its_right_edge_and_a_summary_above_it(tmp_path):
    w, fake = make()
    w.set_workmode("pulso")
    with_folder(w, tmp_path)
    tl = w.pulse_screen.take_line
    assert not tl.playing and w.pulse_screen.lbl_summary.text().startswith("La línea de la toma irá creciendo")
    fixed_take_run(w, fake, [0.0] * 10, 3.0)
    assert tl.playing and tl.now == pytest.approx(3.0, abs=0.1) and tl.visible_seconds() == 10.0                    # al principio enseña 10 s
    assert tl.x_of(tl.now) < tl.plot_rect().right() - 0.5 * tl.plot_rect().width()
    at(fake, 12.0 + 0.1); w.pulse.session.drain(); w.pulse._tick()
    assert tl.visible_seconds() == pytest.approx(12.0, abs=0.1) and tl.x_of(tl.now) == pytest.approx(tl.plot_rect().right(), abs=2)   # «ahora», en el borde derecho
    assert tl.x_of(0.0) == tl.plot_rect().left()                                                                    # y el principio no se mueve
    m = re.fullmatch(r"0:12 · (\d+) rasgueos · (\d+) % en zona · media ([−+]?\d+) ms · dispersión (\d+) ms", w.pulse_screen.lbl_summary.text())
    assert m and int(m.group(1)) == len(tl.hits) == 10 and int(m.group(2)) == 100
    assert w.pulse_screen.lbl_take.text() == TAKE_RUNNING                                                           # con la carpeta elegida: dice que se guardará sola
    w.pulse.stop(); w.close()


def test_the_footer_says_the_folder_will_be_asked_when_there_is_none_yet():
    w, fake = make()
    w.set_workmode("pulso")
    fixed_take_run(w, fake, [], 1.0)
    assert w.pulse_screen.lbl_take.text() == TAKE_RUNNING_ASK
    w.pulse.stop()                                                                                                  # (una toma sin rasgueos se descarta antes de preguntar nada)
    w.close()


def test_the_footer_says_where_the_take_will_go_once_the_folder_is_known(tmp_path):
    w, fake = make()
    w.set_workmode("pulso")
    with_folder(w, tmp_path)
    fixed_take_run(w, fake, [], 1.0)
    assert w.pulse_screen.lbl_take.text() == TAKE_RUNNING
    w.pulse.stop(); w.close()


def test_stopping_saves_a_three_step_take_with_its_name_its_lossless_audio_and_its_analysis(tmp_path):
    w, fake = make()
    w.set_workmode("pulso")
    folder = with_folder(w, tmp_path)
    s = plan_take_run(w, fake)
    names = sorted(p.name for p in folder.iterdir())
    assert names == ["Toma 2026-12-20 10.31.flac", "Toma 2026-12-20 10.31.pulso.json"]
    info = sf.info(str(folder / names[0]))
    assert (info.format, info.channels, info.samplerate) == ("FLAC", 1, SR) and info.frames == fake.stream.pos - int(LEAD_S * SR)      # incluida la cuenta atrás
    d = json.loads((folder / names[1]).read_text(encoding="utf-8"))
    take = Take.from_dict(d)
    assert take is not None and d["version"] == 1 and d["audio"] == names[0] and take.duration == pytest.approx(20.0, abs=0.05)
    assert [(sp.step, sp.bpm) for sp in take.spans] == [(0, 60.0), (1, 65.0), (2, 70.0)]
    assert [round(sp.bars, 1) for sp in take.spans[:2]] == [2.0, 2.0] and 1.2 < take.spans[2].bars < 1.5
    assert take.plan.start == 60 and take.plan.end == 70 and take.objective.label() == "Antes −30 ± 15 ms" and take.count_in and take.card == "Tarjeta falsa"
    assert len(take.hits) == 22 and [sum(1 for h in take.hits if h.step == i) for i in range(3)] == [8, 8, 6]
    assert d["summary"]["strums"] == 22 and d["summary"]["in_zone"] == 22 and d["summary"]["mean_ms"] == pytest.approx(-30.0, abs=1.5)
    assert (take.latency_ms, take.correction_ms) == (12.0, 0.0)
    assert w.pulse_takes.lbl_status.text() == "Toma guardada: Toma 2026-12-20 10.31 (0:20)." and w.status.text() == w.pulse_takes.lbl_status.text()
    assert w.pulse_screen.lbl_take.text() == w.pulse_takes.lbl_status.text() and not w.pulse_takes.lbl_pending.isVisibleTo(w)
    assert leftovers() == []                                                         # el audio provisional se ha ido
    w.close()


def test_after_stopping_the_take_line_keeps_the_whole_take_with_its_steps_and_no_now(tmp_path):
    w, fake = make()
    w.set_workmode("pulso")
    with_folder(w, tmp_path)
    plan_take_run(w, fake)
    sc, tl = w.pulse_screen, w.pulse_screen.take_line
    assert not tl.playing and tl.now == pytest.approx(20.0, abs=0.05) and len(tl.hits) == 22 and [(s.step, s.bpm) for s in tl.spans] == [(0, 60.0), (1, 65.0), (2, 70.0)]
    assert sc.lbl_summary.text().startswith("0:20 · 22 rasgueos · 100 % en zona · media −30 ms")
    pick_kind(w, 0)                                                                                                  # con «sobre el pulso» la misma toma queda fuera de la zona
    assert sc.lbl_summary.text().startswith("0:20 · 22 rasgueos · 0 % en zona")
    w.close()


def test_a_take_shorter_than_ten_seconds_is_not_saved_and_the_screen_says_so(tmp_path):
    w, fake = make()
    w.set_workmode("pulso")
    folder = with_folder(w, tmp_path)
    fixed_take_run(w, fake, [0.0] * 6, 9.0)
    w.pulse.stop()
    assert w.pulse_takes.lbl_status.text() == "La toma dura menos de 10 s: no se ha guardado." and w.pulse_screen.lbl_take.text() == w.pulse_takes.lbl_status.text()
    assert not folder.exists() and leftovers() == [] and w.pulse._unsaved is None
    assert w.pulse_transport.btn_record.isEnabled()
    w.close()


def test_a_take_without_a_single_strum_is_not_saved_either(tmp_path):
    w, fake = make()
    w.set_workmode("pulso")
    folder = with_folder(w, tmp_path)
    fixed_take_run(w, fake, [], 12.0)
    w.pulse.stop()
    assert w.pulse_takes.lbl_status.text() == "La toma no tiene ningún rasgueo: no se ha guardado." and not folder.exists()
    assert leftovers() == []
    w.close()


def test_the_first_time_it_asks_for_the_folder_and_remembers_the_answer(tmp_path, monkeypatch):
    w, fake = make()
    w.set_workmode("pulso")
    asked = []
    chosen = tmp_path / "Mis tomas"
    monkeypatch.setattr(PulseController, "_ask_folder", lambda self: asked.append(1) or str(chosen))
    w.pulse._now = lambda: NOW
    assert "aún sin elegir" in w.pulse_takes.lbl_folder.text() and w.settings.value("pulso/takes_folder", "") == ""
    fixed_take_run(w, fake, [0.0] * 8, 12.0); w.pulse.stop()
    assert asked == [1] and len(list(chosen.iterdir())) == 2
    assert w.settings.value("pulso/takes_folder") == str(chosen) and str(chosen) in w.pulse_takes.lbl_folder.text()
    w.pulse._now = lambda: datetime(2026, 12, 20, 11, 2, 0)
    fixed_take_run(w, fake, [0.0] * 8, 12.0); w.pulse.stop()
    assert asked == [1] and len(list(chosen.iterdir())) == 4                                                         # la segunda vez ya no pregunta
    w.close()


def test_the_dialog_proposes_documents_strumming_tomas_and_lets_use_it_choose_another_or_leave_it_for_later(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    QApplication.instance() or QApplication([])
    shown = []

    def press(label):
        def fake_exec(self):
            shown.append((self.text(), self.informativeText()))
            next(b for b in self.buttons() if b.text() == label).click()
            return 0
        return fake_exec

    seen = []
    choose = lambda start: seen.append(start) or "/otra/carpeta"
    monkeypatch.setattr(QMessageBox, "exec", press("Usar esa carpeta"))
    assert pulse_mod.ask_folder(None, "/x/Documents/Strumming/Tomas", choose) == "/x/Documents/Strumming/Tomas"
    assert shown[0][0] == "¿Dónde guardo tus tomas?" and "/x/Documents/Strumming/Tomas" in shown[0][1]
    monkeypatch.setattr(QMessageBox, "exec", press("Elegir otra…"))
    assert pulse_mod.ask_folder(None, "/x/y", choose) == "/otra/carpeta" and seen and seen[0].endswith("Documents")
    monkeypatch.setattr(QMessageBox, "exec", press("Ahora no"))
    assert pulse_mod.ask_folder(None, "/x/y", choose) is None
    real = pulse_mod.Path.home() / "Documents" / "Strumming" / "Tomas"
    assert str(real).endswith("Documents/Strumming/Tomas")                                                           # la propuesta de verdad, la de la persona


def test_if_the_question_is_left_for_later_the_take_waits_and_nothing_new_can_start_until_it_is_saved_or_dropped(tmp_path, monkeypatch):
    w, fake = make()
    w.set_workmode("pulso")
    w.pulse._now = lambda: NOW
    monkeypatch.setattr(PulseController, "_ask_folder", lambda self: None)
    fixed_take_run(w, fake, [0.0] * 8, 12.0); w.pulse.stop()
    tp = w.pulse_takes
    assert w.pulse._unsaved is not None and tp.lbl_pending.isVisibleTo(w) and "elige en qué carpeta" in tp.lbl_status.text()
    assert len(leftovers()) == 1                                                     # el audio sigue provisional, no se ha perdido
    assert not w.pulse_transport.btn_record.isEnabled() and w.pulse_transport.btn_record.toolTip() == PENDING_TIP
    assert not w.pulse_plan.btn_ramp.isEnabled() and w.pulse_plan.btn_ramp.toolTip() == PENDING_TIP
    space(w)
    assert not w.pulse.running and w.status.text() == PENDING_TIP                                                    # ni con la barra espaciadora
    monkeypatch.setattr(PulseController, "_choose_folder", lambda self, start: str(tmp_path / "Elegida"))
    tp.saveElsewhereRequested.emit()
    assert w.pulse._unsaved is None and not tp.lbl_pending.isVisibleTo(w) and tp.lbl_status.text().startswith("Toma guardada: Toma 2026-12-20 10.31")
    assert len(list((tmp_path / "Elegida").iterdir())) == 2 and leftovers() == []
    assert w.settings.value("pulso/takes_folder") == str(tmp_path / "Elegida") and w.pulse_transport.btn_record.isEnabled() and w.pulse_plan.btn_ramp.isEnabled()
    w.close()


def test_a_folder_that_cannot_be_written_keeps_the_take_and_a_working_folder_saves_it(tmp_path, monkeypatch):
    w, fake = make()
    w.set_workmode("pulso")
    blocked = tmp_path / "no-es-carpeta"
    blocked.write_text("x")
    w.pulse._set_folder(str(blocked)); w.pulse._now = lambda: NOW
    fixed_take_run(w, fake, [0.0] * 8, 12.0); w.pulse.stop()
    tp = w.pulse_takes
    assert w.pulse._unsaved is not None and "no-es-carpeta" in tp.lbl_status.text() and "La toma sigue sin guardar" in tp.lbl_status.text()
    assert tp.lbl_pending.isVisibleTo(w) and not w.pulse_transport.btn_record.isEnabled()
    monkeypatch.setattr(PulseController, "_choose_folder", lambda self, start: str(tmp_path / "Buena"))
    tp.saveElsewhereRequested.emit()
    assert w.pulse._unsaved is None and sorted(p.name for p in (tmp_path / "Buena").iterdir()) == ["Toma 2026-12-20 10.31.flac", "Toma 2026-12-20 10.31.pulso.json"]
    w.close()


def test_the_take_that_could_not_be_saved_can_be_dropped_and_then_a_new_one_starts(tmp_path):
    w, fake = make()
    w.set_workmode("pulso")
    blocked = tmp_path / "no-es-carpeta"; blocked.write_text("x")
    w.pulse._set_folder(str(blocked)); w.pulse._now = lambda: NOW
    fixed_take_run(w, fake, [0.0] * 8, 12.0); w.pulse.stop()
    assert w.pulse._unsaved is not None
    w.pulse_takes.discardRequested.emit()
    assert w.pulse._unsaved is None and w.pulse_takes.lbl_status.text() == "La toma sin guardar se ha descartado." and not w.pulse_takes.lbl_pending.isVisibleTo(w)
    assert leftovers() == [] and w.pulse_transport.btn_record.isEnabled()
    assert w.pulse.start() and w.pulse.running
    w.pulse.stop(); w.close()


def test_changing_the_folder_only_affects_the_new_takes_and_the_old_ones_stay_where_they_were(tmp_path, monkeypatch):
    w, fake = make()
    w.set_workmode("pulso")
    a = with_folder(w, tmp_path, "A")
    fixed_take_run(w, fake, [0.0] * 8, 12.0); w.pulse.stop()
    assert len(list(a.iterdir())) == 2
    b = tmp_path / "B"
    monkeypatch.setattr(PulseController, "_choose_folder", lambda self, start: str(b))
    w.pulse_takes.changeFolderRequested.emit()
    assert w.settings.value("pulso/takes_folder") == str(b) and str(b) in w.pulse_takes.lbl_folder.text()
    w.pulse._now = lambda: datetime(2026, 12, 20, 12, 0, 0)
    fixed_take_run(w, fake, [0.0] * 8, 12.0); w.pulse.stop()
    assert len(list(a.iterdir())) == 2 and [p.name for p in b.iterdir() if p.suffix == ".flac"] == ["Toma 2026-12-20 12.00.flac"]
    monkeypatch.setattr(PulseController, "_choose_folder", lambda self, start: None)                                  # cancelar no cambia nada
    w.pulse_takes.changeFolderRequested.emit()
    assert w.settings.value("pulso/takes_folder") == str(b)
    w.close()


def test_when_the_card_fails_in_the_middle_what_was_played_is_saved_and_the_take_says_so(tmp_path):
    w, fake = make()
    w.set_workmode("pulso")
    folder = with_folder(w, tmp_path)
    s = fixed_take_run(w, fake, [0.0] * 12, 14.0)
    fake.stream.unplug()
    w.pulse._tick()
    assert not w.pulse.running
    d = json.loads(next(folder.glob("*.pulso.json")).read_text(encoding="utf-8"))
    assert d["note"].startswith("La tarjeta de audio «Tarjeta falsa» se desconectó") and d["duration"] == pytest.approx(14.0, abs=0.1) and d["summary"]["strums"] >= 10
    assert next(folder.glob("*.flac")).exists() and "Toma guardada" in w.pulse_takes.lbl_status.text() and "se desconectó" in w.pulse_takes.lbl_status.text()
    w.close()


def test_closing_the_window_in_the_middle_of_a_take_stops_it_and_saves_it_without_asking(tmp_path):
    w, fake = make()
    w.set_workmode("pulso")
    folder = with_folder(w, tmp_path)
    fixed_take_run(w, fake, [0.0] * 8, 12.0)
    assert w.pulse.running
    w.close()
    assert not w.pulse.running and len(list(folder.iterdir())) == 2


def test_closing_in_the_middle_of_the_very_first_take_uses_the_proposed_folder_without_remembering_it(tmp_path):
    w, fake = make()
    w.set_workmode("pulso")
    w.pulse._now = lambda: NOW
    fixed_take_run(w, fake, [0.0] * 8, 12.0)
    w.close()                                                                                                       # sin carpeta elegida: ni pregunta ni se pierde la toma
    proposed = tmp_path / "Documentos" / "Strumming" / "Tomas"
    assert len(list(proposed.iterdir())) == 2 and w.settings.value("pulso/takes_folder", "") == ""


def test_while_a_take_runs_the_other_modes_open_and_new_are_locked_and_the_reason_talks_about_the_take(tmp_path):
    w, fake = make(tmp_path, video=True)
    w.set_workmode("pulso")
    fixed_take_run(w, fake, [], 1.0)
    for key, btn in w.mode_buttons.items():
        if key != "pulso":
            assert not btn.isEnabled() and "toma" in btn.toolTip() and "Pulso" in btn.toolTip()
    assert not w.btn_open.isEnabled() and "toma" in w.btn_open.toolTip()
    w.pulse.stop()
    assert w.btn_open.isEnabled() and all(b.isEnabled() for b in w.mode_buttons.values())
    w.close()


def test_the_tomas_section_shows_the_folder_a_link_to_change_it_and_how_the_last_take_ended():
    w, _ = make()
    w.set_workmode("pulso")
    tp = w.pulse_takes
    assert tp.isVisibleTo(w) and "Carpeta de tomas:" in tp.lbl_folder.text() and "Cambiar la carpeta" in tp.lbl_change.text()
    assert not tp.lbl_status.isVisibleTo(w) and not tp.lbl_pending.isVisibleTo(w)
    tp.set_folder("/Users/x/Tomas"); tp.set_status("Toma guardada: Toma 2026-12-20 10.31 (0:20)."); tp.set_pending(True)
    assert tp.lbl_folder.text() == "Carpeta de tomas: /Users/x/Tomas" and tp.lbl_status.isVisibleTo(w) and tp.lbl_pending.isVisibleTo(w)
    tp.set_status("")
    assert not tp.lbl_status.isVisibleTo(w)
    w.close()


# ---- el dibujo de la línea de la toma
def test_the_take_line_draws_each_strum_the_median_of_each_stretch_the_steps_and_now():
    QApplication.instance() or QApplication([])
    from strumming.domain.pulse import Hit
    tl = TakeLine(); tl.resize(900, 220)
    obj = Objective("antes", -30, 15)                                                                               # zona de −45 a −15
    hits = [Hit(2.0, 4, -30.0, 4, 0, 0, 60.0), Hit(2.5, 5, 40.0, 5, 0, 0, 60.0), Hit(14.0, 28, -20.0, 4, 3, 1, 65.0)]
    spans = [Span(0, 60.0, 0.0, 8.0, 2.0), Span(1, 65.0, 8.0, 20.0, 3.0)]
    tl.set_data(hits, obj, spans, 20.0, False)
    img = tl.grab().toImage()
    px = lambda t, ms, dx=0, dy=0: img.pixelColor(int(tl.x_of(t)) + dx, int(tl.y_of(ms)) + dy)
    assert tl.x_of(0) == tl.plot_rect().left() and tl.x_of(20.0) == tl.plot_rect().right() and tl.y_of(0) == tl.plot_rect().center().y()
    assert tl.y_of(40) < tl.y_of(0) < tl.y_of(-30)                                                                  # arriba = después del pulso
    c = px(2.0, -30.0)                                                                                              # un rasgueo en zona: punto verde
    assert c.green() > c.red() + 40 and c.green() > c.blue()
    c = px(2.5, 40.0)                                                                                               # uno fuera: punto naranja
    assert c.red() > c.green() > c.blue() + 40
    orange = px(1.0, 5.0)                                                                                           # mediana del tramo 0–4 s: (−30 + 40) / 2 = 5, fuera de la zona
    assert (orange.red(), orange.green(), orange.blue()) == (0xf0, 0xa0, 0x20)
    green = px(13.0, -20.0)                                                                                         # mediana del tramo 12–16 s: −20, en zona
    assert (green.red(), green.green(), green.blue()) == (0x4f, 0xbf, 0x7a)
    blue = [img.pixelColor(int(tl.x_of(8.0)), y) for y in range(int(tl.plot_rect().top()) + 2, int(tl.plot_rect().bottom()) - 2)]
    assert any(c.blue() > c.red() + 40 for c in blue)                                                               # la raya del segundo escalón (a los 8 s)
    right = [img.pixelColor(int(tl.x_of(20.0)) - 1, y) for y in range(int(tl.plot_rect().top()) + 2, int(tl.plot_rect().bottom()) - 2)]
    assert not any(c.blue() > 0xc0 and c.red() < 0x80 for c in right)                                               # terminada, no hay «ahora»
    tl.set_data(hits, obj, spans, 20.0, True)
    img = tl.grab().toImage()
    assert any(img.pixelColor(int(tl.x_of(20.0)), y).blue() > 0xe0 for y in range(int(tl.plot_rect().top()) + 20, int(tl.plot_rect().bottom()) - 2))   # «ahora»


def test_the_take_line_pins_what_is_beyond_a_hundred_ms_to_the_edge_and_shows_ten_seconds_at_least():
    QApplication.instance() or QApplication([])
    from strumming.domain.pulse import Hit
    tl = TakeLine(); tl.resize(800, 200)
    tl.set_data([Hit(1.0, 2, 250.0, 2, 0, 0, 60.0)], Objective(), [], 3.0, True)
    assert tl.y_of(250.0) == tl.y_of(100.0) == tl.plot_rect().top() and tl.y_of(-250.0) == tl.plot_rect().bottom()
    assert tl.visible_seconds() == 10.0 and tl.x_of(3.0) == pytest.approx(tl.plot_rect().left() + 0.3 * tl.plot_rect().width())
    tl.set_data([], Objective(), [], 125.0, True)
    assert tl.visible_seconds() == 125.0 and tl.x_of(999.0) == tl.plot_rect().right()
    assert [tick_step(s) for s in (10, 60, 120, 600, 3600)] == [2.0, 10.0, 15.0, 120.0, 600.0]
