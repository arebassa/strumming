"""La Práctica toca el clic con los sonidos que el usuario definió, y se entera si los cambia."""
from test_practice_ui import make

from strumming.domain.click import SILENCE, ClickSettings


def sounds(w):
    return [e[1] for e in w.practice.session.engine._events[:8]]


def custom(w, names):
    s = ClickSettings.default(4, 1)
    for c, n in zip(s.cells, names):
        c.sound = n
    return s


def test_practice_uses_the_sounds_of_the_click_settings_from_the_start(tmp_path):
    from strumming.domain.click import SOUNDS
    w, _svc = make(tmp_path)
    names = [n for n in SOUNDS if n != SILENCE][:4]
    w.analysis.click = custom(w, names)
    w.set_workmode("practica")
    assert sounds(w)[:4] == names


def test_changing_the_click_settings_while_in_practice_reaches_the_engine(tmp_path):
    from strumming.domain.click import SOUNDS
    w, _svc = make(tmp_path)
    w.set_workmode("practica")
    names = [n for n in SOUNDS if n != SILENCE][-4:]
    w._click_edited(custom(w, names))
    assert sounds(w)[:4] == names


def test_resetting_or_changing_the_default_also_reaches_the_engine(tmp_path):
    from strumming.domain.click import SOUNDS
    w, _svc = make(tmp_path)
    w.set_workmode("practica")
    names = [n for n in SOUNDS if n != SILENCE][-4:]
    w._click_edited(custom(w, names))
    w._click_reset()
    assert sounds(w)[:4] != names
    w.analysis.click = None
    w._click_make_default(custom(w, names))
    assert sounds(w)[:4] == names
