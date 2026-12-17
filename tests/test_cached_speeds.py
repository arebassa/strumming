"""Las velocidades que un vídeo ya tiene en la caché, con la calidad pedida: lo que ofrece el desplegable de la pastilla de velocidad."""
import os

from strumming import bootstrap
from strumming.domain import quality as Q
from support import slow_video


def service():
    return bootstrap.services().slow_video


def video_in(folder, name="Toma.mp4"):
    folder.mkdir(parents=True, exist_ok=True)
    v = folder / name; v.write_bytes(b"x" * 100)
    return v


def put(video, cache, speeds, quality=Q.DEFAULT):
    """Deja en la caché un renderizado falso (solo importa que exista) de `video` a cada velocidad."""
    cache.mkdir(parents=True, exist_ok=True)
    for s in speeds:
        service().cache_file(video, s, cache, quality).write_bytes(b"x")


def test_lists_the_speeds_the_video_already_has_in_the_cache(tmp_path):
    v, cache = video_in(tmp_path / "a"), tmp_path / "cache"
    put(v, cache, [0.5, 0.75, 1.25])
    assert service().cached_speeds(v, cache_dir=cache) == [0.5, 0.75, 1.25]


def test_only_the_renders_made_with_the_quality_asked_count(tmp_path):
    v, cache = video_in(tmp_path / "a"), tmp_path / "cache"
    put(v, cache, [0.6], Q.BALANCED); put(v, cache, [0.8], Q.MAX)
    assert service().cached_speeds(v, Q.BALANCED, cache_dir=cache) == [0.6]
    assert service().cached_speeds(v, Q.MAX, cache_dir=cache) == [0.8]       # el otro nivel es otro resultado: «Aplicar» lo volvería a renderizar


def test_the_renders_of_other_videos_do_not_count_even_with_the_same_name(tmp_path):
    cache = tmp_path / "cache"
    mine, other = video_in(tmp_path / "a"), video_in(tmp_path / "b")        # mismo nombre, otra carpeta: otro archivo
    put(other, cache, [0.5])
    longer = video_in(tmp_path / "a", "Toma_2.mp4"); put(longer, cache, [0.7])   # su nombre empieza igual que el mío
    assert service().cached_speeds(mine, cache_dir=cache) == []


def test_a_video_that_changed_no_longer_has_its_old_renders(tmp_path):
    v, cache = video_in(tmp_path / "a"), tmp_path / "cache"
    put(v, cache, [0.5])
    v.write_bytes(b"x" * 200)                                                # otro tamaño: la clave de la caché cambia
    os.utime(v, (1_800_000_000, 1_800_000_000))
    assert service().cached_speeds(v, cache_dir=cache) == []


def test_speeds_outside_the_range_of_the_speed_box_and_stray_files_are_ignored(tmp_path):
    v, cache = video_in(tmp_path / "a"), tmp_path / "cache"
    put(v, cache, [0.2, 0.5, 3.0])                                           # 20 % y 300 % no se pueden pedir desde la casilla (25-150 %)
    (cache / "notas.txt").write_text("x")
    (cache / f"{v.stem}_0.6x_0123456789abcdef.mp4").write_bytes(b"x")        # con la clave de otro archivo
    assert service().cached_speeds(v, cache_dir=cache) == [0.5]


def test_without_cache_folder_or_without_the_video_there_is_nothing_and_nothing_is_created(tmp_path):
    v = video_in(tmp_path / "a")
    assert service().cached_speeds(v, cache_dir=tmp_path / "no-hay") == [] and not (tmp_path / "no-hay").exists()
    assert service().cached_speeds(tmp_path / "borrado.mp4", cache_dir=tmp_path) == []


def test_cached_gives_the_file_or_none(tmp_path):
    v, cache = video_in(tmp_path / "a"), tmp_path / "cache"
    put(v, cache, [0.6])
    got = service().cached(v, 0.6, cache_dir=cache)
    assert got == service().cache_file(v, 0.6, cache) and got.exists()
    assert service().cached(v, 0.7, cache_dir=cache) is None


def test_what_a_real_render_leaves_in_the_cache_is_what_cached_finds(tone_video, tmp_path):
    cache = tmp_path / "c"
    out = slow_video(tone_video, 0.5, cache_dir=cache)                       # `run` y `cached` deben ponerse de acuerdo en el nombre
    assert service().cached(tone_video, 0.5, cache_dir=cache) == out
    assert service().cached_speeds(tone_video, cache_dir=cache) == [0.5]
