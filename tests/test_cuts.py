"""Recorte: reglas puras de segmentos (dividir, eliminar, restaurar, unir, rangos conservados, deshacer) y nombre del vídeo recortado."""
from pathlib import Path

from strumming.domain.cuts import MIN_SEGMENT, CutList, container_of, output_problem, segment_path, trimmed_output, trimmed_path


def bounds(c):
    return [(s.start, s.end, s.removed) for s in c.segments]


def test_a_new_cut_list_is_one_kept_segment_and_nothing_pending():
    c = CutList(100)
    assert bounds(c) == [(0, 100, False)] and not c.pending and c.kept() == [(0, 100)] and not c.can_apply()


def test_split_makes_two_segments_with_the_same_state():
    c = CutList(100)
    assert c.split(30) and bounds(c) == [(0, 30, False), (30, 100, False)] and c.divisions() == [30]
    c.set_removed(0, True)
    assert c.split(10) and bounds(c) == [(0, 10, True), (10, 30, True), (30, 100, False)]     # el trozo nuevo hereda el estado


def test_splitting_twice_at_the_same_place_or_too_close_does_nothing_and_says_why():
    c = CutList(100)
    c.split(30)
    assert not c.split(30) and "Ya hay una división" in c.message and len(c.segments) == 2
    assert not c.split(30 + MIN_SEGMENT / 2) and "menos de 0,5 s" in c.message
    assert not c.split(0.2) and not c.split(99.9) and not c.split(0.0)                       # tampoco junto a los bordes
    assert c.split(30 + MIN_SEGMENT) and len(c.segments) == 3                                 # justo el mínimo sí
    assert len(c._undo) == 2                                                                   # lo rechazado no ensucia el historial


def test_remove_restore_and_you_cannot_remove_everything():
    c = CutList(100)
    c.split(20); c.split(80)
    assert c.set_removed(0, True) and c.pending and c.removed_count() == 1
    assert c.set_removed(2, True)
    assert not c.set_removed(1, True) and "todo el vídeo" in c.message                       # el último que queda no se elimina
    assert not c.set_removed(0, True)                                                         # ya estaba eliminado
    assert c.set_removed(0, False) and c.removed_count() == 1


def test_kept_ranges_merge_neighbours_and_skip_removed_ones():
    c = CutList(100)
    c.split(10); c.split(20); c.split(60); c.split(70)
    c.set_removed(0, True)               # 0-10 fuera (el inicio)
    c.set_removed(2, True)               # 20-60 fuera (el medio)
    c.set_removed(4, True)               # 70-100 fuera (el final)
    assert c.kept() == [(10, 20), (60, 70)] and c.kept_duration() == 20
    c2 = CutList(100); c2.split(40); c2.split(50)
    c2.set_removed(1, True)
    assert c2.kept() == [(0, 40), (50, 100)]
    c3 = CutList(100); c3.split(40)      # dividir sin eliminar: un único rango, nada que aplicar
    assert c3.kept() == [(0, 100)] and not c3.can_apply()


def test_can_apply_needs_something_removed_and_something_kept():
    c = CutList(100)
    c.split(50)
    assert not c.can_apply()
    c.set_removed(1, True)
    assert c.can_apply()


def test_join_two_segments_with_the_same_state():
    c = CutList(100)
    c.split(30); c.split(60)
    assert c.can_join(0) is None and c.join(0) and bounds(c) == [(0, 60, False), (60, 100, False)]
    c.set_removed(1, True)
    assert "uno está eliminado" in c.can_join(0) and not c.join(0) and len(c.segments) == 2   # estados distintos: no se une
    c.split(80)
    assert c.join(1) and bounds(c) == [(0, 60, False), (60, 100, True)]                       # dos eliminados: se unen
    assert c.can_join(5) and not c.join(5)


def test_join_works_even_after_other_actions_which_is_why_undo_is_not_enough():
    c = CutList(100)
    c.split(30)                         # la división que se quiere quitar luego
    c.split(60); c.set_removed(2, True) # …después de hacer otras cosas
    assert c.join(0)
    assert bounds(c) == [(0, 60, False), (60, 100, True)]


def test_undo_and_redo_the_cuts_in_order_with_labels():
    c = CutList(100)
    assert c.undo() is None and c.undo_label is None
    c.split(30); c.set_removed(1, True); c.join(0) or None
    assert c.undo_label == "eliminar segmento"
    assert c.undo() == "eliminar segmento" and not c.pending
    assert c.redo_label == "eliminar segmento"
    assert c.undo() == "dividir" and bounds(c) == [(0, 100, False)]
    assert c.redo() == "dividir" and c.redo() == "eliminar segmento" and c.pending
    c.undo(); c.split(70)                                    # una acción nueva vacía «rehacer»
    assert c.redo_label is None


def test_reset_discards_all_cuts_and_can_be_undone():
    c = CutList(100)
    c.split(30); c.set_removed(0, True)
    c.reset()
    assert bounds(c) == [(0, 100, False)] and not c.pending
    assert c.undo() == "descartar recortes" and c.pending


def test_index_at_and_empty_video():
    c = CutList(100); c.split(30)
    assert c.index_at(0) == 0 and c.index_at(29.99) == 0 and c.index_at(30) == 1 and c.index_at(100) == 1
    e = CutList(0)
    assert e.segments == [] and not e.split(5) and "No hay vídeo" in e.message


def test_trimmed_path_is_next_to_the_original_numbered_and_keeps_the_container():
    taken = {Path("/v/Quan.MOV")}
    assert trimmed_path(Path("/v/Quan.MOV"), taken.__contains__) == Path("/v/Quan recortado.MOV")
    taken |= {Path("/v/Quan recortado.MOV"), Path("/v/Quan recortado 2.MOV")}
    assert trimmed_path(Path("/v/Quan.MOV"), taken.__contains__) == Path("/v/Quan recortado 3.MOV")
    assert trimmed_path(Path("/v/clip.mkv"), set().__contains__) == Path("/v/clip recortado.mp4")    # otros contenedores → mp4


def test_a_saved_segment_is_named_after_its_times_next_to_the_original_numbered_and_keeps_the_container():
    taken = {Path("/v/Quan.MOV")}
    assert segment_path(Path("/v/Quan.MOV"), 18.83, 65.3, taken.__contains__) == Path("/v/Quan - 0.18_8-1.05_3.MOV")
    taken |= {Path("/v/Quan - 0.18_8-1.05_3.MOV"), Path("/v/Quan - 0.18_8-1.05_3 2.MOV")}
    assert segment_path(Path("/v/Quan.MOV"), 18.83, 65.3, taken.__contains__) == Path("/v/Quan - 0.18_8-1.05_3 3.MOV")
    assert segment_path(Path("/v/Quan.MOV"), 0, 2.5, taken.__contains__) == Path("/v/Quan - 0.00_0-0.02_5.MOV")     # otro segmento: otro nombre
    assert segment_path(Path("/v/clip.mkv"), 0, 2.5, set().__contains__) == Path("/v/clip - 0.00_0-0.02_5.mp4")      # otros contenedores → mp4


def test_the_container_is_the_originals_when_it_is_mov_mp4_or_m4v_and_mp4_otherwise():
    assert container_of(Path("/v/Quan.MOV")) == ".MOV" and container_of(Path("/v/a.m4v")) == ".m4v"
    assert container_of(Path("/v/clip.mkv")) == ".mp4" and container_of(Path("/v/sin extension")) == ".mp4"


def test_a_chosen_name_gets_the_container_only_when_it_has_none_and_keeps_what_was_written():
    mov, mkv = Path("/v/Quan.MOV"), Path("/v/clip.mkv")
    assert trimmed_output(mov, Path("/x/Toma")) == Path("/x/Toma.MOV")                 # sin extensión: la del original
    assert trimmed_output(mkv, Path("/x/Toma")) == Path("/x/Toma.mp4")                 # un contenedor raro: mp4
    assert trimmed_output(mov, Path("/x/Toma.mp4")) == Path("/x/Toma.mp4")             # lo que se escribe y vale se respeta
    assert trimmed_output(mov, Path("/x/Toma.M4V")) == Path("/x/Toma.M4V")
    assert trimmed_output(mov, Path("/x/Toma 2.1")) == Path("/x/Toma 2.1.MOV")         # un punto en el nombre no es una extensión
    assert trimmed_output(mov, Path("/x/clip.avi")) == Path("/x/clip.avi.MOV")         # ni una que no sea de vídeo de aquí: no se pierde lo escrito
    assert trimmed_output(mov, Path("/x/Toma .")) == Path("/x/Toma.MOV")               # sin espacios ni puntos sobrantes antes de la extensión


def test_the_trimmed_video_cannot_take_the_original_nor_a_name_that_has_analysis():
    assert output_problem("Toma.mp4", False, False) is None                            # reemplazar otro vídeo cualquiera lo confirma el panel de guardar
    assert "original" in output_problem("Quan.MOV", True, False)
    msg = output_problem("Toma.mp4", False, True)
    assert "«Toma.mp4»" in msg and "análisis" in msg and "Elige otro nombre" in msg
    assert "original" in output_problem("Quan.MOV", True, True)                        # si coinciden, manda el original


def test_jump_from_tells_where_to_skip_to_while_previewing():
    c = CutList(100)
    c.split(20); c.split(40); c.split(60)
    c.set_removed(1, True); c.set_removed(2, True)               # 20-60 eliminado (dos segmentos seguidos)
    assert c.jump_from(10) is None and c.jump_from(70) is None
    assert c.jump_from(20) == 60 and c.jump_from(45) == 60       # salta hasta el siguiente conservado, no al final del segmento
    c.set_removed(3, True)                                       # y ahora hasta el final del vídeo
    assert c.jump_from(30) == 100 and c.first_kept_start() == 0
    d = CutList(100); d.split(30); d.set_removed(0, True)
    assert d.jump_from(5) == 30 and d.first_kept_start() == 30
