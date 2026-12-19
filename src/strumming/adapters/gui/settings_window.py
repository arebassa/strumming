"""Ventana «Ajustes» (el engranaje de la barra superior): una barra lateral y, a la derecha, la página elegida.

Vista pura: recibe las páginas ya construidas. No es la ventana de «Preferencias…» (⌘,), que guarda lo de toda la aplicación (la carpeta de proyectos).

La barra lateral tiene dos tipos de fila que se distinguen a simple vista: un **grupo** (título pequeño en mayúsculas, no se puede pulsar) con sus páginas
sangradas debajo, y las **páginas sueltas** (sin sangría, bajo una línea)."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QScrollArea,
                               QStackedWidget, QVBoxLayout, QWidget)

CSS = """
QListWidget#settingsside { background: #1c1d21; border: none; border-right: 1px solid #2f3138; outline: none; padding: 10px 0; }
QListWidget#settingsside::item { color: #b4b8c2; padding: 0 18px; border-left: 3px solid transparent; }
QListWidget#settingsside::item:hover { background: #26282d; }
QListWidget#settingsside::item:selected { background: rgba(255,255,255,18); color: #ffffff; border-left: 3px solid #3b78f0; }
QLabel#pageTitle { color: #f2f3f5; font-size: 20px; font-weight: 600; }
QLabel#pageHint { color: #8d919b; }
QLabel#pageHint, QLabel#hint { color: #8d919b; font-size: 12px; }
QLabel#sectionTitle { color: #8d919b; font-size: 11px; font-weight: 600; letter-spacing: 1px; border-bottom: 1px solid #383a42; padding-bottom: 5px; }
QCheckBox { min-height: 24px; spacing: 10px; }
QFrame#section { background: transparent; border: none; }
QScrollArea#settingspage { background: transparent; border: none; }
QScrollArea#settingspage > QWidget > QWidget { background: transparent; }
"""

GROUP_ROW, PAGE_ROW, SEPARATOR_ROW = 34, 34, 21


class SettingsWindow(QDialog):
    pageChanged = Signal(str)

    def __init__(self, overlay_pages, bar_combo: QComboBox, overlay_reset: QPushButton, click: QWidget, key_page: QWidget, parent=None):
        """`overlay_pages`: [(clave, título, widget)] de la superposición (uno por elemento); `click`: el diálogo del clic, que se muestra como página;
        `key_page`: la página de la tonalidad de la canción."""
        super().__init__(parent)
        self.setWindowTitle("Ajustes")
        self.setStyleSheet(CSS)
        self.resize(900, 700)
        self.keys: list[str] = []                       # clave de cada página, en el orden de la pila
        self.titles: dict[str, str] = {}
        self.stack = QStackedWidget()
        self.side = QListWidget(); self.side.setObjectName("settingsside"); self.side.setFixedWidth(200)
        self._row_of: dict[str, int] = {}
        self._key_at: dict[int, str] = {}
        self.overlay_keys = [k for k, _t, _w in overlay_pages]

        self._group("SUPERPOSICIÓN")
        for key, title, w in overlay_pages:
            self._page(key, title, w, indent=True)
        self._separator()
        click.setWindowFlags(Qt.Widget); click.btn_close.hide(); click.setMinimumWidth(0)
        for lay in (click.layout(), click.grid_lay, click.editor.layout()):
            lay.setContentsMargins(0, 0, 0, 0)               # que todo el contenido empiece en el mismo borde que el título de la página
        click.editor.layout().setSpacing(10); click.layout().setSpacing(20); click.lbl_sel.setIndent(0)
        self._page("clic", "Clic", click, indent=False, max_width=600)
        self._page("tonalidad", "Tonalidad", key_page, indent=False, max_width=600,
                   hint="Con la tonalidad, el cuadro de acordes puede escribir el grado de cada acorde: es la etiqueta {grade} de su plantilla.")
        bar = QWidget(); form = QGridLayout(bar); form.setContentsMargins(0, 0, 0, 0); form.setHorizontalSpacing(14); form.setVerticalSpacing(10)
        form.setColumnMinimumWidth(0, 170)
        title = QLabel("VISIBILIDAD"); title.setObjectName("sectionTitle"); title.setIndent(0); title.setContentsMargins(0, 12, 0, 0); form.addWidget(title, 0, 0, 1, 2)
        form.addWidget(QLabel("Cuándo se ve"), 1, 0); form.addWidget(bar_combo, 1, 1, Qt.AlignLeft); form.setRowStretch(2, 1)
        self._page("botonera", "Botonera sobre el vídeo", bar, indent=False, hint="Los botones que aparecen sobre el vídeo para ajustar la superposición.", max_width=600)

        self.btn_reset = overlay_reset
        self.btn_close = QPushButton("Cerrar"); self.btn_close.setDefault(True); self.btn_close.clicked.connect(self.accept)
        foot = QHBoxLayout(); foot.setContentsMargins(16, 8, 16, 12)
        foot.addWidget(self.btn_reset); foot.addStretch(1); foot.addWidget(self.btn_close)
        body = QHBoxLayout(); body.setContentsMargins(0, 0, 0, 0); body.setSpacing(0)
        body.addWidget(self.side); body.addWidget(self.stack, 1)
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)
        lay.addLayout(body, 1); lay.addLayout(foot)
        self.side.currentRowChanged.connect(self._row_changed)
        self.show_tab(self.keys[0])

    # ---- construcción de la barra lateral ----
    def _group(self, text: str) -> None:
        it = QListWidgetItem(text); it.setFlags(Qt.NoItemFlags)
        f = it.font(); f.setPointSize(9); f.setBold(True); it.setFont(f); it.setForeground(Qt.darkGray)
        it.setSizeHint(QSize(0, GROUP_ROW)); self.side.addItem(it)

    def _separator(self) -> None:
        it = QListWidgetItem(); it.setFlags(Qt.NoItemFlags); it.setSizeHint(QSize(0, SEPARATOR_ROW)); self.side.addItem(it)
        line = QFrame(); line.setFixedHeight(1); line.setStyleSheet("background:#2f3138;")
        holder = QWidget(); hl = QVBoxLayout(holder); hl.setContentsMargins(18, 10, 18, 10); hl.addWidget(line)
        self.side.setItemWidget(it, holder)

    def _page(self, key: str, title: str, content: QWidget, indent: bool, hint: Optional[str] = None, max_width: Optional[int] = 600) -> None:
        it = QListWidgetItem(("      " if indent else "") + title)               # la sangría distingue las páginas de un grupo de las sueltas
        it.setSizeHint(QSize(0, PAGE_ROW)); self.side.addItem(it)
        row = self.side.row(it)
        self._row_of[key], self._key_at[row] = row, key
        self.keys.append(key); self.titles[key] = title
        head = QLabel(title); head.setObjectName("pageTitle")
        page = QWidget(); pl = QVBoxLayout(page); pl.setContentsMargins(28, 22, 28, 12); pl.setSpacing(6)
        pl.addWidget(head); pl.addSpacing(10)
        if hint:
            h = QLabel(hint); h.setObjectName("pageHint"); h.setWordWrap(True); pl.addWidget(h)
        if max_width:
            content.setFixedWidth(max_width)                         # un formulario a todo el ancho aleja cada control de su texto
        row = QHBoxLayout(); row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(content, 1, Qt.AlignTop); row.addStretch(1 if max_width else 0)      # el contenido ocupa hasta su ancho máximo, pegado a la izquierda
        pl.addLayout(row); content.show(); pl.addStretch(1)
        sa = QScrollArea(); sa.setObjectName("settingspage"); sa.setWidgetResizable(True); sa.setWidget(page)
        sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)           # si un compás tiene muchos huecos, la página se desplaza en vez de cortarse
        self.stack.addWidget(sa)

    # ---- navegación ----
    def _row_changed(self, row: int) -> None:
        key = self._key_at.get(row)
        if key is None:
            return
        self.stack.setCurrentIndex(self.keys.index(key))
        self.btn_reset.setVisible(key in self.overlay_keys)         # restablece la superposición; el clic tiene su propio «Restablecer»
        self.pageChanged.emit(key)

    def current_key(self) -> str:
        return self.keys[self.stack.currentIndex()]

    def show_tab(self, key: str) -> None:
        """Abre la página `key` («superposicion» es la primera de ese grupo)."""
        key = self.overlay_keys[0] if key == "superposicion" else key
        if key in self._row_of:
            self.side.setCurrentRow(self._row_of[key])
