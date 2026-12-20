"""Revisar las tomas del modo «Pulso» (fase 6): la lista, abrir una, cursor, tramo y zoom, oírla y borrarla.
Sin pantalla, sin tarjeta y sin sonido de verdad: la tarjeta es falsa y la salida de sonido también (la prueba «oye» lo que el motor entrega)."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fakes_pulse import SR
from strumming.adapters import macos_desktop, take_files
from strumming.adapters.gui import pulse_review
from strumming.adapters.gui.pulse_panel import SELECTED_BG
from strumming.adapters.gui.pulse_review import CLOUD_GAVE_UP, CLOUD_NOTE, CLOUD_TRIES, GONE, NO_AUDIO, NO_FOLDER, NO_TAKES, RUNNING, PulseReview
from strumming.adapters.gui.pulse_view import GapDots, TakeLine
from strumming.domain.pulse import Hit, Objective
from strumming.domain.take import selection_text, slot_columns, step_rows
from test_pulse_ui import _fake_card, fixed_take_run, make, plan_take_run, space, with_folder  # noqa: F401  (la tarjeta falsa de este modo es automática)


# ───────────────────────────── lo que se necesita para probar sin sonido ni diálogos ─────────────────────────────
class FakeSink:
    """La salida de sonido: no suena; la prueba le pide bloques como lo haría el sistema."""
    made: list = []

    def __init__(self, engine, sr, volume):
        self.engine, self.sr, self.volume, self.running, self.closed = engine, sr, volume, False, False
        FakeSink.made.append(self)

    def start(self): self.running = True
    def stop(self): self.running = False
    def close(self): self.running, self.closed = False, True
    def set_volume(self, v): self.volume = v
    def buffered_s(self): return 0.0

    def pull(self, seconds: float, block: int = 4800) -> np.ndarray:
        """Lo que el sistema se llevaría en `seconds` s: pide bloques al motor hasta cubrirlos."""
        total, out = int(seconds * self.sr), []
        while total > 0:
            n = min(block, total)
            out.append(self.engine.render(n)); total -= n
        return np.concatenate(out) if out else np.zeros((0, 2), np.float32)


@pytest.fixture(autouse=True)
def fake_sound(monkeypatch):
    FakeSink.made = []
    monkeypatch.setattr(PulseReview, "_make_sink", lambda self, engine, sr: FakeSink(engine, sr, self._volume()))


class Confirm:
    """Lo que contesta la persona al «¿Borrar…?» y lo que se le preguntó."""
    def __init__(self, answer=True):
        self.answer, self.asked = answer, []

    def __call__(self, title, text):                      # (un objeto invocable puesto en la clase no recibe `self`)
        self.asked.append((title, text))
        return self.answer


@pytest.fixture
def confirm(monkeypatch):
    c = Confirm()
    monkeypatch.setattr(PulseReview, "_confirm", c)
    return c


def save_takes(w, fake, tmp_path):
    """Dos tomas guardadas: la de ayer (tempo fijo a 120 BPM, 12 s) y la de hoy (plan 60 → 70 BPM, 20 s, tres escalones, objetivo «antes −30»)."""
    folder = with_folder(w, tmp_path)
    w.pulse._now = lambda: datetime(2026, 12, 19, 21, 2, 9)
    fixed_take_run(w, fake, [0.0] * 20, 12.0)
    w.pulse.stop()
    w.pulse._now = lambda: datetime(2026, 12, 20, 18, 47, 3)
    plan_take_run(w, fake)
    w.pulse._now = lambda: datetime(2026, 12, 20, 19, 0, 0)
    w.pulse.review.refresh()
    return folder


def reviewing(tmp_path, row=0):
    """Una ventana con dos tomas guardadas y la fila `row` de la lista abierta (0 = la de hoy, la del plan)."""
    w, fake = make()
    w.set_workmode("pulso")
    folder = save_takes(w, fake, tmp_path)
    QTest.mouseClick(w.pulse_takes.rows()[row], Qt.LeftButton)
    return w, fake, folder, w.pulse.review


def line_xy(tl, t, ms=0.0):
    return QPoint(int(tl.x_of(t)), int(tl.y_of(ms)))


def mouse(tl, kind, pos, buttons=Qt.LeftButton):
    """Un evento de ratón a mano (los de `QTest` no llevan botones al arrastrar)."""
    p = QPointF(pos)
    ev = QMouseEvent(kind, p, tl.mapToGlobal(p), Qt.LeftButton if kind != QEvent.MouseMove else Qt.NoButton, buttons, Qt.NoModifier)
    QApplication.sendEvent(tl, ev)


def drag(tl, t0, t1):
    y = tl.plot_rect().center().y()
    mouse(tl, QEvent.MouseButtonPress, QPointF(tl.x_of(t0), y))
    mouse(tl, QEvent.MouseMove, QPointF((tl.x_of(t0) + tl.x_of(t1)) / 2, y))
    mouse(tl, QEvent.MouseMove, QPointF(tl.x_of(t1), y))
    mouse(tl, QEvent.MouseButtonRelease, QPointF(tl.x_of(t1), y), buttons=Qt.NoButton)


def wheel(tl, t, delta=120, mods=Qt.ShiftModifier):
    pos = QPointF(tl.x_of(t), tl.plot_rect().center().y())
    QApplication.sendEvent(tl, QWheelEvent(pos, tl.mapToGlobal(pos), QPoint(0, 0), QPoint(0, delta), Qt.NoButton, mods, Qt.NoScrollPhase, False))


# ───────────────────────────── la lista: la carpeta es la lista ─────────────────────────────
def test_the_list_shows_what_is_in_the_folder_newest_first_each_with_its_date_tempo_objective_and_hit_rate(tmp_path):
    w, fake = make()
    w.set_workmode("pulso")
    save_takes(w, fake, tmp_path)
    rows = w.pulse_takes.rows()
    assert [r.lbl_title.text() for r in rows] == ["Hoy 18:47 · 0:20", "Ayer 21:02 · 0:12"]
    assert [r.lbl_sub.text() for r in rows] == ["60 → 70 BPM · Antes −30 · 100 %", "120 BPM · Sobre 0 · 100 %"]
    assert [r.toolTip() for r in rows] == ["Toma 2026-12-20 18.47", "Toma 2026-12-19 21.02"] and not any(r.selected for r in rows)
    assert not w.pulse_takes.lbl_empty.isVisibleTo(w)
    w.close()


def test_a_new_take_appears_at_the_top_of_the_list_as_soon_as_it_is_saved(tmp_path):
    w, fake = make()
    w.set_workmode("pulso")
    assert w.pulse_takes.rows() == []
    folder = with_folder(w, tmp_path)
    assert w.pulse_takes.lbl_empty.text() == NO_TAKES and w.pulse_takes.lbl_empty.isVisibleTo(w)
    fixed_take_run(w, fake, [0.0] * 20, 12.0)
    w.pulse.stop()
    assert [r.lbl_title.text() for r in w.pulse_takes.rows()] == ["Hoy 10:31 · 0:12"] and sorted(p.suffix for p in folder.iterdir()) == [".flac", ".json"]
    assert not w.pulse_takes.lbl_empty.isVisibleTo(w)
    w.close()


def test_without_a_folder_chosen_yet_the_list_says_where_the_takes_will_go():
    w, _ = make()
    w.set_workmode("pulso")
    assert w.pulse_takes.rows() == [] and w.pulse_takes.lbl_empty.text() == NO_FOLDER
    w.close()


def test_what_is_moved_or_deleted_in_the_finder_is_noticed_on_returning_to_the_mode(tmp_path):
    w, fake = make(tmp_path, video=True)
    w.set_workmode("pulso")
    folder = save_takes(w, fake, tmp_path)
    assert len(w.pulse_takes.rows()) == 2
    os.remove(folder / "Toma 2026-12-19 21.02.pulso.json")
    (folder / "Toma 2026-12-19 21.02.flac").rename(tmp_path / "otro-sitio.flac")
    assert len(w.pulse_takes.rows()) == 2                                          # mientras no se vuelve, la lista es la de antes
    w.set_workmode("ver"); w.set_workmode("pulso")
    assert [r.lbl_title.text() for r in w.pulse_takes.rows()] == ["Hoy 18:47 · 0:20"]
    w.close()


def test_coming_back_to_the_app_from_the_finder_updates_the_list_but_not_while_a_take_runs(tmp_path):
    w, fake = make()
    w.set_workmode("pulso")
    folder = save_takes(w, fake, tmp_path)
    os.remove(folder / "Toma 2026-12-19 21.02.pulso.json")
    assert len(w.pulse_takes.rows()) == 2
    QApplication.instance().applicationStateChanged.emit(Qt.ApplicationInactive)
    assert len(w.pulse_takes.rows()) == 2
    QApplication.instance().applicationStateChanged.emit(Qt.ApplicationActive)
    assert [r.lbl_title.text() for r in w.pulse_takes.rows()] == ["Hoy 18:47 · 0:20"]
    fixed_take_run(w, fake, [0.0] * 4, 2.0)
    os.remove(folder / "Toma 2026-12-20 18.47.pulso.json")
    QApplication.instance().applicationStateChanged.emit(Qt.ApplicationActive)
    assert len(w.pulse_takes.rows()) == 1 and not w.pulse_takes.rows()[0].isEnabled()                              # (con una toma en marcha, no se toca)
    w.pulse.stop(); w.close()


def test_a_take_with_a_broken_or_future_analysis_is_not_in_the_list(tmp_path):
    w, fake = make()
    w.set_workmode("pulso")
    folder = save_takes(w, fake, tmp_path)
    (folder / "Rota.pulso.json").write_text("{no es json")
    (folder / "Futura.pulso.json").write_text(json.dumps({"version": 99, "date": "2030-01-01T00:00:00"}))
    w.pulse.review.refresh()
    assert len(w.pulse_takes.rows()) == 2
    w.close()


def test_a_take_without_its_audio_or_only_in_icloud_says_so_in_the_list(tmp_path, monkeypatch):
    w, fake = make()
    w.set_workmode("pulso")
    folder = save_takes(w, fake, tmp_path)
    os.remove(folder / "Toma 2026-12-19 21.02.flac")
    monkeypatch.setattr(take_files, "is_dataless", lambda p: str(p).endswith("18.47.flac"))
    w.pulse.review.refresh()
    assert [r.lbl_sub.text() for r in w.pulse_takes.rows()] == ["60 → 70 BPM · Antes −30 · 100 % · en iCloud", "120 BPM · Sobre 0 · 100 % · sin audio"]
    w.close()


# ───────────────────────────── abrir una toma y volver a tocar ─────────────────────────────
def test_opening_a_take_shows_its_title_numbers_and_the_table_by_step_and_puts_the_review_in_place_of_the_playing_sections(tmp_path):
    w, fake, folder, rv = reviewing(tmp_path)
    pr, tk = w.pulse_review, rv.take
    assert rv.active and rv.entry.name == "Toma 2026-12-20 18.47" and w.pulse_takes.rows()[0].selected and not w.pulse_takes.rows()[1].selected
    assert pr.lbl_title.text() == "Hoy 18:47 · 0:20" and pr.lbl_sub.text() == "60 → 70 BPM · cada 2 compases · Antes −30 ± 15 ms"
    assert [lb.text() for lb in pr.nums][:2] == ["22", "100 %"] and len(tk.hits) == 22
    rows = [[pr.grid.itemAtPosition(r, c).widget().text() for c in range(5)] for r in range(1, 4)]
    assert [r[:3] for r in rows] == [["1", "60", "2"], ["2", "65", "2"], ["3", "70", "1,3"]] and all(r[3] == "100 %" for r in rows)
    assert [pr.grid.itemAtPosition(0, c).widget().text() for c in range(5)] == ["Escalón", "BPM", "Compases", "En zona", "Media"]
    assert pr.isVisibleTo(w) and w.pulse_takes.isVisibleTo(w) and not any(x.isVisibleTo(w) for x in (w.pulse_card, w.pulse_metronome, w.pulse_objective, w.pulse_plan))
    sc, tp = w.pulse_screen, w.pulse_transport
    assert sc.reviewing and sc.take_line.interactive and sc.lbl_selection.text() == "Toda la toma" and sc.lbl_selection.isVisibleTo(w)
    assert not sc.dots.isVisibleTo(w) and not sc.lbl_state.isVisibleTo(w) and sc.lbl_objective.text() == "Antes −30 ± 15 ms"
    assert tp.chk_guitar.isVisibleTo(w) and tp.chk_click.isVisibleTo(w) and tp.chk_guitar.isChecked() and tp.chk_click.isChecked()
    assert tp.lbl_time.text() == "0:00 / 0:20" and tp.btn_record.accessibleName() == "Oír la toma" and tp.lbl_bpm.text() == "60 BPM" and tp.lbl_bpm.isVisibleTo(w)
    assert w.status.text() == "Revisando la toma · Hoy 18:47 · 0:20"
    w.close()


def test_a_take_with_a_fixed_tempo_has_one_row_in_the_table_and_no_plan_in_its_subtitle(tmp_path):
    w, fake, folder, rv = reviewing(tmp_path, row=1)
    pr = w.pulse_review
    assert pr.lbl_title.text() == "Ayer 21:02 · 0:12" and pr.lbl_sub.text() == "120 BPM · Sobre 0 ± 15 ms"
    assert [pr.grid.itemAtPosition(1, c).widget().text() for c in range(4)] == ["—", "120", "6", "100 %"] and pr.grid.itemAtPosition(2, 0) is None
    w.close()


def test_back_to_playing_brings_the_live_screen_and_the_start_button_back(tmp_path):
    w, fake, folder, rv = reviewing(tmp_path)
    w.pulse_review.lbl_back.linkActivated.emit("back")
    assert not rv.active and not w.pulse_review.isVisibleTo(w)
    assert all(x.isVisibleTo(w) for x in (w.pulse_card, w.pulse_metronome, w.pulse_objective, w.pulse_plan, w.pulse_takes))
    sc, tp = w.pulse_screen, w.pulse_transport
    assert not sc.reviewing and not sc.take_line.interactive and sc.dots.isVisibleTo(w) and not sc.lbl_selection.isVisibleTo(w) and not sc.lbl_hint.isVisibleTo(w)
    assert not tp.chk_guitar.isVisibleTo(w) and tp.btn_record.accessibleName() == "Empezar" and tp.btn_record.isEnabled() and tp.lbl_time.text() == "0:00"
    assert not any(r.selected for r in w.pulse_takes.rows()) and sc.take_line.cursor is None and sc.take_line.selection is None
    assert w.pulse.start() and w.pulse.running                                       # y se puede volver a tocar
    w.pulse.stop(); w.close()


def test_a_take_that_is_no_longer_in_the_folder_when_clicked_says_so_and_leaves_the_list_up_to_date(tmp_path):
    w, fake = make()
    w.set_workmode("pulso")
    folder = save_takes(w, fake, tmp_path)
    row_path = w.pulse_takes.rows()[0].path
    os.remove(row_path)
    w.pulse_takes.rows()[0].clicked.emit(row_path)
    assert not w.pulse.review.active and w.status.text() == GONE and len(w.pulse_takes.rows()) == 1
    w.close()


def test_opening_another_take_while_reviewing_switches_to_it(tmp_path):
    w, fake, folder, rv = reviewing(tmp_path)
    QTest.mouseClick(w.pulse_takes.rows()[1], Qt.LeftButton)
    assert rv.entry.name == "Toma 2026-12-19 21.02" and w.pulse_review.lbl_title.text() == "Ayer 21:02 · 0:12"
    assert [r.selected for r in w.pulse_takes.rows()] == [False, True] and not w.pulse_card.isVisibleTo(w) and w.pulse_review.isVisibleTo(w)
    w.close()


def test_choosing_the_mode_again_or_leaving_it_while_reviewing_keeps_or_drops_the_review_cleanly(tmp_path):
    w, fake = make(tmp_path, video=True)
    w.set_workmode("pulso")
    save_takes(w, fake, tmp_path)
    QTest.mouseClick(w.pulse_takes.rows()[0], Qt.LeftButton)
    w.set_workmode("pulso")                                                           # pulsar otra vez «Pulso» no deshace la revisión
    assert w.pulse.review.active and w.pulse_review.isVisibleTo(w) and not w.pulse_card.isVisibleTo(w)
    w.set_workmode("ver")                                                             # y al irse a otro modo se deja de revisar
    assert not w.pulse.review.active and not w.pulse_review.isVisibleTo(w) and not w.pulse_card.isVisibleTo(w) and not w.pulse_screen.reviewing
    w.set_workmode("pulso")
    assert w.pulse_card.isVisibleTo(w) and not w.pulse_review.isVisibleTo(w) and w.pulse_screen.dots.isVisibleTo(w)
    w.close()


# ───────────────────────────── la línea de la toma: cursor, tramo y zoom ─────────────────────────────
def test_a_click_on_the_line_puts_the_cursor_there_and_the_strip_shows_the_strums_before_it(tmp_path):
    w, fake, folder, rv = reviewing(tmp_path)
    tl, tp, sc = w.pulse_screen.take_line, w.pulse_transport, w.pulse_screen
    QTest.mouseClick(tl, Qt.LeftButton, pos=line_xy(tl, 9.0))
    assert rv.player.seconds == pytest.approx(9.0, abs=0.1) and tl.cursor == pytest.approx(9.0, abs=0.1)
    assert tp.lbl_time.text() == "0:09 / 0:20" and tp.lbl_bpm.text() == "65 BPM"                                    # a los 9 s suena el segundo escalón
    n = sum(1 for h in rv.take.hits if h.t <= tl.cursor)
    assert 5 <= n < 16 and sc.lbl_count.text().startswith(f"últimos {n}:")
    QTest.mouseClick(tl, Qt.LeftButton, pos=line_xy(tl, 19.8))
    assert tp.lbl_time.text() == "0:20 / 0:20"
    assert tp.lbl_bpm.text() == "70 BPM" and sc.lbl_count.text().startswith("últimos 16:")                           # 16 como mucho
    w.close()


def test_dragging_on_the_line_chooses_a_stretch_that_narrows_the_table_the_text_and_the_gaps(tmp_path):
    w, fake, folder, rv = reviewing(tmp_path)
    tl, sc, pr = w.pulse_screen.take_line, w.pulse_screen, w.pulse_review
    drag(tl, 2.0, 12.0)
    a, b = rv.selection
    assert a == pytest.approx(2.0, abs=0.15) and b == pytest.approx(12.0, abs=0.15) and tl.selection == rv.selection
    assert sc.lbl_selection.text() == selection_text(rv.take, a, b) and "escalones 1 y 2" in sc.lbl_selection.text() and sc.lbl_selection.text().startswith("Selección 0:02 – 0:12")
    assert ["background" in pr.grid.itemAtPosition(r, 0).widget().styleSheet() for r in (1, 2, 3)] == [True, True, False]
    assert SELECTED_BG in pr.grid.itemAtPosition(1, 0).widget().styleSheet()
    inside = [h for h in rv.take.hits if a <= h.t <= b]
    assert 0 < len(inside) < len(rv.take.hits) and sum(len(c) for c in sc.gap_dots.columns.devs) == len(inside)
    assert rv.player.seconds == pytest.approx(a, abs=0.05)                                                           # ▶ empezará donde empieza el tramo
    assert [r.step for r in step_rows(rv.take, rv.selection) if r.selected] == [0, 1]
    w.close()


def test_a_double_click_goes_back_to_the_whole_take(tmp_path):
    w, fake, folder, rv = reviewing(tmp_path)
    tl, sc = w.pulse_screen.take_line, w.pulse_screen
    drag(tl, 2.0, 12.0)
    tl.zoom(2.0, 6.0)
    mouse(tl, QEvent.MouseButtonDblClick, line_xy(tl, 6.0))
    assert rv.selection is None and tl.selection is None and tl.view is None and sc.lbl_selection.text() == "Toda la toma"
    assert sum(len(c) for c in sc.gap_dots.columns.devs) == len(rv.take.hits) and not any("background" in w.pulse_review.grid.itemAtPosition(r, 0).widget().styleSheet() for r in (1, 2, 3))
    w.close()


def test_the_gaps_of_the_whole_take_have_a_column_per_slot_with_a_dot_per_bar_and_the_mean_of_each(tmp_path):
    w, fake, folder, rv = reviewing(tmp_path)
    gd = w.pulse_screen.gap_dots
    per = rv.take.meter.per_bar
    assert len(gd.names) == per == 8 and gd.names == ["1", "y", "2", "y", "3", "y", "4", "y"]
    cols = slot_columns(rv.take.hits, per)
    assert gd.columns == cols and sum(len(c) for c in cols.devs) == 22
    played = [i for i, c in enumerate(cols.devs) if c]
    assert played and all(i % 2 == 0 for i in played)                                                                # se tocó cada dos huecos: los pulsos
    assert all(cols.means[i] == pytest.approx(-30.0, abs=2.0) for i in played) and all(cols.means[i] is None for i in range(per) if i not in played)
    w.close()


def test_the_view_chips_show_the_strip_or_the_dot_plot_while_reviewing_and_the_live_table_otherwise(tmp_path):
    w, fake, folder, rv = reviewing(tmp_path)
    sc = w.pulse_screen
    sc.btn_gaps.click()
    assert sc.view() == "huecos" and sc.stack.currentWidget() is sc.gap_dots and sc.lbl_hint.isVisibleTo(w)
    sc.btn_strip.click()
    assert sc.stack.currentWidget() is sc.strip and not sc.lbl_hint.isVisibleTo(w)
    sc.btn_gaps.click()
    w.pulse_review.lbl_back.linkActivated.emit("back")
    assert sc.view() == "huecos" and sc.stack.currentWidget() is sc.gaps and not sc.lbl_hint.isVisibleTo(w)        # al volver a tocar, la tabla de siempre
    w.close()


def test_shift_and_the_wheel_zoom_the_line_around_the_pointer_and_the_wheel_alone_does_nothing(tmp_path):
    w, fake, folder, rv = reviewing(tmp_path)
    tl = w.pulse_screen.take_line
    wheel(tl, 10.0, mods=Qt.NoModifier)
    assert tl.view is None
    wheel(tl, 10.0)
    a, b = tl.view
    assert (b - a) == pytest.approx(20.0 / 1.25) and a < 10.0 < b and (10.0 - a) / (b - a) == pytest.approx(0.5, abs=0.06)
    assert tl.x_of(a) == tl.plot_rect().left() and tl.x_of(b) == tl.plot_rect().right()
    for _ in range(12):
        wheel(tl, 10.0)
    assert tl.view[1] - tl.view[0] == pytest.approx(tl.MIN_ZOOM_S)                                                 # no se acerca más de 2 s
    for _ in range(30):
        wheel(tl, 10.0, delta=-120)
    assert tl.view is None                                                                                         # alejando se vuelve a ver todo
    w.close()


def test_a_zoomed_line_still_places_the_cursor_and_the_selection_at_the_right_second(tmp_path):
    w, fake, folder, rv = reviewing(tmp_path)
    tl = w.pulse_screen.take_line
    tl.zoom(4.0, 10.0)
    a, b = tl.view
    assert b - a == pytest.approx(5.0) and a < 10.0 < b
    QTest.mouseClick(tl, Qt.LeftButton, pos=line_xy(tl, 10.0))
    assert rv.player.seconds == pytest.approx(10.0, abs=0.05)
    drag(tl, a + 1.0, a + 3.0)
    assert rv.selection == pytest.approx((a + 1.0, a + 3.0), abs=0.05)
    tl.pan(2.0)
    assert tl.view == pytest.approx((a + 2.0, b + 2.0))
    tl.pan(-100.0)
    assert tl.view[0] == 0.0
    w.close()


def test_the_zoom_is_not_available_while_the_take_is_still_playing_live():
    QApplication.instance() or QApplication([])
    tl = TakeLine(); tl.resize(800, 200)
    tl.interactive = True
    tl.set_data([], Objective(), [], 30.0, True)
    tl.zoom(2.0, 15.0)
    assert tl.view is None
    tl.set_data([], Objective(), [], 30.0, False)
    tl.zoom(2.0, 15.0)
    assert tl.view is not None
    tl.set_data([], Objective(), [], 30.0, True)
    assert tl.view is None                                                                                         # si vuelve a crecer, se ve entera


# ───────────────────────────── oír la toma ─────────────────────────────
def test_play_hands_the_system_the_guitar_and_the_click_and_the_cursor_follows_what_is_heard(tmp_path):
    w, fake, folder, rv = reviewing(tmp_path)
    tl, tp = w.pulse_screen.take_line, w.pulse_transport
    lead = rv.player.line.lead
    tp.btn_record.click()                                                                                          # ▶
    sink = FakeSink.made[-1]
    assert rv.playing and sink.running and sink.engine is rv.player and sink.sr == SR and tp.btn_record.accessibleName() == "Pausar"
    out = sink.pull(lead + 3.0)
    assert out.shape[1] == 2 and out.dtype == np.float32 and out.any() and np.max(np.abs(out)) <= 1.0
    rv._tick()
    assert rv.player.seconds == pytest.approx(3.0, abs=0.02) and tl.cursor == pytest.approx(3.0, abs=0.02) and tp.lbl_time.text() == "0:03 / 0:20"
    tp.btn_record.click()                                                                                          # ⏸
    assert not rv.playing and sink.closed and tp.btn_record.accessibleName() == "Oír la toma" and not rv.timer.isActive()
    w.close()


def test_play_starts_from_the_cursor_and_pause_keeps_it_where_it_was(tmp_path):
    w, fake, folder, rv = reviewing(tmp_path)
    tl = w.pulse_screen.take_line
    QTest.mouseClick(tl, Qt.LeftButton, pos=line_xy(tl, 12.0))
    rv.play()
    FakeSink.made[-1].pull(2.0)
    rv.pause()
    assert rv.player.seconds == pytest.approx(14.0, abs=0.02) and tl.cursor == pytest.approx(14.0, abs=0.02)
    rv.play()
    FakeSink.made[-1].pull(1.0)
    rv._tick()
    assert rv.player.seconds == pytest.approx(15.0, abs=0.02)
    w.close()


def test_the_take_stops_by_itself_at_its_end_and_play_again_starts_over_from_the_count_in(tmp_path):
    w, fake, folder, rv = reviewing(tmp_path)
    tp = w.pulse_transport
    rv.play()
    sink = FakeSink.made[-1]
    sink.pull(rv.player.line.lead + 21.0)
    rv._tick()
    assert not rv.playing and rv.player.finished and sink.closed and not rv.timer.isActive() and tp.btn_record.accessibleName() == "Oír la toma"
    assert tp.lbl_time.text() == "0:20 / 0:20" and w.pulse_screen.take_line.cursor == pytest.approx(20.0)
    rv.play()
    assert rv.playing and rv.player.seconds == pytest.approx(-rv.player.line.lead) and FakeSink.made[-1] is not sink
    w.close()


def test_the_space_bar_plays_and_pauses_the_take_instead_of_starting_a_new_one(tmp_path):
    w, fake, folder, rv = reviewing(tmp_path)
    space(w)
    assert rv.playing and not w.pulse.running and FakeSink.made[-1].running
    space(w)
    assert not rv.playing and not w.pulse.running
    w.close()


def test_the_guitar_and_click_boxes_decide_what_is_heard(tmp_path):
    w, fake, folder, rv = reviewing(tmp_path)
    tp = w.pulse_transport
    lead = rv.player.line.lead
    rv.play()
    sink = FakeSink.made[-1]
    both = sink.pull(lead + 2.0)
    tp.chk_click.setChecked(False)
    rv.player.seek(-lead); rv.player.playing = True
    only_guitar = sink.pull(lead + 2.0)
    tp.chk_guitar.setChecked(False)
    rv.player.seek(-lead); rv.player.playing = True
    nothing = sink.pull(lead + 2.0)
    tp.chk_click.setChecked(True)
    rv.player.seek(-lead); rv.player.playing = True
    only_click = sink.pull(lead + 2.0)
    assert not nothing.any() and both.any() and only_guitar.any() and only_click.any()
    assert np.allclose(both, np.clip(only_guitar + only_click, -1, 1), atol=1e-6)
    assert not rv.player.guitar and rv.player.click
    w.close()


def test_the_volume_slider_of_the_window_reaches_the_sound_of_the_take(tmp_path):
    from PySide6.QtMultimedia import QAudio
    w, fake, folder, rv = reviewing(tmp_path)
    w.vol.setValue(40)
    rv.play()
    sink = FakeSink.made[-1]
    expected = QAudio.convertVolume(0.4, QAudio.VolumeScale.LogarithmicVolumeScale, QAudio.VolumeScale.LinearVolumeScale)
    assert sink.volume == pytest.approx(expected)
    w.vol.setValue(80)
    assert sink.volume == pytest.approx(QAudio.convertVolume(0.8, QAudio.VolumeScale.LogarithmicVolumeScale, QAudio.VolumeScale.LinearVolumeScale))
    w.chk_mute.setChecked(True)
    assert sink.volume == 0.0
    w.close()


def test_closing_the_window_or_going_to_another_mode_while_a_take_plays_silences_it(tmp_path):
    w, fake, folder, rv = reviewing(tmp_path)
    rv.play()
    sink = FakeSink.made[-1]
    w.close()
    assert sink.closed and not rv.playing
    w2, fake2 = make(tmp_path, video=True)
    w2.set_workmode("pulso")
    save_takes(w2, fake2, tmp_path / "otra")
    QTest.mouseClick(w2.pulse_takes.rows()[0], Qt.LeftButton)
    w2.pulse.review.play()
    sink2 = FakeSink.made[-1]
    w2.set_workmode("ver")
    assert sink2.closed and not w2.pulse.review.playing
    w2.close()


def test_selecting_while_the_take_plays_does_not_move_the_cursor(tmp_path):
    w, fake, folder, rv = reviewing(tmp_path)
    tl = w.pulse_screen.take_line
    rv.play()
    FakeSink.made[-1].pull(rv.player.line.lead + 10.0)
    pos = rv.player.pos
    drag(tl, 2.0, 5.0)
    assert rv.selection is not None and rv.player.pos == pos
    w.close()


# ───────────────────────────── una toma sin audio, o con el audio en iCloud ─────────────────────────────
def test_a_take_whose_audio_is_gone_can_be_seen_but_only_the_click_is_heard_and_it_says_why(tmp_path):
    w, fake = make()
    w.set_workmode("pulso")
    folder = save_takes(w, fake, tmp_path)
    os.remove(folder / "Toma 2026-12-20 18.47.flac")
    QTest.mouseClick(w.pulse_takes.rows()[0], Qt.LeftButton)
    rv, pr, tp = w.pulse.review, w.pulse_review, w.pulse_transport
    assert rv.active and rv.reader is None and pr.lbl_note.text() == NO_AUDIO and pr.lbl_note.isVisibleTo(w)
    assert not tp.chk_guitar.isEnabled() and "Borrar el audio" not in pr.lbl_actions.text() and "Mostrar en el Finder" in pr.lbl_actions.text()
    assert pr.nums[0].text() == "22" and len(w.pulse_screen.take_line.hits) == 22                                   # se ve igual
    rv.play()
    sink = FakeSink.made[-1]
    assert sink.pull(5.0).any()                                                                                    # el clic suena
    tp.chk_click.setChecked(False)
    rv.player.seek(-rv.player.line.lead)
    assert not sink.pull(5.0).any()
    w.close()


def test_a_take_only_in_icloud_asks_for_its_audio_says_so_and_picks_it_up_when_it_arrives(tmp_path, monkeypatch):
    w, fake = make()
    w.set_workmode("pulso")
    folder = save_takes(w, fake, tmp_path)
    state = {"cloud": True}
    asked = []
    monkeypatch.setattr(take_files, "is_dataless", lambda p: state["cloud"] and str(p).endswith(".flac"))
    monkeypatch.setattr(take_files.TakeFiles, "request_download", lambda self, path: asked.append(path))
    w.pulse.review.refresh()
    QTest.mouseClick(w.pulse_takes.rows()[0], Qt.LeftButton)
    rv, pr, tp = w.pulse.review, w.pulse_review, w.pulse_transport
    assert asked == [str(folder / "Toma 2026-12-20 18.47.pulso.json")] and pr.lbl_note.text() == CLOUD_NOTE and rv.cloud_timer.isActive()
    assert rv.reader is None and not tp.chk_guitar.isEnabled()
    state["cloud"] = False                                                                                         # iCloud termina de bajarlo
    rv._poll_cloud()
    assert rv.reader is not None and not rv.cloud_timer.isActive() and pr.lbl_note.text() == "" and not pr.lbl_note.isVisibleTo(w) and tp.chk_guitar.isEnabled()
    rv.play()
    assert FakeSink.made[-1].pull(6.0).any()
    w.close()


def test_the_wait_for_icloud_is_given_up_after_a_while_with_a_note(tmp_path, monkeypatch):
    w, fake = make()
    w.set_workmode("pulso")
    save_takes(w, fake, tmp_path)
    monkeypatch.setattr(take_files, "is_dataless", lambda p: str(p).endswith(".flac"))
    monkeypatch.setattr(take_files.TakeFiles, "request_download", lambda self, path: None)
    w.pulse.review.refresh()
    QTest.mouseClick(w.pulse_takes.rows()[0], Qt.LeftButton)
    rv = w.pulse.review
    for _ in range(CLOUD_TRIES - 1):
        rv._poll_cloud()
    assert rv.cloud_timer.isActive() and w.pulse_review.lbl_note.text() == CLOUD_NOTE
    rv._poll_cloud()
    assert not rv.cloud_timer.isActive() and w.pulse_review.lbl_note.text() == CLOUD_GAVE_UP
    w.close()


def test_the_note_of_how_a_take_ended_is_kept_with_it(tmp_path):
    w, fake = make()
    w.set_workmode("pulso")
    folder = save_takes(w, fake, tmp_path)
    path = folder / "Toma 2026-12-20 18.47.pulso.json"
    d = json.loads(path.read_text(encoding="utf-8")); d["note"] = "La tarjeta se desconectó a los 0:15."
    path.write_text(json.dumps(d), encoding="utf-8")
    w.pulse.review.refresh()
    QTest.mouseClick(w.pulse_takes.rows()[0], Qt.LeftButton)
    assert w.pulse_review.lbl_note.text() == "La tarjeta se desconectó a los 0:15."
    w.close()


# ───────────────────────────── qué hacer con una toma ─────────────────────────────
def test_show_in_finder_reveals_the_analysis_file_of_the_open_take(tmp_path, monkeypatch):
    w, fake, folder, rv = reviewing(tmp_path)
    shown = []
    monkeypatch.setattr(macos_desktop.MacDesktop, "reveal", lambda self, path: shown.append(path))
    w.pulse_review.lbl_actions.linkActivated.emit("reveal")
    assert shown == [folder / "Toma 2026-12-20 18.47.pulso.json"]
    w.close()


def test_deleting_the_audio_keeps_the_analysis_and_the_take_can_still_be_seen_but_not_heard(tmp_path, confirm):
    w, fake, folder, rv = reviewing(tmp_path)
    rv.play()
    sink = FakeSink.made[-1]
    w.pulse_review.lbl_actions.linkActivated.emit("audio")
    assert confirm.asked[0][0] == "¿Borrar el audio de esta toma?" and "No se puede deshacer" in confirm.asked[0][1]
    assert sorted(p.name for p in folder.iterdir()) == ["Toma 2026-12-19 21.02.flac", "Toma 2026-12-19 21.02.pulso.json", "Toma 2026-12-20 18.47.pulso.json"]
    assert json.loads((folder / "Toma 2026-12-20 18.47.pulso.json").read_text(encoding="utf-8"))["audio"] == ""
    assert sink.closed and not rv.playing and rv.active and rv.reader is None and w.pulse_review.lbl_note.text() == NO_AUDIO
    assert not w.pulse_transport.chk_guitar.isEnabled() and "Borrar el audio" not in w.pulse_review.lbl_actions.text() and len(rv.take.hits) == 22
    assert w.pulse_takes.rows()[0].lbl_sub.text().endswith(" · sin audio") and w.pulse_takes.rows()[0].selected
    w.close()


def test_saying_no_to_deleting_the_audio_or_the_take_leaves_everything_as_it_was(tmp_path, confirm):
    w, fake, folder, rv = reviewing(tmp_path)
    confirm.answer = False
    before = sorted(p.name for p in folder.iterdir())
    w.pulse_review.lbl_actions.linkActivated.emit("audio")
    w.pulse_review.lbl_actions.linkActivated.emit("delete")
    assert [a[0] for a in confirm.asked] == ["¿Borrar el audio de esta toma?", "¿Borrar esta toma?"]
    assert sorted(p.name for p in folder.iterdir()) == before and rv.active and rv.reader is not None
    w.close()


def test_deleting_the_take_removes_both_files_and_goes_back_to_playing(tmp_path, confirm):
    w, fake, folder, rv = reviewing(tmp_path)
    w.pulse_review.lbl_actions.linkActivated.emit("delete")
    assert confirm.asked[0][0] == "¿Borrar esta toma?"
    assert sorted(p.name for p in folder.iterdir()) == ["Toma 2026-12-19 21.02.flac", "Toma 2026-12-19 21.02.pulso.json"]
    assert not rv.active and [r.lbl_title.text() for r in w.pulse_takes.rows()] == ["Ayer 21:02 · 0:12"] and w.status.text() == "Toma borrada."
    assert w.pulse_card.isVisibleTo(w) and not w.pulse_review.isVisibleTo(w)
    w.close()


def test_deleting_the_only_take_leaves_the_list_saying_there_are_none(tmp_path, confirm):
    w, fake = make()
    w.set_workmode("pulso")
    folder = with_folder(w, tmp_path)
    fixed_take_run(w, fake, [0.0] * 20, 12.0)
    w.pulse.stop()
    QTest.mouseClick(w.pulse_takes.rows()[0], Qt.LeftButton)
    w.pulse_review.lbl_actions.linkActivated.emit("delete")
    assert list(folder.iterdir()) == [] and w.pulse_takes.rows() == [] and w.pulse_takes.lbl_empty.text() == NO_TAKES
    w.close()


# ───────────────────────────── con una toma en marcha ─────────────────────────────
def test_while_a_take_is_running_the_list_is_off_and_clicking_a_take_says_why(tmp_path):
    w, fake = make()
    w.set_workmode("pulso")
    save_takes(w, fake, tmp_path)
    path = w.pulse_takes.rows()[0].path
    fixed_take_run(w, fake, [0.0] * 4, 2.0)
    assert w.pulse.running and not any(r.isEnabled() for r in w.pulse_takes.rows())
    w.pulse.review.open(path)
    assert not w.pulse.review.active and w.status.text() == RUNNING
    w.pulse.stop()
    assert all(r.isEnabled() for r in w.pulse_takes.rows())
    w.close()


# ───────────────────────────── el dibujo ─────────────────────────────
def test_the_gap_dots_draw_a_dot_per_bar_in_each_slot_with_a_white_bar_at_the_mean_and_the_zone_in_green():
    QApplication.instance() or QApplication([])
    g = GapDots(); g.resize(800, 320)
    obj = Objective("antes", -30, 15)                                                                              # zona de −45 a −15
    hits = [Hit(0.0, 0, -30.0, 0, 0, 0, 80.0), Hit(3.0, 8, -20.0, 0, 1, 0, 80.0), Hit(0.75, 2, 40.0, 2, 0, 0, 80.0), Hit(3.75, 10, 50.0, 2, 1, 0, 80.0)]
    g.set_data(slot_columns(hits, 8), obj, ["1", "y", "2", "y", "3", "y", "4", "y"])
    img = g.grab().toImage()
    rgb = lambda pt: (lambda c: (c.red(), c.green(), c.blue()))(img.pixelColor(int(pt.x()), int(pt.y())))
    assert g.y_of(40) < g.y_of(0) < g.y_of(-30)                                                                    # arriba = después del pulso
    assert len(g.dot_centers(0)) == 2 and len(g.dot_centers(2)) == 2 and g.dot_centers(1) == []
    c = img.pixelColor(int(g.dot_centers(0)[0].x()), int(g.dot_centers(0)[0].y()))                                 # −30: en zona, verde
    assert c.green() > c.red() + 40 and c.green() > c.blue()
    c = img.pixelColor(int(g.dot_centers(2)[0].x()), int(g.dot_centers(2)[0].y()))                                 # +40: fuera, naranja
    assert c.red() > c.green() > c.blue() + 40
    assert rgb(QPointF(g.x_of(0), g.y_of(-25.0))) == (255, 255, 255)                                               # la media de la columna 1: (−30 − 20) / 2
    assert rgb(QPointF(g.x_of(2), g.y_of(45.0))) == (255, 255, 255)                                                # la de la 3.ª: (40 + 50) / 2
    zone = img.pixelColor(int(g.plot_rect().left()) + 3, int(g.y_of(-30.0)))
    outside = img.pixelColor(int(g.plot_rect().left()) + 3, int(g.y_of(60.0)))
    assert zone.green() > outside.green() + 8                                                                      # la zona del objetivo, en verde
    assert g.columns.means[1] is None and g.columns.means[7] is None


def test_the_gap_dots_pin_what_is_beyond_the_scale_to_the_edge_and_draw_nothing_without_slots():
    QApplication.instance() or QApplication([])
    g = GapDots(); g.resize(600, 260)
    assert g.grab().toImage().width() > 0 and g.dot_centers(0) == []
    g.set_data(slot_columns([Hit(0.0, 0, 200.0, 0, 0, 0, 80.0)], 4), Objective(), ["1", "y", "2", "y"])
    assert g.dot_centers(0)[0].y() == g.plot_rect().top() and g.y_of(-999) == g.plot_rect().bottom()
    g.grab()


def test_the_take_line_draws_the_cursor_in_white_with_its_point_and_the_chosen_stretch_in_blue():
    QApplication.instance() or QApplication([])
    tl = TakeLine(); tl.resize(900, 220); tl.interactive = True
    tl.set_data([], Objective(), [], 20.0, False)
    tl.set_cursor(5.0); tl.set_selection((10.0, 15.0))
    img = tl.grab().toImage()
    r = tl.plot_rect()
    mid = int(r.center().y()) + 20
    c = img.pixelColor(int(tl.x_of(5.0)), mid)
    assert (c.red(), c.green(), c.blue()) == (255, 255, 255)                                                       # la raya del cursor
    assert any(img.pixelColor(int(tl.x_of(5.0)), y).red() > 240 for y in range(int(r.top()) - 3, int(r.top()) + 3))  # y su punta, justo encima
    inside, outside = img.pixelColor(int(tl.x_of(12.0)), mid + 30), img.pixelColor(int(tl.x_of(17.0)), mid + 30)
    assert inside.blue() > outside.blue() + 15 and inside.blue() > inside.red() + 15                               # el tramo, azulado
    tl.set_cursor(None)
    assert img.pixelColor(int(tl.x_of(5.0)), mid) != tl.grab().toImage().pixelColor(int(tl.x_of(5.0)), mid)
    tl.set_cursor(999.0)
    assert tl.cursor == 20.0                                                                                       # sin salirse de la toma
