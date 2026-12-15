"""Tablas de la interfaz: columnas reales con su cabecera, para que título y contenido siempre queden alineados.

`RowTable` se maneja como la lista que sustituye (count, item, row, setCurrentRow…) y `RowItem` guarda una celda por columna.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QBrush
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTreeWidget, QTreeWidgetItem


class RowItem(QTreeWidgetItem):
    """Una fila: una celda de texto por columna. Los métodos sin columna actúan sobre la primera o sobre todas."""

    def __init__(self, cells, right=()):
        super().__init__([str(c) for c in cells])
        for col in right:
            self.setData(col, Qt.TextAlignmentRole, int(Qt.AlignRight | Qt.AlignVCenter))

    def cells(self) -> list[str]:
        return [super(RowItem, self).text(c) for c in range(self.columnCount())]

    def setCells(self, cells):
        for c, t in enumerate(cells):
            super().setText(c, str(t))

    def text(self, column: int | None = None) -> str:           # sin columna: toda la fila, para leerla de un vistazo
        return " ".join(self.cells()) if column is None else super().text(column)

    def setForeground(self, *args):                              # sin columna: toda la fila
        if len(args) == 1:
            for c in range(self.columnCount()):
                super().setForeground(c, QBrush(args[0]))
        else:
            super().setForeground(*args)

    def foreground(self, column: int = 0):
        return super().foreground(column)

    def data(self, *args):
        return super().data(0, *args) if len(args) == 1 else super().data(*args)

    def setData(self, *args):
        return super().setData(0, *args) if len(args) == 2 else super().setData(*args)


class RowTable(QTreeWidget):
    """Tabla de una sola selección, sin árbol, con cabecera propia."""

    def __init__(self, headers, stretch: int = 0, tooltips: dict | None = None, right=(), parent=None, resizable: bool = False):
        """`resizable`: el usuario puede arrastrar el borde entre dos cabeceras: el ancho que gana una columna lo pierde la vecina,
        así el total no cambia y la tabla siempre cabe (como en una hoja de cálculo). La columna `stretch` absorbe los cambios de
        tamaño de la tabla. La primera columna (marcador) tiene ancho fijo."""
        super().__init__(parent)
        self._stretch, self._ncols, self._fitted, self._resizable = stretch, len(headers), False, resizable
        self._busy = self._dragging = False
        self.setColumnCount(len(headers))
        self.setHeaderLabels(list(headers))
        self.setRootIsDecorated(False); self.setItemsExpandable(False); self.setUniformRowHeights(True)
        self.setSelectionMode(QAbstractItemView.SingleSelection); self.setIndentation(0)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        h = self.header(); h.setStretchLastSection(False); h.setSectionsMovable(False); h.setHighlightSections(False)
        for c in range(len(headers)):
            if resizable:
                h.setSectionResizeMode(c, QHeaderView.Fixed if c == 0 else QHeaderView.Interactive)
            else:
                h.setSectionResizeMode(c, QHeaderView.Stretch if c == stretch else QHeaderView.ResizeToContents)
        if resizable:
            h.setMinimumSectionSize(22)
            h.sectionResized.connect(self._section_resized)
            h.sectionResized.connect(lambda *_: self.updateEditorGeometries())      # los botones de las celdas siguen a su columna al instante
            h.viewport().installEventFilter(self)
        for c in right:                                          # la cabecera se alinea igual que sus celdas
            self.headerItem().setData(c, Qt.TextAlignmentRole, int(Qt.AlignRight | Qt.AlignVCenter))
        for c, tip in (tooltips or {}).items():
            self.headerItem().setToolTip(c, tip)

    def eventFilter(self, obj, ev):
        if self._resizable and obj is self.header().viewport():
            if ev.type() == QEvent.MouseButtonPress:
                self._dragging = True
            elif ev.type() == QEvent.MouseButtonRelease:
                self._dragging = False
        return super().eventFilter(obj, ev)

    def _section_resized(self, i, old, new):
        """Arrastre del usuario: el ancho que gana la columna `i` lo pierde su vecina de la derecha (la de la izquierda si es la última)."""
        if self._busy or not self._dragging:
            return
        h = self.header()
        j = i + 1 if i + 1 < self._ncols else i - 1
        if j <= 0:
            return
        d, mn = new - old, h.minimumSectionSize()
        self._busy = True
        try:
            nj = h.sectionSize(j) - d
            if nj < mn:                                          # la vecina no puede ser más estrecha: se limita el arrastre
                h.resizeSection(i, new - (mn - nj)); nj = mn
            h.resizeSection(j, nj)
        finally:
            self._busy = False

    def _fill(self):
        """La columna `stretch` ocupa lo que dejan las demás (al cambiar el tamaño de la tabla o al ajustar a los contenidos)."""
        h = self.header()
        others = sum(h.sectionSize(c) for c in range(self._ncols) if c != self._stretch)
        self._busy = True
        try:
            h.resizeSection(self._stretch, max(h.minimumSectionSize(), self.viewport().width() - others))
        finally:
            self._busy = False

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self._resizable and self._fitted:
            self._fill()

    def fit_once(self, widths: dict | None = None):
        """Con columnas ajustables: la primera vez que hay filas, cada columna toma el ancho de su contenido y «Acorde» (`stretch`) el
        resto; luego manda el usuario. `widths`: anchos fijos de columnas cuyo contenido no es texto (p. ej. botones)."""
        if self._fitted or not self.topLevelItemCount():
            return
        self._fitted = True
        self._busy = True
        try:
            for c in range(self._ncols):
                if c != self._stretch:
                    self.resizeColumnToContents(c)
            for c, wd in (widths or {}).items():
                self.setColumnWidth(c, wd)
        finally:
            self._busy = False
        self._fill()

    # --- API de lista, para que el resto del código no cambie ---
    def addItem(self, item): self.addTopLevelItem(item)
    def count(self) -> int: return self.topLevelItemCount()
    def item(self, i: int): return self.topLevelItem(i)
    def row(self, item) -> int: return self.indexOfTopLevelItem(item)
    def currentRow(self) -> int: return self.indexOfTopLevelItem(self.currentItem()) if self.currentItem() else -1

    def setCurrentRow(self, i: int):
        it = self.topLevelItem(i)
        if it is not None:
            self.setCurrentItem(it)


class SegTable(RowTable):
    """Tabla de tramos: Supr / ⌫ piden borrar el cambio de acorde elegido."""
    deleteRequested = Signal()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.deleteRequested.emit()
            return
        super().keyPressEvent(e)
