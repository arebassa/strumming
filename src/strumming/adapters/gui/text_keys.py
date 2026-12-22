r"""Teclas de edición con el cursor en un campo de texto: son del texto, no de los atajos de la ventana.

Al pulsar un atajo, Qt pregunta antes al campo con el foco (evento `ShortcutOverride`) y, si lo acepta, la tecla es suya. Los campos de
Qt solo la aceptan con ⇧+flecha si el modificador es *exactamente* «Mayús», y en el Mac las flechas llegan además con la bandera
«teclado numérico»: ⇧← y ⇧→ no se aceptaban, se los llevaban «Retroceder 5 s» y «Avanzar 5 s» y no se podía seleccionar con el teclado
(en la Letra, encima, el vídeo se movía). Aquí se aceptan las teclas de moverse y borrar, con o sin ⇧ o ⌥ y con o sin esa bandera,
cuando las recibe un campo de texto. ⌘ y ⌃ los sigue resolviendo el propio campo (⌘C, ⌘←, ⌘Z…) y el resto de los atajos, como siempre.

Lo mismo con los caracteres que se escriben con ⌥: en el teclado español `[` `]` `{` `}` `@` `#` `\` `|` llevan ⌥ y Qt solo deja a un campo
quedarse la tecla si va sola o con ⇧; con ⌥ se la llevaba el atajo de la ventana (`[` y `]` son «Sección anterior» y «Sección siguiente») y
no se podía escribir un corchete en la Letra."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QAbstractSpinBox, QApplication, QComboBox, QLineEdit, QPlainTextEdit, QTextEdit

TEXT_FIELDS = (QLineEdit, QPlainTextEdit, QTextEdit, QAbstractSpinBox)       # donde se escribe (también el número de un cuadro)
EDIT_KEYS = (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down, Qt.Key_Home, Qt.Key_End, Qt.Key_PageUp, Qt.Key_PageDown,
             Qt.Key_Backspace, Qt.Key_Delete)
COMMAND = Qt.ControlModifier | Qt.MetaModifier                              # ⌘ y ⌃ en el Mac


def is_typing() -> bool:
    """¿Está el foco donde se escribe o se elige con el teclado (campo de texto, número o desplegable)?"""
    return isinstance(QApplication.focusWidget(), TEXT_FIELDS + (QComboBox,))


def is_edit_key(ev) -> bool:
    """¿Es una tecla de moverse o borrar, sin ⌘ ni ⌃ (con o sin ⇧, ⌥ y la bandera de teclado numérico del Mac)?"""
    return ev.key() in EDIT_KEYS and not (ev.modifiers() & COMMAND)


def is_typed_char(ev) -> bool:
    """¿Es un carácter que se escribe (con ⇧ o ⌥), no un atajo con ⌘ o ⌃ ni una tecla de moverse o de función?"""
    text = ev.text()
    return bool(text) and text.isprintable() and not (ev.modifiers() & COMMAND)


class _TextKeys(QObject):
    """Filtro de la aplicación: acepta el `ShortcutOverride` de esas teclas y de los caracteres que se escriben, cuando el receptor es un campo de texto."""

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.ShortcutOverride and isinstance(obj, TEXT_FIELDS) and (is_edit_key(ev) or is_typed_char(ev)):
            ev.accept()
        return False


def install(app=None) -> None:
    """Instala el filtro, una sola vez por aplicación (cada ventana lo pide al crearse)."""
    app = app or QApplication.instance()
    if app is not None and app.findChild(_TextKeys) is None:
        app.installEventFilter(_TextKeys(app))
