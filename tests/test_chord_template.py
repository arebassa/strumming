"""La plantilla del texto del cuadro de acordes (PRD 0019, fase 2): texto con {etiquetas} que dice qué se escribe sobre el vídeo. Lógica pura."""
import pytest

from strumming.domain.chord_reading import ChordInfo
from strumming.domain.chord_template import DEFAULT, TAGS, render, render_one, unknown_tags, unpaired_brackets

V = {"current": "Am", "grade": "vi", "next": "F", "next_grade": "IV", "in": "2 pulsos"}


def test_the_tags_and_the_default_template():
    assert TAGS == ("current", "grade", "next", "next_grade", "in", "beats")
    assert DEFAULT == "{current}" and render(DEFAULT, V) == ["Am"]


def test_the_chord_info_gives_a_value_to_every_tag():
    info = ChordInfo(label="Am", since=1.0, degree="vi", next_label="F", next_degree="IV", next_in="2 pulsos", next_beats="2")
    assert info.values() == {**V, "beats": "2"}
    assert set(ChordInfo(label="N.C.", since=1.0).values()) == set(TAGS)
    assert ChordInfo(label="N.C.", since=1.0).values() == {"current": "N.C.", "grade": None, "next": None, "next_grade": None, "in": None, "beats": None}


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


# ───────────────────────── las partes opcionales: lo que va entre [corchetes]

NO_NEXT = dict(V, next=None, next_grade=None, **{"in": None})            # el último acorde: no hay siguiente


@pytest.mark.parametrize("template,values,expected", [
    # con valor, se escribe (sin los corchetes) y lo de dentro, tal cual
    ("{current}[ → {next}]", V, "Am → F"),
    ("{current}[->{next}][ // {grade}]", V, "Am->F // vi"),
    ("{current}[ ({grade})]", V, "Am (vi)"),
    # sin valor, la parte se va entera, con su texto
    ("{current}[ → {next}]", NO_NEXT, "Am"),
    ("{current}[->{next}][ // {grade}]", NO_NEXT, "Am // vi"),
    ("{current}[->{next}][ // {grade}]", dict(V, grade=None), "Am->F"),
    ("{current}[->{next}][ // {grade}]", dict(NO_NEXT, grade=None), "Am"),
    ("{current}[ ({grade})]", dict(V, grade=""), "Am"),                        # vacío o ausente es lo mismo
    # una parte con varias etiquetas se escribe solo si las tiene todas
    ("{current}[ {next} ({next_grade})]", V, "Am F (IV)"),
    ("{current}[ {next} ({next_grade})]", dict(V, next_grade=None), "Am"),
    ("{current}[ {next} ({next_grade})]", dict(V, next=None), "Am"),
    ("{current}[ {next} ({next_grade})]", NO_NEXT, "Am"),
    # partes seguidas: cada una por su cuenta
    ("{current}[ → {next}][ ({next_grade})]", dict(V, next_grade=None), "Am → F"),
    ("{current}[ → {next}][ ({next_grade})]", V, "Am → F (IV)"),
    # una parte dentro de otra: cada corchete mira las etiquetas que tiene directamente dentro
    ("{current}[ → {next}[ ({next_grade})]]", V, "Am → F (IV)"),
    ("{current}[ → {next}[ ({next_grade})]]", dict(V, next_grade=None), "Am → F"),
    ("{current}[ → {next}[ ({next_grade})]]", NO_NEXT, "Am"),
    ("{current}[ → {next}[ ({next_grade})]]", dict(V, next=None), "Am"),      # si la de fuera se va, la de dentro ni se mira
    ("{current}[ a[ b[ {grade}]]]", V, "Am a b vi"),
    ("{current}[ a[ b[ {grade}]]]", dict(V, grade=None), "Am a b"),
    # las mayúsculas dan igual también dentro
    ("{Current}[ → {Next}][ // {GRADE}]", NO_NEXT, "Am // vi"),
    # el texto de fuera de los corchetes no se toca
    ("{current}  [→ {next}]  {grade}", V, "Am  → F  vi"),
    ("{current}  [→ {next}]  {grade}", NO_NEXT, "Am    vi"),
])
def test_what_is_between_brackets_is_written_only_if_all_its_tags_have_a_value(template, values, expected):
    assert render(template, values) == [expected]


def test_a_part_with_no_tags_is_always_written_without_its_brackets():
    assert render("{current}[ // ]{grade}", V) == ["Am // vi"]
    assert render("{current}[]", V) == ["Am"] and render("[]{current}[]", V) == ["Am"]
    assert render("[{current}]", V) == ["Am"]


def test_an_unknown_tag_inside_a_part_is_text_and_does_not_decide_if_the_part_is_written():
    assert render("{current}[ {foo}]", V) == ["Am {foo}"]
    assert render("{current}[ {foo} {next}]", NO_NEXT) == ["Am"]
    assert render("{current}[ {foo} {next}]", V) == ["Am {foo} F"]


@pytest.mark.parametrize("template,expected", [
    (r"\[{current}\]", "[Am]"),                                              # una barra delante, y el corchete es de verdad
    (r"{current}\[ → {next}\]", "Am[ → F]"),
    (r"{current} \[{grade}\]", "Am [vi]"),
    (r"[\[{current}\]]", "[Am]"),                                            # también dentro de una parte
    ("{current}\\\\", "Am\\"),                                               # y la barra se escribe doble
    ("{current}\\\\[ → {next}]", "Am\\ → F"),
    (r"a\b \{current} \n", r"a\b \Am \n"),                                   # una barra delante de otra cosa es una barra
    ("{current}\\", "Am\\"),                                                 # y la de al final también
])
def test_a_backslash_makes_a_bracket_a_real_one(template, expected):
    assert render(template, V) == [expected]


@pytest.mark.parametrize("template,expected", [
    ("{current}[", "Am["),                                                    # sin pareja, tal cual
    ("]{current}", "]Am"),
    ("{current}]", "Am]"),
    ("[{current}", "[Am"),                                                    # lo que lleva detrás es como si no estuviera entre corchetes
    ("{current}[ → {next}", "Am[ → F"),
    ("{current} [{next} {grade}", "Am [F vi"),
    ("[a[b]", "[ab"),                                                         # el de dentro se cierra con el único «]»; el de fuera se queda solo
    ("[a]b]", "ab]"),
    ("]a[b]", "]ab"),
    ("[[", "[["), ("]]", "]]"), ("][", "]["),
    ("[abc", "[abc"), ("{current}[ → fin", "Am[ → fin"), ("a[b[c", "a[b[c"),     # y el texto que sigue al último corchete también
])
def test_a_bracket_without_its_pair_is_written_as_it_is(template, expected):
    assert render(template, V) == [expected]


def test_a_bracket_without_its_pair_does_not_hide_that_the_tags_after_it_have_no_value():
    assert render("{current}[ → {next}", NO_NEXT) == ["Am[ →"]                  # el «[» se queda y «{next}» sin valor se escribe vacío
    assert render("[ → {next}", NO_NEXT) == ["Am"]                              # y una línea sin ningún valor no se escribe, haya o no corchete


def test_brackets_never_join_two_lines():
    assert render("{current}[\n→ {next}]", V) == ["Am[", "→ F]"]
    assert render("[{current}\n{grade}]", V) == ["[Am", "vi]"]


def test_a_line_with_tags_only_inside_parts_is_dropped_when_none_has_a_value():
    assert render("{current}\n[→ {next}][ · {in}]", NO_NEXT) == ["Am"]
    assert render("{current}\n[→ {next}][ · {in}]", V) == ["Am", "→ F · 2 pulsos"]
    assert render("{current}\nSiguiente: [{next}]", NO_NEXT) == ["Am"]       # y el texto suelto de esa línea tampoco queda solo
    assert render("{current}\nSiguiente: [{next}]", V) == ["Am", "Siguiente: F"]


def test_for_the_line_a_tag_counts_wherever_it_is_inside_a_part_or_not():
    assert render("{current}[ → {next}]", NO_NEXT) == ["Am"]
    assert render("{grade}[ → {next}]", dict(NO_NEXT, grade=None)) == ["Am"]       # ninguna tiene valor: no hay línea y sale el nombre
    assert render("{grade}[ → {next}]", dict(V, grade=None)) == ["→ F"]            # la de dentro de la parte basta para que se escriba


def test_a_line_that_is_only_parts_that_come_out_empty_leaves_no_line():
    assert render("{current}\n[ → {next}]", NO_NEXT) == ["Am"]
    assert render("{current}\n[ ]", V) == ["Am"]                                   # se escribe, pero solo queda un espacio y esas líneas no cuentan


def test_a_value_with_brackets_is_never_read_again_as_a_part():
    assert render("{current}", dict(V, current="A[b]")) == ["A[b]"]
    assert render("{current}[ → {next}]", dict(V, current="[", next="]")) == ["[ → ]"]
    assert render("[{current}]", dict(V, current="]x[")) == ["]x["]


def test_the_first_line_with_parts_is_what_a_chord_of_the_bar_row_is_written_with():
    assert render_one("{current}[ // {grade}]", {"current": "G", "grade": "V"}) == "G // V"
    assert render_one("{current}[ // {grade}]", {"current": "G", "grade": None}) == "G"
    assert render_one("{current}[ → {next}]\n{grade}", {"current": "G", "grade": "V"}) == "G"
    assert render_one("[{grade}]", {"current": "G", "grade": None}) == "G"            # sin nada que escribir, el nombre


def test_the_brackets_do_not_matter_to_the_list_of_unknown_tags():
    assert unknown_tags("[{foo}] {current}[ {Bar}]") == ["foo", "Bar"]
    assert unknown_tags("{current}[ → {next}][ // {grade}]") == []


@pytest.mark.parametrize("template,count", [
    ("{current}[ → {next}][ // {grade}]", 0), ("[a[b]]", 0), ("", 0), (None, 0), ("sin corchetes", 0),
    ("[", 1), ("]", 1), ("[a", 1), ("a]", 1), ("[[a]", 1), ("[a]]", 1), ("][", 2), ("]a[", 2), ("[[", 2), ("]]", 2), ("[a[b[c]", 2),
    (r"\[{current}\]", 0), (r"\[", 0), (r"\]", 0), (r"[\]", 1), (r"\\[a]", 0),
    ("[a\nb]", 2), ("[a]\n[b]", 0), ("{current}[\n]", 2),                           # cada línea por su cuenta
])
def test_the_brackets_that_lost_their_pair_are_counted(template, count):
    assert unpaired_brackets(template) == count


def test_a_line_of_the_template_is_read_once_and_not_on_every_frame():
    from strumming.domain import chord_template
    chord_template._parse.cache_clear()
    for _ in range(5):
        render("{current}[ → {next}]\n{grade}", V)
    info = chord_template._parse.cache_info()
    assert info.misses == 2 and info.hits == 8                                   # dos líneas, leídas una vez cada una
