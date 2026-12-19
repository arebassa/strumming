"""Paneles del modo «Pulso» (el panel de opciones de la derecha): el metrónomo y, en las fases siguientes, el plan, la tarjeta de audio,
el objetivo y las tomas.

Son vistas: no conocen la sesión de audio ni los casos de uso; avisan con señales y se rellenan con `set_*`."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QCheckBox, QComboBox, QDoubleSpinBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSpinBox, QVBoxLayout

from ...domain.metronome import BEATS_RANGE, MAX_BPM, MIN_BPM, PLAN_BARS_RANGE, PLAN_STEP_RANGE, SUBS_RANGE, Plan
from ...domain.pulse import KINDS, MARGIN_RANGE, OFFSET_RANGE, PRESETS, Objective
from .panels import Panel
from .practice_panel import StairsView
from .pulse_view import LevelMeter
from .widgets import hbox, segmented, shrinkable

LINK = "#7fb0ff"            # el color va en línea: la paleta no llega a un enlace bajo la hoja de estilos


def link(href: str, text: str) -> str:
    return f'<a href="{href}" style="color:{LINK};text-decoration:none">{text}</a>'          # enlaces, no botones: sin cajas con borde


CORRECTION_RANGE_MS = (-50.0, 50.0)


class CardPanel(Panel):
    """Sección «Tarjeta de audio»: la tarjeta, la entrada de la guitarra, el nivel, la latencia que declara y la «Corrección (ms)»."""
    cardChosen = Signal(str)                     # nombre de la tarjeta elegida ("" = ninguna)
    channelChosen = Signal(int)                  # entrada elegida (desde 0)
    correctionChanged = Signal(float)            # ms
    refreshRequested = Signal()
    EXPOSED = ()

    def __init__(self, correction: float = 0.0):
        super().__init__()
        self.cmb_card = QComboBox(); self.cmb_channel = QComboBox()
        self.spin_correction = QDoubleSpinBox(); self.spin_correction.setRange(*CORRECTION_RANGE_MS); self.spin_correction.setDecimals(1)
        self.spin_correction.setSingleStep(0.5); self.spin_correction.setValue(correction)
        for c in (self.cmb_card, self.cmb_channel):
            c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon); c.setMinimumContentsLength(8)
        shrinkable(self.cmb_card, self.cmb_channel, self.spin_correction, minw=62)
        self.level = LevelMeter()
        self.lbl_latency = QLabel(""); self.lbl_latency.setObjectName("hint"); self.lbl_latency.setWordWrap(True)
        self.lbl_note = QLabel(""); self.lbl_note.setWordWrap(True); self.lbl_note.setTextFormat(Qt.PlainText); self.lbl_note.hide()
        self.lbl_refresh = QLabel(link("refresh", "Buscar tarjetas")); self.lbl_refresh.setTextFormat(Qt.RichText)
        self.lbl_refresh.setCursor(Qt.PointingHandCursor); self.lbl_refresh.setToolTip("Vuelve a mirar qué tarjetas de audio hay conectadas")
        tips = {self.cmb_card: "La tarjeta de audio a la que está conectada la guitarra (solo las que tienen entrada y salida)",
                self.cmb_channel: "La entrada de la tarjeta en la que está la guitarra",
                self.spin_correction: "Milisegundos que se suman a la latencia que declara la tarjeta: positivo si la guitarra te llega con retraso "
                                      "(por ejemplo, por un simulador de amplificador), negativo si te llega antes"}
        for w, tip in tips.items():
            w.setToolTip(tip)
        gr = QGridLayout(); gr.setSpacing(6)
        for col, (text, w) in enumerate((("Entrada", self.cmb_channel), ("Corrección (ms)", self.spin_correction))):
            lb = QLabel(text); lb.setToolTip(w.toolTip())
            gr.addWidget(lb, 0, col); gr.addWidget(w, 1, col)
        lb = QLabel("Tarjeta"); lb.setToolTip(self.cmb_card.toolTip())
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(6)
        lay.addWidget(lb); lay.addWidget(self.cmb_card); lay.addLayout(gr)
        lay.addWidget(self.level); lay.addWidget(self.lbl_latency); lay.addWidget(self.lbl_note); lay.addWidget(self.lbl_refresh)
        self.cmb_card.activated.connect(lambda _i: self.cardChosen.emit(self.cmb_card.currentData() or ""))
        self.cmb_channel.activated.connect(lambda _i: self.channelChosen.emit(int(self.cmb_channel.currentData() or 0)))
        self.spin_correction.valueChanged.connect(self.correctionChanged)
        self.lbl_refresh.linkActivated.connect(lambda _href: self.refreshRequested.emit())
        self._locked, self._has_cards = False, False
        self.set_latency(None, correction)

    def _apply_enabled(self) -> None:
        free = not self._locked
        self.cmb_card.setEnabled(free and self._has_cards)
        self.cmb_channel.setEnabled(free and self.cmb_channel.count() > 0)
        self.spin_correction.setEnabled(free)
        self.lbl_refresh.setEnabled(free)

    # ------------------------------------------------------------------ se rellena desde fuera
    def set_cards(self, names: list, current: str = "", empty_text: str = "— elige una tarjeta —") -> None:
        """La lista de tarjetas; `current` es la elegida ("" = ninguna, y entonces va delante `empty_text`)."""
        b = self.cmb_card.blockSignals(True)
        self.cmb_card.clear()
        if not names:
            self.cmb_card.addItem("— no hay ninguna conectada —", "")
        else:
            if current not in names:
                self.cmb_card.addItem(empty_text, "")
            for n in names:
                self.cmb_card.addItem(n, n)
        i = self.cmb_card.findData(current) if current else 0
        self.cmb_card.setCurrentIndex(max(0, i))
        self.cmb_card.blockSignals(b)
        self._has_cards = bool(names)
        self._apply_enabled()

    def set_channels(self, count: int, current: int = 0) -> None:
        b = self.cmb_channel.blockSignals(True)
        self.cmb_channel.clear()
        for i in range(count):
            self.cmb_channel.addItem(f"Entrada {i + 1}", i)
        self.cmb_channel.setCurrentIndex(min(max(0, current), max(0, count - 1)))
        self.cmb_channel.blockSignals(b)
        self._apply_enabled()

    def set_latency(self, declared_ms, correction_ms: float) -> None:
        """La latencia de ida y vuelta que declara la tarjeta (None = no hay corriente abierta) y lo que queda con la corrección."""
        if declared_ms is None:
            self.lbl_latency.setText("Latencia de ida y vuelta de la tarjeta: —")
            return
        fmt = lambda v: f"{v:.1f}".replace(".", ",")
        text = f"Latencia de ida y vuelta de la tarjeta: {fmt(declared_ms)} ms"
        if abs(correction_ms) >= 0.05:
            text += f" · con la corrección, {fmt(declared_ms + correction_ms)} ms"
        self.lbl_latency.setText(text)

    def set_note(self, text: str, warn: bool = True) -> None:
        """Un aviso (sin tarjeta, tarjeta desconectada, sin permiso…); "" lo quita."""
        self.lbl_note.setText(text)
        self.lbl_note.setStyleSheet(f"color:{'#f0a020' if warn else '#8d919b'};")
        self.lbl_note.setVisible(bool(text))

    def set_locked(self, locked: bool) -> None:
        """Con la toma en marcha la tarjeta, la entrada y la corrección no se tocan."""
        self._locked = locked
        self._apply_enabled()


class TakesPanel(Panel):
    """Sección «Tomas»: dónde se guardan, cómo acabó la última y, si no se pudo guardar, cómo salvarla."""
    changeFolderRequested = Signal()
    saveElsewhereRequested = Signal()
    discardRequested = Signal()
    EXPOSED = ()

    def __init__(self, folder: str = ""):
        super().__init__()
        self.lbl_folder = QLabel(""); self.lbl_folder.setWordWrap(True); self.lbl_folder.setTextFormat(Qt.PlainText)
        self.lbl_change = QLabel(link("change", "Cambiar la carpeta…")); self.lbl_change.setTextFormat(Qt.RichText)
        self.lbl_change.setCursor(Qt.PointingHandCursor); self.lbl_change.setToolTip("Dónde se guardan las tomas nuevas (las que ya hay no se mueven)")
        self.lbl_status = QLabel(""); self.lbl_status.setWordWrap(True); self.lbl_status.setTextFormat(Qt.PlainText); self.lbl_status.hide()
        self.lbl_pending = QLabel(link("save", "Guardar en otra carpeta…") + "   ·   " + link("discard", "Descartar la toma"))
        self.lbl_pending.setTextFormat(Qt.RichText); self.lbl_pending.setCursor(Qt.PointingHandCursor); self.lbl_pending.hide()
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(6)
        lay.addWidget(self.lbl_folder); lay.addWidget(self.lbl_change); lay.addWidget(self.lbl_status); lay.addWidget(self.lbl_pending)
        self.lbl_change.linkActivated.connect(lambda _h: self.changeFolderRequested.emit())
        self.lbl_pending.linkActivated.connect(lambda h: (self.saveElsewhereRequested if h == "save" else self.discardRequested).emit())
        self.set_folder(folder)

    def set_folder(self, folder: str) -> None:
        self.lbl_folder.setText(f"Carpeta de tomas: {folder}" if folder else "Carpeta de tomas: aún sin elegir (se te preguntará al guardar la primera)")
        self.lbl_folder.setToolTip(folder)

    def set_status(self, text: str) -> None:
        """Cómo acabó la última toma (guardada, descartada o con un problema); "" lo quita."""
        self.lbl_status.setText(text)
        self.lbl_status.setVisible(bool(text))

    def set_pending(self, pending: bool) -> None:
        """Hay una toma sin guardar: se ofrece guardarla en otra carpeta o descartarla."""
        self.lbl_pending.setVisible(pending)


class ObjectivePanel(Panel):
    """Sección «Objetivo»: sobre el pulso, antes o después, con su desvío y su margen (cada uno recuerda los suyos)."""
    objectiveChanged = Signal()
    EXPOSED = ()

    def __init__(self, kind: str = "sobre", values: dict = None):
        super().__init__()
        self._values = {k: tuple(PRESETS[k]) for k in KINDS}                # (desvío, margen) de cada objetivo
        for k, v in (values or {}).items():
            if k in self._values:
                self._values[k] = (int(v[0]), int(v[1]))
        self.kind = kind if kind in KINDS else "sobre"
        self.group, self.buttons, row = segmented(["Sobre", "Antes", "Después"])
        self.buttons[KINDS.index(self.kind)].setChecked(True)
        tips = ("Que cada rasgueo caiga justo en el pulso", "Que cada rasgueo caiga un poco antes del pulso (tocar adelantado)",
                "Que cada rasgueo caiga un poco después del pulso (tocar atrasado)")
        for b, tip in zip(self.buttons, tips):
            b.setToolTip(tip)
        self.lbl_zone = QLabel(""); self.lbl_zone.setStyleSheet("color:#4fbf7a;font-weight:700;")
        self.spin_offset = QSpinBox(); self.spin_offset.setRange(*OFFSET_RANGE); self.spin_offset.setSuffix(" ms")
        self.spin_margin = QSpinBox(); self.spin_margin.setRange(*MARGIN_RANGE); self.spin_margin.setPrefix("± "); self.spin_margin.setSuffix(" ms")
        self.spin_offset.setToolTip("Dónde quieres que caiga el rasgueo respecto al pulso: negativo = antes, positivo = después")
        self.spin_margin.setToolTip("Cuánto te puedes desviar de ese punto y seguir dentro de la zona")
        shrinkable(self.spin_offset, self.spin_margin, minw=70)
        self._load(self.kind)
        gr = QGridLayout(); gr.setSpacing(6)
        for col, (text, w) in enumerate((("Desvío", self.spin_offset), ("Margen", self.spin_margin))):
            gr.addWidget(QLabel(text), 0, col); gr.addWidget(w, 1, col)
        top = QHBoxLayout(); top.setSpacing(10); top.addLayout(row); top.addWidget(self.lbl_zone); top.addStretch(1)
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(8)
        lay.addLayout(top); lay.addLayout(gr)
        self.group.idClicked.connect(self._kind_clicked)
        self.spin_offset.valueChanged.connect(self._edited); self.spin_margin.valueChanged.connect(self._edited)

    def _load(self, kind: str) -> None:
        off, mar = self._values[kind]
        for sp, v in ((self.spin_offset, off), (self.spin_margin, mar)):
            sp.blockSignals(True); sp.setValue(v); sp.blockSignals(False)
        self.lbl_zone.setText(self.objective().label().split(" ", 1)[1])

    def _kind_clicked(self, i: int) -> None:
        self.kind = KINDS[i]
        self._load(self.kind)
        self.objectiveChanged.emit()

    def _edited(self, *_):
        self._values[self.kind] = (self.spin_offset.value(), self.spin_margin.value())
        self.lbl_zone.setText(self.objective().label().split(" ", 1)[1])
        self.objectiveChanged.emit()

    def objective(self) -> Objective:
        return Objective(self.kind, self.spin_offset.value(), self.spin_margin.value())

    def values(self) -> dict:
        return {k: list(v) for k, v in self._values.items()}

    def set_locked(self, locked: bool, reason: str = "") -> None:
        for w in (*self.buttons, self.spin_offset, self.spin_margin):
            w.setEnabled(not locked)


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
        self.lbl_warning = QLabel(""); self.lbl_warning.setWordWrap(True); self.lbl_warning.setStyleSheet("color:#f0a020;"); self.lbl_warning.hide()
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(8)
        lay.addLayout(gr); lay.addLayout(row); lay.addWidget(self.lbl_warning)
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

    def set_warning(self, text: str) -> None:
        """Un aviso bajo los ajustes (por ejemplo, que a este tempo los huecos son tan cortos que no se distinguen los ataques); "" lo quita."""
        self.lbl_warning.setText(text)
        self.lbl_warning.setVisible(bool(text))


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
        self.ramp_tip = "Empieza en el primer escalón y sube el tempo cada vez que acaban sus compases (el botón de empezar de siempre toca a tempo fijo)"
        self.btn_ramp.setToolTip(self.ramp_tip)
        self._can_start, self._why_not = True, ""
        self.btn_skip.setToolTip("Pasa al escalón siguiente en el compás que viene"); self.btn_restart.setToolTip("Vuelve al primer escalón en el compás que viene")
        shrinkable(self.btn_ramp, self.btn_skip, self.btn_restart, minw=60)
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(6)
        lay.addWidget(self.stairs)
        lay.addLayout(hbox(QLabel("De"), self.plan_start, QLabel("a"), self.plan_end, QLabel("BPM")))
        lay.addLayout(hbox(QLabel("Subir"), self.plan_step, QLabel("BPM cada"), self.plan_bars, QLabel("compases")))
        lay.addWidget(self.plan_text)
        lay.addWidget(self.btn_ramp)
        lay.addLayout(hbox(self.btn_skip, self.btn_restart))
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
        self._running, self._ramp = running, ramp
        self.btn_ramp.setText("■ Parar" if ramp else "▶ Empezar con subida")
        self.btn_ramp.setEnabled(ramp or (not running and self._can_start))
        self.btn_ramp.setToolTip(self._why_not if not (ramp or running or self._can_start) else self.ramp_tip)
        self.btn_skip.setEnabled(ramp); self.btn_restart.setEnabled(ramp)

    def set_start_enabled(self, enabled: bool, reason: str = "") -> None:
        """Sin tarjeta (o sin poder oírla) no se puede empezar: el botón dice por qué."""
        self._can_start, self._why_not = enabled, "" if enabled else reason
        self.set_running(self._running, self._ramp)
