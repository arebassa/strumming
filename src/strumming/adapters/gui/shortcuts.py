"""Atajos de teclado: una sola fuente (las acciones del menú) para el diálogo de ayuda y para los tooltips.

`keycaps` y `key_text` convierten un atajo de Qt en las teclas que se ven en un Mac (⌃⌥⇧⌘ + tecla). Qt llama «Ctrl» al ⌘ y
«Meta» al ⌃ en macOS."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QScrollArea, QVBoxLayout, QWidget)

MODS = {"Ctrl": "⌘", "Meta": "⌃", "Alt": "⌥", "Shift": "⇧"}
MOD_ORDER = {"⌃": 0, "⌥": 1, "⇧": 2, "⌘": 3}
KEYS = {"Left": "←", "Right": "→", "Up": "↑", "Down": "↓", "Space": "Espacio", "Backspace": "⌫", "Del": "⌦",
        "Return": "↩", "Enter": "↩", "Esc": "esc", "Tab": "⇥"}
# lo que no es una acción de menú: ratón y línea de tiempo (acción, cómo)
MOUSE = [("Ir a un punto", "clic en la línea de tiempo"), ("Bucle temporal", "⇧ + arrastrar en la línea de tiempo (se pega según «Bucles»)"),
         ("Elegir o repetir un bucle guardado", "clic o doble clic en su bloque de la franja"),
         ("Añadir un rasgueo", "doble clic en la línea de tiempo"), ("Desplazar la línea de tiempo", "rueda"),
         ("Zoom de la línea de tiempo", "⇧ + rueda"), ("Fijar el inicio de la canción", "doble clic en el vídeo (Rasgueos)"),
         ("Mover la superposición", "arrastrar sobre el vídeo"),
         ("Elegir la zona del zoom del vídeo", "⇧ + arrastrar sobre el vídeo (o la lupa y arrastrar)"),
         ("Mover el zoom del vídeo", "arrastrar el vídeo ampliado (en «Marcar acordes», ⌥ + arrastrar), o la rueda")]


def keycaps(seq: QKeySequence | str) -> list[str]:
    """Teclas de un atajo, una por cuadro: ['⇧', '⌘', 'Z']."""
    text = seq.toString(QKeySequence.PortableText) if isinstance(seq, QKeySequence) else str(seq)
    if not text:
        return []
    if text == "+":                                  # el «+» solo (sin modificadores) no se puede partir por el «+»
        return ["+"]
    parts = text.replace("++", "+PLUS").split("+")
    mods = sorted((MODS[p] for p in parts[:-1] if p in MODS), key=MOD_ORDER.get)
    k = parts[-1]
    return mods + [KEYS.get(k, "+" if k == "PLUS" else k.upper() if len(k) == 1 else k)]


def key_text(seq: QKeySequence | str) -> str:
    """Atajo en una sola cadena, como en los menús de macOS: «⇧⌘Z», «⌥←», «Espacio»."""
    caps = keycaps(seq)
    return "".join(caps) if len(caps) > 1 and len(caps[-1]) <= 1 else (" ".join(caps) if len(caps) > 1 else "".join(caps))


def tip_with_key(base: str, action) -> str:
    """Tooltip `base` con el atajo actual de `action` al final: «Deshacer (⌘Z)». Sin atajo, queda `base`."""
    s = action.shortcut() if action is not None else QKeySequence()
    kt = key_text(s) if not s.isEmpty() else ""
    return f"{base} ({kt})" if kt else base


def collect(menubar) -> list[tuple[str, list[tuple[str, list[str]]]]]:
    """[(menú, [(acción, teclas)])] de las acciones con atajo, en el orden de los menús."""
    groups = []
    for m in menubar.actions():
        menu = m.menu()
        if menu is None:
            continue
        rows = [(a.text().replace("&", ""), keycaps(a.shortcut())) for a in menu.actions() if not a.shortcut().isEmpty()]
        if rows:
            groups.append((m.text(), rows))
    return groups


def caps_widget(caps: list[str]) -> QWidget:
    f = QWidget(); l = QHBoxLayout(f); l.setContentsMargins(0, 0, 0, 0); l.setSpacing(3)
    for k in caps:
        c = QLabel(k); c.setAlignment(Qt.AlignCenter); c.setObjectName("keycap")
        l.addWidget(c)
    return f


def _row(label: str, right: QWidget) -> QWidget:
    f = QWidget(); l = QHBoxLayout(f); l.setContentsMargins(0, 3, 0, 3)
    l.addWidget(QLabel(label), 1); l.addWidget(right)
    return f


def _card(title: str, rows: list[QWidget]) -> QFrame:
    c = QFrame(); c.setObjectName("section")
    v = QVBoxLayout(c); v.setContentsMargins(14, 12, 14, 12); v.setSpacing(2)
    h = QLabel(title.upper()); h.setObjectName("sectionTitle"); v.addWidget(h)
    for r in rows:
        v.addWidget(r)
    v.addStretch(1)
    return c


class ShortcutsDialog(QDialog):
    """Ayuda de atajos: una tarjeta por menú (más ratón y línea de tiempo), con búsqueda por acción o por tecla."""

    def __init__(self, window):
        super().__init__(window)
        self.setWindowTitle("Atajos de teclado")
        self.resize(860, 720)
        self.groups = collect(window.menuBar())
        root = QVBoxLayout(self); root.setContentsMargins(16, 14, 16, 14); root.setSpacing(10)
        self.search = QLineEdit(); self.search.setPlaceholderText("Buscar una acción o una tecla…"); self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._fill)
        root.addWidget(self.search)
        sc = QScrollArea(); sc.setWidgetResizable(True); sc.setFrameShape(QFrame.NoFrame)
        self.host = QWidget(); self.host.setObjectName("flat")
        self.grid = QGridLayout(self.host); self.grid.setSpacing(12); self.grid.setContentsMargins(0, 0, 0, 0)
        sc.setWidget(self.host); root.addWidget(sc, 1)
        sc.viewport().setStyleSheet("background:transparent;")
        self.host.setStyleSheet("QWidget#flat{background:transparent;}")
        self.setStyleSheet("QLabel#keycap{background:#2a2c31;border:1px solid #44474f;border-bottom:2px solid #44474f;"
                           "border-radius:5px;padding:2px 7px;color:#eceef2;font-size:12px;font-weight:600;min-width:18px;}"
                           "QLabel#how{color:#8d919b;font-size:12px;}")
        self.cards: list[QFrame] = []
        self._fill("")

    def _fill(self, q: str):
        while self.grid.count():
            it = self.grid.takeAt(0)
            wd = it.widget()
            if wd is not None:
                wd.setParent(None); wd.deleteLater()
        q = q.strip().lower()
        self.cards = []
        for g, rows in self.groups:
            r = [(a, c) for a, c in rows if not q or q in a.lower() or q in g.lower() or q in " ".join(c).lower() or q in "".join(c).lower()]
            if r:
                self.cards.append(_card(g, [_row(a, caps_widget(c)) for a, c in r]))
        m = [x for x in MOUSE if not q or q in x[0].lower() or q in x[1].lower() or q in "ratón"]
        if m:
            def how(t):
                l = QLabel(t); l.setObjectName("how"); return l
            self.cards.append(_card("Ratón y línea de tiempo", [_row(a, how(h)) for a, h in m]))
        for n, c in enumerate(self.cards):
            self.grid.addWidget(c, n // 2, n % 2)
        self.grid.setRowStretch(len(self.cards) // 2 + 1, 1)
        if not self.cards:
            self.grid.addWidget(QLabel("Nada coincide con la búsqueda."), 0, 0)
