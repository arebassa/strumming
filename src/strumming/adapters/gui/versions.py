"""Ventana «Versiones anteriores…»: ver, restaurar y borrar las copias de la canción abierta. Ver «Versión anterior» en CONTEXT.md."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable

from PySide6.QtWidgets import (QAbstractItemView, QDialog, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout)

from . import finder

HEADERS = ["Fecha", "Rasgueos", "Acordes", "Con nombre", "Tipo"]
AUTO, BEFORE = "Automática", "Antes de restaurar"


class VersionsDialog(QDialog):
    """`versions` es el caso de uso `Versions`; `on_restored()` se llama tras restaurar (para recargar el análisis en pantalla)."""

    def __init__(self, parent, versions, video: Path, on_restored: Callable[[], None]):
        super().__init__(parent)
        self.setWindowTitle("Versiones anteriores")
        self.versions, self.video, self.on_restored, self.items = versions, video, on_restored, []
        info = QLabel(f"{video.name}"); info.setObjectName("muted")
        self.table = QTableWidget(0, len(HEADERS))
        self.table.setHorizontalHeaderLabels(HEADERS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows); self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers); self.table.verticalHeader().setVisible(False)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.Stretch); hh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.setShowGrid(False)
        self.table.setStyleSheet("QTableWidget{background:#1b1c20;color:#e3e5ea;border:1px solid #3a3c44;border-radius:6px;}"
                                 "QTableWidget::item:selected{background:#2f6fa8;color:#ffffff;}"
                                 "QHeaderView::section{background:#26272c;color:#9aa0ab;border:0;padding:4px;}")
        self.table.setMinimumHeight(240)
        self.lbl = QLabel(); self.lbl.setObjectName("muted")
        self.btn_restore, self.btn_delete = QPushButton("Restaurar"), QPushButton("Borrar")
        self.btn_all, self.btn_finder, close = QPushButton("Borrar todas"), QPushButton("Mostrar en Finder"), QPushButton("Cerrar")
        row = QHBoxLayout()
        for b in (self.btn_restore, self.btn_delete, self.btn_all, self.btn_finder):
            row.addWidget(b)
        row.addStretch(); row.addWidget(close)
        lay = QVBoxLayout(self); lay.setContentsMargins(18, 14, 18, 14); lay.setSpacing(8)
        lay.addWidget(info); lay.addWidget(self.table, 1); lay.addWidget(self.lbl); lay.addLayout(row)
        self.btn_restore.clicked.connect(self.restore_selected); self.btn_delete.clicked.connect(self.delete_selected)
        self.btn_all.clicked.connect(self.delete_all); self.btn_finder.clicked.connect(self.show_in_finder); close.clicked.connect(self.accept)
        self.table.itemSelectionChanged.connect(self._buttons)
        self.resize(640, 420)
        self.refresh()

    def refresh(self) -> None:
        self.items = self.versions.list(self.video)
        self.table.setRowCount(len(self.items))
        for r, v in enumerate(self.items):
            vals = [datetime.fromtimestamp(v.when).strftime("%d/%m/%Y %H:%M:%S"), v.strums, v.chords, v.named, BEFORE if v.before_restore else AUTO]
            for c, val in enumerate(vals):
                self.table.setItem(r, c, QTableWidgetItem(str(val)))
        if self.items:
            self.table.selectRow(0)
        self.lbl.setText("" if self.items else "Aún no hay versiones anteriores: la app las guarda sola mientras editas.")
        self._buttons()

    def _buttons(self) -> None:
        sel, any_ = self.selected() is not None, bool(self.items)
        self.btn_restore.setEnabled(sel); self.btn_delete.setEnabled(sel); self.btn_all.setEnabled(any_)

    def selected(self):
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        return self.items[rows[0].row()] if rows and rows[0].row() < len(self.items) else None

    def restore_selected(self) -> None:
        v = self.selected()
        if v is None:
            return
        self.versions.restore(self.video, v)
        self.on_restored()
        self.refresh()
        self.lbl.setText("Versión restaurada. La que tenías quedó guardada como «Antes de restaurar»: puedes volver a ella.")

    def delete_selected(self) -> None:
        v = self.selected()
        if v is not None and self._confirm("¿Borrar esta versión? No se puede deshacer."):
            self.versions.delete(v)
            self.refresh()

    def delete_all(self) -> None:
        if self.items and self._confirm(f"¿Borrar las {len(self.items)} versiones anteriores de esta canción? No se puede deshacer."):
            self.versions.delete_all(self.video)
            self.refresh()

    def _confirm(self, text: str) -> bool:
        return QMessageBox.question(self, "Versiones anteriores", text) == QMessageBox.Yes

    def show_in_finder(self) -> None:
        folder = self.versions.folder(self.video)
        if folder.is_dir():
            finder.show_folder(folder)
        else:
            self.lbl.setText("Aún no hay carpeta de versiones.")
