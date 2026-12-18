"""Ventana «Archivo ▸ Caché de ralentización…»: los vídeos ralentizados que hay en la caché, para verlos y borrarlos (PRD 0016).

Ver «Vídeo ralentizado» y «Obsoleto» en CONTEXT.md. Es el caso de uso `SlowCache` con una tabla como la de «Versiones anteriores…»: una fila por vídeo
ralentizado (proyecto, vídeo, velocidad, calidad, tamaño, fecha y estado), el total y la ruta de lo elegido debajo, y los botones Borrar, Borrar todos,
Borrar obsoletos y Mostrar en Finder (también con clic derecho). Los del vídeo abierto salen arriba, con un punto y otro fondo; el que suena lo dice."""
from __future__ import annotations

from datetime import datetime
from html import escape
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QHBoxLayout, QHeaderView, QLabel, QMenu, QMessageBox, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout)

from ... import bootstrap
from ...application.slow_cache import CachedRender, SlowCache
from ...domain import quality as Q
from ...domain.slow_cache import CHANGED, GONE, UNKNOWN, VALID
from . import diagnostics, finder
from .overlay import speed_pct

TITLE = "Caché de ralentización"
HEADERS = ["Proyecto", "Vídeo", "Velocidad", "Calidad", "Tamaño", "Fecha", "Estado"]
PROJECT_WIDTH = 190                               # ancho de partida de «Proyecto» (se puede cambiar arrastrando); «Vídeo» se lleva el resto
RIGHT = (4,)                                      # columnas con el texto a la derecha
STATE_COL = 6
DATE = "%d/%m/%Y %H:%M"
NONE = "—"
STATE = {VALID: "Vigente", CHANGED: "Obsoleto · su vídeo ha cambiado", GONE: "Obsoleto · su vídeo ya no está", UNKNOWN: "Sin datos"}
STATE_COLOR = {VALID: "#8fcf9a", CHANGED: "#e5a45c", GONE: "#e5a45c", UNKNOWN: "#8d919b"}      # el ámbar y el gris ya son los del tema
REASON = {GONE: "ya no existe: el vídeo se movió o se borró", CHANGED: "el vídeo ha cambiado"}
NO_ORIGIN = "Se hizo antes de que la app anotase de qué vídeo salía."
LOADED_BG = "#1d2a40"                              # el fondo de los vídeos ralentizados del vídeo abierto
LOADED_TIP = "Del vídeo que tienes abierto."
TABLE_QSS = ("QTableWidget{background:#1b1c20;color:#e3e5ea;border:1px solid #3a3c44;border-radius:6px;}"        # el de «Versiones anteriores…»
             "QTableWidget::item:selected{background:#2f6fa8;color:#ffffff;}"
             "QHeaderView::section{background:#26272c;color:#9aa0ab;border:0;padding:4px;}")


def count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def open_dialog(win) -> None:
    """Archivo ▸ «Caché de ralentización…»: con el vídeo abierto y el archivo que suena ahora (el del reproductor), si los hay."""
    source = win.player.source()
    playing = Path(source.toLocalFile()) if not source.isEmpty() else None
    SlowCacheDialog(win, bootstrap.services().slow_cache, projects_root=bootstrap.projects_root(), loaded=win.video, playing=playing).exec()


class SlowCacheDialog(QDialog):
    """`cache` es el caso de uso `SlowCache`; `cache_dir` la carpeta de la caché (la del sistema si no se dice), `projects_root` la carpeta de
    proyectos (para decir el proyecto de cada vídeo), `loaded` el vídeo abierto y `playing` el archivo que suena ahora."""

    def __init__(self, parent, cache: SlowCache, cache_dir: Optional[Path] = None, projects_root: Optional[Path] = None,
                 loaded: Optional[Path] = None, playing: Optional[Path] = None):
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self.cache, self.cache_dir, self.projects_root, self.shown = cache, cache_dir, projects_root, []
        self.loaded, self.playing = loaded, playing
        t = self.table = QTableWidget(0, len(HEADERS))
        t.setHorizontalHeaderLabels(HEADERS)
        t.setSelectionBehavior(QAbstractItemView.SelectRows); t.setSelectionMode(QAbstractItemView.ExtendedSelection)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers); t.verticalHeader().setVisible(False); t.setShowGrid(False)
        t.setWordWrap(False); t.setStyleSheet(TABLE_QSS); t.setMinimumHeight(260)
        hh = t.horizontalHeader()
        for c in range(len(HEADERS)):
            hh.setSectionResizeMode(c, QHeaderView.Stretch if c == 1 else QHeaderView.Interactive if c == 0 else QHeaderView.ResizeToContents)
        t.setColumnWidth(0, PROJECT_WIDTH)
        self.total = QLabel(); self.total.setObjectName("muted")
        self.path_line = QLabel(); self.path_line.setObjectName("muted"); self.path_line.setTextFormat(Qt.RichText)
        self.path_line.setWordWrap(True); self.path_line.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.status = QLabel(); self.status.setObjectName("muted")
        self.btn_delete, self.btn_all = QPushButton("Borrar"), QPushButton("Borrar todos")
        self.btn_old, self.btn_finder, close = QPushButton("Borrar obsoletos"), QPushButton("Mostrar en Finder"), QPushButton("Cerrar")
        row = QHBoxLayout()
        for b in (self.btn_delete, self.btn_all, self.btn_old, self.btn_finder):
            row.addWidget(b)
        row.addStretch(); row.addWidget(close)
        lay = QVBoxLayout(self); lay.setContentsMargins(18, 14, 18, 14); lay.setSpacing(8)
        lay.addWidget(t, 1); lay.addWidget(self.total); lay.addWidget(self.path_line); lay.addWidget(self.status); lay.addLayout(row)
        self.btn_delete.clicked.connect(self.delete_selected); self.btn_all.clicked.connect(self.delete_all)
        self.btn_old.clicked.connect(self.delete_obsolete); self.btn_finder.clicked.connect(self.show_in_finder); close.clicked.connect(self.accept)
        t.itemSelectionChanged.connect(self._buttons)
        t.setContextMenuPolicy(Qt.CustomContextMenu); t.customContextMenuRequested.connect(self._context_menu)
        self.resize(1000, 520)
        self.refresh()

    # ------------------------------------------------------------------ la lista
    def is_playing(self, r: CachedRender) -> bool:
        """¿Es el archivo que suena ahora?"""
        return self.playing is not None and r.path.resolve() == self.playing.resolve()

    def cells(self, r: CachedRender) -> list[str]:
        return [r.project.name if r.project is not None else NONE, ("● " if r.of_loaded else "") + r.video,
                speed_pct(r.speed) if r.speed is not None else NONE, Q.LABELS.get(r.quality, r.quality) if r.quality else NONE,
                finder.size_text(r.size), datetime.fromtimestamp(r.when).strftime(DATE),
                STATE[r.state] + (" · suena ahora" if self.is_playing(r) else "")]

    def refresh(self) -> None:
        """Vuelve a leer la caché y la enseña; queda elegida la primera fila (como en «Versiones anteriores…»), así «Borrar» y la ruta se ven desde el principio."""
        self.shown = self.cache.renders(self.cache_dir, self.projects_root, self.loaded)
        t = self.table
        t.setRowCount(len(self.shown))
        for i, r in enumerate(self.shown):
            tip = (str(r.source) if r.source is not None else NO_ORIGIN) + (f"\n{LOADED_TIP}" if r.of_loaded else "")
            for c, text in enumerate(self.cells(r)):
                item = QTableWidgetItem(text)
                item.setToolTip(tip)
                if c in RIGHT:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if c == STATE_COL:
                    item.setForeground(QBrush(QColor(STATE_COLOR[r.state])))
                if r.of_loaded:
                    item.setBackground(QBrush(QColor(LOADED_BG)))
                t.setItem(i, c, item)
        self.total.setText(self.total_text())
        if self.shown:
            t.selectRow(0)
        self._buttons()

    def total_text(self) -> str:
        if not self.shown:
            return "No hay vídeos ralentizados en la caché."
        old = self.obsolete()
        text = f"{count(len(self.shown), 'vídeo ralentizado', 'vídeos ralentizados')} · {finder.size_text(sum(r.size for r in self.shown))}"
        return text + (f" · {count(len(old), 'obsoleto', 'obsoletos')} ({finder.size_text(sum(r.size for r in old))})" if old else "")

    def obsolete(self) -> list[CachedRender]:
        return [r for r in self.shown if r.obsolete]

    def selected(self) -> list[CachedRender]:
        sel = self.table.selectionModel()
        rows = sorted(i.row() for i in sel.selectedRows()) if sel else []
        return [self.shown[i] for i in rows if i < len(self.shown)]

    def _buttons(self) -> None:
        rows = self.selected()
        self.btn_delete.setEnabled(bool(rows)); self.btn_finder.setEnabled(bool(rows))
        self.btn_all.setEnabled(bool(self.shown)); self.btn_old.setEnabled(bool(self.obsolete()))
        self.path_line.setText(self.path_text(rows))

    @staticmethod
    def path_text(rows: list[CachedRender]) -> str:
        """La ruta de la carpeta de lo elegido: la del proyecto si el vídeo estaba en uno; con el motivo, si ya no existe o ha cambiado."""
        if not rows:
            return "Elige un vídeo ralentizado (⌘ o ⇧ para varios): aquí verás su ruta y podrás borrarlo."
        folders = {r.folder for r in rows if r.folder is not None}
        if len(folders) > 1:
            return f"La selección abarca {len(folders)} rutas distintas."
        known = next((r for r in rows if r.folder is not None), None)
        if known is None:
            return "Ruta: desconocida (se hizo antes de que la app anotase de qué vídeo salía)."
        label = "Proyecto" if known.project is not None else "Carpeta del vídeo"
        text = f"{label}: <b>{escape(str(known.folder))}</b>"
        reason = REASON.get(known.state)
        return text + (f' <span style="color:{STATE_COLOR[known.state]}">· {reason}</span>' if reason else "")

    # ------------------------------------------------------------------ borrar
    def delete_selected(self) -> None:
        rows = self.selected()
        self._delete(rows, "este vídeo ralentizado" if len(rows) == 1 else f"{len(rows)} vídeos ralentizados")

    def delete_all(self) -> None:
        rows = list(self.shown)
        self._delete(rows, "el vídeo ralentizado" if len(rows) == 1 else f"los {len(rows)} vídeos ralentizados")

    def delete_obsolete(self) -> None:
        rows = self.obsolete()
        self._delete(rows, "el vídeo ralentizado obsoleto" if len(rows) == 1 else f"los {len(rows)} obsoletos")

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
        self.status.setText(self.done_text(done, freed, len(rows)))

    @staticmethod
    def done_text(done: list[CachedRender], freed: int, asked: int) -> str:
        if not done:
            return "No se borró nada: esos vídeos ya no estaban o no se pudieron borrar."
        what = "Borrado 1 vídeo ralentizado" if len(done) == 1 else f"Borrados {len(done)} vídeos ralentizados"
        text = f"{what} · {finder.size_text(freed)} liberados."
        return text + (f" {count(asked - len(done), 'más ya no estaba o no se pudo borrar', 'más ya no estaban o no se pudieron borrar')}." if asked > len(done) else "")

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
