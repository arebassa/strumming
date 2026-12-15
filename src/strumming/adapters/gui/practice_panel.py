"""Panel del modo Práctica: mezclador de stems, velocidad, plan de subida con su escalera y opciones.

Es una vista: no conoce el motor de audio ni los stems; avisa con señales y se rellena con `set_*`."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QCheckBox, QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QSlider, QSpinBox, QVBoxLayout,
                               QWidget)

from ...domain.practice import CLICK, MixState, SILENCE_DB, SILENCE_RANGE, STEM_ORDER, StairPlan, present_stems, stem_label
from . import icons
from .panels import Panel
from .widgets import hbox, icon_button

_ICONS = {"guitar": "note", "vocals": "volume", "bass": "pulse", "drums": "metro", "piano": "grid", "other": "dot", CLICK: "metro"}


class StairsView(QWidget):
    """Escalera de la subida: una barra por escalón (más alta cuanto más rápido), la actual resaltada y las hechas más oscuras."""

    def __init__(self):
        super().__init__()
        self.speeds: list[int] = []
        self.index = -1
        self.setMinimumHeight(76)
        self.setObjectName("stairs")

    def set_state(self, speeds: list[int], index: int) -> None:
        self.speeds, self.index = list(speeds), index
        self.update()

    def paintEvent(self, _e):
        if not self.speeds:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        n, w, h, gap, label_h = len(self.speeds), self.width(), self.height(), 6, 16
        bw = (w - gap * (n - 1)) / n
        lo, hi = min(self.speeds), max(self.speeds)
        for i, v in enumerate(self.speeds):
            frac = 1.0 if hi == lo else 0.3 + 0.7 * (v - lo) / (hi - lo)
            bh = (h - label_h) * frac
            r = QRectF(i * (bw + gap), h - label_h - bh, bw, bh)
            col = QColor("#3b78f0") if i == self.index else (QColor("#2b4a85") if 0 <= i < self.index else QColor("#2a2c31"))
            p.setPen(QPen(QColor("#3a3c44"), 1)); p.setBrush(col); p.drawRoundedRect(r, 4, 4)
            p.setPen(QColor("#d7d9de" if i == self.index else "#8d919b"))
            p.drawText(QRectF(r.left() - 4, h - label_h, bw + 8, label_h), Qt.AlignCenter, f"{v}%")


class StemRow(QWidget):
    """Una fila del mezclador: icono, interruptor con el nombre, deslizador de volumen y porcentaje."""
    changed = Signal(str, bool, int)       # nombre, encendido, volumen
    soloRequested = Signal(str)

    def __init__(self, name: str, on: bool, volume: int):
        super().__init__()
        self.name = name
        lay = QHBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(8)
        self.icon = icon_button(_ICONS.get(name, "dot"), stem_label(name)); self.icon.setEnabled(False)
        self.icon.setStyleSheet("QToolButton{border:none;background:transparent;}")
        self.check = QCheckBox(stem_label(name)); self.check.setFixedWidth(88); self.check.setChecked(on)
        self.check.setToolTip(f"Oír u omitir «{stem_label(name)}». Doble clic en el nombre: oír solo este (otro doble clic: vuelve la mezcla)")
        self.slider = QSlider(Qt.Horizontal); self.slider.setRange(0, 100); self.slider.setValue(volume)
        self.pct = QLabel(f"{volume} %"); self.pct.setFixedWidth(46); self.pct.setObjectName("hint")
        lay.addWidget(self.icon); lay.addWidget(self.check); lay.addWidget(self.slider, 1); lay.addWidget(self.pct)
        self.slider.setEnabled(on)
        self.check.toggled.connect(self._emit)
        self.slider.valueChanged.connect(self._emit)

    def _emit(self, *_):
        self.slider.setEnabled(self.check.isChecked())
        self.pct.setText(f"{self.slider.value()} %")
        self.changed.emit(self.name, self.check.isChecked(), self.slider.value())

    def mouseDoubleClickEvent(self, e):
        self.soloRequested.emit(self.name)

    def show_solo(self, solo: Optional[str]) -> None:
        """Con un stem en solitario, los demás se atenúan (su interruptor sigue como estaba)."""
        self.setEnabled(True)
        self.setStyleSheet("" if solo in (None, self.name) else "QWidget{color:#5d6068;}")

    def set_values(self, on: bool, volume: int) -> None:
        for w in (self.check, self.slider):
            w.blockSignals(True)
        self.check.setChecked(on); self.slider.setValue(volume)
        for w in (self.check, self.slider):
            w.blockSignals(False)
        self.slider.setEnabled(on); self.pct.setText(f"{volume} %")


class PracticePanel(Panel):
    """Todo el modo Práctica en un panel."""
    stemChanged = Signal(str, bool, int)
    soloRequested = Signal(str)
    speedChanged = Signal(int)
    planChanged = Signal()
    startRamp = Signal()
    skipStep = Signal()
    restartRamp = Signal()
    prepareRequested = Signal()
    cancelRequested = Signal()
    videoToggled = Signal(bool)
    countInToggled = Signal(bool)
    silenceChanged = Signal(int)
    EXPOSED = ("spin_silence", "practice_speed", "chk_practice_video", "chk_count_in", "btn_ramp", "plan_start", "plan_end", "plan_step", "plan_laps")

    def __init__(self, show_video: bool = True, count_in: bool = False, silence_db: int = int(SILENCE_DB)):
        super().__init__()
        self.rows: dict[str, StemRow] = {}
        root = QVBoxLayout(self); root.setContentsMargins(0, 0, 0, 0); root.setSpacing(10)

        # --- preparación (separar el audio): se ve mientras no hay stems ---
        self.prep = QFrame(); pv = QVBoxLayout(self.prep); pv.setContentsMargins(0, 0, 0, 0); pv.setSpacing(6)
        self.prep_text = QLabel(""); self.prep_text.setWordWrap(True)
        self.prep_bar = QProgressBar(); self.prep_bar.setRange(0, 100); self.prep_bar.setVisible(False)
        self.btn_prepare = QPushButton("Preparar el audio"); self.btn_cancel = QPushButton("Cancelar"); self.btn_cancel.setVisible(False)
        pv.addWidget(self.prep_text); pv.addWidget(self.prep_bar); pv.addLayout(hbox(self.btn_prepare, self.btn_cancel))
        self.btn_prepare.clicked.connect(self.prepareRequested); self.btn_cancel.clicked.connect(self.cancelRequested)
        root.addWidget(self.prep)

        # --- cuerpo: mezclador, velocidad, plan, opciones ---
        self.body = QWidget(); bv = QVBoxLayout(self.body); bv.setContentsMargins(0, 0, 0, 0); bv.setSpacing(10)
        self.mixer = QVBoxLayout(); self.mixer.setSpacing(6)
        self.mix_hint = QLabel(""); self.mix_hint.setObjectName("hint"); self.mix_hint.setWordWrap(True)
        bv.addLayout(self._titled("Audio", self.mixer)); bv.addWidget(self.mix_hint)

        self.practice_speed = QSpinBox(); self.practice_speed.setRange(25, 150); self.practice_speed.setSuffix(" %")
        self.practice_speed.setValue(100); self.practice_speed.setFixedWidth(96)
        self.practice_speed.setToolTip("Velocidad en %, en vivo y con la calidad del estirado fino")
        step = QHBoxLayout(); step.setSpacing(4); step.addStretch(1)
        self.speed_steps = []
        for d in (-10, -5, None, 5, 10):
            if d is None:
                step.addWidget(self.practice_speed); continue
            b = QPushButton(f"{d:+d}".replace("-", "−")); b.setFixedWidth(40)
            b.clicked.connect(lambda _=False, d=d: self.practice_speed.setValue(self.practice_speed.value() + d))
            step.addWidget(b); self.speed_steps.append(b)
        step.addStretch(1)
        bv.addLayout(self._titled("Velocidad", step))
        self.practice_speed.valueChanged.connect(self.speedChanged)

        self.stairs = StairsView()
        self.plan_start, self.plan_end, self.plan_step, self.plan_laps = (QSpinBox() for _ in range(4))
        for sp, (lo, hi), suf, val in ((self.plan_start, (10, 200), " %", 60), (self.plan_end, (10, 200), " %", 100),
                                       (self.plan_step, (1, 50), " %", 5), (self.plan_laps, (1, 99), " vueltas", 4)):
            sp.setRange(lo, hi); sp.setSuffix(suf); sp.setValue(val); sp.setFixedWidth(88 if "vueltas" not in suf else 104)
            sp.valueChanged.connect(lambda *_: self.planChanged.emit())
        self.plan_text = QLabel(""); self.plan_text.setObjectName("hint"); self.plan_text.setWordWrap(True)
        self.btn_ramp = QPushButton("▶ Practicar con subida"); self.btn_skip = QPushButton("Saltar escalón"); self.btn_restart = QPushButton("Reiniciar")
        self.btn_ramp.setToolTip("Empieza en el primer escalón y sube de velocidad cada vez que completas las vueltas")
        self.btn_ramp.clicked.connect(self.startRamp); self.btn_skip.clicked.connect(self.skipStep); self.btn_restart.clicked.connect(self.restartRamp)
        plan = QVBoxLayout(); plan.setSpacing(6)
        plan.addWidget(self.stairs)
        plan.addLayout(hbox(QLabel("De"), self.plan_start, QLabel("a"), self.plan_end))
        plan.addLayout(hbox(QLabel("Subir"), self.plan_step, QLabel("cada"), self.plan_laps))
        plan.addWidget(self.plan_text)
        plan.addLayout(hbox(self.btn_ramp, self.btn_skip, self.btn_restart))
        bv.addLayout(self._titled("Plan de práctica", plan))

        self.chk_practice_video = QCheckBox("Ver el vídeo"); self.chk_practice_video.setChecked(show_video)
        self.chk_practice_video.setToolTip("Apagado: solo se ve la superposición (metrónomo y acordes) sobre fondo oscuro, y se ahorra CPU")
        self.chk_count_in = QCheckBox("Cuenta atrás de 1 compás"); self.chk_count_in.setChecked(count_in)
        self.chk_count_in.setToolTip("Antes de empezar suena un compás de clics (necesita cuadrícula)")
        self.chk_practice_video.toggled.connect(self.videoToggled); self.chk_count_in.toggled.connect(self.countInToggled)
        opts = QVBoxLayout(); opts.setSpacing(10); opts.addWidget(self.chk_practice_video); opts.addWidget(self.chk_count_in)
        bv.addLayout(self._titled("Opciones", opts))

        self.spin_silence = QSpinBox(); self.spin_silence.setRange(*SILENCE_RANGE); self.spin_silence.setSuffix(" dB")
        self.spin_silence.setValue(silence_db); self.spin_silence.setFixedWidth(96)
        self.spin_silence.setToolTip("Un stem con un nivel medio por debajo de esto no se muestra en el mezclador")
        self._silence_timer = QTimer(self); self._silence_timer.setSingleShot(True); self._silence_timer.setInterval(500)
        self._silence_timer.timeout.connect(lambda: self.silenceChanged.emit(self.spin_silence.value()))
        self.spin_silence.valueChanged.connect(lambda *_: self._silence_timer.start())       # se aplica al dejar de cambiarlo
        self.lbl_levels = QLabel(""); self.lbl_levels.setTextFormat(Qt.RichText); self.lbl_levels.setWordWrap(True)
        hint = QLabel("Más bajo = se muestran también los stems casi vacíos (suelen ser restos de otros instrumentos). "
                      f"Por debajo de {int(SILENCE_RANGE[0])} dB no se guardan.")
        hint.setObjectName("hint"); hint.setWordWrap(True)
        adv = QVBoxLayout(); adv.setSpacing(6)
        adv.addLayout(hbox(QLabel("Umbral de silencio de los stems"), self.spin_silence)); adv.addWidget(hint); adv.addWidget(self.lbl_levels)
        self.advanced = QFrame(); self.advanced.setLayout(adv); self.advanced.setVisible(False)
        self.btn_advanced = QPushButton("▸  Avanzado"); self.btn_advanced.setObjectName("disclosure"); self.btn_advanced.setCheckable(True)
        self.btn_advanced.setFlat(True); self.btn_advanced.setCursor(Qt.PointingHandCursor)
        self.btn_advanced.toggled.connect(self._toggle_advanced)
        bv.addWidget(self.btn_advanced); bv.addWidget(self.advanced)
        root.addWidget(self.body)
        self.set_ready(False)

    def _toggle_advanced(self, on: bool) -> None:
        self.advanced.setVisible(on)
        self.btn_advanced.setText("▾  Avanzado" if on else "▸  Avanzado")

    @staticmethod
    def _titled(title: str, content) -> QVBoxLayout:
        v = QVBoxLayout(); v.setSpacing(4)
        t = QLabel(title.upper()); t.setObjectName("sectionTitle"); v.addWidget(t)
        v.addLayout(content) if hasattr(content, "addWidget") else v.addWidget(content)
        return v

    # ------------------------------------------------------------------ estados
    def set_ready(self, ready: bool) -> None:
        self.body.setVisible(ready)
        self.prep.setVisible(not ready)

    def set_message(self, text: str, button: Optional[str] = None, busy: bool = False) -> None:
        """Texto de la preparación; `button` = texto del botón principal (None = sin botón); `busy` = hay una tarea en curso."""
        self.set_ready(False)
        self.prep_text.setText(text)
        self.btn_prepare.setVisible(button is not None and not busy)
        if button:
            self.btn_prepare.setText(button)
        self.btn_cancel.setVisible(busy)
        self.prep_bar.setVisible(busy)

    def set_progress(self, text: str, frac: float) -> None:
        self.prep_text.setText(text)
        self.prep_bar.setValue(int(max(0.0, min(1.0, frac)) * 100))

    def set_stems(self, names: list[str], mix: MixState) -> None:
        while self.mixer.count():
            it = self.mixer.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self.rows.clear()
        for n in names:
            ch = mix.channels[n]
            row = StemRow(n, ch.on, ch.volume)
            row.changed.connect(self.stemChanged); row.soloRequested.connect(self.soloRequested)
            self.mixer.addWidget(row); self.rows[n] = row
        self.show_solo(mix.solo)
        self.set_ready(True)

    def set_levels(self, levels_db: dict, floor: float) -> None:
        """Nivel medio de cada stem separado, para elegir el umbral: los que quedan por debajo se marcan como ocultos."""
        names = present_stems(levels_db, -1000.0)
        rows = [f"{stem_label(n)}: <b>{levels_db[n]:.0f} dB</b>" + ("" if levels_db[n] > floor else " <span style='color:#d99a3d'>(oculto)</span>")
                for n in names]
        lost = [stem_label(n) for n in STEM_ORDER if n not in levels_db]
        text = "Nivel de cada stem en esta canción:<br>" + "<br>".join(rows)
        if lost:
            text += f"<br>Sin sonido (menos de {int(SILENCE_RANGE[0])} dB): {', '.join(lost)}"
        self.lbl_levels.setText(text)
        for n, row in self.rows.items():
            if n in levels_db:
                row.check.setToolTip(row.check.toolTip() + f"\nNivel medio del stem: {levels_db[n]:.0f} dB")

    def set_mix(self, mix: MixState) -> None:
        for n, row in self.rows.items():
            row.set_values(mix.channels[n].on, mix.channels[n].volume)
        self.show_solo(mix.solo)

    def show_solo(self, solo: Optional[str]) -> None:
        for r in self.rows.values():
            r.show_solo(solo)
        self.mix_hint.setText(f"Solo suena «{stem_label(solo)}» (doble clic de nuevo para volver a la mezcla)." if solo else
                              "Doble clic en un nombre: oír solo ese.")

    # ------------------------------------------------------------------ plan
    def plan(self) -> StairPlan:
        return StairPlan(self.plan_start.value(), self.plan_end.value(), self.plan_step.value(), self.plan_laps.value())

    def set_plan(self, p: StairPlan) -> None:
        for sp, v in ((self.plan_start, p.start), (self.plan_end, p.end), (self.plan_step, p.step), (self.plan_laps, p.laps)):
            sp.blockSignals(True); sp.setValue(v); sp.blockSignals(False)

    def set_stairs(self, speeds: list[int], index: int, text: str) -> None:
        self.stairs.set_state(speeds, index)
        self.plan_text.setText(text)

    def set_ramp_running(self, running: bool) -> None:
        self.btn_ramp.setText("■ Parar la subida" if running else "▶ Practicar con subida")

    def set_speed_silently(self, pct: int) -> None:
        self.practice_speed.blockSignals(True); self.practice_speed.setValue(pct); self.practice_speed.blockSignals(False)
