"""Con el cursor en un campo de texto, las teclas de editar son del texto y no de los atajos de la ventana (sin pantalla).

Se pulsan teclas de verdad (`QTest.keyClick`), que pasan por el mismo reparto de atajos que usa Qt con el teclado. En el Mac las
flechas llegan, además de con ⇧ o ⌥, con la bandera «teclado numérico» (`Qt.KeypadModifier`): `MAC` la añade a la pulsación."""
import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QAction, QKeyEvent, QKeySequence
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit, QPlainTextEdit, QTextEdit, QVBoxLayout, QWidget

from strumming.adapters.gui import text_keys
from test_menus_layout import all_actions, make_window

MAC = Qt.KeypadModifier
SHIFT, ALT = Qt.ShiftModifier, Qt.AltModifier


@pytest.fixture
def win(tmp_path):
    w = make_window(tmp_path)                                    # el vídeo «está» en el segundo 2,13
    w.skips = []
    w.seek_orig = lambda t: w.skips.append(round(t, 2))          # a dónde manda el vídeo cada tecla
    yield w
    w.close()


def focus(w, widget):
    w.activateWindow(); QTest.qWaitForWindowActive(w)
    widget.setFocus(); QApplication.processEvents()
    assert QApplication.focusWidget() is widget                  # sin el foco de verdad la prueba no probaría nada
    return widget


def lyrics(w, text="Camino por la orilla"):
    w.set_workmode("letra")
    ed = w.letra_panel.lyrics_text
    ed.setPlainText(text)
    return focus(w, ed)


def put_cursor(ed, pos):
    c = ed.textCursor(); c.setPosition(pos); ed.setTextCursor(c)


@pytest.mark.parametrize("extra", [Qt.NoModifier, MAC], ids=["teclado", "mac"])
@pytest.mark.parametrize("key,start,selected", [(Qt.Key_Right, 0, "C"), (Qt.Key_Left, 20, "a")], ids=["derecha", "izquierda"])
def test_shift_arrows_select_text_in_the_lyrics_instead_of_skipping_the_video(win, key, start, selected, extra):
    ed = lyrics(win)
    put_cursor(ed, start)
    QTest.keyClick(ed, key, SHIFT | extra)
    assert ed.textCursor().selectedText() == selected
    assert win.skips == []


@pytest.mark.parametrize("mods", [ALT, ALT | SHIFT], ids=["alt", "alt-mayus"])
@pytest.mark.parametrize("key", [Qt.Key_Left, Qt.Key_Right], ids=["izquierda", "derecha"])
def test_the_option_skips_do_not_move_the_video_while_typing_in_the_lyrics(win, key, mods):
    ed = lyrics(win)
    put_cursor(ed, 8)
    QTest.keyClick(ed, key, mods | MAC)
    assert win.skips == []


def test_shift_arrows_also_select_in_one_line_fields(win):
    win.set_workmode("nombrar")
    ed = focus(win, win.name_edit)
    ed.setText("Am7"); ed.setCursorPosition(3)
    QTest.keyClick(ed, Qt.Key_Left, SHIFT | MAC)
    assert ed.selectedText() == "7"
    assert win.skips == []


@pytest.mark.parametrize("mods,jump", [(SHIFT, 5.0), (ALT, 1.0), (ALT | SHIFT, 0.5)], ids=["5 s", "1 s", "0,5 s"])
def test_the_skip_shortcuts_still_work_outside_text_fields(win, mods, jump):
    target = focus(win, win.btn_play)
    QTest.keyClick(target, Qt.Key_Right, mods | MAC)
    assert win.skips == [pytest.approx(2.13 + jump)]


def test_command_shortcuts_still_work_while_typing_in_the_lyrics(win):
    ed = lyrics(win)
    zoom = next(a for a in all_actions(win) if a.shortcut().toString() == "Ctrl+=")          # ⌘= acerca la línea de tiempo
    fired = []
    zoom.triggered.connect(lambda *_: fired.append(1))
    QTest.keyClick(ed, Qt.Key_Equal, Qt.ControlModifier)
    assert fired == [1]


def test_the_skip_and_start_actions_do_nothing_while_typing_in_the_lyrics_or_choosing_in_a_dropdown(win):
    ed = lyrics(win)
    acts = {a.text(): a for a in all_actions(win)}
    for field in (ed, win.letra_panel.cmb_paste_mode):                                           # un texto y un desplegable
        focus(win, field)
        for name in ("Avanzar 1 s", "Retroceder 5 s", "Ir al principio"):
            acts[name].trigger()                                                                 # con ese foco la acción no actúa
    assert win.skips == []
    focus(win, win.btn_play); acts["Avanzar 1 s"].trigger()                                      # fuera de ellos, sí
    assert win.skips == [pytest.approx(3.13)]


def override(key, mods=Qt.NoModifier):
    return QKeyEvent(QEvent.ShortcutOverride, key, mods)


@pytest.mark.parametrize("mods", [Qt.NoModifier, SHIFT, ALT, SHIFT | MAC, ALT | SHIFT | MAC], ids=["sola", "⇧", "⌥", "⇧ en el Mac", "⌥⇧ en el Mac"])
@pytest.mark.parametrize("key", [Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down, Qt.Key_Home, Qt.Key_End, Qt.Key_PageUp, Qt.Key_PageDown,
                                 Qt.Key_Backspace, Qt.Key_Delete])
def test_the_keys_that_move_or_delete_belong_to_the_text_with_shift_option_and_the_mac_flag(key, mods):
    assert text_keys.is_edit_key(override(key, mods))


@pytest.mark.parametrize("key,mods", [(Qt.Key_Left, Qt.ControlModifier), (Qt.Key_Right, Qt.ControlModifier | SHIFT | MAC),
                                      (Qt.Key_Left, Qt.MetaModifier), (Qt.Key_Z, Qt.ControlModifier), (Qt.Key_A, Qt.NoModifier),
                                      (Qt.Key_Escape, Qt.NoModifier), (Qt.Key_F5, Qt.NoModifier)],
                         ids=["⌘←", "⌘⇧→", "⌃←", "⌘Z", "una letra", "esc", "F5"])
def test_command_combinations_letters_and_function_keys_are_not_claimed_by_the_filter(key, mods):
    assert not text_keys.is_edit_key(override(key, mods))


def selected(field):
    return field.selectedText() if isinstance(field, QLineEdit) else field.textCursor().selectedText()


@pytest.mark.parametrize("kind", [QLineEdit, QPlainTextEdit, QTextEdit], ids=["una línea", "texto plano", "texto con formato"])
def test_every_kind_of_text_field_keeps_shift_arrows_even_when_a_window_shortcut_uses_them(kind):
    QApplication.instance() or QApplication([])
    text_keys.install()
    host = QWidget(); lay = QVBoxLayout(host)
    field = kind(); lay.addWidget(field)
    fired = []
    act = QAction("Saltar", host); act.setShortcut(QKeySequence("Shift+Right")); act.triggered.connect(lambda *_: fired.append(1))
    host.addAction(act)
    host.show(); QTest.qWaitForWindowActive(host)
    field.setPlainText("Camino") if kind is not QLineEdit else field.setText("Camino")
    field.setFocus(); QApplication.processEvents()
    assert QApplication.focusWidget() is field
    if kind is QLineEdit:
        field.setCursorPosition(0)
    else:
        c = field.textCursor(); c.setPosition(0); field.setTextCursor(c)
    QTest.keyClick(field, Qt.Key_Right, SHIFT | MAC)
    assert selected(field) == "C" and fired == []
    host.close()


# ───────── caracteres que se escriben con ⌥ (en el teclado español: [ ] { } @ # \ |) ─────────
def section_action(w, name):
    return next(a for a in all_actions(w) if a.text() == name)


@pytest.mark.parametrize("key,char,name", [(Qt.Key_BracketLeft, "[", "Sección anterior"), (Qt.Key_BracketRight, "]", "Sección siguiente")], ids=["[", "]"])
def test_brackets_typed_with_option_are_written_in_the_lyrics_and_do_not_jump_sections(win, key, char, name):
    ed = lyrics(win, "")
    fired = []
    section_action(win, name).triggered.connect(lambda *_: fired.append(1))
    QTest.keyClick(ed, key, ALT, -1)
    assert ed.toPlainText() == char and fired == []


@pytest.mark.parametrize("key,name", [(Qt.Key_BracketLeft, "Sección anterior"), (Qt.Key_BracketRight, "Sección siguiente")], ids=["[", "]"])
def test_the_section_shortcuts_still_work_outside_text_fields(win, key, name):
    target = focus(win, win.btn_play)
    fired = []
    section_action(win, name).triggered.connect(lambda *_: fired.append(1))
    QTest.keyClick(target, key)
    assert fired == [1]


@pytest.mark.parametrize("kind", [QLineEdit, QPlainTextEdit, QTextEdit], ids=["una línea", "texto plano", "texto con formato"])
@pytest.mark.parametrize("mods,char", [(ALT, "["), (ALT | SHIFT, "{"), (Qt.NoModifier, "[")], ids=["⌥", "⌥⇧", "sola"])
def test_every_kind_of_text_field_writes_the_character_even_when_a_window_shortcut_uses_it(kind, mods, char):
    QApplication.instance() or QApplication([])
    text_keys.install()
    host = QWidget(); lay = QVBoxLayout(host)
    field = kind(); lay.addWidget(field)
    fired = []
    act = QAction("Sección", host); act.setShortcut(QKeySequence("[")); act.triggered.connect(lambda *_: fired.append(1))
    host.addAction(act)
    host.show(); QTest.qWaitForWindowActive(host)
    field.setFocus(); QApplication.processEvents()
    ev = QKeyEvent(QEvent.KeyPress, Qt.Key_BracketLeft, mods, char)
    ov = QKeyEvent(QEvent.ShortcutOverride, Qt.Key_BracketLeft, mods, char)
    QApplication.sendEvent(field, ov)
    assert ov.isAccepted() and fired == []                                    # el campo se queda la tecla: en el Mac, ⌥ + tecla también casaba con el atajo
    QApplication.sendEvent(field, ev)
    text = field.text() if kind is QLineEdit else field.toPlainText()
    assert text == char
    host.close()


@pytest.mark.parametrize("key,text,mods", [(Qt.Key_BracketLeft, "[", ALT), (Qt.Key_BracketLeft, "[", ALT | SHIFT), (Qt.Key_Backslash, "\\", ALT)], ids=["⌥[", "⌥⇧[", "⌥\\"])
def test_the_filter_claims_printable_characters_typed_with_option_or_shift(key, text, mods):
    assert text_keys.is_typed_char(QKeyEvent(QEvent.ShortcutOverride, key, mods, text))


@pytest.mark.parametrize("key,text,mods", [(Qt.Key_BracketLeft, "[", Qt.ControlModifier), (Qt.Key_BracketLeft, "[", Qt.MetaModifier | ALT),
                                           (Qt.Key_Left, "", ALT), (Qt.Key_Left, "\uf702", ALT), (Qt.Key_Escape, "\x1b", Qt.NoModifier), (Qt.Key_F5, "", Qt.NoModifier)],
                         ids=["⌘[", "⌃⌥[", "⌥← sin texto", "⌥← texto del Mac", "esc", "F5"])
def test_the_filter_does_not_claim_commands_arrows_or_function_keys_as_typed_characters(key, text, mods):
    assert not text_keys.is_typed_char(QKeyEvent(QEvent.ShortcutOverride, key, mods, text))
