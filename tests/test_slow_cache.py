"""La caché de ralentización (PRD 0016): lo que hay en ella y borrarlo. Caso de uso con archivos reales en una carpeta temporal y reglas puras."""
import os

import pytest

from strumming import bootstrap
from strumming.domain import quality as Q
from strumming.domain.slow_cache import parse_name, render_name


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
