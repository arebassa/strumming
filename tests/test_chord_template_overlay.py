"""La plantilla del texto del cuadro de acordes en la superposición (PRD 0019, fase 2): el dibujo, el ajuste y la página donde se escribe."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QRectF, QSettings, QSizeF  # noqa: E402
from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication, QPlainTextEdit  # noqa: E402

from strumming.adapters.gui.exporter import render_overlay_frame  # noqa: E402
from strumming.adapters.gui.overlay import EXAMPLES, OverlayConfig, OverlayDialog, VideoView, paint_chord_overlay  # noqa: E402
from strumming.domain.chord_reading import ChordInfo  # noqa: E402
from strumming.domain.grid import BeatPosition  # noqa: E402


@pytest.fixture(autouse=True)
def _qt_app():
    """Qt no deja crear fuentes ni pintar sin una aplicación."""
    return QApplication.instance() or QApplication([])


def _paint(cfg, info, size=(1280, 720)):
    img = QImage(*size, QImage.Format_ARGB32); img.fill(0)
    p = QPainter(img); box = paint_chord_overlay(p, QRectF(0, 0, *size), cfg, info); p.end()
    return img, box


def _cfg(template="{current}", **k):
    return OverlayConfig(chord_template=template, chord_flash=False, **k)


AM = ChordInfo(label="Am", since=9.0, degree="vi", next_label="F", next_degree="IV", next_in="2 pulsos")
AM_PLAIN = ChordInfo(label="Am", since=9.0)
AM_DEG = ChordInfo(label="Am", since=9.0, degree="vi")
G_AM = [("G", 0.0, 0.5, "past"), ("Am", 0.5, 1.0, "now")]
ROW = ChordInfo(label="Am", since=9.0, degree="vi", bar=G_AM, bar_degrees=["V", "vi"])
ROW_PLAIN = ChordInfo(label="Am", since=9.0, bar=G_AM)


def _same(a, b):
    """Mismo dibujo y misma caja."""
    return a[0] == b[0] and a[1] == b[1]


# ───────────────────────── sin plantilla, todo como siempre

def test_the_default_template_is_just_the_name_and_draws_what_it_always_drew():
    assert OverlayConfig().chord_template == "{current}"
    for extra in ({}, {"chord_next": True}, {"chord_bar": True}, {"chord_bar": True, "chord_next": True}):
        for with_extra, plain in ((AM_DEG, AM_PLAIN), (ROW, ROW_PLAIN)):
            assert _same(_paint(_cfg(**extra), with_extra), _paint(_cfg(**extra), plain)), extra       # el grado y el siguiente no cambian nada


# ───────────────────────── el texto principal

def test_a_one_line_template_is_drawn_big_like_the_name():
    got = _paint(_cfg("{current}->{next} // {grade}"), AM)
    assert _same(got, _paint(_cfg(), ChordInfo(label="Am->F // vi", since=9.0)))                       # lo mismo que un acorde que se llamase así
    assert _paint(_cfg("{grade}"), AM)[1] == _paint(_cfg(), ChordInfo(label="vi", since=9.0))[1]


def test_a_part_between_brackets_that_has_a_value_is_drawn_as_if_it_had_no_brackets():
    assert _same(_paint(_cfg("{current}[->{next}][ // {grade}]"), AM), _paint(_cfg("{current}->{next} // {grade}"), AM))
    assert _same(_paint(_cfg("{current}[ ({grade})]"), AM), _paint(_cfg("{current} ({grade})"), AM))


def test_a_part_between_brackets_that_has_no_value_is_not_drawn_and_leaves_nothing_behind():
    last = AM_DEG                                                                                        # el último acorde: tiene grado y no tiene siguiente
    assert _same(_paint(_cfg("{current}[->{next}][ // {grade}]"), last), _paint(_cfg(), ChordInfo(label="Am // vi", since=9.0)))
    assert _same(_paint(_cfg("{current}[->{next}][ // {grade}]"), AM_PLAIN), _paint(_cfg(), AM_PLAIN))  # sin siguiente ni grado: solo el nombre
    assert not _same(_paint(_cfg("{current}->{next} // {grade}"), last), _paint(_cfg("{current}[->{next}][ // {grade}]"), last))   # sin corchetes, queda «Am-> // vi»


def test_a_line_made_of_parts_that_are_not_written_adds_no_height():
    assert _same(_paint(_cfg("{current}\n[→ {next}][ · {in}]"), AM_PLAIN), _paint(_cfg(), AM_PLAIN))
    assert _paint(_cfg("{current}\n[→ {next}][ · {in}]"), AM)[1].height() > _paint(_cfg(), AM)[1].height()


def test_a_chord_with_nothing_to_write_is_drawn_by_its_name():
    assert _same(_paint(_cfg("{grade}"), AM_PLAIN), _paint(_cfg(), AM_PLAIN))                           # «solo el grado» sin grado
    assert _same(_paint(_cfg(""), AM), _paint(_cfg(), AM))                                              # plantilla vacía
    assert _same(_paint(_cfg("{current}\n{grade}"), AM_PLAIN), _paint(_cfg(), AM_PLAIN))                # la línea sin valor no se escribe


def test_the_second_line_of_the_template_is_drawn_small_under_the_first_like_the_next_chord_line():
    one, two = _paint(_cfg(), AM)[1], _paint(_cfg("{current}\n{grade}"), AM)[1]
    next_line = _paint(_cfg(chord_next=True), AM)[1]                                                    # una línea pequeña más
    assert two.height() > one.height() and two.width() == pytest.approx(one.width())
    assert two.height() == pytest.approx(next_line.height())


def test_every_line_of_the_template_makes_the_box_taller_and_the_next_chord_line_comes_after():
    h1 = _paint(_cfg(), AM)[1].height()
    h2 = _paint(_cfg("{current}\n{grade}"), AM)[1].height()
    h3 = _paint(_cfg("{current}\n{grade}\n{in}"), AM)[1].height()
    h3_next = _paint(_cfg("{current}\n{grade}", chord_next=True), AM)[1].height()
    assert h3 - h2 == pytest.approx(h2 - h1) and h3_next == pytest.approx(h3)


def _ink_bands(img, box):
    """Las franjas de filas con tinta dentro de la caja (sin fondo, solo el texto): una por línea de texto que no se pisa con otra."""
    alpha = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.width(), 4)[..., 3]
    rows = alpha[int(box.top()):int(box.bottom()) + 1, int(box.left()):int(box.right()) + 1].max(axis=1) > 0
    bands, start = [], None
    for i, on in enumerate([*rows, False]):
        if on and start is None:
            start = i
        elif not on and start is not None:
            bands.append((start, i)); start = None
    return bands


def test_each_line_of_the_template_has_its_own_row_and_the_small_ones_are_drawn_in_small_type():
    info = ChordInfo(label="Am", since=9.0, degree="IV", next_label="F", next_degree="V", next_in="2 pulsos")      # «IV» no tiene letras con punto: una sola franja
    img, box = _paint(_cfg("{current}\n{grade}\n{in}", chord_background=False), info)
    bands = _ink_bands(img, box)
    assert len(bands) == 3                                                    # «Am», «IV» y «2 pulsos», cada uno en su fila sin pisarse
    heights = [b - a for a, b in bands]
    assert heights[1] < 0.6 * heights[0] and heights[2] < heights[0]          # las pequeñas, en letra pequeña: «IV» mide menos de la mitad de «Am»
    img, box = _paint(_cfg("{current}\n{grade}", chord_next=True, chord_background=False), info)
    bands = _ink_bands(img, box)
    assert len(bands) == 3 and bands[2][1] - bands[2][0] < bands[0][1] - bands[0][0]       # y el acorde siguiente, debajo de las de la plantilla


def test_the_next_chord_line_comes_after_the_lines_of_the_template():
    as_template = _paint(_cfg("{current}\n{in}\n→ {next}  ·  en {in}"), AM)                         # las mismas tres líneas, todas de la plantilla
    assert _same(_paint(_cfg("{current}\n{in}", chord_next=True), AM), as_template)


def test_the_box_is_as_wide_as_its_widest_line_wherever_it_is():
    long = "una línea mucho más larga que el nombre"
    assert _paint(_cfg("{current}\n{grade}\n" + long), AM)[1].width() == pytest.approx(_paint(_cfg("{current}\n" + long), AM)[1].width())
    assert _paint(_cfg("{current}\n{grade}\n" + long), AM)[1].width() > _paint(_cfg("{current}\n{grade}"), AM)[1].width()


def test_the_box_is_as_wide_as_its_widest_line():
    wide = _paint(_cfg("{current}\nuna línea mucho más larga que el nombre"), AM)[1]
    assert wide.width() > _paint(_cfg(), AM)[1].width()


def test_the_template_can_be_turned_off_with_the_chords_and_keeps_the_flash():
    assert _paint(_cfg("{current}", chord_enabled=False), AM)[1] is None
    on = _paint(OverlayConfig(chord_template="{grade}", chord_flash=True), ChordInfo(label="Am", since=0.05, degree="vi", changed=True))
    off = _paint(OverlayConfig(chord_template="{grade}", chord_flash=False), ChordInfo(label="Am", since=0.05, degree="vi", changed=True))
    assert on[0] != off[0] and on[1] == off[1]


# ───────────────────────── la fila de los acordes del compás

def test_each_chord_of_the_bar_row_is_written_with_the_first_line_of_the_template():
    on = {"chord_bar": True}
    stand_in = ChordInfo(label="Am vi", since=9.0, bar=[("G V", 0.0, 0.5, "past"), ("Am vi", 0.5, 1.0, "now")])
    assert _same(_paint(_cfg("{current} {grade}", **on), ROW), _paint(_cfg(**on), stand_in))
    only = ChordInfo(label="vi", since=9.0, bar=[("V", 0.0, 0.5, "past"), ("vi", 0.5, 1.0, "now")])
    assert _same(_paint(_cfg("{grade}", **on), ROW), _paint(_cfg(**on), only))


def test_in_the_bar_row_the_parts_follow_what_each_chord_has():
    on = {"chord_bar": True}
    row = ChordInfo(label="Am", since=9.0, degree="vi", bar=G_AM, bar_degrees=[None, "vi"])
    stand_in = ChordInfo(label="Am // vi", since=9.0, bar=[("G", 0.0, 0.5, "past"), ("Am // vi", 0.5, 1.0, "now")])
    assert _same(_paint(_cfg("{current}[ // {grade}]", **on), row), _paint(_cfg(**on), stand_in))      # a G, que no tiene grado, no le queda « // »
    both = ChordInfo(label="Am", since=9.0, degree="vi", bar=G_AM, bar_degrees=["V", "vi"])
    stand_in = ChordInfo(label="Am // vi", since=9.0, bar=[("G // V", 0.0, 0.5, "past"), ("Am // vi", 0.5, 1.0, "now")])
    assert _same(_paint(_cfg("{current}[ // {grade}]", **on), both), _paint(_cfg(**on), stand_in))
    assert _same(_paint(_cfg("{current}[->{next}][ // {grade}]", **on), both), _paint(_cfg("{current}[ // {grade}]", **on), both))     # y no hay siguiente en la fila


def test_in_the_bar_row_a_chord_without_a_degree_keeps_its_name():
    row = ChordInfo(label="Am", since=9.0, degree="vi", bar=G_AM, bar_degrees=[None, "vi"])
    stand_in = ChordInfo(label="vi", since=9.0, bar=[("G", 0.0, 0.5, "past"), ("vi", 0.5, 1.0, "now")])
    assert _same(_paint(_cfg("{grade}", chord_bar=True), row), _paint(_cfg(chord_bar=True), stand_in))
    assert _same(_paint(_cfg("{grade}", chord_bar=True), ROW_PLAIN), _paint(_cfg(chord_bar=True), ROW_PLAIN))      # sin grados: los nombres de siempre


def test_the_other_lines_of_the_template_go_under_the_bar_row():
    on = {"chord_bar": True}
    row_only = _paint(_cfg(**on), ROW)[1]
    with_line = _paint(_cfg("{current}\n{grade}", **on), ROW)[1]
    with_next = _paint(_cfg(chord_bar=True, chord_next=True), ChordInfo(label="Am", since=9.0, next_label="F", next_in="2 pulsos", bar=G_AM))[1]
    assert with_line.height() > row_only.height() and with_line.height() == pytest.approx(with_next.height())


def test_the_row_only_knows_each_chord_and_its_degree_not_the_next_one():
    row = ChordInfo(label="Am", since=9.0, degree="vi", next_label="F", next_degree="IV", next_in="2 pulsos", bar=G_AM, bar_degrees=["V", "vi"])
    stand_in = ChordInfo(label="Am->", since=9.0, bar=[("G->", 0.0, 0.5, "past"), ("Am->", 0.5, 1.0, "now")])
    assert _same(_paint(_cfg("{current}->{next}", chord_bar=True), row), _paint(_cfg(chord_bar=True), stand_in))


def test_every_extra_line_under_the_bar_row_adds_its_height_and_a_wide_one_widens_the_box():
    on = {"chord_bar": True}
    h = [_paint(_cfg(t, **on), ROW)[1].height() for t in ("{current}", "{current}\n{grade}", "{current}\n{grade}\nfin")]
    assert h[2] - h[1] == pytest.approx(h[1] - h[0]) and h[1] > h[0]
    long = _paint(_cfg("{current}\nuna línea mucho más larga que la fila de acordes del compás entero", **on), ROW)[1]
    assert long.width() > _paint(_cfg(**on), ROW)[1].width()


def test_with_a_single_chord_in_the_bar_there_is_no_row_and_the_whole_template_is_used():
    one = ChordInfo(label="Am", since=9.0, degree="vi", bar=[("Am", 0.0, 1.0, "now")], bar_degrees=["vi"])
    assert _same(_paint(_cfg("{current} {grade}", chord_bar=True), one), _paint(_cfg("{current} {grade}"), one))


# ───────────────────────── la exportación

def test_the_exported_overlay_draws_the_template_with_the_same_code_as_the_screen():
    pos = BeatPosition(bar=3, beat=1, sub=0, k=8, since=0.02, phase=0.1)
    for template in ("{current}", "{current}->{next} // {grade}", "{current}\n{grade}", "{grade}", "{current}[->{next}][ // {grade}]", "{current}\n[→ {next}][ · {in}]"):
        cfg = _cfg(template, enabled=False)                                    # sin el metrónomo: solo el cuadro de acordes
        raw = render_overlay_frame((640, 360), cfg, pos, 4, 2, AM)
        assert raw == bytes(_paint(cfg, AM, (640, 360))[0].constBits()), template
    frames = {t: render_overlay_frame((640, 360), _cfg(t, enabled=False), pos, 4, 2, AM) for t in ("{current}", "{grade}")}
    assert frames["{current}"] != frames["{grade}"] and np.frombuffer(frames["{grade}"], np.uint8).max() > 0


# ───────────────────────── el ajuste: guardarlo y escribirlo

def test_the_template_is_saved_with_the_other_overlay_settings():
    st = QSettings()
    OverlayConfig(chord_template="{current}->{next}\n{grade}").save(st)
    assert OverlayConfig.load(st).chord_template == "{current}->{next}\n{grade}"
    OverlayConfig(chord_template="").save(st)
    assert OverlayConfig.load(st).chord_template == ""                         # vacía se queda vacía: se escribe el nombre
    tricky = "{current}[->{next}][ // {grade}]\n\\[{grade}\\] \\\\ [a"
    OverlayConfig(chord_template=tricky).save(st)
    assert OverlayConfig.load(st).chord_template == tricky                     # los corchetes y las barras vuelven como se guardaron


def test_the_overlay_settings_page_has_a_box_to_write_the_template_that_changes_the_overlay_and_saves():
    QApplication.instance() or QApplication([])
    view = VideoView(OverlayConfig())
    d = OverlayDialog(view)
    box = d.templates["chord_template"]
    assert isinstance(box, QPlainTextEdit) and box.toPlainText() == "{current}"
    box.setPlainText("{current}->{next} // {grade}")
    assert view.cfg.chord_template == "{current}->{next} // {grade}"
    assert OverlayConfig.load(QSettings()).chord_template == "{current}->{next} // {grade}"
    view.cfg.chord_template = "{grade}"; d._load_into_widgets()               # un cambio hecho desde fuera se ve en la caja
    assert box.toPlainText() == "{grade}"
    box.setPlainText("{current}\n{grade}")                                    # varias líneas
    assert view.cfg.chord_template == "{current}\n{grade}"
    d._reset()
    assert view.cfg.chord_template == "{current}" and box.toPlainText() == "{current}"          # «Restablecer» vuelve al nombre


def test_reloading_the_same_text_does_not_move_the_cursor_of_whoever_is_typing():
    QApplication.instance() or QApplication([])
    d = OverlayDialog(VideoView(OverlayConfig()))
    box = d.templates["chord_template"]
    box.setPlainText("{current} {grade}")
    cur = box.textCursor(); cur.setPosition(4); box.setTextCursor(cur)
    d._load_into_widgets()                                                    # p. ej. un cambio de la superposición desde otro sitio
    assert box.textCursor().position() == 4 and box.toPlainText() == "{current} {grade}"


def test_reloading_the_page_after_an_outside_change_does_not_overwrite_the_other_settings():
    QApplication.instance() or QApplication([])
    view = VideoView(OverlayConfig())
    d = OverlayDialog(view)
    view.cfg.chord_template = "{grade}"; view.cfg.chord_size = 150; view.cfg.chord_flash = False        # cambios hechos desde fuera de la página
    d._load_into_widgets()
    assert view.cfg.chord_size == 150 and view.cfg.chord_flash is False and view.cfg.chord_template == "{grade}"
    assert d.sliders["chord_size"].value() == 150 and d.templates["chord_template"].toPlainText() == "{grade}"


def test_the_page_offers_examples_that_fill_the_box_in_one_click():
    QApplication.instance() or QApplication([])
    view = VideoView(OverlayConfig())
    d = OverlayDialog(view)
    assert [name for name, _t in EXAMPLES] == ["Nombre", "Nombre y grado", "Solo el grado", "Con el siguiente"]
    assert dict(EXAMPLES) == {"Nombre": "{current}", "Nombre y grado": "{current}\n{grade}", "Solo el grado": "{grade}",
                              "Con el siguiente": "{current}[->{next}][ // {grade}]"}
    assert all(name in d.examples.text() for name, _t in EXAMPLES)
    for i, (name, template) in enumerate(EXAMPLES):
        d.examples.linkActivated.emit(str(i))                                # lo que pasa al pulsar el enlace
        assert view.cfg.chord_template == template and d.templates["chord_template"].toPlainText() == template, name
    from strumming.domain.chord_template import unknown_tags, unpaired_brackets
    assert all(unknown_tags(t) == [] and unpaired_brackets(t) == 0 for _n, t in EXAMPLES)


def test_the_page_warns_about_a_tag_that_does_not_exist_and_says_nothing_otherwise():
    QApplication.instance() or QApplication([])
    d = OverlayDialog(VideoView(OverlayConfig()))
    d.show()
    assert d.template_warning.isHidden()
    d.templates["chord_template"].setPlainText("{current} {foo} {Bar}")
    assert not d.template_warning.isHidden() and "{foo}" in d.template_warning.text() and "{Bar}" in d.template_warning.text()
    d.templates["chord_template"].setPlainText("{Current}->{Next}")
    assert d.template_warning.isHidden()
    d.close()


def test_the_page_warns_about_a_bracket_without_its_pair_and_says_how_to_write_a_real_one():
    QApplication.instance() or QApplication([])
    d = OverlayDialog(VideoView(OverlayConfig()))
    d.show()
    box = d.templates["chord_template"]
    box.setPlainText("{current}[ → {next}")
    assert not d.template_warning.isHidden() and "corchete" in d.template_warning.text() and "\\[" in d.template_warning.text()
    assert "No existe" not in d.template_warning.text()
    box.setPlainText("{current}[ → {next}]")
    assert d.template_warning.isHidden() and d.template_warning.text() == ""                          # una pareja no avisa de nada
    box.setPlainText("\\[{current}\\]")
    assert d.template_warning.isHidden()                                                              # ni los corchetes de verdad
    box.setPlainText("{foo}[ → {next}")
    assert "No existe: {foo}" in d.template_warning.text() and "corchete" in d.template_warning.text()  # los dos avisos, cada uno en su línea
    assert len(d.template_warning.text().splitlines()) == 2
    d.close()


def test_the_page_warns_at_once_when_it_opens_with_a_template_that_has_mistakes():
    QApplication.instance() or QApplication([])
    d = OverlayDialog(VideoView(OverlayConfig(chord_template="{foo}[ → {next}")))
    d.show()
    assert not d.template_warning.isHidden() and "No existe: {foo}" in d.template_warning.text() and "corchete" in d.template_warning.text()
    view = VideoView(OverlayConfig())
    d2 = OverlayDialog(view); d2.show()
    assert d2.template_warning.isHidden()
    view.cfg.chord_template = "{current}["
    d2._load_into_widgets()                                                            # y al recargar la página tras un cambio de fuera
    assert not d2.template_warning.isHidden() and "corchete" in d2.template_warning.text()
    d.close(); d2.close()


def test_the_page_explains_the_parts_between_brackets():
    QApplication.instance() or QApplication([])
    d = OverlayDialog(VideoView(OverlayConfig()))
    text = d.template_help.text()
    assert "[corchetes]" in text and "todas sus etiquetas" in text and "\\[" in text and "\\]" in text


def test_the_tooltip_of_the_box_shows_an_example_that_is_a_good_template():
    QApplication.instance() or QApplication([])
    d = OverlayDialog(VideoView(OverlayConfig()))
    tip = d.templates["chord_template"].toolTip()
    assert tip == "Por ejemplo: {current}[->{next}][ // {grade}]"
    from strumming.domain.chord_template import unknown_tags, unpaired_brackets
    example = tip.split(": ", 1)[1]
    assert unknown_tags(example) == [] and unpaired_brackets(example) == 0


def test_the_page_lists_the_tags():
    QApplication.instance() or QApplication([])
    d = OverlayDialog(VideoView(OverlayConfig()))
    from strumming.domain.chord_template import TAGS
    text = d.template_help.text()
    assert all("{" + t + "}" in text for t in TAGS)


def test_the_faint_sample_shown_while_placing_the_box_follows_the_template():
    QApplication.instance() or QApplication([])
    cfg = OverlayConfig(chord_flash=False)
    view = VideoView(cfg); view.resize(900, 600)
    view.video_item.setSize(QSizeF(1600, 900)); view.scene().setSceneRect(view.video_item.boundingRect())
    view.ghost_allowed = lambda key: key == "chord"
    view._hover = True
    view.set_chord(None)
    shots = {}
    for template in ("{current}", "{grade}", "{current}\n{next}"):
        cfg.chord_template = template
        shots[template] = view.viewport().grab().toImage().constBits().tobytes()
    assert len(set(shots.values())) == 3
