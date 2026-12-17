"""Las velocidades que ofrece la pastilla de velocidad: el original y las que el vídeo ya tiene renderizadas (sin pantalla)."""
from strumming.domain import speeds


def test_the_original_is_always_offered_even_with_nothing_in_the_cache():
    assert speeds.choices([], 1.0) == [1.0]


def test_cached_speeds_go_from_the_fastest_to_the_slowest_without_repeats():
    assert speeds.choices([0.5, 0.75, 1.25, 0.75], 1.0) == [1.25, 1.0, 0.75, 0.5]


def test_the_speed_playing_now_stays_in_the_list_even_if_it_is_no_longer_in_the_cache():
    assert speeds.choices([0.75], 0.6) == [1.0, 0.75, 0.6]              # p. ej. tras «Vaciar caché», con el render aún cargado


def test_speeds_are_compared_by_whole_percent_so_float_noise_does_not_repeat_them():
    assert speeds.choices([0.6, 0.6000000000000001, 0.15 + 0.45], 0.6) == [1.0, 0.6]


def test_the_range_is_the_one_of_the_speed_box():
    assert (speeds.MIN_PCT, speeds.MAX_PCT) == (25, 150)
