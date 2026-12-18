"""Reglas de las secciones (dominio puro) y su persistencia."""
import json

import pytest

from strumming.adapters import json_store
from strumming.domain.gridtime import GridTime
from strumming.domain.merge import merge_keep_manual
from strumming.domain.models import Analysis, Grid, Section, Strum
from strumming.domain import sections as S

# 8 compases de 2 s: el compás n empieza en (n-1)*2 y acaba en n*2
EDGES = {n: (n - 1) * 2.0 for n in range(1, 10)}


def test_round_loop_snaps_each_end_to_the_nearest_bar():
    assert S.round_loop((4.0, 8.0), EDGES) == (3, 4)                       # justo en barras
    assert S.round_loop((4.9, 7.2), EDGES) == (3, 4)                       # a ojo: el inicio cae en el compás 3 (4,0) y el final en el 4 (8,0)
    assert S.round_loop((5.1, 7.9), EDGES) == (4, 4)                       # más cerca de 6,0 que de 4,0 = compás 4
    assert S.round_loop((0.0, 16.0), EDGES) == (1, 8)


def test_a_section_is_at_least_one_bar_and_stays_in_range():
    assert S.round_loop((4.2, 4.4), EDGES) == (3, 3)                       # un bucle diminuto = un compás
    assert S.round_loop((-3.0, 99.0), EDGES) == (1, 8)                     # fuera del vídeo: se queda en los compases que hay
    assert S.round_loop((4.0, 8.0), {}) is None and S.round_loop((4.0, 8.0), {1: 0.0}) is None


def test_two_marks_become_the_bars_between_them_in_any_order():
    assert S.bars_between_marks(4.1, 7.8, EDGES) == (3, 4)
    assert S.bars_between_marks(7.8, 4.1, EDGES) == (3, 4)                 # el final marcado antes que el inicio: se intercambian
    assert S.bars_between_marks(4.3, 4.3, EDGES) == (3, 3)                 # dos clics en el mismo sitio: ese compás
    assert S.bars_between_marks(0.0, 99.0, EDGES) == (1, 8)                # fuera del vídeo: los compases que hay
    assert S.bars_between_marks(4.0, 4.0, {}) is None


def test_loop_names_use_the_first_free_number():
    assert S.next_loop_name([]) == "Bucle 1"
    secs = [Section("Bucle 1", 1, 2), Section("Verso", 3, 4), Section("Bucle 3", 5, 6)]
    assert S.next_loop_name(secs) == "Bucle 2"                             # el hueco que dejó un bucle borrado
    assert S.next_loop_name(secs + [Section("Bucle 2", 7, 7)]) == "Bucle 4"
    assert S.next_loop_name([Section("Riff", 1, 1)]) == "Bucle 1"          # uno renombrado deja libre su número


def test_overlap_names_the_clashing_section_and_ignores_adjacent_ones():
    a, b = Section("Verso", 5, 12), Section("Estribillo", 13, 20)
    assert S.overlapping([a, b], 10, 14) is a                               # el primero que choca
    assert S.overlapping([a, b], 21, 24) is None and S.overlapping([a, b], 1, 4) is None
    assert S.overlapping([a, b], 13, 20) is b and S.overlapping([a, b], 13, 20, ignore=b) is None   # al ajustar no choca consigo misma


def test_section_at_a_bar_with_gaps_and_repeated_names():
    secs = [Section("Intro", 1, 4), Section("Estribillo", 13, 20), Section("Estribillo", 29, 36)]
    assert S.section_at(secs, 3).name == "Intro" and S.section_at(secs, 8) is None
    assert S.section_at(secs, 30).first == 29 and S.section_at(secs, None) is None


def test_next_and_previous_follow_the_player_conventions():
    secs = [Section("A", 1, 4), Section("B", 5, 8), Section("C", 9, 12)]
    start = lambda s: (s.first - 1) * 2.0                                   # A=0, B=8, C=16
    assert S.next_start(secs, 0.0, start).name == "B" and S.next_start(secs, 9.0, start).name == "C"
    assert S.next_start(secs, 16.0, start) is None                          # la última: no hay siguiente
    assert S.previous_start(secs, 12.0, start).name == "B"                  # dentro de B, lejos de su inicio: al inicio de B
    assert S.previous_start(secs, 8.3, start).name == "A"                   # justo al empezar B: a la anterior
    assert S.previous_start(secs, 0.5, start) is None                       # al principio de la primera: nada


def test_fit_to_bars_clips_and_removes_with_a_report():
    secs = [Section("Intro", 1, 4), Section("Verso", 5, 12), Section("Final", 13, 20)]
    out, clipped, removed = S.fit_to_bars(secs, 10)
    assert [(s.name, s.first, s.last) for s in out] == [("Intro", 1, 4), ("Verso", 5, 10)]
    assert [s.name for s in clipped] == ["Verso"] and [s.name for s in removed] == ["Final"]
    assert S.fit_to_bars(secs, 99) == (secs, [], [])


def test_colors_group_by_first_word_and_suggestions_put_used_names_first():
    secs = [Section("Verso", 5, 12), Section("Estribillo", 13, 20), Section("Verso", 21, 28), Section("Estribillo final", 37, 44)]
    assert S.color_slots(secs) == [0, 1, 0, 1]
    assert S.suggested_names(secs)[:2] == ["Verso", "Estribillo"] and "Intro" in S.suggested_names(secs)
    assert S.describe(Section("A", 3, 3)) == "compás 3" and S.describe(Section("A", 3, 5)) == "compases 3–5"


def test_gridtime_gives_the_start_of_each_complete_bar():
    g = Grid(120.0, 4, 0.0, 2, anchored=True)                               # 2 s por compás
    strums = [Strum(0.5 * i) for i in range(40)]                            # 20 s
    gt = GridTime(strums, g, 20.0)
    e = gt.bar_edges()
    assert e[1] == pytest.approx(0.0, abs=0.3) and e[2] == pytest.approx(2.0, abs=0.3)
    assert gt.bar_count() >= 8 and all(e[n + 1] > e[n] for n in range(1, gt.bar_count()))
    assert GridTime().bar_edges() == {} and GridTime().bar_count() == 0


def test_sections_survive_save_load_and_old_files_open_empty(tmp_path, monkeypatch):
    monkeypatch.setenv("STRUMMING_BACKUP_DIR", str(tmp_path / "bk"))
    v = tmp_path / "v.mp4"; v.write_bytes(b"x")
    a = Analysis(str(v), 10.0, 30.0, sections=[Section("Verso", 5, 12), Section("Intro", 1, 4)])
    json_store.save(a, v)
    back = json_store.load(v)
    assert [(s.name, s.first, s.last) for s in back.sections] == [("Intro", 1, 4), ("Verso", 5, 12)]      # ordenadas
    d = json.loads(json_store.sidecar_path(v).read_text()); d.pop("sections")
    json_store.sidecar_path(v).write_text(json.dumps(d))
    assert json_store.load(v).sections == []                                 # fichero de una versión anterior


def test_reanalysing_keeps_the_sections():
    old = Analysis("v", 10.0, 30.0, sections=[Section("Verso", 5, 12)])
    new = merge_keep_manual(Analysis("v", 10.0, 30.0, strums=[Strum(1.0)]), old)
    assert new.sections == [Section("Verso", 5, 12)] and new.sections is not old.sections


# ---------- secciones en segundos: un bucle marcado donde no hay compases (PRD 0017) ----------

def test_a_section_in_seconds_keeps_its_exact_start_and_end():
    s = Section.in_seconds("Bucle 1", 3.7124, 7.9)
    assert s.timed and (s.start, s.end) == (3.712, 7.9)                       # al milisegundo
    assert not Section("Verso", 5, 12).timed
    assert S.describe(s) == "0:03.7–0:07.9"
    assert S.describe(Section.in_seconds("X", 59.96, 125.0)) == "1:00.0–2:05.0"   # la décima ya redondeada: nunca «0:60.0»


def test_a_section_in_seconds_survives_save_and_load_and_old_readers_still_find_bars(tmp_path, monkeypatch):
    monkeypatch.setenv("STRUMMING_BACKUP_DIR", str(tmp_path / "bk"))
    v = tmp_path / "v.mp4"; v.write_bytes(b"x")
    a = Analysis(str(v), 10.0, 0.0, sections=[Section.in_seconds("Bucle 1", 3.5, 6.25), Section("Verso", 5, 12)])
    json_store.save(a, v)
    back = json_store.load(v)
    loop = next(s for s in back.sections if s.timed)
    assert (loop.name, loop.start, loop.end) == ("Bucle 1", 3.5, 6.25)
    assert next(s for s in back.sections if not s.timed) == Section("Verso", 5, 12)
    raw = json.loads(json_store.sidecar_path(v).read_text())["sections"]
    assert {"name": "Bucle 1", "first": 0, "last": 0, "start": 3.5, "end": 6.25} in raw     # con first y last: una versión anterior no se rompe
    assert {"name": "Verso", "first": 5, "last": 12} in raw                                   # las de compases siguen igual que siempre


def test_sections_in_seconds_and_in_bars_are_told_apart_by_the_clock_not_the_bars():
    loop = Section.in_seconds("Bucle 1", 1.0, 3.0)
    verso = Section("Verso", 3, 4)
    start = lambda s: s.start if s.timed else (s.first - 1) * 2.0           # el compás 3 empieza en 4 s
    assert [s.name for s in S.in_order([verso, loop], start)] == ["Bucle 1", "Verso"]
    later, earlier = Section.in_seconds("B", 5.0, 6.0), Section.in_seconds("A", 1.0, 2.0)
    assert [s.name for s in S.ordered([later, earlier])] == ["A", "B"]         # las de segundos, juntas y por su inicio
    assert S.next_start([verso, loop], 0.0, start).name == "Bucle 1" and S.next_start([verso, loop], 1.0, start).name == "Verso"
    assert S.previous_start([verso, loop], 5.5, start).name == "Verso" and S.previous_start([verso, loop], 2.5, start).name == "Bucle 1"
    assert S.section_at([loop, verso], 3).name == "Verso" and S.section_at([loop], 0) is None      # el compás 0 no existe: una en segundos nunca es «un compás»
    assert S.section_at_time([loop, verso], 2.0) is loop and S.section_at_time([loop], 3.0) is None and S.section_at_time([verso], 4.5) is None


def test_overlap_in_seconds_ignores_touching_edges_and_names_the_first_clash():
    a, b = Section.in_seconds("A", 2.0, 5.0), Section.in_seconds("B", 8.0, 12.0)
    span = lambda s: (s.start, s.end)
    assert S.overlapping_span([a, b], 4.0, 9.0, span) is a                   # choca con las dos: la primera
    assert S.overlapping_span([a, b], 5.0, 8.0, span) is None                # justo entre las dos: solo se tocan
    assert S.overlapping_span([a, b], 2.0, 5.0, span, ignore=a) is None      # al ajustar no choca consigo misma
    assert S.overlapping_span([a, b], 0.0, 1.0, span) is None
    flat = Section("Plana", 1, 1)
    assert S.overlapping_span([flat], 0.0, 9.0, lambda s: (0.0, 0.0)) is None   # una sin sitio (sin compases a los que mirar) no estorba
    assert S.overlapping_span([flat], 1.0, 9.0, lambda s: (4.0, 4.0)) is None   # ni una sin ancho en medio del tramo: no hay nada que cruzar


def test_sections_in_seconds_do_not_depend_on_the_bars_and_do_not_clash_with_them():
    loop = Section.in_seconds("Bucle 1", 3.0, 4.0)
    assert S.overlapping([loop], 1, 20) is None                               # las de compases no las ven
    out, clipped, removed = S.fit_to_bars([loop, Section("Verso", 5, 12)], 3)
    assert out == [loop] and not clipped and [s.name for s in removed] == ["Verso"]     # al recortar la cuadrícula la de segundos se queda
    assert S.next_loop_name([loop, Section.in_seconds("Bucle 2", 5.0, 6.0)]) == "Bucle 3"
    assert S.color_slots([Section("Verso", 1, 2), loop, Section("Verso 2", 3, 4)]) == [0, 1, 0]      # en el orden dado


def test_an_analysis_without_strums_is_not_analysed_and_keeps_its_loops_through_a_reanalysis():
    loops = Analysis("v", 10.0, 0.0, sections=[Section.in_seconds("Bucle 1", 3.0, 4.0)])
    assert not loops.analyzed and Analysis("v", 10.0, 30.0, strums=[Strum(1.0)]).analyzed
    new = merge_keep_manual(Analysis("v", 10.0, 30.0, strums=[Strum(1.0)]), loops)
    assert new.analyzed and [(s.name, s.start, s.end) for s in new.sections] == [("Bucle 1", 3.0, 4.0)]
