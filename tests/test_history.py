"""Historial único de ediciones del análisis: deshacer / rehacer de rasgueos, acordes, cuadrícula, inicio y reanálisis."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from strumming.adapters import json_store as store
from strumming.domain.models import DOWN, SONORO, UP, Analysis, Chord, Grid, Strum
from strumming.adapters.gui.main import MainWindow


def make_window(tmp_path, chords=None, anchored=False, n=20):
    QApplication.instance() or QApplication([])
    w = MainWindow()
    w.resize(1000, 800)
    v = tmp_path / "v.mp4"; v.write_bytes(b"x")
    w.video = v; w.set_workmode("rasgueos")             # (sin abrir un vídeo de verdad, la ventana arranca en «Ver»)
    sts = [Strum(1.0 + 0.25 * i, SONORO, DOWN if i % 2 == 0 else UP) for i in range(n)]
    w.set_analysis(Analysis(str(v), 16.0, 30.0, sts, grid=Grid(120.0, 4, 1.0, 2, anchored=anchored),
                            chords=chords if chords is not None else []))
    w.orig_pos = lambda: 2.13
    w.show()
    return w


def state(w):
    return w._snapshot()


def test_every_kind_of_edit_is_undoable_and_redoable_in_order(tmp_path):
    w = make_window(tmp_path, chords=[Chord(1.0, "Am"), Chord(3.0, "G")])
    s0 = state(w)
    w._flip_directions()                                       # rasgueos
    s1 = state(w)
    w.bpm.setValue(100.0)                                      # cuadrícula
    s2 = state(w)
    w.set_workmode("marcar"); w._mark_chord()                  # acordes
    s3 = state(w)
    assert len({str(s0), str(s1), str(s2), str(s3)}) == 4 and len(w._undo) == 3
    w.undo(); assert state(w) == s2
    w.undo(); assert state(w) == s1
    w.undo(); assert state(w) == s0 and not w._undo
    assert w.bpm.value() == 120.0                              # y los controles reflejan el estado
    w.redo(); assert state(w) == s1
    w.redo(); assert state(w) == s2
    w.redo(); assert state(w) == s3 and not w._redo
    assert store.load(w.video).to_dict()["chords"] == w.analysis.to_dict()["chords"]      # lo guardado sigue al historial


def test_new_edit_after_undo_clears_redo_and_noop_actions_leave_no_steps(tmp_path):
    w = make_window(tmp_path)
    w._flip_directions(); w._shift_strums(0.1)
    w.undo()
    assert w._redo
    w._flip_directions()                                       # edición nueva: el futuro anterior desaparece
    assert not w._redo
    n = len(w._undo)
    w.undo(); w.redo()
    w._shift_strums(0.0)                                       # no cambia nada
    w.set_workmode("ver"); w.set_workmode("rasgueos")          # cambiar de modo no es una edición
    w.chk_overlay.setChecked(not w.chk_overlay.isChecked())    # ni los ajustes de la capa
    assert len(w._undo) == n
    w.undo(); w.undo(); w.undo()
    assert not w._undo
    w.undo(); w.redo(); w.redo(); w.redo(); w.redo()           # de más: no rompe nada
    assert not w._redo


def test_dragging_and_adding_strums_are_steps_and_a_plain_click_is_not(tmp_path):
    w = make_window(tmp_path)
    tl = w.timeline
    tl.start, tl.window = 0.0, 16.0
    s0 = state(w)
    QTest.mouseClick(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(tl._x(14.0)), 30))     # clic sin arrastrar
    assert state(w) == s0 and not w._undo
    QTest.mouseDClick(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(tl._x(12.0)), 30))   # añadir un rasgueo
    assert len(w.analysis.strums) == 21 and len(w._undo) == 1
    w.undo()
    assert len(w.analysis.strums) == 20 and state(w) == s0
    w.redo()
    assert len(w.analysis.strums) == 21


def test_grid_spinbox_bursts_are_one_step_but_later_ones_are_separate(tmp_path, monkeypatch):
    w = make_window(tmp_path)
    for v in (121.0, 122.0, 123.0, 130.0):                    # girar la rueda del BPM: un solo paso
        w.bpm.setValue(v)
    assert len(w._undo) == 1
    w.undo()
    assert w.bpm.value() == 120.0
    w.redo()
    assert w.bpm.value() == 130.0
    import strumming.application.edit_history as eh
    t = [1000.0]
    monkeypatch.setattr(eh.time, "monotonic", lambda: t[0])
    w.bpm.setValue(131.0)                                      # pasado el tiempo de agrupación: paso nuevo
    t[0] += 5
    w.bpm.setValue(140.0)
    assert len(w._undo) == 3
    w.undo(); assert w.bpm.value() == 131.0


def test_reanalysis_is_one_undoable_step_and_opening_a_video_clears_history(tmp_path):
    w = make_window(tmp_path, chords=[Chord(1.0, "Am")])
    w._flip_directions()
    old = state(w)
    new = Analysis(str(w.video), 16.0, 30.0, [Strum(2.0 + i * 0.5, SONORO, DOWN) for i in range(5)], grid=Grid(90.0, 4, 2.0, 2))
    w._analysis_done(new, False)
    assert len(w.analysis.strums) == 5 and len(w._undo) == 2
    assert [c.name for c in w.analysis.chords] == ["Am"]               # reanalizar no toca los acordes
    w.undo()
    assert state(w) == old and len(w.analysis.strums) == 20 and w.bpm.value() == 120.0
    w.redo()
    assert len(w.analysis.strums) == 5
    w.open_video(w.video)                                              # abrir un vídeo empieza con el historial vacío
    assert not w._undo and not w._redo
    assert not w.btn_undo_icon.isEnabled() and not w.btn_redo_icon.isEnabled()


def test_toolbar_icons_menu_and_tooltips_follow_the_history(tmp_path):
    w = make_window(tmp_path, chords=[Chord(1.0, "Am"), Chord(3.0, "G")])
    assert not w.btn_undo_icon.isEnabled() and not w.btn_redo_icon.isEnabled()
    assert not w.act_undo.isEnabled() and w.act_undo.text() == "Deshacer"
    w.set_workmode("nombrar")
    w._select_segment(1, False)
    w.btn_delete.click()                                               # borrar un cambio de acorde
    assert w.btn_undo_icon.isEnabled() and "borrar cambio de acorde" in w.btn_undo_icon.toolTip()
    assert w.act_undo.isEnabled() and "borrar cambio de acorde" in w.act_undo.text()
    assert len(w.analysis.chords) == 1
    w.btn_undo_icon.click()
    assert len(w.analysis.chords) == 2 and w.btn_redo_icon.isEnabled() and "borrar cambio de acorde" in w.btn_redo_icon.toolTip()
    assert "Deshecho: borrar cambio de acorde" in w.status.text()
    w.btn_redo_icon.click()
    assert len(w.analysis.chords) == 1 and "Rehecho" in w.status.text()
    assert w.btn_undo_icon.parent() is not None and not w.btn_undo_icon.icon().isNull() and not w.btn_redo_icon.icon().isNull()
    w.act_undo.trigger()
    assert len(w.analysis.chords) == 2


def test_history_is_capped(tmp_path):
    w = make_window(tmp_path)
    for i in range(MainWindow.HISTORY_MAX + 20):
        w._shift_strums(0.01 if i % 2 == 0 else -0.01 + 0.0)
        w._flip_directions()
    assert len(w._undo) == MainWindow.HISTORY_MAX


def test_edit_history_works_without_any_interface():
    """El historial es lógica de aplicación: se prueba sin ventana."""
    from strumming.application.edit_history import EditHistory
    a = Analysis("v.mp4", 10.0, 30.0, [Strum(1.0, SONORO, DOWN)], grid=Grid(100.0, 4, 1.0, 2))
    h = EditHistory(); h.reset(a)
    a.chords.append(Chord(2.0, "G")); assert h.record(a, "añadir") and h.undo_label == "añadir"
    assert not h.record(a, "nada")                                  # sin cambios no hay paso
    assert h.undo(a) == "añadir" and a.chords == [] and h.redo_label == "añadir"
    assert h.redo(a) == "añadir" and [c.name for c in a.chords] == ["G"] and h.undo(a) and h.undo(a) is None
    h.depth = 1; a.chords.append(Chord(3.0, "C")); assert not h.record(a, "dentro de otra acción")


def test_pressing_on_an_arrow_never_moves_it_or_marks_it_as_manual_but_a_real_drag_does(tmp_path):
    """Un clic con un poco de temblor sobre una flecha la desplazaba y le ponía la marca ✎ sin que el usuario lo supiera."""
    from PySide6.QtCore import QPointF
    w = make_window(tmp_path); tl = w.timeline
    tl.start, tl.window = 0.0, 16.0
    s0 = state(w)
    i = 5; t0 = tl.strums[i].time; x = tl._x(t0)
    QTest.mousePress(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(x), 30))
    QTest.mouseMove(tl, QPoint(int(x) + 2, 31))                              # temblor de 2 px
    QTest.mouseRelease(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(x) + 2, 31))
    assert state(w) == s0 and not w._undo and not tl.strums[i].manual and tl.strums[i].time == t0
    QTest.mousePress(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(x), 30))
    QTest.mouseMove(tl, QPoint(int(x) + 25, 30))                             # un arrastre de verdad sí lo mueve
    QTest.mouseRelease(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(x) + 25, 30))
    assert any(s.manual for s in tl.strums) and len(w._undo) == 1


def test_strums_are_only_editable_in_the_rasgueos_mode(tmp_path):
    w = make_window(tmp_path); tl = w.timeline
    tl.start, tl.window = 0.0, 16.0
    n, s0 = len(w.analysis.strums), state(w)
    for mode in ("ver", "ralentizar", "marcar", "nombrar", "letra"):
        w.set_workmode(mode)
        assert not tl.edit_strums, mode
        x = tl._x(tl.strums[5].time)
        QTest.mousePress(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(x), 30))
        QTest.mouseMove(tl, QPoint(int(x) + 40, 30)); QTest.mouseRelease(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(x) + 40, 30))
        QTest.mouseDClick(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(tl._x(12.3)), 30))
        assert len(w.analysis.strums) == n and state(w) == s0 and not w._undo, mode          # ni arrastrar ni doble clic tocan los rasgueos
    w.set_workmode("rasgueos"); assert tl.edit_strums
    w.close()


def test_undo_restores_sections_in_seconds():
    from strumming.application.edit_history import EditHistory
    from strumming.domain.sections import Section
    h = EditHistory()
    a = Analysis("v", 10.0, 0.0)
    h.reset(a)
    a.sections.append(Section.in_seconds("Bucle 1", 3.0, 4.5))
    assert h.record(a, "crear la sección «Bucle 1»")
    assert h.undo(a) == "crear la sección «Bucle 1»" and a.sections == []
    assert h.redo(a) and [(s.name, s.start, s.end) for s in a.sections] == [("Bucle 1", 3.0, 4.5)]
