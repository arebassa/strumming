"""La caché de ralentización (PRD 0016): lo que hay en ella y borrarlo. Caso de uso con archivos reales en una carpeta temporal y reglas puras."""
import json
import os
import threading
from types import SimpleNamespace

import pytest

from strumming import bootstrap
from strumming.adapters.render_origins import FILE, JsonRenderOrigins
from strumming.application.errors import Cancelled
from strumming.application.slow_cache import SlowCache
from strumming.application.slow_video import SlowVideo
from strumming.domain import quality as Q
from strumming.domain.slow_cache import (CHANGED, GONE, UNKNOWN, VALID, Origin, is_obsolete, parse_name, render_name, state_of)


def slow():
    return bootstrap.services().slow_video


def cache_uc():
    return bootstrap.services().slow_cache


def video_in(folder, name="Toma.mp4", size=100):
    folder.mkdir(parents=True, exist_ok=True)
    v = folder / name; v.write_bytes(b"x" * size)
    return v


def put(video, cache, speed, size=10, quality=Q.DEFAULT, when=None):
    """Deja en la caché un vídeo ralentizado falso de `video` a `speed` (solo importa que exista y lo que pesa)."""
    cache.mkdir(parents=True, exist_ok=True)
    f = slow().cache_file(video, speed, cache, quality)
    f.write_bytes(b"x" * size)
    if when is not None:
        os.utime(f, (when, when))
    return f


# ---------------------------------------------------------------- el nombre del archivo
def test_the_name_says_the_video_and_the_speed():
    assert parse_name(render_name("Quan somrius", 0.6, "0123456789abcdef")) == ("Quan somrius", 0.6)
    assert parse_name(render_name("Toma_2 (copia)", 1.25, "fedcba9876543210")) == ("Toma_2 (copia)", 1.25)
    assert parse_name(render_name("clip", 4.0, "0123456789abcdef")) == ("clip", 4.0)


def test_a_name_that_is_not_ours_is_shown_as_it_is_without_a_speed():
    assert parse_name("lo-que-sea.mp4") == ("lo-que-sea", None)
    assert parse_name("Toma_0.6x_xyz.mp4") == ("Toma_0.6x_xyz", None)


def test_the_cache_file_name_is_the_one_the_name_rules_describe(tmp_path):
    v = video_in(tmp_path)
    f = slow().cache_file(v, 0.75, tmp_path / "cache")
    assert parse_name(f.name) == ("Toma", 0.75)


# ---------------------------------------------------------------- qué hay
def test_it_lists_every_slowed_video_with_its_size_and_date_fastest_first_within_a_video(tmp_path):
    cache = tmp_path / "cache"
    a, b = video_in(tmp_path / "a", "Bossa.mp4"), video_in(tmp_path / "b", "Alegría.mp4")
    put(a, cache, 0.5, 30, when=1_700_000_000); put(a, cache, 0.8, 20); put(b, cache, 0.6, 40)
    rows = cache_uc().renders(cache)
    assert [(r.video, r.speed, r.size) for r in rows] == [("Alegría", 0.6, 40), ("Bossa", 0.8, 20), ("Bossa", 0.5, 30)]
    assert rows[2].when == 1_700_000_000
    assert all(r.path.parent == cache and r.path.exists() for r in rows)


def test_only_the_slowed_videos_count_not_other_files_nor_the_stems_folder(tmp_path):
    cache = tmp_path / "cache"
    v = video_in(tmp_path / "a")
    put(v, cache, 0.5)
    (cache / "stems").mkdir(); (cache / "stems" / "Toma_0.5x_0123456789abcdef.mp4").write_bytes(b"x")
    (cache / "notas.txt").write_text("hola")
    assert [r.speed for r in cache_uc().renders(cache)] == [0.5]


def test_an_empty_or_missing_cache_lists_nothing(tmp_path):
    assert cache_uc().renders(tmp_path / "no-existe") == []
    (tmp_path / "vacia").mkdir()
    assert cache_uc().renders(tmp_path / "vacia") == []


def test_the_default_cache_folder_is_used_when_none_is_given(tmp_path, monkeypatch):
    import strumming.application.slow_video as slow_module
    cache = tmp_path / "cache"; monkeypatch.setattr(slow_module, "DEFAULT_CACHE", cache)
    put(video_in(tmp_path / "a"), cache, 0.7)
    assert [r.speed for r in cache_uc().renders()] == [0.7]


# ---------------------------------------------------------------- borrar
def test_delete_removes_only_the_chosen_ones_and_says_which(tmp_path):
    cache = tmp_path / "cache"
    v = video_in(tmp_path / "a")
    keep, drop1, drop2 = put(v, cache, 0.5), put(v, cache, 0.6), put(v, cache, 0.7)
    chosen = [r for r in cache_uc().renders(cache) if r.path in (drop1, drop2)]
    done = cache_uc().delete(chosen, cache)
    assert {r.path for r in done} == {drop1, drop2}
    assert keep.exists() and not drop1.exists() and not drop2.exists()


def test_a_deleted_speed_is_no_longer_offered_as_a_cached_speed(tmp_path):
    cache = tmp_path / "cache"
    v = video_in(tmp_path / "a")
    put(v, cache, 0.5); put(v, cache, 0.75)
    assert slow().cached_speeds(v, cache_dir=cache) == [0.5, 0.75]
    cache_uc().delete([r for r in cache_uc().renders(cache) if r.speed == 0.75], cache)
    assert slow().cached_speeds(v, cache_dir=cache) == [0.5]


def test_one_that_is_already_gone_is_skipped_without_failing(tmp_path):
    cache = tmp_path / "cache"
    v = video_in(tmp_path / "a")
    f, g = put(v, cache, 0.5), put(v, cache, 0.6)
    rows = cache_uc().renders(cache)
    f.unlink()                                                   # alguien lo borró entre medias
    done = cache_uc().delete(rows, cache)
    assert [r.path for r in done] == [g] and not g.exists()


def test_a_folder_that_happens_to_be_called_something_dot_mp4_is_not_a_slowed_video(tmp_path):
    cache = tmp_path / "cache"; cache.mkdir()
    (cache / "carpeta.mp4").mkdir()
    put(video_in(tmp_path / "a"), cache, 0.5)
    assert [r.speed for r in cache_uc().renders(cache)] == [0.5]


def test_one_that_cannot_be_deleted_is_skipped_and_does_not_break_the_rest(tmp_path, monkeypatch):
    from pathlib import Path
    cache = tmp_path / "cache"
    v = video_in(tmp_path / "a")
    stuck, free = put(v, cache, 0.5), put(v, cache, 0.6)
    real_unlink = Path.unlink

    def unlink(self, *a, **k):
        if self == stuck:
            raise PermissionError("no se puede")
        return real_unlink(self, *a, **k)
    monkeypatch.setattr(Path, "unlink", unlink)
    done = cache_uc().delete(cache_uc().renders(cache), cache)
    assert [r.path for r in done] == [free] and stuck.exists() and not free.exists()


def test_it_never_deletes_anything_outside_the_cache_folder_nor_what_is_not_an_mp4(tmp_path):
    from strumming.application.slow_cache import CachedRender
    cache = tmp_path / "cache"; cache.mkdir()
    outside = video_in(tmp_path / "otra", "Mi vídeo.mp4")                     # un vídeo del usuario, fuera de la caché
    stems = cache / "stems"; stems.mkdir(); inner = stems / "x.mp4"; inner.write_bytes(b"x")
    note = cache / "notas.txt"; note.write_text("hola")
    asked = [CachedRender(p, "x", None, 1, 0.0) for p in (outside, inner, note)]
    assert cache_uc().delete(asked, cache) == []
    assert outside.exists() and inner.exists() and note.exists()


def test_deleting_leaves_the_original_video_and_the_other_videos_alone(tmp_path):
    cache = tmp_path / "cache"
    mine, other = video_in(tmp_path / "a"), video_in(tmp_path / "b", "Otro.mp4")
    f, g = put(mine, cache, 0.5), put(other, cache, 0.5)
    cache_uc().delete([r for r in cache_uc().renders(cache) if r.video == "Toma"], cache)
    assert mine.exists() and other.exists() and g.exists() and not f.exists()


# ================================================================ fase 2: de dónde salió cada uno
def note(video, render, quality=Q.DEFAULT):
    """Anota, como haría Ralentizar al terminar, de qué vídeo salió ese vídeo ralentizado."""
    JsonRenderOrigins().remember(render.parent, render.name, SlowVideo.origin_of(video, quality))


def only(cache, root=None):
    rows = cache_uc().renders(cache, root)
    assert len(rows) == 1
    return rows[0]


# ---------------------------------------------------------------- reglas puras
def test_the_state_comes_from_what_was_noted_and_what_the_video_is_now():
    o = Origin("/v/Toma.mp4", 100, 1_700_000_000, Q.MAX)
    assert state_of(None, (100, 1_700_000_000)) == UNKNOWN and state_of(None, None) == UNKNOWN
    assert state_of(o, (100, 1_700_000_000)) == VALID
    assert state_of(o, (101, 1_700_000_000)) == CHANGED and state_of(o, (100, 1_700_000_001)) == CHANGED
    assert state_of(o, None) == GONE


def test_obsolete_is_changed_or_gone_never_unknown():
    assert is_obsolete(CHANGED) and is_obsolete(GONE)
    assert not is_obsolete(VALID) and not is_obsolete(UNKNOWN)


# ---------------------------------------------------------------- el registro (adaptador)
def test_the_registry_remembers_each_origin_by_file_name(tmp_path):
    cache = tmp_path / "cache"; cache.mkdir()
    (cache / "a.mp4").write_bytes(b"x"); (cache / "b.mp4").write_bytes(b"x")
    reg = JsonRenderOrigins()
    reg.remember(cache, "a.mp4", Origin("/v/A.mp4", 10, 20, Q.MAX))
    reg.remember(cache, "b.mp4", Origin("/v/Ñ ñ.mp4", 11, 21, Q.FAST))
    assert reg.load(cache) == {"a.mp4": Origin("/v/A.mp4", 10, 20, Q.MAX), "b.mp4": Origin("/v/Ñ ñ.mp4", 11, 21, Q.FAST)}
    assert sorted(p.name for p in cache.iterdir()) == ["a.mp4", "b.mp4", FILE]                 # sin restos a medias


def test_remembering_again_corrects_the_entry_and_forgets_the_files_that_are_gone(tmp_path):
    cache = tmp_path / "cache"; cache.mkdir()
    (cache / "a.mp4").write_bytes(b"x"); (cache / "b.mp4").write_bytes(b"x")
    reg = JsonRenderOrigins()
    reg.remember(cache, "a.mp4", Origin("/v/A.mp4", 1, 1, Q.MAX)); reg.remember(cache, "b.mp4", Origin("/v/B.mp4", 2, 2, Q.MAX))
    (cache / "a.mp4").unlink()                                                 # alguien lo borró por fuera
    reg.remember(cache, "b.mp4", Origin("/v/B2.mp4", 3, 3, Q.FAST))
    assert reg.load(cache) == {"b.mp4": Origin("/v/B2.mp4", 3, 3, Q.FAST)}


def test_forget_removes_only_the_named_entries(tmp_path):
    cache = tmp_path / "cache"; cache.mkdir()
    for n in ("a.mp4", "b.mp4"):
        (cache / n).write_bytes(b"x")
    reg = JsonRenderOrigins()
    reg.remember(cache, "a.mp4", Origin("/v/A.mp4", 1, 1, Q.MAX)); reg.remember(cache, "b.mp4", Origin("/v/B.mp4", 2, 2, Q.MAX))
    reg.forget(cache, ["a.mp4", "no-estaba.mp4"])
    assert set(reg.load(cache)) == {"b.mp4"}


def test_forgetting_with_no_registry_creates_nothing(tmp_path):
    JsonRenderOrigins().forget(tmp_path, ["a.mp4"])
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("content", ["", "no es json", "[1, 2]", "{}", '{"origenes": 3}', '{"origenes": null}'])
def test_a_missing_or_unreadable_registry_knows_nothing(tmp_path, content):
    reg = JsonRenderOrigins()
    assert reg.load(tmp_path) == {}                                            # sin registro
    (tmp_path / FILE).write_text(content, encoding="utf-8")
    assert reg.load(tmp_path) == {}


def test_one_broken_entry_does_not_spoil_the_others(tmp_path):
    (tmp_path / FILE).write_text(json.dumps({"origenes": {"a.mp4": {"video": "/v/A.mp4", "size": 1, "mtime": 2, "quality": "max"},
                                                           "b.mp4": {"video": "/v/B.mp4"}, "c.mp4": "raro"}}), encoding="utf-8")
    assert JsonRenderOrigins().load(tmp_path) == {"a.mp4": Origin("/v/A.mp4", 1, 2, "max")}


# ---------------------------------------------------------------- Ralentizar anota el origen
class Probe:
    def __init__(self, audio): self.audio = audio
    def info(self, video): return SimpleNamespace(fps=30.0, has_audio=self.audio, duration=4.0)


class Media:
    def extract_audio(self, video, wav, **k): wav.write_bytes(b"w")
    def encode_slow_video(self, video, out, **k): out.write_bytes(b"v")
    def mux(self, video, wav, out): out.write_bytes(b"m")


class Stretcher:
    name = "rubberband"
    def stretch(self, wav_in, wav_out, speed): wav_out.write_bytes(b"s")


def make_slow(audio, origins):
    return SlowVideo(Probe(audio), Media(), Stretcher(), "rubberband", origins)


@pytest.mark.parametrize("audio", [True, False], ids=["con audio", "sin audio"])
def test_a_new_render_notes_where_it_came_from(tmp_path, audio):
    cache, v = tmp_path / "cache", video_in(tmp_path / "a", size=123)
    os.utime(v, (1_700_000_000, 1_700_000_000))
    out = make_slow(audio, JsonRenderOrigins()).run(v, 0.5, cache_dir=cache, quality=Q.BALANCED)
    assert JsonRenderOrigins().load(cache) == {out.name: Origin(str(v.resolve()), 123, 1_700_000_000, Q.BALANCED)}


def test_the_origin_is_noted_with_the_default_quality_when_none_is_asked(tmp_path):
    cache, v = tmp_path / "cache", video_in(tmp_path / "a")
    out = make_slow(True, JsonRenderOrigins()).run(v, 0.5, cache_dir=cache)
    assert JsonRenderOrigins().load(cache)[out.name].quality == Q.DEFAULT


def test_reusing_a_render_already_in_the_cache_does_not_touch_the_registry(tmp_path):
    cache, v = tmp_path / "cache", video_in(tmp_path / "a")
    f = put(v, cache, 0.5)                                                     # uno de «antes del registro»
    assert make_slow(True, JsonRenderOrigins()).run(v, 0.5, cache_dir=cache) == f
    assert not (cache / FILE).exists()


class BrokenOrigins:
    def remember(self, cache, name, origin): raise OSError("disco lleno")


def test_a_failure_noting_the_origin_never_spoils_the_render(tmp_path):
    cache, v = tmp_path / "cache", video_in(tmp_path / "a")
    out = make_slow(True, BrokenOrigins()).run(v, 0.5, cache_dir=cache)
    assert out.exists() and out.read_bytes() == b"m"


def test_without_a_registry_ralentizar_works_as_before(tmp_path):
    cache, v = tmp_path / "cache", video_in(tmp_path / "a")
    out = make_slow(True, None).run(v, 0.5, cache_dir=cache)
    assert out.exists() and [p.name for p in cache.iterdir()] == [out.name]


def test_a_cancelled_render_notes_nothing(tmp_path):
    cache, v = tmp_path / "cache", video_in(tmp_path / "a")
    stop = threading.Event(); stop.set()
    with pytest.raises(Cancelled):
        make_slow(True, JsonRenderOrigins()).run(v, 0.5, cache_dir=cache, cancel=stop)
    assert not (cache / FILE).exists() and list(cache.glob("*.mp4")) == []


# ---------------------------------------------------------------- la lista con el origen
def test_a_render_whose_video_has_not_changed_is_valid_and_says_its_quality(tmp_path):
    cache, v = tmp_path / "cache", video_in(tmp_path / "a")
    note(v, put(v, cache, 0.6, quality=Q.BALANCED), Q.BALANCED)
    r = only(cache)
    assert (r.state, r.quality, r.source, r.obsolete) == (VALID, Q.BALANCED, v.resolve(), False)


def test_a_video_that_changed_makes_its_renders_obsolete(tmp_path):
    cache, v = tmp_path / "cache", video_in(tmp_path / "a")
    note(v, put(v, cache, 0.6))
    v.write_bytes(b"x" * 300)                                                  # otro tamaño
    r = only(cache)
    assert r.state == CHANGED and r.obsolete
    v.write_bytes(b"x" * 100); os.utime(v, (1_600_000_000, 1_600_000_000))     # el mismo tamaño pero otra fecha
    note_before = JsonRenderOrigins().load(cache)
    assert only(cache).state == CHANGED and JsonRenderOrigins().load(cache) == note_before    # listar nunca toca el registro


def test_a_video_that_was_moved_renamed_or_deleted_makes_its_renders_obsolete_but_still_says_where_it_was(tmp_path):
    cache, root = tmp_path / "cache", tmp_path / "Proyectos"
    v = video_in(root / "Gloria", "Gloria.mp4")
    note(v, put(v, cache, 0.6))
    v.rename(tmp_path / "Gloria.mp4")                                          # se movió el vídeo fuera del proyecto
    r = only(cache, root)
    assert r.state == GONE and r.obsolete
    assert r.source == (root / "Gloria" / "Gloria.mp4").resolve() and r.folder == (root / "Gloria").resolve() and r.project.name == "Gloria"


def test_a_render_made_before_the_registry_is_unknown_and_never_obsolete(tmp_path):
    cache, v = tmp_path / "cache", video_in(tmp_path / "a")
    put(v, cache, 0.6)
    r = only(cache)
    assert (r.state, r.quality, r.source, r.project, r.folder, r.obsolete) == (UNKNOWN, None, None, None, None, False)
    v.unlink()
    assert only(cache).state == UNKNOWN                                        # aunque su vídeo ya no esté: no se sabe que fuera ese


def test_the_project_is_the_folder_of_the_video_under_the_projects_root(tmp_path):
    cache, root = tmp_path / "cache", tmp_path / "Proyectos"
    inside, outside = video_in(root / "Quan somrius", "Quan somrius.mov"), video_in(tmp_path / "Movies", "clip.mp4")
    deep = video_in(root / "Quan somrius" / "sub", "otro.mp4")                  # dentro de un proyecto pero no a su altura
    for v in (inside, outside, deep):
        note(v, put(v, cache, 0.6))
    by = {r.video: r for r in cache_uc().renders(cache, root)}
    assert by["Quan somrius"].project.name == "Quan somrius" and by["clip"].project is None and by["otro"].project is None
    assert all(r.project is None for r in cache_uc().renders(cache))           # sin carpeta de proyectos no se dice ninguno


def test_the_list_goes_by_project_with_the_ones_outside_any_project_last(tmp_path):
    cache, root = tmp_path / "cache", tmp_path / "Proyectos"
    for folder, name, sp in (("Zeta", "Zeta.mp4", 0.5), ("Alfa", "Alfa.mp4", 0.5), ("Alfa", "Alfa.mp4", 0.8)):
        v = video_in(root / folder, name); note(v, put(v, cache, sp))
    v = video_in(tmp_path / "Movies", "Aaa.mp4"); note(v, put(v, cache, 0.5))
    put(video_in(tmp_path / "x", "Bbb.mp4"), cache, 0.5)                       # sin datos: también fuera de proyecto
    assert [(r.video, r.speed) for r in cache_uc().renders(cache, root)] == [("Alfa", 0.8), ("Alfa", 0.5), ("Zeta", 0.5), ("Aaa", 0.5), ("Bbb", 0.5)]


def test_the_same_video_at_the_same_speed_with_two_qualities_gives_two_rows_with_their_quality(tmp_path):
    cache, v = tmp_path / "cache", video_in(tmp_path / "a")
    for q in (Q.MAX, Q.FAST):
        note(v, put(v, cache, 0.6, quality=q), q)
    assert sorted(r.quality for r in cache_uc().renders(cache)) == sorted([Q.MAX, Q.FAST])


def test_deleting_also_forgets_the_origin(tmp_path):
    cache, v = tmp_path / "cache", video_in(tmp_path / "a")
    keep, drop = put(v, cache, 0.5), put(v, cache, 0.6)
    note(v, keep); note(v, drop)
    cache_uc().delete([r for r in cache_uc().renders(cache) if r.path == drop], cache)
    assert set(JsonRenderOrigins().load(cache)) == {keep.name}


def test_a_corrupt_registry_does_not_stop_the_list_or_the_delete(tmp_path):
    cache, v = tmp_path / "cache", video_in(tmp_path / "a")
    f = put(v, cache, 0.5)
    (cache / FILE).write_text("{ esto no es json", encoding="utf-8")
    r = only(cache)
    assert r.state == UNKNOWN
    assert [x.path for x in cache_uc().delete([r], cache)] == [f] and not f.exists()


def test_the_registry_file_is_not_listed_as_a_slowed_video(tmp_path):
    cache, v = tmp_path / "cache", video_in(tmp_path / "a")
    note(v, put(v, cache, 0.5))
    assert (cache / FILE).exists() and len(cache_uc().renders(cache)) == 1


def test_clearing_the_whole_cache_as_before_leaves_a_registry_that_lists_nothing(tmp_path):
    cache, v = tmp_path / "cache", video_in(tmp_path / "a")
    note(v, put(v, cache, 0.5))
    assert SlowVideo.clear_cache(cache) == 1
    assert cache_uc().renders(cache) == []


# ================================================================ fase 3: el vídeo abierto
def rows_by_speed(cache, root, loaded):
    return {(r.video, r.speed, r.quality): r for r in cache_uc().renders(cache, root, loaded)}


def test_the_renders_of_the_open_video_are_recognised_by_their_key_even_if_made_before_the_registry(tmp_path):
    cache, root = tmp_path / "cache", tmp_path / "Proyectos"
    mine = video_in(root / "Quan somrius", "Quan somrius.mov")
    put(mine, cache, 0.6, quality=Q.MAX); put(mine, cache, 0.6, quality=Q.BALANCED); put(mine, cache, 0.75, quality=Q.FAST)   # nada anotado
    rows = rows_by_speed(cache, root, mine)
    assert set(rows) == {("Quan somrius", 0.6, Q.MAX), ("Quan somrius", 0.6, Q.BALANCED), ("Quan somrius", 0.75, Q.FAST)}
    assert all(r.of_loaded and r.state == VALID and not r.obsolete and r.project.name == "Quan somrius" and r.source == mine.resolve()
               for r in rows.values())


def test_a_render_of_another_video_with_the_same_name_is_not_the_open_ones(tmp_path):
    cache = tmp_path / "cache"
    mine, other = video_in(tmp_path / "a", "Toma.mp4"), video_in(tmp_path / "b", "Toma.mp4", size=200)
    put(mine, cache, 0.5); put(other, cache, 0.6)
    rows = rows_by_speed(cache, None, mine)
    assert rows[("Toma", 0.5, Q.MAX)].of_loaded and not rows[("Toma", 0.6, None)].of_loaded
    assert rows[("Toma", 0.6, None)].state == UNKNOWN


def test_the_renders_of_the_open_video_come_first(tmp_path):
    cache, root = tmp_path / "cache", tmp_path / "Proyectos"
    a, z = video_in(root / "Alfa", "Alfa.mp4"), video_in(root / "Zeta", "Zeta.mp4")
    for v in (a, z):
        note(v, put(v, cache, 0.5))
    put(video_in(tmp_path / "x", "Aaa.mp4"), cache, 0.5)
    assert [r.video for r in cache_uc().renders(cache, root, z)] == ["Zeta", "Alfa", "Aaa"]
    assert [r.video for r in cache_uc().renders(cache, root)] == ["Alfa", "Zeta", "Aaa"]


def test_with_no_open_video_none_is_marked(tmp_path):
    cache, v = tmp_path / "cache", video_in(tmp_path / "a")
    note(v, put(v, cache, 0.5)); put(v, cache, 0.6)
    assert not any(r.of_loaded for r in cache_uc().renders(cache))


def test_a_render_noted_from_the_open_video_that_has_since_changed_still_counts_as_its_own_and_is_obsolete(tmp_path):
    cache, v = tmp_path / "cache", video_in(tmp_path / "a")
    note(v, put(v, cache, 0.5))
    v.write_bytes(b"x" * 500)                                                  # el vídeo abierto cambió: la clave de ahora ya no es la suya
    r = only_loaded(cache, v)
    assert r.of_loaded and r.state == CHANGED and r.obsolete


def only_loaded(cache, loaded):
    rows = cache_uc().renders(cache, None, loaded)
    assert len(rows) == 1
    return rows[0]


def test_an_open_video_that_is_no_longer_there_does_not_break_the_list(tmp_path):
    cache, v = tmp_path / "cache", video_in(tmp_path / "a")
    put(v, cache, 0.5)
    v.unlink()
    r = only_loaded(cache, v)
    assert not r.of_loaded and r.state == UNKNOWN


def test_the_open_video_given_with_a_link_or_a_relative_spelling_is_recognised(tmp_path):
    cache, v = tmp_path / "cache", video_in(tmp_path / "real", "Toma.mp4")
    link_dir = tmp_path / "enlace"; link_dir.symlink_to(v.parent)
    put(v, cache, 0.5)
    assert only_loaded(cache, link_dir / "Toma.mp4").of_loaded                 # la clave usa la ruta real, igual que el desplegable


def test_with_the_real_tools_a_render_leaves_its_origin_and_shows_up_as_valid(tmp_path, tone_video):
    """De punta a punta (ffmpeg y rubberband de verdad): ralentizar anota el origen y la lista lo reconoce."""
    from support import slow_video
    cache = tmp_path / "cache"
    out = slow_video(tone_video, 0.5, cache_dir=cache, quality=Q.FAST)
    assert out.exists() and out.parent == cache
    assert JsonRenderOrigins().load(cache)[out.name] == SlowVideo.origin_of(tone_video, Q.FAST)
    (r,) = cache_uc().renders(cache)
    assert (r.path, r.video, r.speed, r.quality, r.state, r.source) == (out, "tone", 0.5, Q.FAST, VALID, tone_video.resolve())
