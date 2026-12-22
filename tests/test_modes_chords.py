"""Modos de trabajo, marcar y nombrar acordes, capa sobre el vídeo (sin pantalla)."""
import os

import pytest

from strumming import bootstrap

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from strumming.domain import chords as ch  # noqa: E402
from strumming.adapters import json_store as store
from strumming.domain.merge import merge_keep_manual  # noqa: E402
from strumming.domain.models import Analysis, Chord, DOWN, Grid, SONORO, Strum, UP  # noqa: E402
from strumming.adapters.gui.main import MainWindow  # noqa: E402


def make_window(tmp_path, chords=None, anchored=False):
    QApplication.instance() or QApplication([])
    w = MainWindow()
    w.resize(1000, 800)
    v = tmp_path / "v.mp4"; v.write_bytes(b"x")
    w.video = v; w.set_workmode("rasgueos")             # (sin abrir un vídeo de verdad, la ventana arranca en «Ver»)
    sts = [Strum(1.0 + 0.25 * i, SONORO, DOWN if i % 2 == 0 else UP) for i in range(60)]
    w.set_analysis(Analysis(str(v), 16.0, 30.0, sts, grid=Grid(120.0, 4, 1.0, 2, anchored=anchored),
                            chords=chords if chords is not None else []))
    w.orig_pos = lambda: 2.13
    w.show()
    return w


def test_modes_show_only_their_controls_and_are_remembered(tmp_path):
    w = make_window(tmp_path)
    assert w.workmode == "rasgueos"                                    # arranca donde se trabaja hoy

    def vis(widget):
        return widget.isVisibleTo(w)
    w.set_workmode("ver")
    assert vis(w.vv) and vis(w.btn_play) and vis(w.vol) and vis(w.timeline) and vis(w.btn_open)
    assert vis(w.bars) and vis(w.now_chord)                           # en Ver: dónde estoy y a dónde ir, sin editar
    assert not (vis(w.btn_analyze) or vis(w.speed) or vis(w.btn_mark) or vis(w.name_edit))
    w.set_workmode("ralentizar")
    assert vis(w.speed) and vis(w.bars) and not (vis(w.first) or vis(w.btn_analyze))
    w.set_workmode("rasgueos")
    assert vis(w.btn_analyze) and vis(w.first) and vis(w.btn_flip) and vis(w.bars) and not (vis(w.speed) or vis(w.btn_mark))
    w.set_workmode("marcar")
    assert vis(w.btn_mark) and vis(w.segs_list) and not (vis(w.speed) or vis(w.first) or vis(w.name_edit) or vis(w.bars))
    w.set_workmode("nombrar")
    assert vis(w.name_edit) and vis(w.segs_list) and not (vis(w.speed) or vis(w.btn_mark))
    assert vis(w.timeline) and vis(w.chk_overlay) and vis(w.btn_open)    # siempre
    w2 = MainWindow(); assert w2.workmode == "ver"                       # sin vídeo, «Ver»…
    w2.open_video(w.video); assert w2.workmode == "nombrar"             # …y al abrir el primero, el modo que se recuerda
    w2.close()


def test_video_gestures_depend_on_mode(tmp_path):
    w = make_window(tmp_path)
    for mode in ("ver", "ralentizar", "nombrar"):
        w.set_workmode(mode)
        w.vv.doubleClicked.emit(); w.vv.clicked.emit()
        assert not w.analysis.grid.anchored and w.analysis.chords == []
    w.set_workmode("rasgueos")
    w.vv.clicked.emit()
    assert w.analysis.chords == []                                      # el clic solo marca en «Marcar acordes»
    w.vv.doubleClicked.emit()
    assert w.analysis.grid.anchored
    w.analysis.grid.anchored = False
    w.set_workmode("marcar")
    w.vv.doubleClicked.emit()
    assert not w.analysis.grid.anchored                                 # el doble clic solo fija inicio en Rasgueos
    w.vv.clicked.emit()
    assert len(w.analysis.chords) == 1


def test_mark_chord_snaps_saves_and_survives_reanalysis(tmp_path):
    w = make_window(tmp_path)
    w.set_workmode("marcar")
    w._key_mark()                                                       # tecla C
    assert abs(w.analysis.chords[0].time - 2.0) < 1e-6                 # 2,13 -> pulso más cercano (2,0), no la subdivisión 2,25
    w.chk_snap.setChecked(False)
    w.orig_pos = lambda: 4.13
    w.btn_mark.click()
    assert [round(c.time, 2) for c in w.analysis.chords] == [2.0, 4.13]
    w.btn_mark.click()                                                  # duplicado: no se añade
    assert len(w.analysis.chords) == 2
    saved = store.load(w.video)
    assert [round(c.time, 2) for c in saved.chords] == [2.0, 4.13]
    # los acordes no se tocan al corregir la cuadrícula ni al reanalizar
    w.first.setValue(1.1)
    assert [round(c.time, 2) for c in w.analysis.chords] == [2.0, 4.13]
    new = Analysis(str(w.video), 16.0, 30.0, [Strum(1.0)], grid=Grid(100.0))
    assert [c.time for c in merge_keep_manual(new, w.analysis).chords] == [2.0, 4.13]


def test_mark_without_analysis_creates_one(tmp_path):
    QApplication.instance() or QApplication([])
    w = MainWindow(); v = tmp_path / "v.mp4"; v.write_bytes(b"x")
    w.video = v; w.set_workmode("marcar")
    w.orig_pos = lambda: 3.0
    w.player.duration = lambda: 16000
    w._mark_chord()
    assert w.analysis is not None and [c.time for c in w.analysis.chords] == [3.0]


def test_chord_row_mouse_add_drag_delete_undo(tmp_path):
    w = make_window(tmp_path)
    w.set_workmode("marcar"); w.chk_snap.setChecked(True)
    tl = w.timeline
    tl.start, tl.window = 0.0, 16.0
    y = int(tl._row_top() + 8)

    def xt(t):
        return int(tl._x(t))
    QTest.mouseClick(tl, Qt.LeftButton, Qt.NoModifier, QPoint(xt(3.1), y))   # clic en la fila: añade
    assert len(w.analysis.chords) == 1 and abs(w.analysis.chords[0].time - 3.0) < 0.2
    c = w.analysis.chords[0]
    t0 = c.time
    QTest.mousePress(tl, Qt.LeftButton, Qt.NoModifier, QPoint(xt(t0), y))     # un clic con un temblor de 2 px no lo mueve
    QTest.mouseMove(tl, QPoint(xt(t0) + 2, y))
    QTest.mouseRelease(tl, Qt.LeftButton, Qt.NoModifier, QPoint(xt(t0) + 2, y))
    assert w.analysis.chords[0].time == t0
    w.chk_snap.setChecked(False)
    QTest.mousePress(tl, Qt.LeftButton, Qt.NoModifier, QPoint(xt(t0), y))     # sin imán: arrastrar es libre
    QTest.mouseMove(tl, QPoint(xt(6.1), y))
    QTest.mouseRelease(tl, Qt.LeftButton, Qt.NoModifier, QPoint(xt(6.1), y))
    moved = w.analysis.chords[0].time
    assert abs(moved - 6.1) < 0.05
    assert abs((moved - 1.0) / 0.25 - round((moved - 1.0) / 0.25)) > 0.05      # libre: no se ajustó a la cuadrícula
    w.undo()                                                           # deshacer el arrastre
    assert abs(w.analysis.chords[0].time - t0) < 1e-9
    w.chk_snap.setChecked(True)
    beats = w.timeline.chord_beat_times()
    QTest.mousePress(tl, Qt.LeftButton, Qt.NoModifier, QPoint(xt(t0), y))     # con imán: al soltar se pega al pulso más cercano
    QTest.mouseMove(tl, QPoint(xt(6.1), y))
    QTest.mouseRelease(tl, Qt.LeftButton, Qt.NoModifier, QPoint(xt(6.1), y))
    snapped = w.analysis.chords[0].time
    assert min(abs(beats - snapped)) < 1e-9 and abs(snapped - 6.1) < 0.35
    w.undo()
    assert abs(w.analysis.chords[0].time - t0) < 1e-9
    tl.sel_chord = 0
    QTest.keyClick(tl, Qt.Key_Delete)                                          # borrar
    assert w.analysis.chords == []
    w.undo()                                                           # y deshacer el borrado
    assert len(w.analysis.chords) == 1
    for _ in range(5):
        w.undo()
    assert w.analysis.chords == []
    assert store.load(w.video).chords == []                                    # lo deshecho también se guarda


def test_name_chords_enter_advances_without_looping(tmp_path):
    w = make_window(tmp_path, chords=[Chord(2.0), Chord(4.0), Chord(6.0), Chord(8.0)])
    w.set_workmode("nombrar")
    assert w.segs_list.count() == 4 and w._sel_seg == 0
    w.name_edit.setText("Am"); w.name_edit.returnPressed.emit()
    assert w.analysis.chords[0].name == "Am" and w._sel_seg == 1
    assert w.timeline.loop is None                                             # elegir un tramo solo salta a él: el bucle es cosa de Mayús+arrastrar
    w.name_edit.setText(ch.NC); w.name_edit.returnPressed.emit()
    assert w.analysis.chords[1].name == "N.C." and w._sel_seg == 2
    w.name_edit.setText("G"); w.name_edit.returnPressed.emit()
    w.name_edit.setText("Fmaj7"); w.name_edit.returnPressed.emit()             # último: se queda
    assert [c.name for c in w.analysis.chords] == ["Am", "N.C.", "G", "Fmaj7"] and w._sel_seg == 3
    assert store.load(w.video).chords[3].name == "Fmaj7"
    # sugerencias: lo usado primero (el más reciente antes)
    sug = w.name_model.stringList()
    assert sug[:4] == ["Fmaj7", "G", "N.C.", "Am"]
    w.undo()
    assert w.analysis.chords[3].name is None


def test_goto_next_unnamed(tmp_path):
    cs = [Chord(2.0, "Am"), Chord(3.0, "G"), Chord(4.0), Chord(5.0), Chord(6.0), Chord(7.0)]
    w = make_window(tmp_path, chords=cs)
    w.set_workmode("nombrar")
    w._select_segment(2, True); w.name_edit.setText("Am"); w._commit_name()
    w._select_segment(3, True); w.name_edit.setText("G"); w._commit_name()
    assert w._sel_seg == 4
    w._select_segment(0, True)
    w._goto_unnamed()
    assert w._sel_seg == 4
    w._select_segment(5, True); w.name_edit.setText("C"); w._commit_name()
    w._select_segment(4, True); w.name_edit.setText("D"); w._commit_name()
    w._goto_unnamed()
    assert "Todos" in w.status.text()
    assert not any(it.foreground().color() == Qt.gray for it in [w.segs_list.item(i) for i in range(w.segs_list.count())])


def test_chord_overlay_info_and_painting(tmp_path):
    w = make_window(tmp_path, chords=[Chord(2.0, "Am"), Chord(4.0, "G"), Chord(6.0)])
    from PySide6.QtCore import QSizeF
    w.vv.video_item.setSize(QSizeF(1600, 900)); w.vv.scene().setSceneRect(w.vv.video_item.boundingRect())   # con vídeo real; sin él no se dibuja
    info = w._chord_info(1.0)
    assert info.label == "N.C."                                                # antes de la primera marca
    info = w._chord_info(2.05)
    assert info.label == "Am" and abs(info.since - 0.05) < 1e-6 and info.next_label == "G"
    assert info.next_in == "4 pulsos"                                         # 2 s a 120 bpm = 4 pulsos
    assert w._chord_info(5.9).next_label == "Acorde 3"
    assert w._chord_info(7.0).next_label is None and w._chord_info(7.0).label == "Acorde 3"
    assert MainWindow()._chord_info(1.0) is None

    def colors(widget):
        img = widget.grab().toImage()
        return {img.pixel(x, y) for x in range(0, img.width(), 5) for y in range(0, img.height(), 5)}
    w.overlay_cfg.chord_next, w.overlay_cfg.chord_anchor = True, "top-left"   # la ventana sin pantalla solo enseña la esquina de arriba a la izquierda
    w._update_overlay(2.05)
    on = colors(w.vv.viewport())
    w.chk_chords_hud.setChecked(False)
    off = colors(w.vv.viewport())
    assert len(on) > len(off)
    assert w.vv.chord_info is not None                                         # la información sigue; solo se oculta el dibujo
    w.chk_chords_hud.setChecked(True)
    assert MainWindow().overlay_cfg.chord_enabled


def test_marks_use_original_time_at_any_speed(tmp_path):
    w = make_window(tmp_path)
    del w.orig_pos                                                             # usa la conversión real
    w.set_workmode("marcar"); w.chk_snap.setChecked(False)
    w.media_speed = 0.5                                                        # archivo ralentizado al 50 %
    w.mode.setCurrentIndex(0)                                                  # modo Calidad
    w.player.position = lambda: 10000                                          # 10 s del archivo lento
    w._mark_chord()
    assert abs(w.analysis.chords[0].time - 5.0) < 1e-6                         # = segundo 5 del original
    w.mode.setCurrentIndex(1)                                                  # modo Rápido: el archivo es el original
    assert abs(w.orig_pos() - 10.0) < 1e-6
    w.mode.setCurrentIndex(0)
    assert [c.time for c in w.analysis.chords] == [5.0]                        # cambiar de modo no mueve nada


def test_list_marks_the_playing_segment_apart_from_the_selected_one(tmp_path):
    w = make_window(tmp_path, chords=[Chord(2.0, "G"), Chord(4.0, "C"), Chord(6.0)])
    w.set_workmode("nombrar")
    assert w._sel_seg == 0                                      # elegido para nombrar: el primero
    w._highlight_segment(1.0)                                   # la reproducción está antes de la primera marca
    assert "N.C." in w.seg_now.text() and "antes del primer cambio" in w.seg_now.text()
    assert not any(w.segs_list.item(i).text().startswith("▶") for i in range(3))
    w._highlight_segment(4.5)                                   # ahora suena el tramo 2 (C), aunque el elegido sea el 1
    assert w.seg_now.text() == "Ahora suena: tramo 2 · C"
    assert [w.segs_list.item(i).text()[0] for i in range(3)] == [" ", "▶", " "]
    assert w._sel_seg == 0 and w.segs_list.currentRow() == 0     # la elección no se mueve sola
    w._highlight_segment(6.5)
    assert [w.segs_list.item(i).text()[0] for i in range(3)] == [" ", " ", "▶"]


# ---------------- inicio de la canción ----------------
def test_song_starting_at_zero_without_pause(tmp_path):
    w = make_window(tmp_path)                                    # los rasgueos empiezan en 1,0 s
    w.set_workmode("marcar")
    w._start_at_zero()
    a = w.analysis
    assert a.start == 0.0 and a.grid.anchored and a.grid.first_beat == 0.0
    assert [(c.time, c.name) for c in a.chords] == [(0.0, None)]         # el primer acorde empieza en el 0
    info = w._chord_info(0.05)
    assert info.label == "Acorde 1"
    pos = w.timeline.position_at(0.05)
    assert (pos.bar, pos.beat) == (1, 1)
    assert w._update_overlay(0.05) is not None                           # el metrónomo visual ya está activo
    assert store.load(w.video).start == 0.0                              # 0 s se guarda como inicio fijado


def test_before_start_nothing_is_drawn_and_no_nc(tmp_path):
    w = make_window(tmp_path, chords=[Chord(2.0, "Am")])                 # rasgueos desde 1,0; acorde desde 2,0
    assert w.analysis.start is None                                      # inicio automático = 1,0 (lo primero que ocurre)
    assert w._chord_info(0.5) is None and w._update_overlay(0.5) is None  # aún no ha empezado: nada
    assert w._chord_info(1.2).label == "N.C."                            # empezó, pero sin acorde todavía
    assert w._chord_info(2.5).label == "Am"
    assert w.timeline.auto_start == 1.0 and w.timeline.fixed_start is None


def test_fixed_start_dims_previous_marks_like_the_users_file(tmp_path):
    cs = [Chord(1.4, "G"), Chord(2.0, "C"), Chord(5.4, "C"), Chord(7.0, "G")]
    w = make_window(tmp_path, chords=cs)
    w.set_workmode("nombrar")
    w.orig_pos = lambda: 3.75
    w._set_first()                                                       # la canción empieza en 3,75
    a = w.analysis
    assert a.start == 3.75 and a.grid.first_beat == 3.75
    assert [c.time for c in a.chords] == [1.4, 2.0, 3.75, 5.4, 7.0]      # se crea el primer acorde; las previas siguen
    segs = w._segments()
    assert [(s.n, s.start) for s in segs] == [(1, 3.75), (2, 5.4), (3, 7.0)]
    assert w.segs_list.count() == 3 and "antes del inicio" in w.segs_label.text()
    assert w._chord_info(1.7) is None and w._update_overlay(1.7) is None  # antes del inicio: nada (ni N.C.)
    assert w._chord_info(3.8).label == "Acorde 1"
    w._highlight_segment(1.7)
    assert "antes del inicio" in w.seg_now.text()
    # nombrar: Enter recorre solo los tramos válidos
    assert w._sel_seg == -1 or w._sel_seg >= w._k0
    w._select_segment(segs[0].index, True)
    w.name_edit.setText("C"); w._commit_name()
    assert a.chords[2].name == "C" and w._sel_seg == 3                  # el siguiente es el de 5,4, no uno previo


def test_first_chord_reuses_a_nearby_mark_and_not_in_rasgueos_mode(tmp_path):
    w = make_window(tmp_path, chords=[Chord(3.9, "Am"), Chord(8.0)])
    w.set_workmode("marcar")
    w.set_song_start(3.75)
    assert [c.time for c in w.analysis.chords] == [3.75, 8.0] and w.analysis.chords[0].name == "Am"
    w3 = make_window(tmp_path)                                           # modo Rasgueos y sin acordes: no se crea ninguno
    w3.set_workmode("rasgueos")
    w3.set_song_start(2.0)
    assert w3.analysis.start == 2.0 and w3.analysis.chords == []


def test_first_strum_button_unanchor_and_undo(tmp_path):
    w = make_window(tmp_path)
    w.set_workmode("marcar")
    w._start_at_first_strum()
    assert w.analysis.start == 1.0 and [c.time for c in w.analysis.chords] == [1.0]
    w.undo()                                                     # un solo Cmd+Z deshace todo el inicio
    assert w.analysis.start is None and w.analysis.chords == [] and not w.analysis.grid.anchored
    w.set_song_start(2.0)
    assert w.analysis.start == 2.0
    w._unanchor()
    assert w.analysis.start is None and not w.analysis.grid.anchored
    assert w.timeline.fixed_start is None


def test_shift_bar_start_moves_the_start_and_its_first_chord(tmp_path):
    w = make_window(tmp_path)
    w.set_workmode("marcar")
    w.set_song_start(2.0)
    w._shift_bar_start(1)                                                # una posición = 0,25 s a 120 bpm con 2 subdivisiones
    assert w.analysis.start == 2.25 and [c.time for c in w.analysis.chords] == [2.25]
    assert w.analysis.grid.first_beat == 2.25


def test_start_flag_can_be_dragged(tmp_path):
    w = make_window(tmp_path)
    w.set_workmode("rasgueos")
    tl = w.timeline
    tl.start, tl.window = 0.0, 16.0
    w.set_song_start(2.0)
    x0 = int(tl._x(2.0)) + 3
    QTest.mousePress(tl, Qt.LeftButton, Qt.NoModifier, QPoint(x0, 5))
    QTest.mouseMove(tl, QPoint(int(tl._x(4.5)), 5))
    QTest.mouseRelease(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(tl._x(4.5)), 5))
    assert abs(w.analysis.start - 4.5) < 0.05 and abs(w.analysis.grid.first_beat - w.analysis.start) < 1e-9
    assert tl.fixed_start == w.analysis.start


def test_start_survives_reanalysis_and_start_buttons_exist_in_both_modes(tmp_path):
    w = make_window(tmp_path)
    w.set_workmode("rasgueos")
    assert w.btn_first.isVisibleTo(w) and w.btn_start0.isVisibleTo(w) and w.btn_start_strum.isVisibleTo(w)
    w.set_workmode("marcar")
    assert all(b.isVisibleTo(w) for b in w._start_trio_mark) and not w.btn_first.isVisibleTo(w)
    w.set_song_start(3.0)
    new = Analysis(str(w.video), 16.0, 30.0, [Strum(1.0)], grid=Grid(100.0))
    m = merge_keep_manual(new, w.analysis)
    assert m.start == 3.0 and m.chords is not new.strums


def test_opening_the_real_users_old_file_layout(tmp_path):
    import json
    QApplication.instance() or QApplication([])
    v = tmp_path / "v.mp4"; v.write_bytes(b"x")
    a = Analysis(str(v), 16.0, 30.0, [Strum(1.0 + 0.25 * i, SONORO, DOWN if i % 2 == 0 else UP) for i in range(40)],
                 grid=Grid(120.0, 4, 3.75, 2, anchored=True),
                 chords=[Chord(1.4, "G"), Chord(2.0, "C"), Chord(5.4), Chord(7.0)])
    store.save(a, v)
    p = store.sidecar_path(v); d = json.loads(p.read_text()); d.pop("start"); p.write_text(json.dumps(d))   # fichero anterior
    w = MainWindow(str(v))
    assert w.analysis.start == 3.75                                      # el inicio fijado se conserva
    assert w.timeline.fixed_start == 3.75
    assert [s.n for s in w._segments()] == [1, 2] and w._k0 == 2         # las dos marcas de antes quedan fuera
    assert w._chord_info(1.7) is None


def test_delete_and_insert_chord_changes_from_the_list(tmp_path):
    cs = [Chord(1.4, "G"), Chord(2.0, "C"), Chord(5.0, "Am"), Chord(7.0, "Em"), Chord(9.0, "D")]
    w = make_window(tmp_path, chords=cs)
    w.set_workmode("nombrar")
    w.set_song_start(1.4)                                                # el de 1,4 pasa a ser el primero válido
    a = w.analysis
    assert [c.time for c in a.chords] == [1.4, 2.0, 5.0, 7.0, 9.0] and w._k0 == 0
    # borrar con la tecla Supr en la lista: el tramo se une al anterior
    w._select_segment(1, False)                                          # «C» (2,0)
    QTest.keyClick(w.segs_list, Qt.Key_Delete)
    assert [c.name for c in a.chords] == ["G", "Am", "Em", "D"]
    assert w._sel_seg == 0                                               # se elige el tramo que lo absorbe
    assert store.load(w.video).chords[1].name == "Am"                    # y queda guardado
    # insertar el cambio que se había dejado, en la posición actual: divide el tramo «Am» (5,0–7,0)
    w.chk_snap.setChecked(False)
    w.orig_pos = lambda: 6.0
    w.btn_insert.click()
    assert [c.time for c in a.chords] == [1.4, 5.0, 6.0, 7.0, 9.0]
    assert a.chords[2].name is None and w._sel_seg == 2                  # nuevo tramo sin asignar, elegido para nombrarlo
    w.name_edit.setText("Dm"); w._commit_name()
    assert a.chords[2].name == "Dm" and w._sel_seg == 3
    w.btn_insert.click()                                                 # misma posición: no duplica
    assert len(a.chords) == 5 and "Ya hay" in w.status.text()
    # Cmd+Z recupera lo borrado y quita lo insertado, paso a paso
    w.undo()                                                     # nombre «Dm»
    assert a.chords[2].name is None
    w.undo()                                                     # inserción
    assert [c.time for c in a.chords] == [1.4, 5.0, 7.0, 9.0]
    w.undo()                                                     # borrado
    assert [c.time for c in a.chords] == [1.4, 2.0, 5.0, 7.0, 9.0] and a.chords[1].name == "C"
    # no se puede insertar antes del inicio fijado
    w.orig_pos = lambda: 0.5
    w._insert_chord_here()
    assert len(a.chords) == 5 and "anterior al inicio" in w.status.text()
    # sin nada elegido: avisa en vez de borrar
    w._sel_seg = -1; w.timeline.sel_chord = -1
    w.btn_delete.click()
    assert len(a.chords) == 5 and "Elige primero" in w.status.text()


def test_delete_prior_marks_button_and_menu_label(tmp_path):
    w = make_window(tmp_path, chords=[Chord(1.4, "G"), Chord(2.0, "C"), Chord(5.4, "C"), Chord(7.0, "G")])
    w.set_workmode("nombrar")
    w.set_song_start(3.75)
    assert w._k0 == 2 and w.btn_del_prior.isVisibleTo(w) and "2 cambios" in w.btn_del_prior.text()
    w.btn_del_prior.click()
    assert [c.time for c in w.analysis.chords] == [3.75, 5.4, 7.0] and w._k0 == 0
    assert not w.btn_del_prior.isVisibleTo(w)
    w.undo()
    assert len(w.analysis.chords) == 5 and w._k0 == 2


def test_clicking_a_mark_without_moving_leaves_no_empty_undo_step(tmp_path):
    w = make_window(tmp_path, chords=[Chord(3.0, "Am"), Chord(6.0, "G")])
    w.set_workmode("marcar")
    tl = w.timeline
    tl.start, tl.window = 0.0, 16.0
    y = int(tl._row_top() + 8)
    n = len(w._undo)
    QTest.mouseClick(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(tl._x(3.0)), y))      # solo elegir la marca
    assert len(w._undo) == n and tl.sel_chord == 0
    QTest.mousePress(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(tl._x(3.0)), y))      # y ahora arrastrar de verdad
    QTest.mouseMove(tl, QPoint(int(tl._x(3.5)), y))
    QTest.mouseRelease(tl, Qt.LeftButton, Qt.NoModifier, QPoint(int(tl._x(3.5)), y))
    assert len(w._undo) == n + 1 and w.analysis.chords[0].time > 3.3
    w.undo()
    assert w.analysis.chords[0].time == 3.0


def test_naming_shows_the_settled_chord_not_the_instant_of_change(tmp_path):
    w = make_window(tmp_path, chords=[Chord(2.0, "Am"), Chord(4.0), Chord(4.3), Chord(9.0)])
    seeks = []
    w.seek_orig = lambda t: seeks.append(round(t, 3))
    w.set_workmode("nombrar")
    w.spin_peek.setValue(0.30)
    w._select_segment(1, True)                       # tramo de 4,0 a 4,3 (corto): como mucho la mitad
    w._select_segment(0, True)                       # tramo largo: +0,30 s
    assert seeks == [4.15, 2.3]
    assert w.timeline.loop is None                   # y no crea bucle
    assert w._chord_info(seeks[-1]).label == "Am"    # y a esa posición la capa ya dice el tramo elegido
    w.spin_peek.setValue(0.0)
    w._select_segment(0, True)
    assert seeks[-1] == 2.0                          # ajustable hasta el instante exacto
    w.set_workmode("marcar")                         # al marcar se ve el instante exacto de la marca
    w.spin_peek.setValue(0.30)
    w._select_segment(0, True)
    assert seeks[-1] == 2.0
    assert MainWindow().spin_peek.value() == 0.30    # se recuerda


def test_next_chord_checkbox_in_toolbar_syncs_with_settings(tmp_path):
    w = make_window(tmp_path, chords=[Chord(1.0, "Am"), Chord(3.0, "G")])
    assert not w.chk_next.isChecked() and not w.overlay_cfg.chord_next
    w.chk_next.setChecked(True)
    assert w.overlay_cfg.chord_next and w.vv.cfg.chord_next
    assert w._chord_info(1.5).next_label == "G"
    w.open_overlay_settings()
    assert w._overlay_dlg.chk["chord_next"].isChecked()          # el diálogo de ajustes lo refleja
    w._overlay_dlg.chk["chord_next"].setChecked(False)           # y al cambiarlo allí, la botonera también
    assert not w.chk_next.isChecked() and not w.overlay_cfg.chord_next


def test_video_keeps_its_size_when_changing_mode(tmp_path):
    w = make_window(tmp_path)
    app = QApplication.instance()
    sizes = {}
    for m in ("ver", "ralentizar", "rasgueos", "marcar", "nombrar", "ver"):
        w.set_workmode(m); app.processEvents()
        sizes.setdefault(m, (w.vv.width(), w.vv.height()))
    assert len(set(sizes.values())) == 1, sizes


def test_insert_falls_back_to_exact_instant_when_grid_slot_is_taken_and_icons_sit_beside_the_title(tmp_path):
    w = make_window(tmp_path, chords=[Chord(1.0, "Am"), Chord(5.0, "G")])
    w.set_workmode("nombrar")
    w.chk_snap.setChecked(True)
    slot = w.timeline.snap(5.1)
    assert abs(slot - 5.0) < 0.3                                         # con ajuste, 5,1 caería en la casilla de 5,0…
    w.orig_pos = lambda: 5.1
    n = len(w.analysis.chords)
    w.btn_insert.click()                                                 # …que ya tiene marca: se usa el instante exacto
    assert len(w.analysis.chords) == n + 1 and any(abs(c.time - 5.1) < 1e-6 for c in w.analysis.chords)
    w.orig_pos = lambda: 5.1
    w.btn_insert.click()                                                 # encima de una marca real: se rechaza y avisa
    assert len(w.analysis.chords) == n + 1 and "Ya hay un cambio" in w.status.text()
    # marcar con C sigue sin duplicar cerca de una marca (no cambia el comportamiento de Marcar)
    w.set_workmode("marcar"); w.orig_pos = lambda: 5.0
    w._mark_chord()
    assert len(w.analysis.chords) == n + 1
    # los botones de texto ya no existen: son botones con icono y tooltip, en la fila del título; el resumen va en el pie de la lista
    from PySide6.QtWidgets import QToolButton
    assert isinstance(w.btn_insert, QToolButton) and isinstance(w.btn_delete, QToolButton)
    assert w.btn_insert.toolTip() and w.btn_delete.toolTip() and "Insertar" not in w.btn_insert.text()
    assert w.btn_insert.objectName() == "segbtn" and not w.btn_insert.icon().isNull() and not w.btn_delete.icon().isNull()
    ins, dele, lst, lab = w.btn_insert.geometry(), w.btn_delete.geometry(), w.segs_list, w.segs_label
    assert w.btn_insert.parent() is w.btn_delete.parent() and dele.left() > ins.left() and abs(ins.center().y() - dele.center().y()) < 4
    top = w.segs_list.mapTo(w, w.segs_list.rect().topLeft()).y()
    assert w.btn_insert.mapTo(w, w.btn_insert.rect().bottomLeft()).y() < top              # los botones, encima de la lista
    lst_mid = w.segs_list.mapTo(w, w.segs_list.rect().center()).y()
    assert lab.mapTo(w, lab.rect().center()).y() > lst_mid                                # el resumen, en el pie, bajo la lista
    assert "sin asignar" in w.segs_label.text() and "Tramos:" in w.segs_label.text()


def test_changing_mode_does_not_write_a_status_message(tmp_path):
    from PySide6.QtWidgets import QApplication
    from strumming.adapters.gui.main import MainWindow
    QApplication.instance() or QApplication([])
    w = MainWindow()
    w.status.setText("otra cosa")
    for key in ("marcar", "nombrar", "ver"):
        w.set_workmode(key)
        assert w.status.text() == "otra cosa"             # el modo ya se ve en los botones: la barra es para avisos de tareas


def test_status_bar_is_not_used_for_things_already_visible_elsewhere(tmp_path):
    """Bucle, repetir y marcar el inicio ya se ven en la línea de tiempo y en los botones: la barra queda para tareas y avisos."""
    from PySide6.QtWidgets import QApplication
    from strumming.adapters.gui.main import MainWindow
    QApplication.instance() or QApplication([])
    w = MainWindow()
    w.status.setText("otra cosa")
    w._loop_changed((1.0, 2.0)); w._loop_changed(None); w._clear_loop()
    w.repeat_all = False; w._click_repeat(); w._click_repeat()
    assert w.status.text() == "otra cosa"


def _window_with_chords(tmp_path):
    from PySide6.QtWidgets import QApplication
    from strumming.domain.models import Analysis, Chord, Grid, Strum, SONORO, DOWN, UP
    from strumming.adapters.gui.main import MainWindow
    QApplication.instance() or QApplication([])
    w = MainWindow(); w.resize(1500, 900)
    v = tmp_path / "v.mp4"; v.write_bytes(b"x"); w.video = v
    sts = [Strum(0.1 + 0.25 * i, SONORO, DOWN if i % 2 == 0 else UP) for i in range(60)]
    a = Analysis(str(v), 16.0, 30.0, sts, grid=Grid(120.0, 4, 0.1, 2, anchored=True))     # pulso cada 0,5 s desde 0,1
    a.chords = [Chord(0.1), Chord(2.2), Chord(4.6), Chord(7.1)]
    a.start = 0.1
    w.set_analysis(a); w.set_workmode("nombrar"); w.show()
    return w


def test_segment_table_has_nudge_buttons_on_every_row_but_the_first(tmp_path):
    from PySide6.QtWidgets import QToolButton
    w = _window_with_chords(tmp_path)
    t = w.segs_list
    assert t.headerItem().text(5) == "Mover" and t.count() == 4
    assert t.itemWidget(t.item(0), 5) is None                      # el cambio del inicio de la canción no se mueve
    for r in (1, 2, 3):
        assert [b.text() for b in t.itemWidget(t.item(r), 5).findChildren(QToolButton)] == ["‹", "›"]


def test_nudge_buttons_move_one_beat_and_cascade_moves_the_rest_and_undo_restores(tmp_path):
    w = _window_with_chords(tmp_path)
    times = lambda: [round(c.time, 3) for c in w.analysis.chords]
    base = times()
    w._nudge_chord(1, +1, False)
    assert times()[1] > base[1] and times()[2:] == base[2:]        # solo se mueve ese
    w.undo()
    assert times() == base
    w.chk_cascade.setChecked(True)
    w._nudge_chord(1, -1, w.chk_cascade.isChecked())
    d = [round(a - b, 3) for a, b in zip(times(), base)]
    assert d[0] == 0 and d[1] < 0 and d[2] == d[1] and d[3] == d[1]   # los posteriores se mueven lo mismo
    w.undo()
    assert times() == base


def test_nudge_cannot_cross_the_next_change(tmp_path):
    w = _window_with_chords(tmp_path)
    w.analysis.chords[2].time = 2.62                               # pegado al pulso siguiente (2,6): el cambio chocaría con él
    w._refresh_segments()
    before = [c.time for c in w.analysis.chords]
    w._nudge_chord(1, +1, False)
    assert [c.time for c in w.analysis.chords] == before
    assert "No se puede mover" in w.status.text()


def test_chord_overlay_can_show_every_chord_of_the_bar(tmp_path):
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QImage, QPainter
    from strumming.domain.models import Chord
    from strumming.adapters.gui.overlay import OverlayConfig, paint_chord_overlay
    w = _window_with_chords(tmp_path)
    w.analysis.chords = [Chord(0.1, "C"), Chord(2.2, "G"), Chord(3.1, "Am"), Chord(4.6, "F"), Chord(7.1, "C")]
    info = w._chord_info(3.5)                                    # compás 2 (2,1–4,1): suenan G y luego Am
    assert [(i.label, i.active, i.cell, i.late) for i in info.row.items] == [("C", False, 0, False), ("G", False, 0, True), ("Am", True, 2, False)]   # G entra 100 ms tarde
    assert [(i.label, i.active) for i in w._chord_info(1.0).row.items] == [("C", True)]

    def image(cfg, i):
        img = QImage(1280, 720, QImage.Format_ARGB32); img.fill(0)
        p = QPainter(img); box = paint_chord_overlay(p, QRectF(0, 0, 1280, 720), cfg, i); p.end()
        return img, box
    off, on = OverlayConfig(chord_flash=False), OverlayConfig(chord_bar=True, chord_flash=False)
    assert off.chord_bar is False                                # por defecto, sin fila
    assert image(on, info)[0] != image(off, info)[0]
    assert image(on, info)[1] == image(off, info)[1]             # la fila no mueve el grupo


def test_bar_chords_option_is_in_the_overlay_settings_and_is_saved(tmp_path):
    from PySide6.QtCore import QSettings
    from strumming.adapters.gui.overlay import OverlayConfig, OverlayDialog, VideoView
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    d = OverlayDialog(VideoView(OverlayConfig()))
    assert "chord_bar" in d.chk
    c = OverlayConfig(chord_bar=True); c.save(QSettings())
    assert OverlayConfig.load(QSettings()).chord_bar is True


def test_segment_table_columns_trade_width_with_their_neighbour_and_always_fit(tmp_path):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    w = _window_with_chords(tmp_path); w.resize(1500, 900)
    QApplication.processEvents()
    t = w.segs_list; h = t.header()
    widths = lambda: [h.sectionSize(i) for i in range(6)]
    total = sum(widths())
    assert abs(total - t.viewport().width()) <= 1                    # al abrir, las columnas llenan la tabla

    def drag(col, dx):
        x = h.sectionViewportPosition(col) + h.sectionSize(col) - 1
        QTest.mousePress(h.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(x, 5))
        QTest.mouseMove(h.viewport(), QPoint(x + dx, 5))
        QTest.mouseRelease(h.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(x + dx, 5))
        QApplication.processEvents()
    for col, dx in ((3, 20), (2, -15), (4, 25), (1, 10), (3, -30), (4, 400)):      # incluido un arrastre exagerado
        before = widths(); drag(col, dx)
        assert sum(widths()) == total, (col, dx, before, widths())                  # el total no cambia: nada se sale de la tabla
        assert min(widths()[1:]) >= h.minimumSectionSize()
    before = widths(); drag(2, 20)                                                  # el borde de «Acorde» también se mueve
    assert widths()[2] == before[2] + 20 and widths()[3] == before[3] - 20
    assert widths()[0] == before[0]                                                 # el marcador ▶ tiene ancho fijo


def test_magnet_snaps_to_beats_follows_grid_and_resnap_button_is_gone(tmp_path):
    w = make_window(tmp_path)
    assert not hasattr(w, "btn_resnap") and not hasattr(w.timeline, "resnap_chord")
    w.set_workmode("marcar")
    assert w.timeline.snap(2.2) == 2.0 and w.timeline.snap(2.3) == 2.5          # pulsos cada 0,5 s (no las subdivisiones de 0,25)
    w.chk_snap.setChecked(False)
    w.analysis.chords = [Chord(2.0, "C"), Chord(4.018, "G"), Chord(6.2, "D")]   # 4,018 es una deriva de 18 ms; 6,2 es un cambio libre
    w.timeline.set_chords(w.analysis.chords); w._save()
    w.chk_snap.setChecked(True)                                                 # activar el imán pega los cercanos al pulso
    assert [round(c.time, 3) for c in w.analysis.chords] == [2.0, 4.0, 6.2]
    assert [round(c.time, 3) for c in store.load(w.video).chords] == [2.0, 4.0, 6.2]
    w.undo()
    assert [round(c.time, 3) for c in w.analysis.chords] == [2.0, 4.018, 6.2]
    w.chk_snap.setChecked(False)
    w.analysis.chords[1].time = 4.03
    w.first.setValue(0.0)                                                       # imán apagado: la cuadrícula cambia y no toca nada
    assert round(w.analysis.chords[1].time, 3) == 4.03


def test_insert_button_only_in_name_mode_and_start_is_one_menu_button(tmp_path):
    w = make_window(tmp_path)
    w.show()
    w.set_workmode("marcar")
    assert not w.btn_insert.isVisibleTo(w) and w.btn_mark.isVisibleTo(w)
    w.set_workmode("nombrar")
    assert w.btn_insert.isVisibleTo(w)
    w.set_workmode("marcar")
    assert len(w._start_trio_mark) == 1 and w.btn_start.menu() is not None
    assert [a.text() for a in w.btn_start.menu().actions()] == [
        "Aquí, en la posición actual del vídeo  (I)", "Al principio del vídeo (0 s)", "En el primer rasgueo detectado"]
    w.btn_start.menu().actions()[1].trigger()
    assert w.analysis.start == 0.0


def test_nudge_buttons_follow_their_column_while_resizing(tmp_path):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    w = _window_with_chords(tmp_path); w.resize(1500, 900); w.show()
    w.set_workmode("nombrar"); QApplication.processEvents()
    t = w.segs_list; h = t.header()
    it = t.item(1); box = t.itemWidget(it, 5)
    assert box is not None
    x = h.sectionViewportPosition(4) + h.sectionSize(4) - 1                  # borde entre «Tiempo» y «Mover»
    QTest.mousePress(h.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(x, 5))
    QTest.mouseMove(h.viewport(), QPoint(x - 15, 5))                         # sin soltar y sin procesar eventos pendientes
    cell = t.visualRect(t.indexFromItem(it, 5))
    assert abs(box.geometry().center().x() - cell.center().x()) <= 1
    QTest.mouseRelease(h.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(x - 15, 5))


def test_closing_the_window_stops_running_analysis_instead_of_aborting(tmp_path, monkeypatch):
    import time
    from strumming.application.analyze_song import AnalyzeSong
    from strumming.adapters.gui.workers import AnalyzeWorker
    w = make_window(tmp_path)
    started = []

    def slow_analyze(self, video, roi=None, use_video=True, progress=None, quality=None):
        started.append(1)
        for _ in range(1000):
            progress("x", 0.1); time.sleep(0.01)                  # 10 s si nadie lo detiene
    monkeypatch.setattr(AnalyzeSong, "run", slow_analyze)
    wk = AnalyzeWorker(w.video, bootstrap.services()); w._worker = wk; wk.start()
    t0 = time.monotonic()
    while not started and time.monotonic() - t0 < 3:
        QApplication.processEvents()
    w.close()
    assert wk.isFinished() and time.monotonic() - t0 < 5          # se canceló y se esperó: no queda ningún hilo vivo
