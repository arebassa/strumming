"""Paneles del modo «Pulso» (el panel de opciones de la derecha): el metrónomo y, en las fases siguientes, el plan, la tarjeta de audio,
el objetivo y las tomas.

Son vistas: no conocen la sesión de audio ni los casos de uso; avisan con señales y se rellenan con `set_*`."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QCheckBox, QDoubleSpinBox, QGridLayout, QHBoxLayout, QLabel, QSpinBox, QVBoxLayout

from ...domain.metronome import BEATS_RANGE, MAX_BPM, MIN_BPM, SUBS_RANGE
from .panels import Panel
from .widgets import shrinkable

LINK = "#7fb0ff"            # el color va en línea: la paleta no llega a un enlace bajo la hoja de estilos


def link(href: str, text: str) -> str:
    return f'<a href="{href}" style="color:{LINK};text-decoration:none">{text}</a>'          # enlaces, no botones: sin cajas con borde


class MetronomePanel(Panel):
    """Sección «Metrónomo»: tempo, compás, los sonidos del clic y la cuenta atrás."""
    bpmChanged = Signal(float)
    meterChanged = Signal()                      # cambió el número de pulsos o de subdivisiones
    countInToggled = Signal(bool)
    soundsRequested = Signal()
    EXPOSED = ()

    def __init__(self, bpm: float = 80.0, beats: int = 4, subs: int = 2, count_in: bool = True):
        super().__init__()
        self.spin_bpm = QDoubleSpinBox(); self.spin_bpm.setRange(MIN_BPM, MAX_BPM); self.spin_bpm.setDecimals(1); self.spin_bpm.setValue(bpm)
        self.spin_beats = QSpinBox(); self.spin_beats.setRange(*BEATS_RANGE); self.spin_beats.setValue(beats)
        self.spin_subs = QSpinBox(); self.spin_subs.setRange(*SUBS_RANGE); self.spin_subs.setValue(subs)
        shrinkable(self.spin_bpm, self.spin_beats, self.spin_subs, minw=62)
        self.lbl_sounds = QLabel(link("sounds", "Sonidos del clic…")); self.lbl_sounds.setTextFormat(Qt.RichText)
        self.lbl_sounds.setCursor(Qt.PointingHandCursor)
        self.lbl_sounds.setToolTip("Un sonido y un volumen para cada hueco del compás: acentuar un pulso, callar las «y»…")
        self.chk_count_in = QCheckBox("Cuenta atrás de 1 compás"); self.chk_count_in.setChecked(count_in)
        self.chk_count_in.setToolTip("Antes de la toma suena un compás de clics para entrar en el pulso; lo que toques durante él no cuenta")
        gr = QGridLayout(); gr.setSpacing(6)
        for col, (text, tip, w) in enumerate((("BPM", "Pulsos por minuto", self.spin_bpm), ("Pulsos", "Pulsos por compás", self.spin_beats),
                                              ("Subdiv.", "Subdivisiones por pulso", self.spin_subs))):
            lb = QLabel(text); lb.setToolTip(tip); w.setToolTip(tip)
            gr.addWidget(lb, 0, col); gr.addWidget(w, 1, col)
        row = QHBoxLayout(); row.setSpacing(14); row.addWidget(self.lbl_sounds); row.addWidget(self.chk_count_in); row.addStretch(1)
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(8)
        lay.addLayout(gr); lay.addLayout(row)
        self.spin_bpm.valueChanged.connect(self.bpmChanged)
        self.spin_beats.valueChanged.connect(lambda *_: self.meterChanged.emit())
        self.spin_subs.valueChanged.connect(lambda *_: self.meterChanged.emit())
        self.chk_count_in.toggled.connect(self.countInToggled)
        self.lbl_sounds.linkActivated.connect(lambda _href: self.soundsRequested.emit())

    # ------------------------------------------------------------------ estado
    def set_locked(self, locked: bool, reason: str = "") -> None:
        """Mientras suena (o hay una toma) el tempo y el compás no se tocan; los demás ajustes de la toma, tampoco."""
        for w in (self.spin_beats, self.spin_subs, self.chk_count_in, self.lbl_sounds):
            w.setEnabled(not locked)
        self.lock_bpm(locked, reason)

    def lock_bpm(self, locked: bool, reason: str = "") -> None:
        self.spin_bpm.setEnabled(not locked)
        for w in (self.spin_bpm, self.spin_beats, self.spin_subs):
            w.setToolTip(reason if locked and reason else {self.spin_bpm: "Pulsos por minuto", self.spin_beats: "Pulsos por compás",
                                                           self.spin_subs: "Subdivisiones por pulso"}[w])

    def set_bpm_silently(self, bpm: float) -> None:
        self.spin_bpm.blockSignals(True); self.spin_bpm.setValue(bpm); self.spin_bpm.blockSignals(False)
