"""La plantilla del texto del cuadro de acordes (PRD 0019, fase 2): texto con {etiquetas} que dice qué se escribe sobre el vídeo. Lógica pura."""
import pytest

from strumming.domain.chord_reading import ChordInfo
from strumming.domain.chord_template import DEFAULT, TAGS, render, render_one, unknown_tags

V = {"current": "Am", "grade": "vi", "next": "F", "next_grade": "IV", "in": "2 pulsos"}


def test_the_tags_and_the_default_template():
    assert TAGS == ("current", "grade", "next", "next_grade", "in")
    assert DEFAULT == "{current}" and render(DEFAULT, V) == ["Am"]


def test_the_chord_info_gives_a_value_to_every_tag():
    info = ChordInfo(label="Am", since=1.0, degree="vi", next_label="F", next_degree="IV", next_in="2 pulsos")
    assert info.values() == V
    assert set(ChordInfo(label="N.C.", since=1.0).values()) == set(TAGS)
    assert ChordInfo(label="N.C.", since=1.0).values() == {"current": "N.C.", "grade": None, "next": None, "next_grade": None, "in": None}


@pytest.mark.parametrize("template,expected", [
    ("{current}->{next} // {grade}", "Am->F // vi"),                        # el ejemplo de quien lo pidió
    ("{current} ({grade})", "Am (vi)"),
    ("{grade}", "vi"),
    ("{current}  ·  {next}", "Am  ·  F"),                                   # los espacios de dentro se respetan
    ("→ {next} ({next_grade}) · en {in}", "→ F (IV) · en 2 pulsos"),
    ("{current}{current}", "AmAm"),
    ("Acorde: {current}", "Acorde: Am"),
    ("sin etiquetas", "sin etiquetas"),
])
def test_tags_are_replaced_and_the_text_around_them_is_kept(template, expected):
    assert render(template, V) == [expected]


def test_tags_do_not_care_about_capitals():
    assert render("{Current}->{Next} // {GRADE}", V) == ["Am->F // vi"]
    assert render("{Next_Grade}", V) == ["IV"]


def test_each_line_of_the_template_is_a_line_of_the_box():
    assert render("{current}\n{grade}", V) == ["Am", "vi"]
    assert render("{current}\r\n{grade}", V) == ["Am", "vi"]                  # también con los saltos de línea de otros sistemas
    assert render("{current}\n\n   \n{grade}", V) == ["Am", "vi"]             # las líneas en blanco no cuentan


def test_the_spaces_at_the_ends_of_a_line_do_not_count():
    assert render("   {current}   ", V) == ["Am"]
    assert render("{current}\n   → {next}  ", V) == ["Am", "→ F"]


def test_a_line_whose_tags_have_no_value_is_not_written():
    gone = dict(V, next=None, next_grade=None, **{"in": None})
    assert render("{current}\n→ {next} · en {in}", gone) == ["Am"]            # al final de la canción no hay «→ … en …»
    assert render("{current}\n{grade}", dict(V, grade=None)) == ["Am"]
    assert render("{current}\n{grade}", dict(V, grade="")) == ["Am"]          # vacío o ausente es lo mismo
    assert render("{grade}\n{current}", dict(V, grade=None)) == ["Am"]        # la primera que se escribe es la primera que se ve


def test_a_line_with_several_tags_is_written_if_any_of_them_has_a_value():
    assert render("{current}\n{next_grade} · {in}", dict(V, next_grade=None)) == ["Am", "· 2 pulsos"]
    assert render("{current}\n{next_grade} · {in}", dict(V, next_grade=None, **{"in": None})) == ["Am"]


def test_a_line_is_dropped_whatever_the_capitals_of_its_empty_tags():
    assert render("{current}\n→ {Next}", dict(V, next=None)) == ["Am"]
    assert render("{current}\n→ {NEXT_GRADE}", dict(V, next_grade=None)) == ["Am"]


def test_a_line_that_is_only_text_is_always_written():
    assert render("{current}\nacorde", dict(V, grade=None)) == ["Am", "acorde"]
    assert render("{current}\n→ {next}\nfin", dict(V, next=None)) == ["Am", "fin"]


def test_a_tag_without_a_value_is_empty_inside_a_line_that_has_others():
    assert render("{current}->{next} // {grade}", dict(V, next=None)) == ["Am-> // vi"]
    assert render("{current}->{next} // {grade}", dict(V, grade=None)) == ["Am->F //"]


def test_when_there_is_nothing_to_write_the_chord_is_written_by_its_name():
    assert render("{grade}", dict(V, grade=None)) == ["Am"]                  # «solo el grado» en un acorde sin grado
    assert render("{next} {next_grade}", dict(V, next=None, next_grade=None)) == ["Am"]
    assert render("", V) == ["Am"] and render("   \n  ", V) == ["Am"] and render(None, V) == ["Am"]
    assert render("{current}", {"current": "N.C."}) == ["N.C."]


def test_unknown_tags_and_unclosed_braces_are_written_as_they_are():
    assert render("{current} {foo}", V) == ["Am {foo}"]
    assert render("{foo}", dict(V, grade=None)) == ["{foo}"]                  # una etiqueta que no existe es texto: la línea se escribe
    assert render("{current", V) == ["{current"] and render("current}", V) == ["current}"]
    assert render("{ current }", V) == ["{ current }"]                       # sin espacios dentro de las llaves
    assert render("{}", V) == ["{}"]


def test_a_missing_value_is_empty_text_never_none():
    assert render("{grade}", {}) == [""] and render("{current}", {"current": None}) == [""]
    assert render("{current}-{grade}", {"current": "Am"}) == ["Am-"]


def test_a_value_is_never_read_again_as_a_tag():
    assert render("{current}", {"current": "{next}", "next": "F"}) == ["{next}"]


def test_unknown_tags_are_listed_once_in_order():
    assert unknown_tags("{current} {foo} {Bar} {foo} {grade}") == ["foo", "Bar"]
    assert unknown_tags("{Foo} {foo} {FOO}") == ["Foo"]                         # sin repetir aunque cambien las mayúsculas
    assert unknown_tags("{} {  } { current }") == []                            # unas llaves vacías o con espacios son texto, no una etiqueta
    assert unknown_tags("{current}->{next} // {grade}") == [] and unknown_tags("") == [] and unknown_tags(None) == []
    assert unknown_tags("{Current} {IN}") == []


def test_render_does_not_change_what_it_is_given():
    values = dict(V)
    render("{current} {grade}", values)
    assert values == V


@pytest.mark.parametrize("template,values,expected", [
    ("{current}", {"current": "G", "grade": "V"}, "G"),
    ("{current} {grade}", {"current": "G", "grade": "V"}, "G V"),
    ("{grade}", {"current": "G", "grade": "V"}, "V"),
    ("{grade}", {"current": "G", "grade": None}, "G"),                       # sin grado, el nombre
    ("{current} {grade}\n{next}", {"current": "G", "grade": "V"}, "G V"),    # solo la primera línea
    ("\n{grade}", {"current": "G", "grade": "V"}, "G"),                      # una primera línea vacía no se salta
    ("", {"current": "G"}, "G"), (None, {"current": "G"}, "G"),
])
def test_one_chord_of_the_bar_row_is_written_with_the_first_line_of_the_template(template, values, expected):
    assert render_one(template, values) == expected
