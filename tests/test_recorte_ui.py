"""Recortar en la interfaz (PRD 0013), sin pantalla: dividir, eliminar, restaurar, unir, deshacer, bloqueo, avisos, generar el vídeo y guardar un segmento."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import threading
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

import strumming.bootstrap as bs
from strumming.adapters.gui.main import MainWindow
from strumming.adapters.gui.modes import DEFAULT_MODE, WORK_MODES
from strumming.application.errors import Cancelled
from strumming.domain.models import Analysis, Strum

DEL = "Eliminar el segmento o quitar la división"


@pytest.fixture
def env(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    monkeypatch.setattr(MainWindow, "duration", property(lambda self: 100.0))
    w = MainWindow(); w.resize(1200, 800)
    v = tmp_path / "Quan.mp4"; v.write_bytes(b"not a real video")
    w.video = v
    pos = {"t": 30.0}
    w.orig_pos = lambda: pos["t"]
    w.timeline.resize(1000, 140)
    w.set_workmode("recortar")
    yield {"w": w, "c": w.cutter, "pos": pos, "video": v, "tmp": tmp_path}
    w.cutter.cuts = None
    w.close()


def pump_until(cond, seconds=3):
    end = time.time() + seconds
    while not cond() and time.time() < end:
        QApplication.processEvents(); time.sleep(0.01)
    assert cond()


def split_at(env, t):
    env["pos"]["t"] = t
    env["w"].recorte_panel.btn_split.click()


def click_strip(env, t, y=5):
    tl = env["w"].timeline
    QTest.mouseClick(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(tl._x(t)), y))


def menu_action(env, text):
    """La acción del menú del clic derecho para lo elegido (None si no está)."""
    m = env["c"].build_menu()
    return next((a for a in (m.actions() if m else []) if a.text() == text), None)


def bounds(env):
    return [(s.start, s.end, s.removed) for s in env["c"].cuts.segments]


def test_the_mode_is_between_ver_and_ralentizar_with_ctrl_8(env):
    keys = [k for k, _ in WORK_MODES]
    assert keys[:3] == ["ver", "recortar", "ralentizar"]
    w = env["w"]
    assert w.mode_actions["recortar"].shortcut() == QKeySequence("Ctrl+8")
    assert w.workmode == "recortar" and w.recorte_panel.isVisibleTo(w) and not w.inspector.isVisibleTo(w)     # barra sí, panel lateral no
    assert w.timeline.cuts is env["c"].cuts and w.timeline.duration == 100.0       # sin análisis, la línea de tiempo usa la duración del vídeo


def test_split_with_button_and_shortcut_and_repeating_does_nothing(env):
    w = env["w"]
    split_at(env, 30)
    assert bounds(env) == [(0, 30, False), (30, 100, False)]
    assert w._acts["Dividir el vídeo aquí"].shortcut() == QKeySequence("Ctrl+B")
    w._acts["Dividir el vídeo aquí"].trigger()                                   # la segunda pulsación, sin querer
    assert len(env["c"].cuts.segments) == 2 and "Ya hay una división" in w.status.text()
    split_at(env, 30.2)
    assert len(env["c"].cuts.segments) == 2 and "menos de 0,5 s" in w.status.text()
    split_at(env, 70)
    assert len(env["c"].cuts.segments) == 3


def test_click_on_the_strip_chooses_a_segment_or_a_division_and_seeks(env):
    w = env["w"]
    split_at(env, 30); split_at(env, 70)
    seeks = []
    w.timeline.seekRequested.connect(seeks.append)
    click_strip(env, 50)
    assert w.timeline.cut_sel == ("seg", 1) and seeks and abs(seeks[-1] - 50) < 0.5
    click_strip(env, 30)
    assert w.timeline.cut_sel == ("div", 0)


def test_remove_restore_and_the_summary(env):
    w, p = env["w"], env["w"].recorte_panel
    split_at(env, 30); split_at(env, 70)
    assert p.lbl_summary.text() == "1:40.0" and not p.btn_apply.isVisibleTo(p)                       # «Crear vídeo» solo aparece con algo eliminado
    click_strip(env, 50)
    assert p.btn_remove.isEnabled() and p.btn_remove.toolTip().startswith("Eliminar segmento")
    p.btn_remove.click()
    assert bounds(env)[1][2] and p.lbl_summary.text() == "Quedan 1:00.0 de 1:40.0"
    assert p.btn_remove.isEnabled() and p.btn_remove.toolTip().startswith("Restaurar segmento") and p.btn_apply.isVisibleTo(p)   # el mismo botón restaura
    p.btn_remove.click()
    assert not env["c"].pending and not p.btn_apply.isVisibleTo(p) and p.btn_remove.toolTip().startswith("Eliminar segmento")


def test_delete_key_removes_a_segment_and_joins_a_division_and_warns_when_nothing_is_chosen(env):
    w = env["w"]
    act = w._acts[DEL]
    assert QKeySequence("Delete") in act.shortcuts() and QKeySequence("Backspace") in act.shortcuts()
    act.trigger()
    assert "Elige un segmento" in w.status.text()
    split_at(env, 30); split_at(env, 70)
    click_strip(env, 50); act.trigger()                                          # Supr sobre un segmento: lo elimina
    assert bounds(env)[1][2]
    act.trigger()
    assert "ya está eliminado" in w.status.text()                               # y una segunda vez no hace nada raro
    click_strip(env, 70)                                                         # división entre un segmento eliminado y uno conservado
    assert w.timeline.cut_sel == ("div", 1)
    assert not menu_action(env, "Quitar división (unir los dos segmentos)").isEnabled()
    assert "uno está eliminado" in menu_action(env, "Quitar división (unir los dos segmentos)").toolTip()
    act.trigger()
    assert len(env["c"].cuts.segments) == 3                                      # no se une
    click_strip(env, 50); w.recorte_panel.btn_remove.click()                     # restauro el eliminado: ahora los tres están conservados
    click_strip(env, 30)
    act.trigger()                                                                # Supr sobre una división: la quita
    assert bounds(env) == [(0, 70, False), (70, 100, False)]


def test_join_even_after_other_actions_and_unlike_undo(env):
    w, p = env["w"], env["w"].recorte_panel
    split_at(env, 30)                                                            # la división que quiero quitar
    split_at(env, 60); click_strip(env, 80); p.btn_remove.click()                # …y luego hago otras cosas
    click_strip(env, 30)
    act = menu_action(env, "Quitar división (unir los dos segmentos)")
    assert act.isEnabled()
    act.trigger()
    assert bounds(env) == [(0, 60, False), (60, 100, True)]
    w.undo()
    assert len(env["c"].cuts.segments) == 3                                      # Ctrl+Z también deshace la unión


def test_undo_and_redo_work_on_the_cuts_in_this_mode_and_the_label_shows(env):
    w = env["w"]
    split_at(env, 30)
    assert w.act_undo.isEnabled() and "dividir" in w.act_undo.text()
    w.undo()
    assert len(env["c"].cuts.segments) == 1 and "Deshecho: dividir" in w.status.text()
    assert w.act_redo.isEnabled()
    w.redo()
    assert len(env["c"].cuts.segments) == 2


def test_the_rest_of_the_app_is_locked_while_there_are_pending_cuts(env):
    w, p = env["w"], env["w"].recorte_panel
    split_at(env, 30); click_strip(env, 50); p.btn_remove.click()
    assert env["c"].pending
    assert p.lbl_lock.isVisibleTo(w) and "exporta el vídeo recortado o restaura los segmentos eliminados" in p.lbl_lock.text()     # el pie dice cómo continuar
    assert not w.mode_buttons["rasgueos"].isEnabled() and not w.mode_actions["marcar"].isEnabled() and w.mode_buttons["recortar"].isEnabled()
    assert not w._acts["Exportar vídeo con la superposición…"].isEnabled() and not w.btn_export.isEnabled()
    w.set_workmode("rasgueos")
    assert w.workmode == "recortar" and "recortes sin aplicar" in w.status.text()
    w._acts["Quitar todos los cortes"].trigger()                                 # quitar todos los cortes desbloquea
    assert not env["c"].pending and w.mode_buttons["rasgueos"].isEnabled() and w.btn_export.isEnabled()
    assert not p.lbl_lock.isVisibleTo(w)                                         # y el aviso desaparece
    assert len(env["c"].cuts.segments) == 1
    w.set_workmode("rasgueos")
    assert w.workmode == "rasgueos" and w.timeline.cuts is None and env["c"].cuts is None


def test_without_a_video_the_modes_and_export_are_disabled_until_one_opens(tmp_path):
    QApplication.instance() or QApplication([])
    w = MainWindow(); w.resize(1200, 800)
    assert w.video is None
    assert [k for k, b in w.mode_buttons.items() if b.isEnabled()] == ["pulso"]            # «Pulso» no necesita vídeo: es el único que se puede usar
    assert [k for k, a in w.mode_actions.items() if a.isEnabled()] == ["pulso"]
    assert not w.btn_export.isEnabled() and not w._acts["Exportar vídeo con la superposición…"].isEnabled()
    w.video = tmp_path / "v.mp4"; w.cutter.apply_lock()                          # (lo que hace open_video una vez elegido el vídeo)
    assert all(b.isEnabled() for b in w.mode_buttons.values()) and w.btn_export.isEnabled()


def test_leaving_the_mode_without_removed_segments_forgets_the_divisions(env):
    split_at(env, 30)
    env["w"].set_workmode("ver")
    assert env["w"].timeline.cuts is None and env["c"].cuts is None


def test_closing_or_opening_another_video_asks_only_if_something_is_removed(env, monkeypatch):
    w, p = env["w"], env["w"].recorte_panel
    asked = []
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: (asked.append(a[2]), QMessageBox.No)[1])
    split_at(env, 30)                                                            # solo una división: no hay nada que perder
    other = env["tmp"] / "Otro.mp4"; other.write_bytes(b"x")
    w.open_video(other)
    assert asked == [] and w.video == other
    w.video = env["video"]
    split_at(env, 30); click_strip(env, 50); p.btn_remove.click()
    w.open_video(other)                                                          # con un segmento eliminado: pregunta, «No» cancela
    assert len(asked) == 1 and "recortes sin aplicar" in asked[0] and w.video == env["video"] and env["c"].pending
    assert w.close() is False and len(asked) == 2                                # salir también pregunta y se cancela
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    w.open_video(other)
    assert w.video == other and not env["c"].pending                             # «Sí»: se abre y los cortes se pierden


def test_the_strip_paints_removed_and_chosen_segments(env):
    split_at(env, 30); split_at(env, 70); click_strip(env, 50); env["w"].recorte_panel.btn_remove.click(); click_strip(env, 30)
    img = env["w"].timeline.grab().toImage()
    assert not img.isNull()


# ───────────── aplicar ─────────────
@pytest.fixture
def real(tmp_path, tone_video, monkeypatch):
    QApplication.instance() or QApplication([])
    monkeypatch.setattr(MainWindow, "duration", property(lambda self: 4.0))
    w = MainWindow(); w.resize(1200, 800)
    v = tmp_path / "Quan.mp4"; v.write_bytes(Path(tone_video).read_bytes())
    w.video = v
    w.orig_pos = lambda: 1.0
    opened = []
    w.projects.request_open = lambda p: opened.append(Path(p))
    w.set_workmode("recortar")
    yield {"w": w, "video": v, "opened": opened, "tmp": tmp_path}
    w.cutter.cuts = None
    w.close()


def wait_done(w, secs=30):
    end = time.time() + secs
    while w.cutter.worker is not None and time.time() < end:
        QApplication.processEvents(); time.sleep(0.02)
    QApplication.processEvents()


def save_as(monkeypatch, *answers):
    """Sustituye el panel «Guardar como…»: contesta con cada ruta (o "" = cancelar) y apunta lo que se le pidió (título, dónde empieza, filtro)."""
    asked, it = [], iter(answers)

    def fake(parent, caption, start, flt, *a, **k):
        asked.append((caption, start, flt))
        return str(next(it)), ""
    monkeypatch.setattr(QFileDialog, "getSaveFileName", fake)
    return asked


def cut_first_second(real):
    """Divide en 1 s y elimina el primer segmento: queda algo que exportar."""
    w = real["w"]; p = w.recorte_panel
    w.orig_pos = lambda: 1.0; p.btn_split.click()
    tl = w.timeline; tl.resize(1000, 140)
    QTest.mouseClick(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(tl._x(0.5)), 5)); p.btn_remove.click()
    return p


def test_apply_generates_the_trimmed_video_and_opens_it_with_no_analysis_question_when_there_is_none(real, monkeypatch):
    w = real["w"]
    asked = save_as(monkeypatch, real["tmp"] / "Quan recortado.mp4")                 # el panel acepta lo que propone
    p = w.recorte_panel
    assert not p.btn_apply.isVisibleTo(p)
    w.orig_pos = lambda: 1.0; p.btn_split.click()                                # divide en 1 s: [0-1][1-4]
    tl = w.timeline; tl.resize(1000, 140)
    QTest.mouseClick(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(tl._x(0.5)), 5))   # elige el primer segmento
    p.btn_remove.click()
    assert p.btn_apply.isVisibleTo(p)
    p.btn_apply.click()
    assert asked == [("Exportar el vídeo recortado", str(real["tmp"] / "Quan recortado.mp4"), "Vídeo (*.mp4 *.mov *.m4v)")]     # propone el nombre junto al original
    w.video = real["tmp"] / "Toma.MOV"
    assert w.cutter._filter() == "Vídeo (*.mov *.mp4 *.m4v)"                      # el contenedor del original, el primero
    w.video = real["video"]
    assert w.cutter.worker is not None
    wait_done(w)
    out = real["tmp"] / "Quan recortado.mp4"
    assert out.exists() and real["opened"] == [out]
    assert w.workmode == DEFAULT_MODE and w.cutter.cuts is None and w.btn_export.isEnabled()
    assert "Vídeo recortado" in w.status.text() and "sin análisis" not in w.status.text() and real["video"].exists()
    info = bs.services().probe.info(out)
    assert abs(info.duration - 3.0) < 0.15


def test_cancelling_the_save_panel_generates_nothing_and_a_video_with_analysis_says_it_starts_without_it(real, monkeypatch):
    w = real["w"]
    w.analysis = Analysis(str(real["video"]), 4.0, 30.0, [Strum(1.0)])
    asked = save_as(monkeypatch, "", real["tmp"] / "Quan recortado.mp4")             # primero «Cancelar» en el panel, luego acepta
    p = cut_first_second(real)
    p.btn_apply.click()
    assert len(asked) == 1 and w.cutter.worker is None and w.cutter.pending           # cancelado: no se genera nada y los cortes siguen
    assert not list(real["tmp"].glob("*recortado*")) and p.btn_apply.isVisibleTo(p)
    p.btn_apply.click(); wait_done(w)
    assert (real["tmp"] / "Quan recortado.mp4").exists()
    assert "empieza sin análisis" in w.status.text() and "«Quan.mp4»" in w.status.text()      # el aviso que antes iba en el diálogo, ahora al terminar


def test_the_trimmed_video_gets_the_name_and_folder_the_person_chooses(real, monkeypatch):
    w = real["w"]
    other = real["tmp"] / "Para enviar"; other.mkdir()
    save_as(monkeypatch, other / "Toma buena")                                         # sin extensión: se le pone la del original
    p = cut_first_second(real)
    p.btn_apply.click(); wait_done(w)
    out = other / "Toma buena.mp4"
    assert out.exists() and real["opened"] == [out] and not list(real["tmp"].glob("*recortado*"))
    assert real["video"].exists() and abs(bs.services().probe.info(out).duration - 3.0) < 0.15


def test_the_panel_asks_again_when_the_choice_is_the_original_or_a_name_with_analysis(real, monkeypatch):
    w, tmp = real["w"], real["tmp"]
    before = real["video"].read_bytes()
    taken = tmp / "Con análisis.mp4"
    bs.services().repository.location(taken).write_text("{}")
    asked = save_as(monkeypatch, real["video"], taken, tmp / "Buena.mp4")
    warned = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: warned.append(a[2]))
    p = cut_first_second(real)
    p.btn_apply.click(); wait_done(w)
    assert len(asked) == 3 and asked[1][1] == str(real["video"]) and asked[2][1] == str(taken)      # cada vez vuelve a empezar donde lo dejó
    assert "original" in warned[0] and "análisis" in warned[1] and len(warned) == 2
    assert (tmp / "Buena.mp4").exists() and not taken.exists() and real["video"].read_bytes() == before


def test_cancel_stops_the_generation_and_keeps_the_cuts(real, monkeypatch):
    w = real["w"]
    started = threading.Event()

    def slow(video, kept, progress=None, cancel=None, out=None):
        started.set()
        while not cancel.is_set():
            time.sleep(0.01)
        raise Cancelled()
    monkeypatch.setattr(bs.services().trim, "run", slow)
    save_as(monkeypatch, real["tmp"] / "Quan recortado.mp4")
    monkeypatch.setattr(w.tasks, "DELAY_MS", 0)
    p = w.recorte_panel
    p.btn_split.click()
    tl = w.timeline; tl.resize(1000, 140)
    QTest.mouseClick(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(tl._x(0.5)), 5)); p.btn_remove.click()
    p.btn_apply.click()
    started.wait(5)
    pump_until(lambda: w.tasks.overlay.isVisibleTo(w.vv.viewport()))
    ov = w.tasks.overlay
    assert not p.btn_apply.isVisibleTo(p) and ov.btn_cancel.isVisibleTo(ov)     # mientras genera: el overlay con «Cancelar»
    ov.btn_cancel.click()
    assert w.cutter.worker is None and "cancelada" in w.status.text() and w.cutter.pending and p.btn_apply.isVisibleTo(p)
    deadline = time.time() + 5
    while w._orphans and time.time() < deadline:
        QApplication.processEvents(); time.sleep(0.02)
    assert not w._orphans and real["opened"] == []


def test_a_failure_is_reported_and_the_cuts_stay(real, monkeypatch):
    w = real["w"]
    monkeypatch.setattr(bs.services().trim, "run", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("ffmpeg no pudo")))
    warned = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: warned.append(a[2]))
    save_as(monkeypatch, real["tmp"] / "Quan recortado.mp4")
    p = w.recorte_panel
    p.btn_split.click()
    tl = w.timeline; tl.resize(1000, 140)
    QTest.mouseClick(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(tl._x(0.5)), 5)); p.btn_remove.click()
    p.btn_apply.click(); wait_done(w)
    assert warned and "ffmpeg no pudo" in warned[0] and w.cutter.pending and w.cutter.worker is None


def test_playing_skips_the_removed_segments_so_the_result_can_be_previewed(env, monkeypatch):
    from PySide6.QtMultimedia import QMediaPlayer
    w, p = env["w"], env["w"].recorte_panel
    split_at(env, 30); split_at(env, 70); click_strip(env, 50); p.btn_remove.click()      # 30-70 eliminado
    seeks, paused = [], []
    monkeypatch.setattr(w, "seek_orig", lambda t: seeks.append(round(t, 2)))
    monkeypatch.setattr(w.player, "pause", lambda: paused.append(1))
    state = {"s": QMediaPlayer.PausedState}
    monkeypatch.setattr(w.player, "playbackState", lambda: state["s"])
    w._on_position(45_000)
    assert seeks == []                                                           # en pausa (por ejemplo al elegirlo para restaurarlo) no salta
    state["s"] = QMediaPlayer.PlayingState
    w._on_position(20_000)
    assert seeks == []                                                           # en un segmento conservado, reproduce normal
    w._on_position(30_100)
    assert seeks == [70.02]                                                      # entra en el eliminado: salta a donde sigue el vídeo
    click_strip(env, 70); click_strip(env, 90); p.btn_remove.click()             # ahora también 70-100 eliminado
    seeks.clear()
    w._on_position(75_000)
    assert paused and seeks == [0.02]                                            # hasta el final no queda nada: para y vuelve al principio del resultado


def test_debug_report_includes_the_cuts_and_where_the_playhead_is(env):
    from strumming.adapters.gui import diagnostics
    split_at(env, 30); click_strip(env, 50); env["w"].recorte_panel.btn_remove.click()
    info = diagnostics.collect(env["w"])["recorte"]
    assert info["modo"] == "recortar" and info["pendientes"] and info["segmentos"][1] == {"inicio": 30.0, "fin": 100.0, "eliminado": True}
    assert "reproduciendo" in info and "posición_s" in info


def test_the_tools_sit_in_the_zoom_row_next_to_the_zoom_and_the_duration_goes_in_the_footer(env):
    from PySide6.QtWidgets import QLabel, QPushButton, QToolButton
    w = env["w"]; p = w.recorte_panel
    assert p.parent() is w.zoom_row                                                                   # misma fila que el zoom: no hay una fila aparte
    assert p.findChildren(QPushButton) == []                                                          # «Cancelar» está en el overlay del vídeo, no aquí
    assert [b.toolTip()[:20] for b in p.findChildren(QToolButton)] == ["Dividir en el cursor", "Eliminar segmento (S", "Guardar el segmento ", "Exportar el vídeo re"]
    assert [l.text() for l in p.findChildren(QLabel)] == []                                           # sin textos en los iconos
    assert p.lbl_summary.text() == "1:40.0" and p.lbl_summary.parent() is not p                      # la duración va en el pie
    assert not p.btn_apply.isVisibleTo(p)
    assert w._acts["Quitar todos los cortes"].isEnabled()                                             # lo que no tiene botón está en el menú


def test_right_click_on_the_strip_chooses_what_is_under_it_and_offers_its_menu(env, monkeypatch):
    shown = []
    monkeypatch.setattr(env["c"], "run_menu", lambda m, pos: shown.append(m))     # un menú de verdad bloquearía la prueba
    w = env["w"]
    split_at(env, 30); split_at(env, 70)
    asked = []
    w.timeline.cutMenuRequested.connect(asked.append)
    tl = w.timeline
    QTest.mouseClick(tl, Qt.RightButton, Qt.NoModifier, QPoint(int(tl._x(50)), 5))
    assert tl.cut_sel == ("seg", 1) and len(asked) == 1 and len(shown) == 1
    texts = [a.text() for a in env["c"].build_menu().actions() if a.text()]
    assert texts == ["Eliminar segmento", "Guardar segmento como…", "Unir con el anterior", "Unir con el siguiente"]
    QTest.mouseClick(tl, Qt.RightButton, Qt.NoModifier, QPoint(int(tl._x(70)), 5))
    assert tl.cut_sel == ("div", 1) and [a.text() for a in env["c"].build_menu().actions()] == ["Quitar división (unir los dos segmentos)"]


def test_a_chosen_segment_can_be_joined_with_its_neighbours_from_the_menu(env):
    w = env["w"]
    split_at(env, 30); split_at(env, 70)
    click_strip(env, 10)                                                         # el primer segmento: no tiene anterior
    assert not menu_action(env, "Unir con el anterior").isEnabled() and menu_action(env, "Unir con el siguiente").isEnabled()
    click_strip(env, 50)
    menu_action(env, "Unir con el anterior").trigger()
    assert bounds(env) == [(0, 70, False), (70, 100, False)] and w.timeline.cut_sel == ("seg", 0)   # unido; queda elegido el resultado
    menu_action(env, "Unir con el siguiente").trigger()
    assert bounds(env) == [(0, 100, False)]
    assert not menu_action(env, "Unir con el siguiente").isEnabled()


def test_joining_with_a_neighbour_in_another_state_is_disabled_and_says_why(env):
    w, p = env["w"], env["w"].recorte_panel
    split_at(env, 30); click_strip(env, 60); p.btn_remove.click()                # 30-100 eliminado
    click_strip(env, 10)
    act = menu_action(env, "Unir con el siguiente")
    assert not act.isEnabled() and "uno está eliminado" in act.toolTip()
    act.trigger()                                                                # (desactivado: no hace nada)
    assert len(env["c"].cuts.segments) == 2


# ───────────── guardar un segmento ─────────────
def fake_trim(monkeypatch):
    """Sustituye el generador del vídeo: apunta qué rango y a dónde se le pidió, y escribe un fichero de mentira."""
    calls = []

    def run(video, kept, progress=None, cancel=None, out=None):
        calls.append((Path(video), list(kept), Path(out)))
        Path(out).write_bytes(b"segmento")
        return Path(out)
    monkeypatch.setattr(bs.services().trim, "run", run)
    return calls


def test_the_save_icon_comes_after_the_trash_and_is_enabled_only_with_a_segment_chosen(env):
    w, p = env["w"], env["w"].recorte_panel
    assert p.btn_save_segment.toolTip().startswith("Guardar el segmento elegido como vídeo")
    assert p.btn_save_segment.accessibleName() == "Guardar el segmento elegido como vídeo"
    assert not p.btn_save_segment.isEnabled()                                   # no hay nada elegido
    split_at(env, 30)                                                            # al dividir queda elegido el segmento nuevo
    assert p.btn_save_segment.isEnabled()
    click_strip(env, 30)                                                         # una división no es un segmento
    assert w.timeline.cut_sel == ("div", 0) and not p.btn_save_segment.isEnabled()
    click_strip(env, 60); p.btn_remove.click()                                   # uno eliminado también se puede guardar
    assert env["c"].cuts.segments[1].removed and p.btn_save_segment.isEnabled()


def test_the_save_icon_is_drawn_and_is_not_the_export_one():
    from strumming.adapters.gui import icons
    QApplication.instance() or QApplication([])
    save, export = icons.icon("save").pixmap(20, 20).toImage(), icons.icon("export").pixmap(20, 20).toImage()
    assert any(save.pixelColor(x, y).alpha() for x in range(20) for y in range(20)) and save != export


def test_saving_a_segment_asks_for_a_name_writes_that_range_and_changes_nothing_else(env, monkeypatch):
    w, p = env["w"], env["w"].recorte_panel
    calls = fake_trim(monkeypatch)
    opened = []
    w.projects.request_open = lambda path: opened.append(path)
    split_at(env, 30.5); split_at(env, 70)
    click_strip(env, 50)                                                         # el del medio: 30,5 – 70
    before, out = bounds(env), env["tmp"] / "Estribillo.mp4"
    asked = save_as(monkeypatch, out)
    p.btn_save_segment.click()
    assert asked == [("Guardar el segmento como vídeo", str(env["tmp"] / "Quan - 0.30_5-1.10_0.mp4"), "Vídeo (*.mp4 *.mov *.m4v)")]    # propone el nombre de ⌘E
    wait_done(w)
    assert calls == [(env["video"], [(30.5, 70.0)], out)] and out.exists()
    assert bounds(env) == before and not env["c"].pending                       # los cortes siguen igual
    assert w.video == env["video"] and w.workmode == "recortar" and opened == []        # y no se abre nada: la app se queda donde estaba
    assert w.timeline.cut_sel == ("seg", 1) and p.btn_save_segment.isEnabled() and env["c"].worker is None and w._worker is None
    assert w.status.text() == "Guardado: Estribillo.mp4"


def test_several_segments_can_be_saved_in_a_row_from_the_same_cuts(env, monkeypatch):
    w, p = env["w"], env["w"].recorte_panel
    calls = fake_trim(monkeypatch)
    split_at(env, 30); split_at(env, 70)
    save_as(monkeypatch, env["tmp"] / "Uno.mp4", env["tmp"] / "Tres.mp4")
    click_strip(env, 10); p.btn_save_segment.click(); wait_done(w)
    click_strip(env, 90); p.btn_save_segment.click(); wait_done(w)
    assert [(k, o.name) for _, k, o in calls] == [([(0.0, 30.0)], "Uno.mp4"), ([(70.0, 100.0)], "Tres.mp4")]
    assert bounds(env) == [(0, 30, False), (30, 70, False), (70, 100, False)]


def test_a_removed_segment_can_be_saved_and_the_cuts_and_the_lock_stay_as_they_were(env, monkeypatch):
    w, p = env["w"], env["w"].recorte_panel
    calls = fake_trim(monkeypatch)
    split_at(env, 30); split_at(env, 70); click_strip(env, 50); p.btn_remove.click()      # 30-70 eliminado: el resto de la app, bloqueado
    assert env["c"].pending and not w.mode_buttons["rasgueos"].isEnabled()
    save_as(monkeypatch, env["tmp"] / "Fallo.mp4")
    p.btn_save_segment.click(); wait_done(w)
    assert [k for _, k, _ in calls] == [[(30.0, 70.0)]]
    assert bounds(env)[1][2] and env["c"].pending and not w.mode_buttons["rasgueos"].isEnabled()      # sigue eliminado y bloqueado
    assert p.btn_apply.isVisibleTo(p)                                           # y exportar el recortado sigue disponible


def test_cancelling_the_panel_saves_nothing(env, monkeypatch):
    p = env["w"].recorte_panel
    calls = fake_trim(monkeypatch)
    split_at(env, 30)
    asked = save_as(monkeypatch, "")
    p.btn_save_segment.click()
    assert len(asked) == 1 and calls == [] and env["c"].worker is None and not list(env["tmp"].glob("Quan - *"))


def test_the_panel_asks_again_when_the_segment_name_is_the_original_or_one_with_analysis(env, monkeypatch):
    w, p, tmp = env["w"], env["w"].recorte_panel, env["tmp"]
    calls = fake_trim(monkeypatch)
    taken = tmp / "Con análisis.mp4"
    bs.services().repository.location(taken).write_text("{}")
    asked = save_as(monkeypatch, env["video"], taken, tmp / "Buena.mp4")
    warned = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: warned.append(a[2]))
    split_at(env, 30)
    p.btn_save_segment.click(); wait_done(w)
    assert len(asked) == 3 and asked[1][1] == str(env["video"]) and asked[2][1] == str(taken)
    assert "original" in warned[0] and "análisis" in warned[1] and len(warned) == 2
    assert [o for _, _, o in calls] == [tmp / "Buena.mp4"] and env["video"].read_bytes() == b"not a real video"


def test_the_right_click_menu_and_the_edit_menu_also_save_the_chosen_segment(env, monkeypatch):
    w = env["w"]
    calls = fake_trim(monkeypatch)
    split_at(env, 30); click_strip(env, 60)
    save_as(monkeypatch, env["tmp"] / "A.mp4", env["tmp"] / "B.mp4")
    menu_action(env, "Guardar segmento como…").trigger(); wait_done(w)
    act = w._acts["Guardar el segmento como vídeo…"]
    assert act.isEnabled() and act.shortcut().isEmpty()
    act.trigger(); wait_done(w)
    assert [(k, o.name) for _, k, o in calls] == [([(30.0, 100.0)], "A.mp4"), ([(30.0, 100.0)], "B.mp4")]
    click_strip(env, 30)                                                         # una división: no hay segmento que guardar
    assert menu_action(env, "Guardar segmento como…") is None
    act.trigger()
    assert w.status.text().startswith("Elige un segmento") and len(calls) == 2
    w.set_workmode("ver")
    assert not act.isEnabled()                                                   # el menú solo vale en Recortar
    w.set_workmode("recortar")
    assert act.isEnabled()


def test_saving_does_nothing_while_another_task_is_running(env, monkeypatch):
    w, p = env["w"], env["w"].recorte_panel
    calls = fake_trim(monkeypatch)
    split_at(env, 30)
    asked = save_as(monkeypatch, env["tmp"] / "A.mp4")
    w._worker = object()                                                         # un análisis o un render en curso
    try:
        w._acts["Guardar el segmento como vídeo…"].trigger()
    finally:
        w._worker = None
    assert asked == [] and calls == []


def test_a_saved_segment_is_a_real_video_of_the_right_length_and_the_app_stays_on_the_original(real, monkeypatch):
    w, p = real["w"], real["w"].recorte_panel
    before = real["video"].read_bytes()
    p.btn_split.click()                                                          # divide en 1 s: [0-1][1-4]
    tl = w.timeline; tl.resize(1000, 140)
    QTest.mouseClick(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(tl._x(2.5)), 5))       # elige el segundo: 1-4
    out = real["tmp"] / "Toma buena.mp4"
    save_as(monkeypatch, out)
    p.btn_save_segment.click()
    assert w.cutter.worker is not None and not p.btn_save_segment.isEnabled()    # mientras guarda, el icono no se puede volver a pulsar
    wait_done(w)
    info = bs.services().probe.info(out)
    assert out.exists() and abs(info.duration - 3.0) < 0.15 and info.has_audio
    assert real["video"].read_bytes() == before and real["opened"] == [] and w.video == real["video"]
    assert [(s.start, s.end, s.removed) for s in w.cutter.cuts.segments] == [(0.0, 1.0, False), (1.0, 4.0, False)]
    assert w.workmode == "recortar" and w.status.text() == "Guardado: Toma buena.mp4" and p.btn_save_segment.isEnabled()


def test_cancelling_a_segment_that_is_being_saved_keeps_the_cuts_and_leaves_no_file(real, monkeypatch):
    w, p = real["w"], real["w"].recorte_panel
    started = threading.Event()

    def slow(video, kept, progress=None, cancel=None, out=None):
        started.set()
        while not cancel.is_set():
            time.sleep(0.01)
        raise Cancelled()
    monkeypatch.setattr(bs.services().trim, "run", slow)
    save_as(monkeypatch, real["tmp"] / "Toma.mp4")
    monkeypatch.setattr(w.tasks, "DELAY_MS", 0)
    p.btn_split.click()                                                          # queda elegido el segundo segmento
    p.btn_save_segment.click()
    started.wait(5)
    pump_until(lambda: w.tasks.overlay.isVisibleTo(w.vv.viewport()))
    ov = w.tasks.overlay
    assert ov.btn_cancel.isVisibleTo(ov) and not p.btn_save_segment.isEnabled()
    ov.btn_cancel.click()
    assert w.cutter.worker is None and "cancelada" in w.status.text() and p.btn_save_segment.isEnabled()
    deadline = time.time() + 5
    while w._orphans and time.time() < deadline:
        QApplication.processEvents(); time.sleep(0.02)
    assert not w._orphans and real["opened"] == [] and not (real["tmp"] / "Toma.mp4").exists()
    assert len(w.cutter.cuts.segments) == 2 and w.video == real["video"]


def test_a_failure_while_saving_a_segment_is_reported_and_the_cuts_stay(real, monkeypatch):
    w, p = real["w"], real["w"].recorte_panel
    monkeypatch.setattr(bs.services().trim, "run", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("ffmpeg no pudo")))
    warned = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: warned.append(a[2]))
    save_as(monkeypatch, real["tmp"] / "Toma.mp4")
    p.btn_split.click(); p.btn_save_segment.click(); wait_done(w)
    assert warned and "ffmpeg no pudo" in warned[0] and w.cutter.worker is None and len(w.cutter.cuts.segments) == 2
    assert p.btn_save_segment.isEnabled() and real["opened"] == []


def test_abandoning_a_task_by_opening_another_video_leaves_recortar_usable(real, monkeypatch, tone_video):
    w, p = real["w"], real["w"].recorte_panel
    started = threading.Event()

    def slow(video, kept, progress=None, cancel=None, out=None):
        started.set()
        while not cancel.is_set():
            time.sleep(0.01)
        raise Cancelled()
    monkeypatch.setattr(bs.services().trim, "run", slow)
    save_as(monkeypatch, real["tmp"] / "Toma.mp4")
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)          # «abrir el otro vídeo de todos modos»
    p.btn_split.click(); p.btn_save_segment.click()
    started.wait(5)
    other = real["tmp"] / "Otro.mp4"; other.write_bytes(Path(tone_video).read_bytes())
    w.open_video(other)
    assert w.video == other and w.cutter.worker is None
    w.set_workmode("recortar")
    assert p.btn_split.isEnabled()                                               # los iconos de Recortar vuelven a funcionar con el vídeo nuevo
    p.btn_split.click()
    assert p.btn_save_segment.isEnabled()
    deadline = time.time() + 5
    while w._orphans and time.time() < deadline:                                 # la tarea abandonada termina sola
        QApplication.processEvents(); time.sleep(0.02)
    assert not w._orphans
