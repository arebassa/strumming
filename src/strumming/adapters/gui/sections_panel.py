"""Panel «Secciones»: lista de las secciones de la canción, navegación y guardar el bucle como sección.

Es una vista: no conoce el análisis ni el reproductor; la ventana (`sections.py`) le da los datos y recibe sus señales."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QLabel, QMenu, QPushButton, QVBoxLayout

from ...domain.sections import Section, color_slots, describe
from .panels import Panel
from .tables import RowItem, RowTable
from .widgets import hbox

PALETTE = ("#4f8cff", "#3fbf8f", "#d98a3d", "#b266e0", "#e0627a", "#5bc0cf", "#c9b43c", "#8fa3b8")


def section_color(slot: int) -> QColor:
    return QColor(PALETTE[slot % len(PALETTE)])


class SectionsPanel(Panel):
    EXPOSED = ("sections_table", "btn_save_section", "btn_prev_section", "btn_next_section")
    saveRequested = Signal()
    clicked = Signal(int)            # índice en la lista ordenada
    activated = Signal(int)          # doble clic: practicarla en bucle
    prevRequested = Signal()
    nextRequested = Signal()
    renameRequested = Signal(int)
    adjustRequested = Signal(int)
    deleteRequested = Signal(int)

    def __init__(self):
        super().__init__()
        self.sections_table = RowTable(["Sección", "Compases"], stretch=0)
        self.sections_table.setMinimumHeight(96)
        self.sections_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.sections_table.itemClicked.connect(lambda it, *_: self.clicked.emit(self.sections_table.indexOfTopLevelItem(it)))
        self.sections_table.itemDoubleClicked.connect(lambda it, *_: self.activated.emit(self.sections_table.indexOfTopLevelItem(it)))
        self.sections_table.customContextMenuRequested.connect(self._menu)
        self.btn_prev_section = QPushButton("◀ Anterior"); self.btn_next_section = QPushButton("Siguiente ▶")
        self.btn_prev_section.setToolTip("Ir a la sección anterior ( [ )")
        self.btn_next_section.setToolTip("Ir a la sección siguiente ( ] )")
        self.btn_prev_section.clicked.connect(self.prevRequested); self.btn_next_section.clicked.connect(self.nextRequested)
        self.hint = QLabel(""); self.hint.setObjectName("hint"); self.hint.setWordWrap(True)
        self.btn_save_section = QPushButton("Guardar el bucle como sección…")
        self.btn_save_section.clicked.connect(self.saveRequested)
        self.empty = QLabel("Aún no hay secciones. Marca un bucle (Mayús+arrastrar) y guárdalo.")
        self.empty.setObjectName("hint"); self.empty.setWordWrap(True)
        self.help = QLabel("Clic: ir al inicio · doble clic: practicarla en bucle · clic derecho: renombrar, ajustar o borrar")
        self.help.setObjectName("hint"); self.help.setWordWrap(True)
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(6)
        lay.addWidget(self.empty); lay.addWidget(self.sections_table, 1)
        lay.addLayout(hbox(self.btn_prev_section, self.btn_next_section))
        lay.addWidget(self.hint); lay.addWidget(self.btn_save_section); lay.addWidget(self.help)
        self._rows: list[Section] = []
        self.set_sections([])

    def set_sections(self, sections: list[Section], current: Optional[Section] = None) -> None:
        """Las filas, en el orden en que vienen (la ventana las da por instante: las de compases y las de segundos juntas)."""
        secs = list(sections)
        self._rows = secs
        t = self.sections_table
        t.blockSignals(True)
        t.clear()
        t.setHeaderLabels(["Sección", "Tramo" if any(s.timed for s in secs) else "Compases"])     # una en segundos no tiene compases
        for s, slot in zip(secs, color_slots(secs)):
            it = RowItem([s.name, describe(s).replace("compases ", "").replace("compás ", "")])
            it.setForeground(0, section_color(slot))
            t.addTopLevelItem(it)
            if s is current:
                t.setCurrentItem(it)
        t.blockSignals(False)
        t.setVisible(bool(secs)); self.empty.setVisible(not secs)
        self.btn_prev_section.setEnabled(bool(secs)); self.btn_next_section.setEnabled(bool(secs))

    def mark_current(self, section: Optional[Section]) -> None:
        """Resalta la sección que suena ahora (sin disparar clics)."""
        t = self.sections_table
        t.blockSignals(True)
        if section is None or section not in self._rows:
            t.setCurrentItem(None)
        else:
            t.setCurrentItem(t.topLevelItem(self._rows.index(section)))
        t.blockSignals(False)

    def set_save_state(self, enabled: bool, text: str) -> None:
        """Estado del botón de guardar y el texto que explica qué se guardaría o por qué no se puede."""
        self.btn_save_section.setEnabled(enabled)
        self.hint.setText(text)

    def _menu(self, pos) -> None:
        i = self.sections_table.indexOfTopLevelItem(self.sections_table.itemAt(pos))
        if i < 0:
            return
        m = QMenu(self)
        ren, adj, rm = m.addAction("Renombrar…"), m.addAction("Ajustar compases…"), m.addAction("Borrar")
        act = m.exec(self.sections_table.viewport().mapToGlobal(pos))
        if act is ren:
            self.renameRequested.emit(i)
        elif act is adj:
            self.adjustRequested.emit(i)
        elif act is rm:
            self.deleteRequested.emit(i)
