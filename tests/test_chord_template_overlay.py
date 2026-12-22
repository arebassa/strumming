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


AM = ChordInfo(label="Am", since=9.0, degree="vi", next_label="F", next_degree="IV", next_in="2 pulsos", next_beats="2")


# ───────────────────────── la exportación

def test_the_exported_overlay_draws_the_templates_with_the_same_code_as_the_screen():
    pos = BeatPosition(bar=3, beat=1, sub=0, k=8, since=0.02, phase=0.1)
    for template in ("{current}", "{current}\n{grade}", "{grade}", "{current}[ // {grade}]"):
        cfg = _cfg(template, enabled=False, chord_next=True, chord_beats=True)           # sin el metrónomo: solo los acordes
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
    box.setPlainText("{current} // {grade}")
    assert view.cfg.chord_template == "{current} // {grade}"
    assert OverlayConfig.load(QSettings()).chord_template == "{current} // {grade}"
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
    assert [name for name, _t in EXAMPLES] == ["Nombre", "Nombre y grado", "Solo el grado"]
    assert dict(EXAMPLES) == {"Nombre": "{current}", "Nombre y grado": "{current}\n{grade}", "Solo el grado": "{grade}"}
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
    d.templates["chord_template"].setPlainText("{Current} {Grade}")
    assert d.template_warning.isHidden()
    d.close()


def test_the_page_warns_about_a_bracket_without_its_pair_and_says_how_to_write_a_real_one():
    QApplication.instance() or QApplication([])
    d = OverlayDialog(VideoView(OverlayConfig()))
    d.show()
    box = d.templates["chord_template"]
    box.setPlainText("{current}[ → {grade}")
    assert not d.template_warning.isHidden() and "corchete" in d.template_warning.text() and "\\[" in d.template_warning.text()
    assert "No existe" not in d.template_warning.text()
    box.setPlainText("{current}[ → {grade}]")
    assert d.template_warning.isHidden() and d.template_warning.text() == ""                          # una pareja no avisa de nada
    box.setPlainText("\\[{current}\\]")
    assert d.template_warning.isHidden()                                                              # ni los corchetes de verdad
    box.setPlainText("{foo}[ → {grade}")
    assert "No existe: {foo}" in d.template_warning.text() and "corchete" in d.template_warning.text()  # los dos avisos, cada uno en su línea
    assert len(d.template_warning.text().splitlines()) == 2
    d.close()


def test_the_page_warns_at_once_when_it_opens_with_a_template_that_has_mistakes():
    QApplication.instance() or QApplication([])
    d = OverlayDialog(VideoView(OverlayConfig(chord_template="{foo}[ → {grade}")))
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
    assert tip == "Por ejemplo: {current}[ ({grade})]"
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
    for template in ("{current}", "{grade}", "{current}\n{grade}"):
        cfg.chord_template = template
        shots[template] = view.viewport().grab().toImage().constBits().tobytes()
    assert len(set(shots.values())) == 3
