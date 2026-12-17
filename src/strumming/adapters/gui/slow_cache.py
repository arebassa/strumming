"""Ventana «Archivo ▸ Caché de ralentización…»: los vídeos ralentizados que hay en la caché, para verlos y borrarlos (PRD 0016).

Ver «Vídeo ralentizado» en CONTEXT.md. Es el caso de uso `SlowCache` con una tabla como la de «Versiones anteriores…»: una fila por vídeo
ralentizado, el total debajo y los botones Borrar, Borrar todos y Mostrar en Finder (también con clic derecho)."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QHBoxLayout, QHeaderView, QLabel, QMenu, QMessageBox, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout)

from ... import bootstrap
from ...application.slow_cache import CachedRender, SlowCache
from . import diagnostics, finder
from .overlay import speed_pct

TITLE = "Caché de ralentización"
HEADERS = ["Vídeo", "Velocidad", "Tamaño", "Fecha"]
RIGHT = (2,)                                      # columnas con el texto a la derecha
DATE = "%d/%m/%Y %H:%M"
TABLE_QSS = ("QTableWidget{background:#1b1c20;color:#e3e5ea;border:1px solid #3a3c44;border-radius:6px;}"        # el de «Versiones anteriores…»
             "QTableWidget::item:selected{background:#2f6fa8;color:#ffffff;}"
             "QHeaderView::section{background:#26272c;color:#9aa0ab;border:0;padding:4px;}")


def count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def open_dialog(win) -> None:
    """Archivo ▸ «Caché de ralentización…»."""
    SlowCacheDialog(win, bootstrap.services().slow_cache).exec()


class SlowCacheDialog(QDialog):
    """`cache` es el caso de uso `SlowCache`; `cache_dir` la carpeta de la caché (la del sistema si no se dice)."""

    def __init__(self, parent, cache: SlowCache, cache_dir: Optional[Path] = None):
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self.cache, self.cache_dir, self.shown = cache, cache_dir, []
        t = self.table = QTableWidget(0, len(HEADERS))
        t.setHorizontalHeaderLabels(HEADERS)
        t.setSelectionBehavior(QAbstractItemView.SelectRows); t.setSelectionMode(QAbstractItemView.ExtendedSelection)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers); t.verticalHeader().setVisible(False); t.setShowGrid(False)
        t.setWordWrap(False); t.setStyleSheet(TABLE_QSS); t.setMinimumHeight(260)
        hh = t.horizontalHeader()
        for c in range(len(HEADERS)):
            hh.setSectionResizeMode(c, QHeaderView.Stretch if c == 0 else QHeaderView.ResizeToContents)
        self.total = QLabel(); self.total.setObjectName("muted")
        self.status = QLabel(); self.status.setObjectName("muted")
        self.btn_delete, self.btn_all = QPushButton("Borrar"), QPushButton("Borrar todos")
        self.btn_finder, close = QPushButton("Mostrar en Finder"), QPushButton("Cerrar")
        row = QHBoxLayout()
        for b in (self.btn_delete, self.btn_all, self.btn_finder):
            row.addWidget(b)
        row.addStretch(); row.addWidget(close)
        lay = QVBoxLayout(self); lay.setContentsMargins(18, 14, 18, 14); lay.setSpacing(8)
        lay.addWidget(t, 1); lay.addWidget(self.total); lay.addWidget(self.status); lay.addLayout(row)
        self.btn_delete.clicked.connect(self.delete_selected); self.btn_all.clicked.connect(self.delete_all)
        self.btn_finder.clicked.connect(self.show_in_finder); close.clicked.connect(self.accept)
        t.itemSelectionChanged.connect(self._buttons)
        t.setContextMenuPolicy(Qt.CustomContextMenu); t.customContextMenuRequested.connect(self._context_menu)
        self.resize(720, 460)
        self.refresh()

    # ------------------------------------------------------------------ la lista
    def cells(self, r: CachedRender) -> list[str]:
        return [r.video, speed_pct(r.speed) if r.speed is not None else "—", finder.size_text(r.size),
                datetime.fromtimestamp(r.when).strftime(DATE)]

    def refresh(self) -> None:
        """Vuelve a leer la caché y la enseña; queda elegida la primera fila (como en «Versiones anteriores…»), así «Borrar» se ve desde el principio."""
        self.shown = self.cache.renders(self.cache_dir)
        t = self.table
        t.setRowCount(len(self.shown))
        for i, r in enumerate(self.shown):
            for c, text in enumerate(self.cells(r)):
                item = QTableWidgetItem(text)
                if c in RIGHT:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                t.setItem(i, c, item)
        self.total.setText(self.total_text())
        if self.shown:
            t.selectRow(0)
        self._buttons()

    def total_text(self) -> str:
        if not self.shown:
            return "No hay vídeos ralentizados en la caché."
        return f"{count(len(self.shown), 'vídeo ralentizado', 'vídeos ralentizados')} · {finder.size_text(sum(r.size for r in self.shown))}"

    def selected(self) -> list[CachedRender]:
        sel = self.table.selectionModel()
        rows = sorted(i.row() for i in sel.selectedRows()) if sel else []
        return [self.shown[i] for i in rows if i < len(self.shown)]

    def _buttons(self) -> None:
        has = bool(self.selected())
        self.btn_delete.setEnabled(has); self.btn_finder.setEnabled(has); self.btn_all.setEnabled(bool(self.shown))

    # ------------------------------------------------------------------ borrar
    def delete_selected(self) -> None:
        rows = self.selected()
        self._delete(rows, "este vídeo ralentizado" if len(rows) == 1 else f"{len(rows)} vídeos ralentizados")

    def delete_all(self) -> None:
        rows = list(self.shown)
        self._delete(rows, "el vídeo ralentizado" if len(rows) == 1 else f"los {len(rows)} vídeos ralentizados")

    def _delete(self, rows: list[CachedRender], what: str) -> None:
        """Pregunta (cuántos y cuánto liberan) y borra; después vuelve a leer la caché y dice qué se borró."""
        if not rows:
            return
        again = "Se puede volver a ralentizar." if len(rows) == 1 else "Se pueden volver a ralentizar."
        if QMessageBox.question(self, TITLE, f"¿Borrar {what} ({finder.size_text(sum(r.size for r in rows))})? {again}") != QMessageBox.Yes:
            return
        done = self.cache.delete(rows, self.cache_dir)
        freed = sum(r.size for r in done)
        diagnostics.LOG.add("acción", f"borrar {count(len(done), 'vídeo ralentizado', 'vídeos ralentizados')} de la caché ({freed} bytes)")
        self.refresh()
        self.status.setText(self.done_text(done, freed))

    @staticmethod
    def done_text(done: list[CachedRender], freed: int) -> str:
        if not done:
            return "No se borró nada: esos vídeos ya no estaban."
        what = "Borrado 1 vídeo ralentizado" if len(done) == 1 else f"Borrados {len(done)} vídeos ralentizados"
        return f"{what} · {finder.size_text(freed)} liberados."

    # ------------------------------------------------------------------ Finder y clic derecho
    def show_in_finder(self) -> None:
        finder.reveal_all([r.path for r in self.selected()])

    def _context_menu(self, pos) -> None:
        """Clic derecho sobre un vídeo ralentizado: Borrar y Mostrar en Finder (por si no se ven los botones de abajo)."""
        n = len(self.selected())
        menu = QMenu(self.table)
        delete = menu.addAction("Borrar" if n <= 1 else f"Borrar {n} vídeos")
        delete.setEnabled(n > 0); delete.triggered.connect(self.delete_selected)
        show = menu.addAction("Mostrar en Finder")
        show.setEnabled(n > 0); show.triggered.connect(self.show_in_finder)
        self.open_menu(menu, self.table.viewport().mapToGlobal(pos))

    def open_menu(self, menu: QMenu, pos) -> None:
        menu.exec(pos)
