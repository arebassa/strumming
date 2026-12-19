"""Paneles del modo «Pulso» (el panel de opciones de la derecha): el metrónomo y, en las fases siguientes, el plan, la tarjeta de audio,
el objetivo y las tomas.

Son vistas: no conocen la sesión de audio ni los casos de uso; avisan con señales y se rellenan con `set_*`."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QCheckBox, QDoubleSpinBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSpinBox, QVBoxLayout

from ...domain.metronome import BEATS_RANGE, MAX_BPM, MIN_BPM, PLAN_BARS_RANGE, PLAN_STEP_RANGE, SUBS_RANGE, Plan
from .panels import Panel
from .practice_panel import StairsView
from .widgets import hbox, shrinkable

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


class PlanPanel(Panel):
    """Sección «Plan de práctica»: de un tempo a otro, subiendo (o bajando) cada tantos compases, con la escalera dibujada."""
    planChanged = Signal()
    startRamp = Signal()
    skipStep = Signal()
    restartRamp = Signal()
    EXPOSED = ()

    def __init__(self, plan: Plan = None):
        super().__init__()
        plan = plan or Plan()
        self.stairs = StairsView(unit="")
        self.plan_start, self.plan_end, self.plan_step, self.plan_bars = (QSpinBox() for _ in range(4))
        for sp, (lo, hi), val in ((self.plan_start, (int(MIN_BPM), int(MAX_BPM)), plan.start), (self.plan_end, (int(MIN_BPM), int(MAX_BPM)), plan.end),
                                  (self.plan_step, PLAN_STEP_RANGE, plan.step), (self.plan_bars, PLAN_BARS_RANGE, plan.bars)):
            sp.setRange(lo, hi); sp.setValue(val); sp.setFixedWidth(76)
            sp.valueChanged.connect(lambda *_: self.planChanged.emit())
        self.plan_start.setToolTip("Tempo del primer escalón (BPM)"); self.plan_end.setToolTip("Tempo del último escalón (BPM); si es menor, el tempo baja")
        self.plan_step.setToolTip("Cuántos BPM sube (o baja) cada escalón"); self.plan_bars.setToolTip("Cuántos compases dura cada escalón")
        self.plan_text = QLabel(""); self.plan_text.setObjectName("hint"); self.plan_text.setWordWrap(True)
        self.btn_ramp = QPushButton("▶ Empezar con subida"); self.btn_skip = QPushButton("Saltar escalón"); self.btn_restart = QPushButton("Reiniciar")
        self.btn_ramp.setToolTip("Empieza en el primer escalón y sube el tempo cada vez que acaban sus compases (el botón de empezar de siempre toca a tempo fijo)")
        self.btn_skip.setToolTip("Pasa al escalón siguiente en el compás que viene"); self.btn_restart.setToolTip("Vuelve al primer escalón en el compás que viene")
        shrinkable(self.btn_ramp, self.btn_skip, self.btn_restart, minw=60)
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(6)
        lay.addWidget(self.stairs)
        lay.addLayout(hbox(QLabel("De"), self.plan_start, QLabel("a"), self.plan_end, QLabel("BPM")))
        lay.addLayout(hbox(QLabel("Subir"), self.plan_step, QLabel("BPM cada"), self.plan_bars, QLabel("compases")))
        lay.addWidget(self.plan_text)
        lay.addLayout(hbox(self.btn_ramp, self.btn_skip, self.btn_restart))
        self.btn_ramp.clicked.connect(self.startRamp); self.btn_skip.clicked.connect(self.skipStep); self.btn_restart.clicked.connect(self.restartRamp)
        self.set_running(False, False)

    def plan(self) -> Plan:
        return Plan(self.plan_start.value(), self.plan_end.value(), self.plan_step.value(), self.plan_bars.value())

    def set_plan(self, p: Plan) -> None:
        for sp, v in ((self.plan_start, p.start), (self.plan_end, p.end), (self.plan_step, p.step), (self.plan_bars, p.bars)):
            sp.blockSignals(True); sp.setValue(v); sp.blockSignals(False)

    def set_stairs(self, steps: list, index: int, text: str) -> None:
        self.stairs.set_state(steps, index)
        self.plan_text.setText(text)

    def set_running(self, running: bool, ramp: bool) -> None:
        """Con la subida en marcha, el primer botón la para y los otros dos actúan; con el tempo fijo sonando, el plan no se toca; parado, vale todo."""
        for w in (self.plan_start, self.plan_end, self.plan_step, self.plan_bars):
            w.setEnabled(not running)
        self.btn_ramp.setText("■ Parar" if ramp else "▶ Empezar con subida")
        self.btn_ramp.setEnabled(not running or ramp)
        self.btn_skip.setEnabled(ramp); self.btn_restart.setEnabled(ramp)
