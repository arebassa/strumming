from strumming.adapters.json_store import JsonSongRepository
from strumming.application.song_service import SongService
from strumming.domain import chords as chordlib
from strumming.domain.models import DOWN, SONORO, Analysis, Chord, Grid, Strum


class FixedTempo:
    name = "fixed"
    def estimate(self, strums, video=None, y=None):
        return Grid(bpm=90.0, beats_per_bar=4, first_beat=0.0, subdivisions=2)


def _svc():
    return SongService(JsonSongRepository(), FixedTempo())


def test_reanalysis_keeps_chords_start_and_click_and_anchors_the_grid(tmp_path):
    v = tmp_path / "s.mp4"; v.write_bytes(b"x")
    svc = _svc()
    old = Analysis(str(v), 10.0, 30.0, [Strum(1.0, SONORO, DOWN)], grid=Grid(100.0, 4, 1.0, 2), chords=[Chord(1.0, "Am")], start=1.0)
    new = Analysis(str(v), 10.0, 30.0, [Strum(2.0, SONORO, DOWN)], grid=Grid(80.0, 4, 2.0, 2))
    out = svc.integrate(new, v, old, keep_manual=False)
    assert [c.name for c in out.chords] == ["Am"] and out.start == 1.0
    assert out.grid.first_beat == 1.0 and out.grid.anchored
    assert svc.repository.load(v).chords[0].name == "Am"                 # y queda guardado


def test_open_completes_a_missing_grid(tmp_path):
    v = tmp_path / "s.mp4"; v.write_bytes(b"x")
    svc = _svc()
    assert svc.open(v) is None
    svc.save(Analysis(str(v), 10.0, 30.0, [Strum(1.0, SONORO, DOWN)]), v)
    assert svc.open(v).grid.bpm == 90.0


def test_pure_chord_helpers():
    cs = [Chord(1.0, "A"), Chord(2.004, "B"), Chord(3.0, "C")]
    assert chordlib.glue_to_beats(cs, [1.0, 2.0, 3.0]) and [c.time for c in cs] == [1.0, 2.0, 3.0]
    assert not chordlib.glue_to_beats(cs, [1.0, 2.0, 3.0])
    assert [c.name for c in chordlib.remove_before(cs, 2.0)] == ["A"] and len(cs) == 2
    assert chordlib.remove_before(cs, None) == []


def test_a_video_with_only_saved_loops_is_not_given_a_grid(tmp_path):
    """Sin analizar no hay cuadrícula (los bucles van en segundos): abrirlo no debe ponerse a estimar el tempo del audio."""
    from strumming.domain.sections import Section
    v = tmp_path / "s.mp4"; v.write_bytes(b"x")
    svc = _svc()
    svc.save(Analysis(str(v), 10.0, 0.0, sections=[Section.in_seconds("Bucle 1", 3.0, 4.0)]), v)
    a = svc.open(v)
    assert a.grid is None and a.sections[0].timed
    new = Analysis(str(v), 10.0, 30.0, [Strum(1.0, SONORO, DOWN)], grid=Grid(80.0, 4, 1.0, 2))
    out = svc.integrate(new, v, a, keep_manual=False)                    # analizarlo después no pierde los bucles
    assert [s.name for s in out.sections] == ["Bucle 1"] and svc.repository.load(v).sections[0].start == 3.0
