"""El modo «Pulso» en la ventana principal, sin pantalla y con una tarjeta de audio falsa (fase 1: el modo y su metrónomo)."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from fakes_pulse import SR, FakeDuplex
from strumming.adapters.gui.main import MainWindow
from strumming.adapters.gui.modes import WORK_MODES
from strumming.domain.click import SILENCE, ClickSettings
from strumming.domain.models import DOWN, SONORO, UP, Analysis, Grid, Strum


def make(tmp_path=None, video=False, fake=None, settings_from=None):
    """Una ventana con la tarjeta falsa. Con `video`, con un análisis cargado como si se hubiera abierto un vídeo."""
    QApplication.instance() or QApplication([])
    fake = fake or FakeDuplex()
    w = MainWindow(); w.resize(1320, 880)
    w.pulse._audio = lambda: fake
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
    assert [f.property("titulo") for f in shown] == ["Metrónomo", "Plan de práctica"]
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


def test_a_card_that_cannot_be_opened_says_so_in_the_status_and_nothing_hangs():
    fake = FakeDuplex(); fake.fail = "No se pudo abrir la tarjeta de audio: ocupada"
    w, _ = make(fake=fake)
    w.set_workmode("pulso")
    space(w)
    assert not w.pulse.running and "ocupada" in w.status.text() and w.pulse_transport.btn_record.isEnabled()
    fake.fail = None
    space(w)
    assert w.pulse.running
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
