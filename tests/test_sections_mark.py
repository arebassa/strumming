"""«Marcar bucle»: dos clics crean una sección con nombre automático que se repite; la papelera, el menú de la franja y lo que descarta
un inicio a medias (PRD 0017). Sin pantalla, como las pruebas de las secciones."""
import json

from PySide6.QtCore import QPoint

from strumming import bootstrap
from strumming.adapters.gui.sections import NEEDS_GRID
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


def test_without_a_grid_marking_does_nothing_and_says_why(win):
    w = win
    w.analysis.grid = None
    w.timeline.grid = None
    w.timeline.refresh(); w._update_pattern()
    assert w.sections.can_mark() == (False, NEEDS_GRID)
    mark_at(w, 5.0)
    assert w.timeline.pending is None and "cuadrícula" in w.status.text() and secs(w) == []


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
    w.timeline.sectionClicked.emit(-1)                                          # un hueco: se quita la elección, el bucle sigue
    assert w.sections.chosen is None and w.timeline.sec_sel == -1 and w.timeline.loop is not None
    w.set_workmode("ver"); w._clear_loop()
    w.timeline.sectionClicked.emit(0)                                           # fuera de la Práctica un clic solo elige y va al inicio
    assert w.sections.chosen.name == "A" and w.timeline.loop is None and w.jumps[-1] == round(e[1], 2)
    w.timeline.sectionActivated.emit(1)                                         # el doble clic sí la repite
    assert w.sections.chosen.name == "B" and w.timeline.loop is not None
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
    assert not w.bucle_panel.btn_mark.isEnabled() and "analízalo" in w.bucle_panel.btn_mark.toolTip()     # el vídeo nuevo aún no tiene análisis
