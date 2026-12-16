"""Diálogo «Ajustes del clic»: una rejilla con un hueco por cada posición del compás y un editor del hueco elegido."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QAbstractButton, QButtonGroup, QComboBox, QDialog, QFrame, QHBoxLayout, QLabel, QPushButton,
                               QSizePolicy, QSpinBox, QVBoxLayout)

from ...domain.click import SILENCE, SOUND_LABELS, SOUNDS, ClickSettings

LETTER = {"clic": "C", "madera": "M", "cencerro": "Ce", "pitido": "P", SILENCE: "–"}
SUB_NAMES = {1: [""], 2: ["", "y"], 3: ["", "y", "a"], 4: ["", "e", "y", "a"]}


def sub_name(subs: int, s: int, beat: int) -> str:
    names = SUB_NAMES.get(subs)
    return (str(beat) if s == 0 else names[s]) if names else (str(beat) if s == 0 else str(s + 1))


class CellButton(QAbstractButton):
    """Un hueco del compás: la letra de su sonido y una barra con su volumen. Apagado si es «Silencio»."""

    def __init__(self, sound: str, volume: int, parent=None):
        super().__init__(parent)
        self.sound, self.volume = sound, volume
        self.setCheckable(True)
        self.setMinimumSize(38, 52); self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)

    def sizeHint(self):
        return QSize(44, 52)

    def set_cell(self, sound: str, volume: int):
        self.sound, self.volume = sound, volume
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        on = self.sound != SILENCE and self.volume > 0
        p.setPen(QPen(QColor("#5b8def") if self.isChecked() else QColor("#3a3c44"), 2 if self.isChecked() else 1))
        p.setBrush(QColor("#2a2c31") if on else QColor("#1e2024"))
        p.drawRoundedRect(r, 6, 6)
        bar = QRectF(r.left() + 5, r.bottom() - 11, r.width() - 10, 6)             # barra de volumen
        p.setPen(Qt.NoPen); p.setBrush(QColor("#17181b")); p.drawRoundedRect(bar, 3, 3)
        if on:
            p.setBrush(QColor("#3b78f0"))
            p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * self.volume / 100, bar.height()), 3, 3)
        f = QFont(self.font()); f.setPointSize(13); f.setBold(True); p.setFont(f)
        p.setPen(QColor("#d7d9de") if on else QColor("#5d6068"))
        p.drawText(QRectF(r.left(), r.top() + 2, r.width(), r.height() - 14), Qt.AlignCenter, LETTER.get(self.sound, "?"))


class ClickDialog(QDialog):
    """Edita una copia de los ajustes y avisa de cada cambio; no guarda nada por sí mismo.

    Señales: `edited(ClickSettings)` tras cada cambio; `previewRequested(sonido, volumen)`; `resetRequested()` (volver a la
    preferencia global); `defaultRequested(ClickSettings)` (fijar lo que se ve como preferencia global)."""
    edited = Signal(object)
    previewRequested = Signal(str, int)
    resetRequested = Signal()
    defaultRequested = Signal(object)

    def __init__(self, settings: ClickSettings, has_grid: bool = True, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Ajustes del clic")
        self.has_grid = has_grid
        self.s = settings.copy()
        self.sel = 0
        self.buttons: list[CellButton] = []
        self._loading = False
        self.setMinimumWidth(700)
        root = QVBoxLayout(self); root.setSpacing(10)
        self.lbl_info = QLabel(); self.lbl_info.setWordWrap(True); self.lbl_info.setObjectName("hint")
        root.addWidget(self.lbl_info)
        self.grid_box = QFrame(); self.grid_box.setObjectName("section")
        self.grid_lay = QHBoxLayout(self.grid_box); self.grid_lay.setContentsMargins(10, 10, 10, 10); self.grid_lay.setSpacing(10)
        root.addWidget(self.grid_box)
        self.group = QButtonGroup(self); self.group.setExclusive(True)
        self.group.idClicked.connect(self._choose)
        # editor del hueco elegido
        ed = QFrame(); ed.setObjectName("section"); self.editor = ed
        el = QVBoxLayout(ed); el.setContentsMargins(10, 10, 10, 10); el.setSpacing(8)
        self.lbl_sel = QLabel(); self.lbl_sel.setObjectName("sectionTitle")
        el.addWidget(self.lbl_sel)
        row = QHBoxLayout(); row.setSpacing(8)
        self.cmb_sound = QComboBox()
        for s in SOUNDS:
            self.cmb_sound.addItem(SOUND_LABELS[s], s)
        self.cmb_sound.setToolTip("Sonido de este hueco. «Silencio» no suena")
        self.spin_vol = QSpinBox(); self.spin_vol.setRange(0, 100); self.spin_vol.setSuffix(" %"); self.spin_vol.setFixedWidth(96)
        self.spin_vol.setToolTip("Volumen de este hueco (independiente del volumen del vídeo)")
        self.btn_try = QPushButton("Probar"); self.btn_try.setToolTip("Oír este hueco ahora")
        row.addWidget(QLabel("Sonido")); row.addWidget(self.cmb_sound, 1); row.addWidget(QLabel("Volumen")); row.addWidget(self.spin_vol)
        row.addWidget(self.btn_try)
        el.addLayout(row)
        row2 = QHBoxLayout(); row2.setSpacing(8)
        self.btn_all_beats = QPushButton("Aplicar a todos los pulsos")
        self.btn_all_beats.setToolTip("Copia el sonido y el volumen del hueco elegido a todos los pulsos del compás")
        self.btn_all_subs = QPushButton("Aplicar a todas las subdivisiones")
        self.btn_all_subs.setToolTip("Copia el sonido y el volumen del hueco elegido a todas las subdivisiones del compás")
        row2.addWidget(self.btn_all_beats); row2.addWidget(self.btn_all_subs)
        el.addLayout(row2)
        root.addWidget(ed)
        foot = QHBoxLayout(); foot.setSpacing(8)
        self.btn_reset = QPushButton("Restablecer"); self.btn_reset.setToolTip("Vuelve a la preferencia global (los ajustes predeterminados)")
        self.btn_default = QPushButton("Usar como predeterminado")
        self.btn_default.setToolTip("Guarda lo que ves como preferencia global: la usarán las canciones que no tengan ajustes propios")
        self.btn_close = QPushButton("Cerrar"); self.btn_close.setDefault(True); self.btn_close.clicked.connect(self.accept)
        foot.addWidget(self.btn_reset); foot.addWidget(self.btn_default); foot.addStretch(1); foot.addWidget(self.btn_close)
        root.addLayout(foot)
        root.addStretch(1)                                  # el espacio que sobre queda abajo, no repartido entre las tarjetas
        self.cmb_sound.currentIndexChanged.connect(self._sound_changed)
        self.spin_vol.valueChanged.connect(self._volume_changed)
        self.btn_try.clicked.connect(lambda: self.previewRequested.emit(self.s.cells[self.sel].sound, self.s.cells[self.sel].volume))
        self.btn_all_beats.clicked.connect(lambda: self._apply_to(sub=False))
        self.btn_all_subs.clicked.connect(lambda: self._apply_to(sub=True))
        self.btn_reset.clicked.connect(self.resetRequested.emit)
        self.btn_default.clicked.connect(lambda: self.defaultRequested.emit(self.s.copy()))
        self.set_settings(self.s)

    # ---- contenido ----
    def set_settings(self, s: ClickSettings, keep: bool = True, has_grid: Optional[bool] = None):
        """Muestra `s` (p. ej. tras «Restablecer»). Reconstruye la rejilla si cambió su forma; `has_grid` cambia si la canción tiene cuadrícula."""
        if has_grid is not None:
            self.has_grid = has_grid
        self.s = s.copy()
        self.sel = min(self.sel, len(self.s.cells) - 1) if keep else 0
        self._build()
        self._load_editor()

    def _build(self):
        while self.grid_lay.count():
            it = self.grid_lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.setParent(None); w.deleteLater()
        for b in self.buttons:
            self.group.removeButton(b)
        self.buttons = []
        beats, subs = self.s.beats, self.s.subs
        self.lbl_info.setText(
            f"Compás de {beats} pulsos × {subs} subdivisiones = {beats * subs} huecos. Elige un hueco para cambiar su sonido y su "
            f"volumen; la barra azul es el volumen." if self.has_grid else
            "⚠ Esta canción aún no tiene cuadrícula (tempo): analiza los rasgueos o fíjala para poder configurar el clic.")
        for b in range(beats):
            col = QVBoxLayout(); col.setSpacing(4)
            cells = QHBoxLayout(); cells.setSpacing(3)
            names = QHBoxLayout(); names.setSpacing(3)
            for s in range(subs):
                i = b * subs + s
                c = self.s.cells[i]
                btn = CellButton(c.sound, c.volume)
                btn.setToolTip(f"Pulso {b + 1}" + ("" if s == 0 else f" · subdivisión «{sub_name(subs, s, b + 1)}»"))
                self.group.addButton(btn, i); self.buttons.append(btn); cells.addWidget(btn)
                lab = QLabel(sub_name(subs, s, b + 1)); lab.setAlignment(Qt.AlignCenter)
                lab.setObjectName("hint" if s else "sectionTitle"); names.addWidget(lab)
            col.addLayout(cells); col.addLayout(names)
            holder = QFrame(); holder.setLayout(col)
            self.grid_lay.addWidget(holder, subs)
        for w in (self.grid_box, self.editor, self.btn_reset, self.btn_default):
            w.setEnabled(self.has_grid)
        self.buttons[self.sel].setChecked(True)
        self.btn_all_subs.setEnabled(self.has_grid and subs > 1)

    def _load_editor(self):
        self._loading = True
        c = self.s.cells[self.sel]
        self.cmb_sound.setCurrentIndex(SOUNDS.index(c.sound)); self.spin_vol.setValue(c.volume)
        b, s = divmod(self.sel, self.s.subs)
        self.lbl_sel.setText(f"Hueco elegido: pulso {b + 1}" + ("" if s == 0 else f" · subdivisión «{sub_name(self.s.subs, s, b + 1)}»"))
        self._loading = False

    def _choose(self, i: int):
        self.sel = i
        self._load_editor()

    def _refresh(self):
        for btn, c in zip(self.buttons, self.s.cells):
            btn.set_cell(c.sound, c.volume)

    def _sound_changed(self):
        if self._loading:
            return
        self.s.cells[self.sel].sound = self.cmb_sound.currentData()
        self._refresh(); self.edited.emit(self.s.copy())

    def _volume_changed(self, v):
        if self._loading:
            return
        self.s.cells[self.sel].volume = int(v)
        self._refresh(); self.edited.emit(self.s.copy())

    def _apply_to(self, sub: bool):
        src = self.s.cells[self.sel]
        for i, c in enumerate(self.s.cells):
            if (i % self.s.subs != 0) == sub:
                c.sound, c.volume = src.sound, src.volume
        self._refresh(); self._load_editor(); self.edited.emit(self.s.copy())
