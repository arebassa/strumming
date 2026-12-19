"""«Marcar bucle»: dos clics crean una sección con nombre automático que se repite; la papelera, el menú de la franja y lo que descarta
un inicio a medias (PRD 0017). Sin pantalla, como las pruebas de las secciones."""
import json

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication

from strumming import bootstrap
from strumming.adapters.gui.main import MainWindow
from strumming.adapters.gui.sections import NO_VIDEO, NO_VIDEO_STRIP_HINT
from strumming.domain.models import Section
from tests.test_sections_ui import bars, loop, secs, win  # noqa: F401  (`win` es un fixture)


def mark_at(w, t):
    """El usuario pulsa «Marcar bucle» con la línea de reproducción en `t` (sin vídeo real, la posición se fija a mano)."""
    w.orig_pos = lambda: t
    w.sections.mark()


def test_two_marks_save_a_section_called_bucle_1_that_repeats_and_is_chosen(win):
    w = win
    e, n = bars(w)
    w._reset_history()
    mark_at(w, e[3] + 0.2)                                                      # justo después del inicio del compás 3
    assert w.timeline.pending == e[3] and secs(w) == [] and "empieza en el compás 3" in w.status.text()
    assert w.timeline.loop is None                                              # marcar el inicio no repite nada
    mark_at(w, e[5] - 0.1)                                                      # casi al final del compás 4
    assert secs(w) == [("Bucle 1", 3, 4)] and w.timeline.pending is None
    a, b = w.timeline.loop
    assert abs(a - e[3]) < 1e-6 and abs(b - e[5]) < 1e-6                        # se repite…
    assert w.jumps[-1] == round(e[3], 2)                                        # …y vuelve a su inicio
    assert w.sections.chosen is w.analysis.sections[0] and w.timeline.sec_sel == 0
    saved = json.loads(bootstrap.services().repository.location(w.video).read_text())
    assert saved["sections"] == [{"name": "Bucle 1", "first": 3, "last": 4}]    # se guarda en el JSON, como cualquier sección
    assert "«Bucle 1»" in w.status.text() and "Clic derecho" in w.status.text()
    assert w.sections_panel.sections_table.topLevelItem(0).text(0) == "Bucle 1"
    w.undo(); assert secs(w) == []                                              # ⌘Z la quita


def test_each_new_loop_takes_the_first_free_number(win):
    w = win
    e, n = bars(w)
    mark_at(w, e[1]); mark_at(w, e[3])                                          # Bucle 1: compases 1–2
    mark_at(w, e[4]); mark_at(w, e[5])                                          # Bucle 2: compás 4
    assert secs(w) == [("Bucle 1", 1, 2), ("Bucle 2", 4, 4)]
    w.sections.delete(0)
    mark_at(w, e[6]); mark_at(w, e[7])
    assert secs(w) == [("Bucle 2", 4, 4), ("Bucle 1", 6, 6)]                    # el número que dejó libre el borrado vuelve a usarse


def test_marks_in_reverse_order_are_swapped_and_two_clicks_in_one_place_make_that_bar(win):
    w = win
    e, n = bars(w)
    mark_at(w, e[5] - 0.1); mark_at(w, e[3] + 0.2)                              # primero el final y luego el inicio
    assert secs(w) == [("Bucle 1", 3, 4)]
    mark_at(w, e[6] + 0.1); mark_at(w, e[6] + 0.3)                              # dos clics en el compás 6
    assert secs(w)[-1] == ("Bucle 2", 6, 6)


def test_a_loop_that_crosses_a_section_is_not_saved_and_the_status_names_it(win):
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section("Verso", 3, 4)]
    w.sections.refresh()
    mark_at(w, e[4] + 0.1); mark_at(w, e[6] - 0.1)                              # compases 4–5: choca con «Verso»
    assert secs(w) == [("Verso", 3, 4)] and "No se creó" in w.status.text() and "«Verso»" in w.status.text()
    assert w.timeline.pending is None and w.timeline.loop is None and w.sections.chosen is None
    mark_at(w, e[5] + 0.1)                                                      # no se queda a medias: el siguiente clic vuelve a marcar un inicio
    assert w.timeline.pending == e[5]


def test_the_first_mark_lets_go_of_what_was_repeating_but_keeps_the_sections(win):
    w = win
    e, n = bars(w)
    mark_at(w, e[1]); mark_at(w, e[3])                                          # «Bucle 1» repitiéndose y elegida
    assert w.timeline.loop and w.sections.chosen is not None
    mark_at(w, e[5])                                                            # el primer clic de otro bucle
    assert w.timeline.loop is None and w.sections.chosen is None and w.timeline.sec_sel == -1
    assert secs(w) == [("Bucle 1", 1, 2)] and w.timeline.pending == e[5]


def test_other_ways_of_changing_the_loop_discard_a_half_marked_one(win):
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section("Verso", 1, 2)]
    w.sections.refresh()

    def begin():
        mark_at(w, e[4])
        assert w.timeline.pending == e[4]

    begin(); w._clear_loop()                                                    # «Quitar el bucle» (L)
    assert w.timeline.pending is None
    begin(); loop(w, e[5], e[6])                                                # Mayús+arrastrar
    assert w.timeline.pending is None
    begin(); w.sections.choose(0)                                               # elegir una sección
    assert w.timeline.pending is None
    w.set_workmode("practica"); begin(); w.set_workmode("ver")                  # salir de la Práctica
    assert w.timeline.pending is None
    mark_at(w, e[6])                                                            # y el siguiente clic empieza otro, no termina el descartado
    assert w.timeline.pending == e[6] and secs(w) == [("Verso", 1, 2)]


def no_grid(w):
    """El vídeo sigue abierto, pero sin cuadrícula: no hay compases a los que redondear."""
    w.analysis.grid = None
    w.timeline.grid = None
    w.timeline.refresh(); w._update_pattern()
    assert not w.sections.has_grid()


def spans(w):
    """Las secciones en segundos: (nombre, inicio, final)."""
    return [(s.name, s.start, s.end) for s in w.sections.sections if s.timed]


def unanalysed(w, tmp_path, name="Otra.mp4"):
    """Abre un vídeo que aún no se analizó (con la duración que daría el reproductor) y devuelve su ruta."""
    other = tmp_path / name; other.write_bytes(b"x")
    w._mode_after_open = None
    w.player.duration = lambda: 20000                                           # sin vídeo real el reproductor no sabe cuánto dura
    w.open_video(other)
    assert w.analysis is None
    return other


def test_without_a_grid_two_marks_save_a_section_in_seconds_that_repeats_and_is_chosen(win):
    w = win
    no_grid(w)
    w._reset_history()
    assert w.sections.can_mark() == (True, "")
    mark_at(w, 2.2)
    assert w.timeline.pending == 2.2 and "empieza en 0:02.2" in w.status.text()   # el inicio queda donde se marcó, sin redondear
    w.sections.refresh()
    assert w.timeline.pending == 2.2                                            # y sobrevive a ponerse al día la franja
    tip = w.bucle_panel.btn_mark.toolTip()
    assert "final" in tip and "guardarlo" in tip
    assert w.timeline.loop is None and spans(w) == []
    mark_at(w, 5.0)
    assert spans(w) == [("Bucle 1", 2.2, 5.0)] and w.timeline.pending is None  # se guarda entre los dos instantes…
    assert w.timeline.loop == (2.2, 5.0) and w.jumps[-1] == 2.2                 # …se repite desde el primero…
    assert w.sections.chosen is w.analysis.sections[0] and w.timeline.sec_sel == 0       # …y queda elegido
    assert w.timeline.sections == [(2.2, 5.0, "Bucle 1", 0)]                    # y sale en la franja como cualquier bloque
    saved = json.loads(bootstrap.services().repository.location(w.video).read_text())
    assert saved["sections"] == [{"name": "Bucle 1", "first": 0, "last": 0, "start": 2.2, "end": 5.0}]     # con sus segundos, en el JSON
    assert "«Bucle 1»" in w.status.text() and "0:02.2–0:05.0" in w.status.text() and "Clic derecho" in w.status.text()
    t = w.sections_panel.sections_table
    assert (t.topLevelItem(0).text(0), t.topLevelItem(0).text(1)) == ("Bucle 1", "0:02.2–0:05.0")
    assert t.headerItem().text(1) == "Tramo"                                    # ya no son solo compases
    p = w.bucle_panel
    assert p.btn_delete.isEnabled() and "Borrar «Bucle 1»" in p.btn_delete.toolTip()
    w.undo(); assert spans(w) == [] and w.timeline.sections == []               # ⌘Z la quita
    assert t.headerItem().text(1) == "Compases"


def test_marks_in_seconds_work_in_any_order_and_two_marks_in_the_same_instant_make_no_loop(win):
    w = win
    no_grid(w)
    mark_at(w, 5.0); mark_at(w, 2.2)
    assert spans(w) == [("Bucle 1", 2.2, 5.0)]
    mark_at(w, 8.0)                                                             # el primer clic suelta el bucle de antes (y su elección)
    assert w.timeline.loop is None and w.sections.chosen is None and w.timeline.pending == 8.0
    mark_at(w, 8.05)                                                            # a menos de 0,15 s: como un Mayús+arrastrar demasiado corto
    assert spans(w) == [("Bucle 1", 2.2, 5.0)] and w.timeline.pending is None and "No se creó" in w.status.text()
    mark_at(w, 6.0); mark_at(w, 7.5)
    assert spans(w)[-1] == ("Bucle 2", 6.0, 7.5)                                # el primer número libre, como con compases


def test_a_loop_in_seconds_that_crosses_another_is_not_saved_and_the_status_names_it(win):
    w = win
    no_grid(w)
    mark_at(w, 2.0); mark_at(w, 5.0)
    mark_at(w, 4.0); mark_at(w, 7.0)                                            # 4–7 s choca con «Bucle 1» (2–5 s)
    assert spans(w) == [("Bucle 1", 2.0, 5.0)] and "No se creó" in w.status.text() and "«Bucle 1»" in w.status.text()
    assert w.timeline.pending is None and w.timeline.loop is None
    mark_at(w, 5.0); mark_at(w, 7.0)                                            # justo a continuación: solo se tocan en un borde
    assert spans(w) == [("Bucle 1", 2.0, 5.0), ("Bucle 2", 5.0, 7.0)]


def test_a_video_without_analysis_gets_its_json_with_the_first_loop_and_keeps_it_when_reopened(win, tmp_path):
    w = win
    other = unanalysed(w, tmp_path)
    assert w.bucle_panel.btn_mark.isEnabled() and "donde está la línea de reproducción" in w.bucle_panel.btn_mark.toolTip()
    repo = bootstrap.services().repository
    assert not repo.location(other).exists()                                    # nada guardado hasta que haya un bucle
    mark_at(w, 1.0)
    assert w.analysis is None and not repo.location(other).exists()             # marcar el inicio no crea nada
    mark_at(w, 3.5)
    assert w.analysis is not None and not w.analysis.analyzed and w.analysis.duration == 20.0
    saved = json.loads(repo.location(other).read_text())                        # y ahora sí: el JSON junto al vídeo, solo con el bucle
    assert saved["sections"] == [{"name": "Bucle 1", "first": 0, "last": 0, "start": 1.0, "end": 3.5}]
    assert saved["strums"] == [] and saved["grid"] is None and saved["duration"] == 20.0
    assert w.timeline.sections == [(1.0, 3.5, "Bucle 1", 0)] and w.timeline.loop == (1.0, 3.5)
    w.undo()                                                                    # el primero también se deshace
    assert spans(w) == [] and json.loads(repo.location(other).read_text())["sections"] == []
    w.redo(); assert spans(w) == [("Bucle 1", 1.0, 3.5)]
    other2 = tmp_path / "Tercera.mp4"; other2.write_bytes(b"x")
    w.open_video(other2)                                                        # otro vídeo, y luego otra vez el de los bucles
    assert w.analysis is None and w.timeline.sections == []
    w.open_video(other)
    assert w.analysis is not None and not w.analysis.analyzed and w.analysis.grid is None      # no se le inventa una cuadrícula
    assert w.timeline.sections == [(1.0, 3.5, "Bucle 1", 0)]                    # y el bucle sigue ahí
    w.status.setText(w.LOADING); w._on_duration(20000)
    assert w.status.text() == w.OPENED                                          # aún falta analizarlo: el aviso de siempre
    assert w.timeline.duration == 20.0 and w.duration == 20.0
    w.player.duration = lambda: 25000; w._on_duration(25000)                    # sin analizar, lo que dura lo dice el reproductor (no el archivo)
    assert w.duration == 25.0 and w.timeline.duration == 25.0


def test_too_short_or_unloaded_marks_do_not_create_the_json(win, tmp_path):
    w = win
    other = unanalysed(w, tmp_path)
    repo = bootstrap.services().repository
    mark_at(w, 2.0); mark_at(w, 2.05)                                           # demasiado corto
    assert w.analysis is None and not repo.location(other).exists()
    w.player.duration = lambda: 0                                               # el vídeo aún no ha dicho cuánto dura
    mark_at(w, 2.0); mark_at(w, 5.0)
    assert w.analysis is None and not repo.location(other).exists() and "aún no se ha cargado" in w.status.text()
    loop(w, 2.0, 5.0)
    w.names.append("Riff"); w.sections_panel.btn_save_section.click()           # tampoco con el botón de guardar el bucle
    assert w.analysis is None and not repo.location(other).exists() and w.names == ["Riff"]


def test_analysing_a_video_that_only_had_loops_keeps_them(win, tmp_path):
    w = win
    other = unanalysed(w, tmp_path)
    mark_at(w, 1.0); mark_at(w, 3.5)
    from strumming.domain.models import Analysis, Grid, Strum
    new = Analysis(str(other), 20.0, 30.0, [Strum(1.0 + 0.25 * i) for i in range(40)], grid=Grid(120.0, 4, 1.0, 2))
    out = bootstrap.services().songs.integrate(new, other, w.analysis, keep_manual=False)
    w.set_analysis(out, keep_history=True)
    assert out.analyzed and [(s.name, s.start, s.end) for s in out.sections] == [("Bucle 1", 1.0, 3.5)]
    assert w.timeline.sections[0][:3] == (1.0, 3.5, "Bucle 1")                  # sigue en la franja, ahora con cuadrícula
    e, n = bars(w)
    mark_at(w, e[1]); mark_at(w, e[3])                                          # compases 1–2 empiezan en 1,0 s: se cruzan con el bucle en segundos
    assert [s.name for s in w.sections.sections] == ["Bucle 1"] and "No se creó" in w.status.text() and "«Bucle 1»" in w.status.text()
    mark_at(w, e[6]); mark_at(w, e[7])                                          # más allá: sí, y la lista las mezcla por instante
    assert [s.name for s in w.sections.sections] == ["Bucle 1", "Bucle 2"]
    assert [s.timed for s in w.sections.sections] == [True, False]


def test_sections_in_seconds_and_in_bars_share_the_strip_and_the_list_in_time_order(win):
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section("Verso", 5, 6), Section.in_seconds("Riff", e[2], e[3]), Section.in_seconds("Final", e[8], e[9])]
    w.sections.refresh()
    assert [s.name for s in w.sections.sections] == ["Riff", "Verso", "Final"]                           # por instante, no por compases
    assert [b[2] for b in w.timeline.sections] == ["Riff", "Verso", "Final"]
    t = w.sections_panel.sections_table
    assert [t.topLevelItem(i).text(0) for i in range(3)] == ["Riff", "Verso", "Final"]
    w.set_workmode("practica")
    w.timeline.sectionClicked.emit(2)                                           # el bloque de la franja es el mismo que la fila de la lista
    assert w.sections.chosen.name == "Final" and w.timeline.loop == (e[8], e[9])
    w.orig_pos = lambda: e[2] + 0.5                                             # dentro de «Riff»
    assert w.sections.name_at(e[2] + 0.5) == "Riff" and w.sections.section_at(e[5] + 0.5).name == "Verso"
    w.sections.highlight(e[2] + 0.5, force=True)
    assert w.timeline.cur_section == 0
    w.sections.step(1)
    assert w.sections.chosen.name == "Verso"                                    # «siguiente» salta de una en segundos a una en compases


def test_the_menu_of_a_section_in_seconds_has_no_bars_to_adjust_and_renaming_and_deleting_work(win):
    w = win
    no_grid(w)
    mark_at(w, 2.0); mark_at(w, 5.0)
    assert [a.text() for a in w.sections.build_menu(0).actions()] == ["Renombrar…", "Borrar"]
    w.sections.adjust(0)                                                        # desde la lista sí se puede pedir: lo explica y no hace nada
    assert "va en segundos" in w.status.text() and spans(w) == [("Bucle 1", 2.0, 5.0)]
    w.names.append("Riff"); w.sections.rename(0)
    assert spans(w) == [("Riff", 2.0, 5.0)] and w.timeline.sections[0][2] == "Riff"
    saved = json.loads(bootstrap.services().repository.location(w.video).read_text())["sections"]
    assert saved == [{"name": "Riff", "first": 0, "last": 0, "start": 2.0, "end": 5.0}]
    w.sections.delete_chosen()
    assert spans(w) == [] and w.timeline.loop is None
    w.undo(); assert spans(w) == [("Riff", 2.0, 5.0)]


def test_save_loop_button_saves_a_shift_drag_loop_in_seconds_when_there_are_no_bars(win):
    w = win
    no_grid(w)
    p = w.sections_panel
    loop(w, 2.0, 5.0)
    assert p.btn_save_section.isEnabled() and "0:02.0 a 0:05.0" in p.hint.text() and "en segundos" in p.hint.text()
    w.names.append("Riff")
    p.btn_save_section.click()
    assert spans(w) == [("Riff", 2.0, 5.0)] and w.timeline.loop is None
    loop(w, 4.0, 6.0)                                                           # choca con «Riff»
    assert "Se cruza con «Riff»" in p.hint.text()
    w.names.append("Otro"); p.btn_save_section.click()
    assert spans(w) == [("Riff", 2.0, 5.0)] and w.warnings and "«Riff»" in w.warnings[-1]


def test_the_save_loop_button_works_for_a_video_without_analysis_too(win, tmp_path):
    w = win
    other = unanalysed(w, tmp_path)
    p = w.sections_panel
    assert not p.btn_save_section.isEnabled() and "Marca un bucle" in p.hint.text()
    loop(w, 2.0, 5.0)
    assert p.btn_save_section.isEnabled()
    w.names.append("Riff"); p.btn_save_section.click()
    assert w.analysis is not None and spans(w) == [("Riff", 2.0, 5.0)]
    assert bootstrap.services().repository.location(other).exists()


def test_letra_and_export_treat_sections_in_seconds_sensibly(win):
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section("Verso", 3, 4), Section.in_seconds("Riff", 1.0, 3.0), Section.in_seconds("Riff", 6.0, 8.0)]
    w.sections.refresh()
    assert w.lyrics.sheet.ordered_sections(w.analysis) == [Section("Verso", 3, 4)]       # la letra va por compases: solo las que los tienen
    choices = w.exporter._section_choices()
    by_label = {c[0]: c for c in choices}
    assert by_label["Riff · 0:01.0–0:03.0"][1:3] == (1.0, 3.0)                  # se exporta entre sus dos instantes
    assert by_label["Riff · 0:06.0–0:08.0"][3] == "Riff 6-8 s"                  # y con el nombre repetido, el archivo lleva los segundos
    assert by_label["Verso · compases 3–4"][1] == e[3]


def test_a_loop_in_seconds_survives_a_grid_change(win):
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section.in_seconds("Riff", 1.0, 3.0), Section("Final", n - 1, n)]
    w.sections.refresh()
    w.sections.fit_to_grid()
    assert [s.name for s in w.analysis.sections] == ["Riff", "Final"]


def test_the_trash_deletes_the_chosen_section_stops_its_loop_and_can_be_undone(win):
    w = win
    e, n = bars(w)
    w._reset_history()
    mark_at(w, e[1]); mark_at(w, e[3])
    w.sections.delete_chosen()
    assert secs(w) == [] and w.timeline.loop is None and w.sections.chosen is None and w.timeline.sec_sel == -1
    w.undo(); assert secs(w) == [("Bucle 1", 1, 2)]
    w.sections.delete_chosen()                                                  # tras deshacer no hay nada elegido: no pasa nada
    assert secs(w) == [("Bucle 1", 1, 2)]


def test_the_trash_with_a_half_marked_loop_only_discards_the_start(win):
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section("Verso", 1, 2)]
    w.sections.refresh()
    mark_at(w, e[4])
    w.sections.delete_chosen()
    assert w.timeline.pending is None and secs(w) == [("Verso", 1, 2)] and "descartado" in w.status.text()


def test_deleting_a_section_that_is_not_repeating_leaves_the_loop_alone(win):
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section("Verso", 1, 2), Section("Coro", 4, 5)]
    w.sections.refresh()
    w.sections.practice(1)                                                      # «Coro» se repite
    w.sections.delete(0)
    assert secs(w) == [("Coro", 4, 5)] and w.timeline.loop is not None


def test_the_strip_chooses_repeats_and_deselects(win):
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section("A", 1, 2), Section("B", 3, 4)]
    w.sections.refresh()
    w.set_workmode("practica")
    w.timeline.sectionClicked.emit(1)                                           # un clic en la franja, en la Práctica: elegida y repitiéndose
    assert w.sections.chosen.name == "B" and w.timeline.sec_sel == 1
    a, b = w.timeline.loop
    assert abs(a - e[3]) < 1e-6 and abs(b - e[5]) < 1e-6
    w.timeline.sectionClicked.emit(-1)                                          # un hueco, en la Práctica: se quita la elección y con ella el bucle (lo elegido es lo que se repite)
    assert w.sections.chosen is None and w.timeline.sec_sel == -1 and w.timeline.loop is None
    w.set_workmode("ver")
    w.timeline.sectionClicked.emit(0)                                           # fuera de la Práctica un clic solo elige y va al inicio
    assert w.sections.chosen.name == "A" and w.timeline.loop is None and w.jumps[-1] == round(e[1], 2)
    w.timeline.sectionActivated.emit(1)                                         # el doble clic sí la repite
    assert w.sections.chosen.name == "B" and w.timeline.loop is not None
    w.timeline.sectionClicked.emit(-1)                                          # fuera de la Práctica un hueco solo quita la elección: el bucle sigue
    assert w.sections.chosen is None and w.timeline.loop is not None
    w.orig_pos = lambda: e[3] + 0.1                                             # recién empezada «B»
    w.sections.step(-1)                                                         # «anterior» también elige la sección a la que va
    assert w.sections.chosen.name == "A"


def test_right_click_on_a_block_chooses_it_and_offers_rename_adjust_and_delete(win):
    w = win
    w.analysis.sections = [Section("Verso", 1, 2), Section("Coro", 4, 5)]
    w.sections.refresh()
    shown = []
    w.sections._exec_menu = lambda m, pos: shown.append([x.text() for x in m.actions()])      # sin abrir un menú de verdad
    w.timeline.sectionMenuRequested.emit(1, QPoint(0, 0))
    assert shown == [["Renombrar…", "Ajustar compases…", "Borrar"]]
    assert w.sections.chosen.name == "Coro" and w.timeline.sec_sel == 1 and w.jumps == []   # el clic derecho elige, pero no mueve la reproducción
    m = w.sections.build_menu(1)
    w.names.append("Estribillo"); m.actions()[0].trigger()
    assert secs(w)[1][0] == "Estribillo"
    m.actions()[2].trigger()
    assert secs(w) == [("Verso", 1, 2)]
    assert w.sections.build_menu(9) is None                                     # un índice que no existe: sin menú


def test_adjusting_the_repeating_section_moves_the_loop_with_it(win):
    w = win
    e, n = bars(w)
    mark_at(w, e[1]); mark_at(w, e[3])                                          # «Bucle 1», compases 1–2, repitiéndose
    w.analysis.sections.append(Section("Otro", 6, 7))
    w.sections.refresh()
    w.sections._ask_bars = lambda s, nb: (1, 3)
    w.sections.adjust(0)
    a, b = w.timeline.loop
    assert secs(w)[0] == ("Bucle 1", 1, 3) and abs(a - e[1]) < 1e-6 and abs(b - e[4]) < 1e-6      # el bucle sigue a la sección
    w.sections._ask_bars = lambda s, nb: (6, 8)
    w.sections.adjust(1)                                                        # ajustar otra no toca el bucle
    a, b = w.timeline.loop
    assert abs(a - e[1]) < 1e-6 and abs(b - e[4]) < 1e-6


def test_in_practice_the_strip_is_always_there_and_a_new_loop_restarts_the_ramp(win):
    w = win
    e, n = bars(w)
    assert w.timeline._top() == 0                                               # fuera de la Práctica, sin secciones no hay franja
    w.set_workmode("practica")
    assert w.timeline._top() > 0 and w.timeline.sections_always                 # en la Práctica sí, aunque esté vacía
    restarted = []
    w.practice.restart_ramp = lambda: restarted.append(1)
    mark_at(w, e[1])
    assert not restarted
    mark_at(w, e[3])
    assert restarted == [1]                                                     # un bucle nuevo: la subida vuelve a su primer escalón
    w.set_workmode("ver")
    assert not w.timeline.sections_always


def test_opening_another_video_discards_a_half_marked_loop(win, tmp_path):
    w = win
    e, n = bars(w)
    w.set_workmode("practica")
    mark_at(w, e[3])
    assert w.timeline.pending == e[3]
    w._mode_after_open = None                                                   # no es el primer vídeo de la sesión: abrir otro no cambia de modo (y no lo descarta por esa vía)
    other = tmp_path / "Otra.mp4"; other.write_bytes(b"x")
    w.open_video(other)
    assert w.workmode == "practica" and w.video == other
    assert w.timeline.pending is None and w.sections._mark is None
    assert w.bucle_panel.btn_mark.isEnabled() and "donde está la línea de reproducción" in w.bucle_panel.btn_mark.toolTip()     # el vídeo nuevo aún no tiene análisis: se puede marcar, en segundos


def test_the_trash_removes_a_free_loop_without_deleting_sections(win):
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section("Verso", 1, 2)]
    w.sections.refresh()
    w.set_workmode("practica")
    p = w.bucle_panel
    assert not p.btn_delete.isEnabled()
    loop(w, e[4] + 0.3, e[5] - 0.2)                                             # Mayús+arrastrar: un bucle libre, sin guardar
    assert p.btn_delete.isEnabled() and "Quitar el bucle" in p.btn_delete.toolTip()
    p.btn_delete.click()
    assert w.timeline.loop is None and secs(w) == [("Verso", 1, 2)] and not p.btn_delete.isEnabled()
    assert "quitado" in w.status.text()


def test_a_free_loop_replaces_the_chosen_section_as_the_selection(win):
    w = win
    e, n = bars(w)
    w.analysis.sections = [Section("Verso", 1, 2)]
    w.sections.refresh()
    w.set_workmode("practica")
    w.sections.choose(0)
    assert w.sections.chosen is not None and w.timeline.sec_sel == 0
    loop(w, e[4] + 0.3, e[5] - 0.2)
    assert w.sections.chosen is None and w.timeline.sec_sel == -1               # lo elegido es ahora el bucle libre
    assert "Quitar el bucle" in w.bucle_panel.btn_delete.toolTip()
    w.bucle_panel.btn_delete.click()                                            # y la papelera quita ese bucle, no borra «Verso»
    assert secs(w) == [("Verso", 1, 2)] and w.timeline.loop is None


def test_removing_the_loop_deselects_the_section_that_was_repeating_but_not_one_that_was_only_chosen(win):
    w = win
    w.analysis.sections = [Section("Verso", 1, 2), Section("Coro", 4, 5)]
    w.sections.refresh()
    w.set_workmode("practica")
    w.sections.practice(0)                                                      # «Verso» se repite y está elegida
    assert w.sections.chosen.name == "Verso" and w.timeline.loop is not None
    w._clear_loop()                                                             # la tecla L, el botón de repetición…
    assert w.sections.chosen is None and w.timeline.loop is None and w.timeline.sec_sel == -1
    w.set_workmode("ver")
    w.sections.choose(1)                                                        # «Coro»: elegida, pero no se repite
    w._clear_loop()
    assert w.sections.chosen.name == "Coro"                                     # no era lo que se repetía: sigue elegida


def test_a_click_on_the_empty_strip_removes_a_free_loop_in_practice(win):
    w = win
    e, n = bars(w)
    w.set_workmode("practica")
    loop(w, e[4] + 0.3, e[5] - 0.2)
    w.timeline.sectionClicked.emit(-1)                                          # la franja vacía de la Práctica: quita lo elegido, que es el bucle
    assert w.timeline.loop is None and not w.bucle_panel.btn_delete.isEnabled()


def test_a_loop_in_seconds_made_in_practice_restarts_the_ramp(win):
    w = win
    no_grid(w)
    w.set_workmode("practica")
    restarted = []
    w.practice.restart_ramp = lambda: restarted.append(1)
    mark_at(w, 2.2)
    assert not restarted
    mark_at(w, 5.0)
    assert restarted == [1]                                                     # como con compases: un bucle nuevo, la subida vuelve a su primer escalón


def test_a_video_with_only_saved_loops_works_in_every_mode(win, tmp_path):
    """Es el primer análisis que existe sin rasgueos ni cuadrícula: ningún modo ni panel puede dar por hecho que los hay."""
    w = win
    unanalysed(w, tmp_path)
    mark_at(w, 1.0); mark_at(w, 3.5)
    assert w.analysis is not None and not w.analysis.analyzed and w.analysis.grid is None
    for key in list(w.mode_buttons):
        w.set_workmode(key)
        w.timeline.grab(); w._update_pattern(); w._update_overlay()
        w.lyrics.refresh(); w.sections.refresh()
    assert w.workmode == list(w.mode_buttons)[-1]
    w.set_workmode("practica")
    w.timeline.sectionClicked.emit(0)                                           # elegir el bloque en la Práctica lo repite, también sin cuadrícula
    assert w.timeline.loop == (1.0, 3.5) and w.sections.chosen.name == "Bucle 1"
    combo = w.lyrics.panel.cmb_lyrics_section
    assert [combo.itemText(i) for i in range(combo.count())] == ["Toda la canción"]     # la letra va por compases: el bucle en segundos no es una sección suya
