"""Lógica pura de acordes y su guardado."""
import numpy as np

from strumming.domain import chords as ch
from strumming.adapters import json_store as store
from strumming.domain.merge import merge_keep_manual
from strumming.domain.models import Analysis, Chord, Grid, Strum


def mk(*times, names=None):
    names = names or [None] * len(times)
    return [Chord(t, n) for t, n in zip(times, names)]


def test_segments_before_first_mark_and_last_to_end():
    cs = mk(2.0, 5.0, 9.0)
    segs = ch.segments(cs, 12.0)
    assert [(s.start, s.end) for s in segs] == [(2.0, 5.0), (5.0, 9.0), (9.0, 12.0)]
    assert ch.segment_at(cs, 12.0, 1.0) is None            # antes de la primera marca: sin acorde
    assert ch.segment_at(cs, 12.0, 2.0).index == 0
    assert ch.segment_at(cs, 12.0, 11.9).index == 2
    assert ch.segment_at(cs, 12.0, 4.99).label == "Acorde 1"
    assert ch.next_segment(cs, 12.0, 1.0).index == 0
    assert ch.next_segment(cs, 12.0, 6.0).index == 2 and ch.next_segment(cs, 12.0, 10.0) is None


def test_snap_to_nearest_grid_position():
    kt = np.array([0.0, 0.5, 1.0, 1.5])
    assert ch.snap_time(0.62, 0, kt) == 0.5 and ch.snap_time(0.80, 0, kt) == 1.0
    assert ch.snap_time(-1.0, 0, kt) == 0.0 and ch.snap_time(9.0, 0, kt) == 1.5
    assert ch.snap_time(0.62, 0, None) == 0.62               # sin cuadrícula: exacto


def test_add_change_rejects_duplicates_and_sorts():
    cs = mk(2.0)
    assert ch.add_change(cs, 1.0) is not None
    assert ch.add_change(cs, 2.02) is None
    assert [c.time for c in cs] == [1.0, 2.0]


def test_suggestions_used_first_then_common_and_repeat_helpers():
    cs = mk(1, 2, 3, 4, 5, names=["Am", "G", "Am", None, "Dm7"])
    sg = ch.suggestions(cs)
    assert sg[:3] == ["Dm7", "Am", "G"]                       # usados, el más reciente antes
    assert sg[3:5] == ["C", "D"] and "Dm7" not in sg[3:] and ch.NC in sg
    assert len(set(sg)) == len(sg)
    assert ch.next_unnamed(cs, 0) == 3 and ch.next_unnamed(cs, 3) == 3
    assert ch.next_unnamed(mk(1, names=["C"]), 0) is None


def test_store_roundtrip_old_file_and_reanalysis(tmp_path):
    v = tmp_path / "v.mp4"; v.write_bytes(b"x")
    a = Analysis("v.mp4", 10.0, 30.0, [Strum(1.0)], grid=Grid(120.0), chords=mk(1.0, 3.0, names=["Am", ch.NC]))
    store.save(a, v)
    b = store.load(v)
    assert [(c.time, c.name) for c in b.chords] == [(1.0, "Am"), (3.0, "N.C.")]
    # fichero anterior, sin la sección de acordes
    import json
    p = store.sidecar_path(v); d = json.loads(p.read_text()); d.pop("chords"); p.write_text(json.dumps(d))
    assert store.load(v).chords == []
    # reanalizar conserva acordes y cuadrícula nueva no los mueve
    new = Analysis("v.mp4", 10.0, 30.0, [Strum(2.0)], grid=Grid(90.0))
    merged = merge_keep_manual(new, a)
    assert [c.time for c in merged.chords] == [1.0, 3.0]


def test_history_backups_protect_against_losing_work(tmp_path, monkeypatch):
    import time
    monkeypatch.setenv("STRUMMING_BACKUP_DIR", str(tmp_path / "bk"))
    v = tmp_path / "v.mp4"; v.write_bytes(b"x")
    full = Analysis("v.mp4", 10.0, 30.0, [Strum(1.0)], chords=mk(*range(1, 21), names=["Am"] * 20))
    store.save(full, v)
    assert store.list_backups(v) == []                       # primer guardado: no había nada que copiar
    full.chords[0].name = "G"; store.save(full, v)           # cambio normal dentro de los 2 min: sin copia extra
    assert len(store.list_backups(v)) == 1                   # …salvo la primera del historial
    full.chords[:] = full.chords[:3]; store.save(full, v)    # borrado masivo por error
    bks = store.list_backups(v)
    assert len(bks) >= 2
    # una copia del historial conserva los 20 acordes aunque .bak y el fichero ya no
    assert any(store._counts(b.read_bytes())[1] == 20 for b in bks)
    full.chords[:] = full.chords[:1]; store.save(full, v)    # y el siguiente guardado no la pisa
    assert any(store._counts(b.read_bytes())[1] == 20 for b in store.list_backups(v))
    assert store._counts(store.sidecar_path(v).read_bytes())[1] == 1
    best = [b for b in store.list_backups(v) if store._counts(b.read_bytes())[1] == 20][0]
    store.restore(v, best)
    assert len(store.load(v).chords) == 20
    # el historial no crece sin límite
    monkeypatch.setattr(store, "BACKUP_KEEP", 3)
    for i in range(8):
        full.chords[:] = full.chords[:max(1, 8 - i)]; store.save(full, v); time.sleep(1.05)
    assert len(store.list_backups(v)) <= 3


def test_start_hides_prior_marks_and_numbers_from_the_start():
    cs = mk(1.4, 2.0, 5.4, 7.0, names=["G", "C", "C", "G"])
    segs = ch.segments(cs, 20.0, start=3.75)
    assert [(s.index, s.n, s.start) for s in segs] == [(2, 1, 5.4), (3, 2, 7.0)]
    allsegs = ch.segments(cs, 20.0, start=3.75, include_prior=True)
    assert [s.prior for s in allsegs] == [True, True, False, False] and allsegs[0].label == "G"
    assert ch.segment_at(cs, 20.0, 3.8, start=3.75) is None            # entre el inicio y la primera marca válida
    assert ch.segment_at(cs, 20.0, 1.7, start=3.75) is None            # antes del inicio: nada
    assert ch.segment_at(cs, 20.0, 5.5, start=3.75).label == "C"
    assert ch.next_segment(cs, 20.0, 3.8, start=3.75).n == 1
    assert ch.next_unnamed(mk(1, 2, 3, 4, names=["A", None, "B", None]), 1, start=1.5) == 3
    assert ch.next_unnamed(mk(1, 2, names=[None, None]), 0, start=1.5) == 1
    # sin inicio fijado nada es «previo»
    assert [s.n for s in ch.segments(cs, 20.0)] == [1, 2, 3, 4]


def test_auto_start_and_first_chord_placement():
    from strumming.domain.models import Strum
    assert ch.auto_start([], []) == 0.0
    assert ch.auto_start([Strum(0.4), Strum(2.0)], mk(3.0)) == 0.4
    assert ch.auto_start([Strum(2.0)], mk(1.0)) == 1.0
    assert ch.effective_start(0.0, [Strum(5.0)], []) == 0.0 and ch.effective_start(None, [Strum(5.0)], []) == 5.0
    cs = mk(0.2, 3.0)
    c = ch.place_first_chord(cs, 0.0)                    # hay un cambio a 0,2 s del inicio: se reutiliza
    assert c.time == 0.0 and len(cs) == 2
    cs = mk(1.0)
    c = ch.place_first_chord(cs, 0.0)                    # hay uno a 1 s: no se toca y se crea otro
    assert [x.time for x in cs] == [0.0, 1.0]


def test_old_file_with_anchored_grid_becomes_fixed_start(tmp_path):
    import json
    v = tmp_path / "v.mp4"; v.write_bytes(b"x")
    a = Analysis("v.mp4", 10.0, 30.0, [Strum(1.0)], grid=Grid(120.0, 4, 3.75, 2, anchored=True), chords=mk(1.4, 2.0))
    store.save(a, v)
    p = store.sidecar_path(v); d = json.loads(p.read_text()); d.pop("start"); p.write_text(json.dumps(d))
    assert store.load(v).start == 3.75                    # migración: el primer pulso fijado era el inicio
    a.start = 0.0; store.save(a, v)
    assert store.load(v).start == 0.0                      # 0 s es un inicio válido, distinto de «automático»
    a.start = None; a.grid.anchored = False; store.save(a, v)
    assert store.load(v).start is None
