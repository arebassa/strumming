"""Exportar el vídeo con la capa: dibujo de cada fotograma, tarea en segundo plano y ventana de opciones."""
from __future__ import annotations

import dataclasses
import threading
from pathlib import Path
from typing import Callable, Optional

from PySide6.QtCore import QRectF, Qt, QThread, Signal
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QRadioButton, QSpinBox, QVBoxLayout)

from ...domain import quality as Q
from ... import bootstrap
from ...application.errors import Cancelled
from ...application.export_practice import RampStep
from ...domain.timecodes import (VideoInfo, bar_range_span, format_time, frame_times, parse_time, target_size)
from .overlay import OverlayConfig, paint_chord_overlay, paint_overlay, paint_speed_overlay, speed_text


def render_overlay_frame(size: tuple[int, int], cfg: OverlayConfig, pos, beats: int, subs: int, chord_info,
                         speed_info=None) -> Optional[bytes]:
    """Píxeles BGRA (sin premultiplicar) de la capa para un fotograma, dibujada con el mismo código que en pantalla.
    None si no hay nada que dibujar."""
    metro = cfg.enabled and pos is not None
    chord = cfg.chord_enabled and chord_info is not None
    speed = cfg.speed_enabled and speed_text(cfg, speed_info) is not None
    if not (metro or chord or speed):
        return None
    w, h = size
    img = QImage(w, h, QImage.Format_ARGB32)
    img.fill(0)
    p = QPainter(img)
    try:
        r = QRectF(0, 0, w, h)
        paint_overlay(p, r, cfg, pos, beats, subs)
        paint_chord_overlay(p, r, cfg, chord_info)
        paint_speed_overlay(p, r, cfg, speed_info)
    finally:
        p.end()
    return bytes(img.constBits())


class ExportWorker(QThread):
    progress = Signal(float, str)
    done = Signal(str)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, video, out, speed, start, end, max_height, cfg: OverlayConfig,
                 states: list, beats: int, subs: int, services, click: Optional[list] = None, speed_info=None, parent=None, quality: str = Q.DEFAULT,
                 stem_mix: Optional[dict] = None):
        """`states[i]` = (BeatPosition | None, ChordInfo | None) del fotograma de salida i, ya calculado en el hilo
        principal: así el hilo no toca los datos que el usuario podría seguir editando."""
        super().__init__(parent)
        self.video, self.out, self.speed, self.start_s, self.end_s, self.max_height = video, out, speed, start, end, max_height
        self.cfg, self.states, self.beats, self.subs = cfg, states, beats, subs
        self.services = services
        self.speed_info = speed_info          # velocidad que dibuja la etiqueta (la del vídeo exportado), o None
        self.click = click                    # disparos del clic ya calculados (hilo principal), o None
        self.quality = quality
        self.stem_mix = stem_mix              # {WAV de un stem: ganancia} o None (audio original)
        self._cancel = threading.Event()

    def cancel(self):
        self._cancel.set()

    def run(self):
        try:
            sv = self.services
            info = sv.probe.info(self.video)
            size = target_size(info, self.max_height)

            def render(i, t):
                pos, chord = self.states[min(i, len(self.states) - 1)]
                return render_overlay_frame(size, self.cfg, pos, self.beats, self.subs, chord, self.speed_info)
            out = sv.export_video.run(self.video, self.out, speed=self.speed, start=self.start_s, end=self.end_s,
                               max_height=self.max_height, render=render, click=self.click,
                               progress=lambda f, m: self.progress.emit(f, m), cancel=self._cancel, quality=self.quality,
                               stem_mix=self.stem_mix)
            self.done.emit(str(out))
        except Cancelled:
            self.cancelled.emit()
        except Exception as e:
            self.failed.emit(str(e))


class RampExportWorker(QThread):
    """Exporta la subida progresiva completa (un vídeo con todos los escalones)."""
    progress = Signal(float, str)
    done = Signal(str)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, video, out, plan_steps: list, start, end, max_height, cfg: OverlayConfig, beats: int, subs: int, services,
                 click: Optional[list] = None, stem_mix: Optional[dict] = None, parent=None, quality: str = Q.DEFAULT):
        """`plan_steps[i]` = (velocidad %, vueltas, estados, información de velocidad) con los estados de cada fotograma de ese
        escalón ya calculados en el hilo principal (igual que en `ExportWorker`)."""
        super().__init__(parent)
        self.video, self.out, self.plan_steps, self.start_s, self.end_s, self.max_height = video, out, plan_steps, start, end, max_height
        self.cfg, self.beats, self.subs, self.click, self.stem_mix, self.quality = cfg, beats, subs, click, stem_mix, quality
        self.services = services
        self._cancel = threading.Event()

    def cancel(self):
        self._cancel.set()

    def run(self):
        try:
            sv = self.services
            size = target_size(sv.probe.info(self.video), self.max_height)

            def maker(states, speed_info):
                def render(i, t):
                    pos, chord = states[min(i, len(states) - 1)]
                    return render_overlay_frame(size, self.cfg, pos, self.beats, self.subs, chord, speed_info)
                return render
            steps = [RampStep(pct, laps, maker(states, info)) for pct, laps, states, info in self.plan_steps]
            out = sv.export_practice.run(self.video, self.out, steps, start=self.start_s, end=self.end_s, max_height=self.max_height,
                                         stem_mix=self.stem_mix, click=self.click, quality=self.quality, cancel=self._cancel,
                                         progress=lambda f, m: self.progress.emit(f, m))
            self.done.emit(str(out))
        except Cancelled:
            self.cancelled.emit()
        except Exception as e:
            self.failed.emit(str(e))


class ExportDialog(QDialog):
    """Opciones de la exportación. Tras aceptar: `.speed`, `.start`, `.end`, `.max_height`, `.metro`, `.chords`."""
    ROW_H = 26      # alto común de las casillas y de las opciones del tramo
    ROW_GAP = 4     # hueco común entre filas

    def __init__(self, video: Path, speed_pct: int, loop: Optional[tuple[float, float]], cfg: OverlayConfig,
                 has_grid: bool, has_chords: bool, settings, parent=None, spans: Optional[dict] = None,
                 current: float = 0.0, has_click: bool = False, stems_summary: Optional[str] = None, ramp_plan=None,
                 sections: Optional[list] = None):
        """`spans`: compases con rasgueos {n.º−1: (inicio, fin)}; `current`: posición actual del vídeo (s); `sections`: secciones de la
        canción como (texto del desplegable, inicio, fin, nombre para el archivo)."""
        super().__init__(parent)
        self.setWindowTitle("Exportar vídeo con la superposición")
        self.info: VideoInfo = bootstrap.services().probe.info(video)
        self.loop = loop
        self.spin_speed = QSpinBox(); self.spin_speed.setRange(25, 150); self.spin_speed.setSuffix(" %")
        self.spin_speed.setValue(int(speed_pct))
        self.spans = spans or {}
        D = self.info.duration
        self.r_all = QRadioButton("Todo el vídeo")
        self.r_loop = QRadioButton("El bucle actual")
        if loop is None:
            self.r_loop.setEnabled(False); self.r_loop.setText("El bucle actual (no hay bucle)")
        else:
            self.r_loop.setText(f"El bucle actual ({format_time(loop[0])} – {format_time(loop[1])})")
        self.sections = list(sections or [])
        self.r_section = QRadioButton("Una sección")
        self.cmb_section = QComboBox()
        for text, a_, b_, name in self.sections:
            self.cmb_section.addItem(text, (a_, b_, name))
        if self.sections:
            inside = next((i for i, (_t, a_, b_, _n) in enumerate(self.sections) if a_ - 1e-6 <= current < b_), 0)
            self.cmb_section.setCurrentIndex(inside)               # la sección en la que estás
        else:
            self.r_section.setEnabled(False); self.r_section.setText("Una sección (aún no hay secciones)")
            self.cmb_section.setEnabled(False)
        self.cmb_section.activated.connect(lambda *_: self.r_section.setChecked(True))
        self.r_bars = QRadioButton("Compases")
        self.r_time = QRadioButton("De una marca de tiempo a otra")
        self.r_all.setChecked(True)
        self.bar_from, self.bar_to = QSpinBox(), QSpinBox()
        nums = sorted(b + 1 for b in self.spans)
        if nums:
            for sb in (self.bar_from, self.bar_to):
                sb.setRange(nums[0], nums[-1])
            lo, hi = self._bars_of(loop) if loop else self._bars_of((current, current))
            self.bar_from.setValue(lo); self.bar_to.setValue(hi)
        else:
            self.r_bars.setEnabled(False); self.r_bars.setText("Compases (aún no hay cuadrícula)")
            self.bar_from.setEnabled(False); self.bar_to.setEnabled(False)
        t0, t1 = loop if loop else (current, min(current + 10.0, D))
        self.t_from, self.t_to = QLineEdit(format_time(t0)), QLineEdit(format_time(t1))
        for le in (self.t_from, self.t_to):
            le.setFixedWidth(80); le.setToolTip("Minutos y segundos: 18,8 · 0:18,8 · 1:05")
        self.cmb_h = QComboBox()
        self.cmb_h.addItem(f"Original ({self.info.width}×{self.info.height})", None)
        for h in (1080, 720):
            if h < self.info.height:
                w, _ = target_size(self.info, h)
                self.cmb_h.addItem(f"{h}p ({w}×{h})", h)
        want = settings.value("export_height", None)
        want = int(want) if want not in (None, "", "None") else None
        i = self.cmb_h.findData(want)
        self.cmb_h.setCurrentIndex(i if i >= 0 else 0)
        self.cmb_quality = QComboBox()
        for lv in Q.LEVELS:
            self.cmb_quality.addItem(Q.LABELS[lv], lv)
            self.cmb_quality.setItemData(self.cmb_quality.count() - 1, Q.TIPS[lv], Qt.ToolTipRole)
        self.cmb_quality.setCurrentIndex(max(0, self.cmb_quality.findData(Q.normalize(settings.value("quality", Q.DEFAULT)))))
        self.cmb_quality.setToolTip("Calidad de la codificación frente a tiempo. Es la misma opción del menú Archivo → Calidad de procesado.")
        self.chk_metro = QCheckBox("Metrónomo visual (compás y pulso)")
        self.chk_metro.setChecked(cfg.enabled and has_grid); self.chk_metro.setEnabled(has_grid)
        self.chk_chords = QCheckBox("Acordes (acorde actual, destello y, si está activo, el siguiente)")
        self.chk_chords.setChecked(cfg.chord_enabled and has_chords); self.chk_chords.setEnabled(has_chords)
        self.chk_next = QCheckBox("Avisar del acorde siguiente («→ G en 2 pulsos»)")
        self.chk_next.setChecked(cfg.chord_next)
        self.chk_next.setToolTip("Solo se muestra si el tramo siguiente tiene nombre")
        self.chk_chords.toggled.connect(self.chk_next.setEnabled); self.chk_next.setEnabled(self.chk_chords.isChecked())
        self.chk_speed = QCheckBox("Velocidad (etiqueta con la velocidad del vídeo exportado)")
        self.chk_speed.setChecked(cfg.speed_enabled)
        self.chk_speed.setToolTip("Dibuja «60 %» (por ejemplo) sobre el vídeo. A velocidad normal solo sale si en «Ajustes…» está "
                                  "activado «Mostrar también a velocidad normal».")
        self.chk_click = QCheckBox("Incluir el clic (metrónomo sonoro, a la velocidad de la imagen)")
        self.chk_click.setChecked(False); self.chk_click.setEnabled(has_click)
        self.chk_click.setToolTip("Mezcla el clic en el audio del vídeo con los sonidos y volúmenes de «Ajustes del clic»."
                                  if has_click else "Hace falta una cuadrícula (tempo) para generar el clic.")
        self.ramp_plan = ramp_plan
        self.chk_stems = QCheckBox("Solo los stems elegidos en la Práctica")
        self.chk_stems.setEnabled(bool(stems_summary))
        self.chk_stems.setChecked(bool(stems_summary) and settings.value("export_stems", False, type=bool))
        self.chk_stems.setToolTip(f"El audio exportado es la mezcla de la Práctica: {stems_summary}." if stems_summary else
                                  "Hace falta haber separado el audio en la Práctica (modo «Práctica»).")
        self.chk_ramp = QCheckBox("Subida progresiva completa (cada escalón repetido sus vueltas)")
        self.chk_ramp.setEnabled(ramp_plan is not None)
        self.chk_ramp.setToolTip(("Un solo vídeo con los escalones del plan de la Práctica: " + ", ".join(f"{v} %" for v in ramp_plan.steps())
                                  + f", {ramp_plan.laps} vueltas cada uno. Ignora la velocidad de arriba; se usa el tramo elegido.")
                                 if ramp_plan is not None else "")
        self.chk_ramp.toggled.connect(lambda on: (self.spin_speed.setEnabled(not on), self._update_len()))
        self.lbl_summary = QLabel(); self.lbl_summary.setObjectName("muted"); self.lbl_summary.setTextFormat(Qt.RichText)

        def section(text):
            lb = QLabel(text); lb.setObjectName("sect"); return lb

        def field(text, w):
            c = QVBoxLayout(); c.setSpacing(3); c.addWidget(section(text)); c.addWidget(w); return c
        info = QLabel(f"{Path(video).name} · {self.info.width}×{self.info.height} · {self.info.duration:.1f} s · "
                      f"{self.info.fps:g} fps")
        info.setObjectName("muted")
        top = QHBoxLayout(); top.setSpacing(18)
        top.addLayout(field("VELOCIDAD", self.spin_speed)); top.addLayout(field("TAMAÑO", self.cmb_h))
        top.addLayout(field("CALIDAD", self.cmb_quality)); top.addStretch()
        # las cuatro opciones del tramo (y las casillas) miden y se separan igual, tengan o no campos al lado
        grid = QGridLayout(); grid.setHorizontalSpacing(10); grid.setVerticalSpacing(self.ROW_GAP)
        mid = Qt.AlignVCenter
        grid.addWidget(self.r_all, 0, 0, 1, 5, mid)
        grid.addWidget(self.r_loop, 1, 0, 1, 5, mid)
        grid.addWidget(self.r_bars, 2, 0, mid); grid.addWidget(QLabel("del"), 2, 1, mid); grid.addWidget(self.bar_from, 2, 2, mid)
        grid.addWidget(QLabel("al"), 2, 3, mid); grid.addWidget(self.bar_to, 2, 4, mid)
        grid.addWidget(self.r_time, 3, 0, mid); grid.addWidget(QLabel("de"), 3, 1, mid); grid.addWidget(self.t_from, 3, 2, mid)
        grid.addWidget(QLabel("a"), 3, 3, mid); grid.addWidget(self.t_to, 3, 4, mid)
        grid.addWidget(self.r_section, 4, 0, mid); grid.addWidget(self.cmb_section, 4, 1, 1, 4, mid)
        for r in range(5):
            grid.setRowMinimumHeight(r, self.ROW_H + 6)
        grid.setColumnStretch(5, 1)
        checks = QVBoxLayout(); checks.setSpacing(self.ROW_GAP)
        for c in (self.chk_metro, self.chk_chords, self.chk_next, self.chk_speed, self.chk_click, self.chk_stems, self.chk_ramp):
            c.setMinimumHeight(self.ROW_H); checks.addWidget(c)
        lay = QVBoxLayout(self); lay.setContentsMargins(18, 14, 18, 14); lay.setSpacing(10)
        lay.addWidget(info); lay.addLayout(top); lay.addWidget(section("TRAMO")); lay.addLayout(grid)
        lay.addWidget(self.lbl_summary); lay.addWidget(section("SUPERPOSICIÓN Y SONIDO")); lay.addLayout(checks)
        if not (has_grid or has_chords):
            warn = QLabel("⚠ Este vídeo aún no tiene cuadrícula ni acordes: se exportará sin superposición.")
            warn.setStyleSheet("color:#c60;")
            lay.addWidget(warn)
        btns = QHBoxLayout(); ok = QPushButton("Exportar…"); ok.setDefault(True); cancel = QPushButton("Cancelar")
        self.btn_ok = ok
        ok.clicked.connect(self.accept); cancel.clicked.connect(self.reject)
        btns.addStretch(); btns.addWidget(cancel); btns.addWidget(ok); lay.addLayout(btns)
        self.spin_speed.valueChanged.connect(self._update_len)
        for r in (self.r_all, self.r_loop, self.r_bars, self.r_time, self.r_section):
            r.toggled.connect(self._update_len)
        self.cmb_section.currentIndexChanged.connect(self._update_len)
        for sb in (self.bar_from, self.bar_to):
            sb.valueChanged.connect(self._bars_edited)
        for le in (self.t_from, self.t_to):
            le.textEdited.connect(self._time_edited)
            le.editingFinished.connect(self._time_finished)
        self._update_len()

    def _bars_of(self, span: tuple[float, float]) -> tuple[int, int]:
        """Números de compás (desde 1) que cubren el tramo [a, b]."""
        a, b = span
        keys = sorted(self.spans)
        first = next((k for k in reversed(keys) if self.spans[k][0] <= a + 1e-6), keys[0])
        last = next((k for k in reversed(keys) if self.spans[k][0] < b - 1e-6 or self.spans[k][0] <= a + 1e-6), keys[-1])
        return first + 1, max(first, last) + 1

    def _bars_edited(self, *_):
        sender = self.sender()
        if self.bar_from.value() > self.bar_to.value():          # el rango nunca queda al revés
            (self.bar_to if sender is self.bar_from else self.bar_from).setValue(sender.value())
        self.r_bars.setChecked(True)
        self._update_len()

    def _time_edited(self, *_):
        self.r_time.setChecked(True)
        self._update_len()

    def _time_finished(self):
        for le in (self.t_from, self.t_to):                      # deja el texto en un formato uniforme
            v = parse_time(le.text())
            if v is not None:
                le.setText(format_time(min(v, self.info.duration)))
        self._update_len()

    def _range(self) -> tuple[float, Optional[float]]:
        """(inicio, fin) del tramo elegido; fin None = hasta el final del vídeo. (nan, nan) si no es válido."""
        if self.r_loop.isChecked() and self.loop:
            return float(self.loop[0]), float(self.loop[1])
        if self.r_section.isChecked() and self.sections:
            a_, b_, _name = self.cmb_section.currentData()
            return float(a_), min(float(b_), self.info.duration)
        if self.r_bars.isChecked() and self.spans:
            sp = bar_range_span(self.spans, self.bar_from.value(), self.bar_to.value())
            if sp is not None:
                return sp[0], min(sp[1], self.info.duration)
        if self.r_time.isChecked():
            a, b = parse_time(self.t_from.text()), parse_time(self.t_to.text())
            if a is None or b is None or a >= self.info.duration or b - a < 0.1:
                return float("nan"), float("nan")
            return a, min(b, self.info.duration)
        return 0.0, None

    @property
    def valid(self) -> bool:
        return self._range()[0] == self._range()[0]

    def _update_len(self, *_):
        """Una sola línea: cuánto durará el vídeo exportado y qué tramo del original cubre (o el aviso si las marcas no valen)."""
        a, b = self._range()
        if a != a:
            self.lbl_summary.setText("<span style='color:#e0a030'>⚠ Revisa las marcas de tiempo: la segunda debe ser posterior a "
                                     "la primera y estar dentro del vídeo.</span>")
            self.btn_ok.setEnabled(False)
            return
        self.btn_ok.setEnabled(True)
        end = self.info.duration if b is None else b
        if self.ramp:
            total = sum(self.ramp_plan.laps * (end - a) / (v / 100) for v in self.ramp_plan.steps())
            self.lbl_summary.setText(f"Subida de {len(self.ramp_plan.steps())} escalones: durará <b style='color:#d7d9de'>{format_time(total)}</b>"
                                     f" &nbsp;·&nbsp; tramo del original {format_time(a)} – {format_time(end)}")
            return
        self.lbl_summary.setText(f"Durará <b style='color:#d7d9de'>{format_time((end - a) / self.speed)}</b>"
                                 f" &nbsp;·&nbsp; tramo del original {format_time(a)} – {format_time(end)}")

    @property
    def label(self) -> str:
        """Texto corto del tramo para el nombre del archivo."""
        if self.r_section.isChecked() and self.sections:
            return self.cmb_section.currentData()[2].replace("/", "-").replace(":", ".")
        if self.r_bars.isChecked() and self.spans:
            lo, hi = sorted((self.bar_from.value(), self.bar_to.value()))
            return f"compases {lo}" if lo == hi else f"compases {lo}-{hi}"
        if self.r_time.isChecked() or self.r_loop.isChecked():
            a, b = self._range()
            return f"{format_time(a).replace(':', '.')}-{format_time(b).replace(':', '.')}".replace(",", "_")
        return ""

    # resultados
    @property
    def quality(self) -> str:
        return self.cmb_quality.currentData()

    @property
    def speed(self) -> float:
        return self.spin_speed.value() / 100

    @property
    def start(self) -> float:
        return self._range()[0]

    @property
    def end(self) -> Optional[float]:
        return self._range()[1]

    @property
    def max_height(self) -> Optional[int]:
        return self.cmb_h.currentData()

    @property
    def metro(self) -> bool:
        return self.chk_metro.isChecked()

    @property
    def speed_label(self) -> bool:
        return self.chk_speed.isChecked()

    @property
    def click(self) -> bool:
        return self.chk_click.isChecked()

    @property
    def use_stems(self) -> bool:
        return self.chk_stems.isChecked()

    @property
    def ramp(self) -> bool:
        return self.chk_ramp.isChecked() and self.ramp_plan is not None

    @property
    def chords(self) -> bool:
        return self.chk_chords.isChecked()

    @property
    def next_chord(self) -> bool:
        return self.chk_next.isChecked()
