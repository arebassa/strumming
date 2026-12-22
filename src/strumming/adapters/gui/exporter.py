"""Exportar el vídeo con la capa: dibujo de cada fotograma, tarea en segundo plano y ventana de opciones."""
from __future__ import annotations

import dataclasses
import threading
from pathlib import Path
from typing import Callable, Optional

from PySide6.QtCore import QRectF, Qt, QThread, Signal
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import (QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea,
                               QSpinBox, QStackedWidget, QVBoxLayout, QWidget)

from ...domain import quality as Q
from ... import bootstrap
from ...application.errors import Cancelled
from ...application.export_practice import Piece
from ...domain.timecodes import (VideoInfo, bar_range_span, format_time, frame_times, parse_time, span_label, target_size)
from ...domain.video_zoom import Zoom, crop_box, output_size
from .widgets import chip, segmented
from .overlay import OverlayConfig, export_config, paint_chord_overlay, paint_overlay, paint_section_overlay, paint_speed_overlay, speed_text


def render_overlay_frame(size: tuple[int, int], cfg: OverlayConfig, pos, beats: int, subs: int, chord_info,
                         speed_info=None) -> Optional[bytes]:
    """Píxeles BGRA (sin premultiplicar) de la capa para un fotograma, dibujada con el mismo código que en pantalla.
    None si no hay nada que dibujar."""
    metro = cfg.enabled and pos is not None
    chord = cfg.chord_enabled and chord_info is not None
    speed = cfg.speed_enabled and speed_text(cfg, speed_info) is not None
    section = cfg.show_section and bool(getattr(pos, "section", None))
    if not (metro or chord or speed or section):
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
        paint_section_overlay(p, r, cfg, pos)
    finally:
        p.end()
    return bytes(img.constBits())


def render_export(services, video, out, *, speed, start, end, max_height, cfg: OverlayConfig, states: list, beats: int, subs: int,
                  click=None, speed_info=None, quality: str = Q.DEFAULT, stem_mix=None, zoom=None, progress=None, cancel=None):
    """Compone el vídeo con la capa de cada fotograma (`states`). Lo usan la ventana y «strumming export»."""
    size = output_size(services.probe.info(video), max_height, zoom)      # la capa se dibuja al tamaño de lo que sale (la zona, si hay zoom)

    def render(i, _t):
        pos, chord = states[min(i, len(states) - 1)]
        return render_overlay_frame(size, cfg, pos, beats, subs, chord, speed_info)
    return services.export_video.run(video, out, speed=speed, start=start, end=end, max_height=max_height, render=render, click=click,
                                     progress=progress, cancel=cancel, quality=quality, stem_mix=stem_mix, zoom=zoom)


class ExportWorker(QThread):
    progress = Signal(float, str)
    done = Signal(str)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, video, out, speed, start, end, max_height, cfg: OverlayConfig,
                 states: list, beats: int, subs: int, services, click: Optional[list] = None, speed_info=None, parent=None, quality: str = Q.DEFAULT,
                 stem_mix: Optional[dict] = None, zoom: Optional[Zoom] = None):
        """`states[i]` = (BeatPosition | None, ChordInfo | None) del fotograma de salida i, ya calculado en el hilo
        principal: así el hilo no toca los datos que el usuario podría seguir editando. `zoom` = la zona del vídeo que se exporta (None = entero)."""
        super().__init__(parent)
        self.video, self.out, self.speed, self.start_s, self.end_s, self.max_height = video, out, speed, start, end, max_height
        self.cfg, self.states, self.beats, self.subs = cfg, states, beats, subs
        self.services = services
        self.speed_info = speed_info          # velocidad que dibuja la etiqueta (la del vídeo exportado), o None
        self.click = click                    # disparos del clic ya calculados (hilo principal), o None
        self.quality = quality
        self.stem_mix = stem_mix              # {WAV de un stem: ganancia} o None (audio original)
        self.zoom = zoom
        self._cancel = threading.Event()

    def cancel(self):
        self._cancel.set()

    def run(self):
        try:
            out = render_export(self.services, self.video, self.out, speed=self.speed, start=self.start_s, end=self.end_s,
                                max_height=self.max_height, cfg=self.cfg, states=self.states, beats=self.beats, subs=self.subs,
                                click=self.click, speed_info=self.speed_info, quality=self.quality, stem_mix=self.stem_mix, zoom=self.zoom,
                                progress=lambda f, m: self.progress.emit(f, m), cancel=self._cancel)
            self.done.emit(str(out))
        except Cancelled:
            self.cancelled.emit()
        except Exception as e:
            self.failed.emit(str(e))


class PiecesExportWorker(QThread):
    """Exporta en un solo vídeo varias partes seguidas: la subida progresiva, varias secciones o las dos cosas."""
    progress = Signal(float, str)
    done = Signal(str)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, video, out, parts: list, max_height, cfg: OverlayConfig, beats: int, subs: int, services,
                 click: Optional[list] = None, stem_mix: Optional[dict] = None, parent=None, quality: str = Q.DEFAULT,
                 zoom: Optional[Zoom] = None):
        """`parts[i]` = (inicio, fin, velocidad %, vueltas, estados, información de velocidad, nombre) con los estados de cada
        fotograma de esa parte ya calculados en el hilo principal (igual que en `ExportWorker`)."""
        super().__init__(parent)
        self.video, self.out, self.parts, self.max_height = video, out, parts, max_height
        self.cfg, self.beats, self.subs, self.click, self.stem_mix, self.quality = cfg, beats, subs, click, stem_mix, quality
        self.zoom = zoom
        self.services = services
        self._cancel = threading.Event()

    def cancel(self):
        self._cancel.set()

    def run(self):
        try:
            sv = self.services
            size = output_size(sv.probe.info(self.video), self.max_height, self.zoom)

            def maker(states, speed_info):
                def render(i, t):
                    pos, chord = states[min(i, len(states) - 1)]
                    return render_overlay_frame(size, self.cfg, pos, self.beats, self.subs, chord, speed_info)
                return render
            pieces = [Piece(a, b, pct, laps, maker(states, info), name) for a, b, pct, laps, states, info, name in self.parts]
            out = sv.export_practice.run_pieces(self.video, self.out, pieces, max_height=self.max_height, stem_mix=self.stem_mix,
                                                click=self.click, quality=self.quality, cancel=self._cancel,
                                                progress=lambda f, m: self.progress.emit(f, m), zoom=self.zoom)
            self.done.emit(str(out))
        except Cancelled:
            self.cancelled.emit()
        except Exception as e:
            self.failed.emit(str(e))


class CutOption:
    """Una opción del desplegable «Qué parte», que se maneja como un botón de opción (`isChecked`, `setChecked`, `isEnabled`…)."""

    def __init__(self, combo: QComboBox, index: int):
        self.combo, self.index = combo, index

    def isChecked(self) -> bool:
        return self.combo.currentIndex() == self.index

    def setChecked(self, on: bool = True) -> None:
        if on:
            self.combo.setCurrentIndex(self.index)

    def isEnabled(self) -> bool:
        return self.combo.model().item(self.index).isEnabled()

    def setEnabled(self, on: bool, tip: str = "") -> None:
        item = self.combo.model().item(self.index)
        item.setEnabled(on)
        if tip:
            self.combo.setItemData(self.index, tip, Qt.ToolTipRole)

    def setText(self, text: str) -> None:
        self.combo.setItemText(self.index, text)

    def text(self) -> str:
        return self.combo.itemText(self.index)


class ExportDialog(QDialog):
    """Opciones de la exportación, en bloques: Qué parte · Velocidad · Sonido · Se dibuja sobre el vídeo.

    Una elección entre varias es un selector segmentado o un desplegable; un sí/no es siempre una etiqueta que se enciende.
    Tras aceptar: `.speed`, `.start`, `.end`, `.pieces`, `.max_height`, `.metro`, `.chords`…"""
    ALL, LOOP, SECTION, SECTIONS, BARS, TIME = range(6)

    def __init__(self, video: Path, speed_pct: int, loop: Optional[tuple[float, float]], cfg: OverlayConfig,
                 has_grid: bool, has_chords: bool, settings, parent=None, spans: Optional[dict] = None,
                 current: float = 0.0, has_click: bool = False, stems_summary: Optional[str] = None, ramp_plan=None,
                 sections: Optional[list] = None, edit_plan: Optional[Callable[[], None]] = None,
                 overlay_settings: Optional[Callable[[], None]] = None, zoom: Optional[Zoom] = None,
                 overlay_warnings: Optional[Callable] = None):
        """`spans`: compases con rasgueos {n.º−1: (inicio, fin)}; `current`: posición actual del vídeo (s); `sections`: secciones de la
        canción como (texto, inicio, fin, nombre para el archivo); `edit_plan` y `overlay_settings`: abren esos ajustes; `zoom`: la zona
        del vídeo que se está viendo (la opción «Con el zoom del vídeo» solo existe si la hay)."""
        super().__init__(parent)
        self.setWindowTitle("Exportar vídeo con la superposición")
        self.info: VideoInfo = bootstrap.services().probe.info(video)
        self.loop, self.spans, self.ramp_plan = loop, spans or {}, ramp_plan
        self.sections = list(sections or [])
        D = self.info.duration

        # --- qué parte
        self.cut = QComboBox()
        self.cut.addItems(["Todo el vídeo", "El bucle actual", "Una sección", "Varias secciones", "Compases", "De una marca de tiempo a otra"])
        self.r_all, self.r_loop, self.r_section, self.r_sections, self.r_bars, self.r_time = (CutOption(self.cut, i) for i in range(6))
        if loop is None:
            self.r_loop.setEnabled(False, "No hay un bucle marcado"); self.r_loop.setText("El bucle actual (no hay bucle)")
        else:
            self.r_loop.setText(f"El bucle actual ({format_time(loop[0])} – {format_time(loop[1])})")
        self.cmb_section = QComboBox()
        for text, a_, b_, name in self.sections:
            self.cmb_section.addItem(text, (a_, b_, name))
        inside = next((i for i, (_t, a_, b_, _n) in enumerate(self.sections) if a_ - 1e-6 <= current < b_), 0)
        if self.sections:
            self.cmb_section.setCurrentIndex(inside)               # la sección en la que estás
        else:
            for r in (self.r_section, self.r_sections):
                r.setEnabled(False, "Aún no hay secciones: guárdalas desde un bucle")
            self.r_section.setText("Una sección (aún no hay secciones)"); self.r_sections.setText("Varias secciones (aún no hay secciones)")
        self.cmb_section.activated.connect(lambda *_: self.r_section.setChecked(True))
        self.section_chips: list[QPushButton] = []
        multi = QWidget(); mg = QGridLayout(multi); mg.setContentsMargins(0, 0, 0, 0); mg.setHorizontalSpacing(6); mg.setVerticalSpacing(6)
        for i, (text, _a, _b, _n) in enumerate(self.sections):
            c = chip(text, i == inside, "Márcala para incluirla; salen en el orden de la canción")
            c.toggled.connect(self._update_len)
            self.section_chips.append(c); mg.addWidget(c, i // 2, i % 2)
        mg.setColumnStretch(2, 1); mg.setContentsMargins(0, 0, 8, 0)
        self.multi_area = QScrollArea(); self.multi_area.setWidget(multi); self.multi_area.setWidgetResizable(True)
        self.multi_area.setFrameShape(QFrame.NoFrame); self.multi_area.setFixedHeight(min(150, 36 * max(1, (len(self.sections) + 1) // 2) + 4))
        self.multi_area.setStyleSheet("QScrollArea,QScrollArea>QWidget>QWidget{background:transparent;}")
        multi.setObjectName("multi"); multi.setStyleSheet("QWidget#multi{background:transparent;}")
        self.bar_from, self.bar_to = QSpinBox(), QSpinBox()
        nums = sorted(b + 1 for b in self.spans)
        if nums:
            for sb in (self.bar_from, self.bar_to):
                sb.setRange(nums[0], nums[-1])
            lo, hi = self._bars_of(loop) if loop else self._bars_of((current, current))
            self.bar_from.setValue(lo); self.bar_to.setValue(hi)
        else:
            self.r_bars.setEnabled(False, "Hace falta una cuadrícula"); self.r_bars.setText("Compases (aún no hay cuadrícula)")
            self.bar_from.setEnabled(False); self.bar_to.setEnabled(False)
        t0, t1 = loop if loop else (current, min(current + 10.0, D))
        self.t_from, self.t_to = QLineEdit(format_time(t0)), QLineEdit(format_time(t1))
        for le in (self.t_from, self.t_to):
            le.setFixedWidth(80); le.setToolTip("Minutos y segundos: 18,8 · 0:18,8 · 1:05")
        self.fields = QStackedWidget()                                  # los campos de la opción elegida
        for w in (QWidget(), QWidget(), self.cmb_section, self.multi_area, self._row("del", self.bar_from, "al", self.bar_to),
                  self._row("de", self.t_from, "a", self.t_to)):
            self.fields.addWidget(w)
        self.cut.currentIndexChanged.connect(self._cut_changed)
        self.r_all.setChecked(True)

        # --- velocidad
        self.speed_group, (self.btn_fixed, self.btn_ramp), speed_row = segmented(["Fija", "Subida progresiva"])
        self.chk_ramp = self.btn_ramp
        self.spin_speed = QSpinBox(); self.spin_speed.setRange(25, 150); self.spin_speed.setSuffix(" %"); self.spin_speed.setValue(int(speed_pct))
        self.spin_speed.setFixedWidth(100)
        self.lbl_plan = QLabel(); self.lbl_plan.setObjectName("muted"); self.lbl_plan.setWordWrap(True)
        self.btn_edit_plan = QPushButton("Cambiar plan…"); self.btn_edit_plan.setVisible(edit_plan is not None)
        if edit_plan is not None:
            self.btn_edit_plan.clicked.connect(lambda: (self.reject(), edit_plan()))
        plan_row = QWidget(); pl = QHBoxLayout(plan_row); pl.setContentsMargins(0, 0, 0, 0); pl.addWidget(self.lbl_plan, 1); pl.addWidget(self.btn_edit_plan)
        self.speed_pages = QStackedWidget(); self.speed_pages.addWidget(self.spin_speed); self.speed_pages.addWidget(plan_row)
        if ramp_plan is None:
            self.btn_ramp.setEnabled(False); self.btn_ramp.setToolTip("Define el plan de subida en el modo Práctica")
        else:
            st = ramp_plan.steps()
            self.lbl_plan.setText(f"{st[0]} → {st[-1]} %, de {ramp_plan.step} en {ramp_plan.step} · {ramp_plan.laps} vueltas por escalón · "
                                  f"{len(st)} escalones")
            self.btn_ramp.setToolTip("Un solo vídeo con los escalones del plan de la Práctica; ignora la velocidad fija")
        self.speed_group.idToggled.connect(self._speed_mode)

        # --- sonido
        self.audio_group, (self.btn_original, self.btn_stems), audio_row = segmented(["Audio original", "Stems de la Práctica"])
        self.chk_stems = self.btn_stems
        self.lbl_mix = QLabel(); self.lbl_mix.setObjectName("muted"); self.lbl_mix.setWordWrap(True)
        if stems_summary:
            self.lbl_mix.setText(f"Mezcla de la Práctica: {stems_summary}")
            self.btn_stems.setToolTip(f"El audio exportado es la mezcla de la Práctica: {stems_summary}")
            if settings.value("export_stems", False, type=bool):
                self.btn_stems.setChecked(True)
        else:
            self.btn_stems.setEnabled(False)
            self.btn_stems.setToolTip("Hace falta haber separado el audio en la Práctica (modo «Práctica»)")
        self.audio_group.idToggled.connect(lambda *_: self.lbl_mix.setVisible(self.btn_stems.isChecked()))
        self.lbl_mix.setVisible(self.btn_stems.isChecked())
        self.chk_click = chip("Clic del metrónomo", False, "Mezcla el clic en el audio, a la velocidad de la imagen, con los sonidos y "
                              "volúmenes de «Ajustes del clic»." if has_click else "Hace falta una cuadrícula (tempo) para generar el clic.")
        self.chk_click.setEnabled(has_click)

        # --- se dibuja sobre el vídeo
        self.chk_metro = chip("Metrónomo", cfg.enabled and has_grid, "Compás y pulso"); self.chk_metro.setEnabled(has_grid)
        self.chk_chords = chip("Acordes", cfg.chord_enabled and has_chords, "Acorde actual y su destello"); self.chk_chords.setEnabled(has_chords)
        self.chk_next = chip("Acorde siguiente", cfg.chord_next or cfg.chord_beats, "El acorde siguiente y los pulsos que faltan")
        self.chk_chords.toggled.connect(self.chk_next.setEnabled); self.chk_next.setEnabled(self.chk_chords.isChecked())
        self.chk_speed = chip("Velocidad", cfg.speed_enabled, "Dibuja «60 %» (por ejemplo) sobre el vídeo. A velocidad normal solo sale si "
                              "en «Ajustes…» está activado «Mostrar también a velocidad normal».")
        self.chk_section = chip("Sección", cfg.show_section and bool(self.sections), "Nombre de la sección mientras suena (su posición se ajusta en la superposición)")
        self.chk_section.setEnabled(bool(self.sections))
        self.btn_overlay = QPushButton("Ajustes de la superposición…"); self.btn_overlay.setFlat(True)
        self.btn_overlay.setVisible(overlay_settings is not None)
        if overlay_settings is not None:
            self.btn_overlay.clicked.connect(overlay_settings)

        # --- tamaño, calidad y resumen
        self.view_zoom = zoom if zoom is not None and not zoom.is_whole else None
        self.chk_zoom = chip("Con el zoom del vídeo", True, "Exporta solo la zona ampliada que estás viendo, con la superposición dibujada sobre ella. "
                             "Sin marcar, se exporta el vídeo entero.")
        self.chk_zoom.setVisible(self.view_zoom is not None)
        self.cmb_h = QComboBox()
        want = settings.value("export_height", None)
        self._want_height = int(want) if want not in (None, "", "None") else None     # lo que la persona prefiere (no se pierde si ahora no cabe)
        self._fill_sizes()
        self.cmb_h.currentIndexChanged.connect(lambda _i: setattr(self, "_want_height", self.cmb_h.currentData()))
        self.chk_zoom.toggled.connect(lambda _on: self._fill_sizes())
        self.cmb_quality = QComboBox()
        for lv in Q.LEVELS:
            self.cmb_quality.addItem(Q.LABELS[lv], lv)
            self.cmb_quality.setItemData(self.cmb_quality.count() - 1, Q.TIPS[lv], Qt.ToolTipRole)
        self.cmb_quality.setCurrentIndex(max(0, self.cmb_quality.findData(Q.normalize(settings.value("quality", Q.DEFAULT)))))
        self.cmb_quality.setToolTip("Calidad de la codificación frente a tiempo. Es la misma opción del menú Archivo → Calidad de procesado.")
        self.lbl_summary = QLabel(); self.lbl_summary.setObjectName("muted"); self.lbl_summary.setTextFormat(Qt.RichText)
        self.lbl_summary.setWordWrap(True)

        # --- disposición
        def block(text):
            lb = QLabel(text.upper()); lb.setObjectName("sect"); return lb

        info = QLabel(f"{Path(video).name} · {self.info.width}×{self.info.height} · {self.info.duration:.1f} s · {self.info.fps:g} fps")
        info.setObjectName("muted")
        lay = QVBoxLayout(self); lay.setContentsMargins(18, 14, 18, 14); lay.setSpacing(8)
        lay.addWidget(info)
        lay.addSpacing(4); lay.addWidget(block("Qué parte")); lay.addWidget(self.cut); lay.addWidget(self.fields)
        lay.addSpacing(6); lay.addWidget(block("Velocidad")); lay.addLayout(speed_row); lay.addWidget(self.speed_pages)
        lay.addSpacing(6); lay.addWidget(block("Sonido")); lay.addLayout(audio_row); lay.addWidget(self.lbl_mix)
        lay.addLayout(self._flow(self.chk_click))
        lay.addSpacing(6); lay.addWidget(block("Se dibuja sobre el vídeo"))
        lay.addLayout(self._flow(self.chk_metro, self.chk_chords, self.chk_speed, self.chk_section))
        lay.addLayout(self._flow(self.chk_next)); lay.addWidget(self.btn_overlay, 0, Qt.AlignLeft)
        if not (has_grid or has_chords):
            warn = QLabel("⚠ Este vídeo aún no tiene cuadrícula ni acordes: se exportará sin superposición.")
            warn.setStyleSheet("color:#c60;")
            lay.addWidget(warn)
        card = QFrame(); card.setObjectName("card"); cl = QVBoxLayout(card); cl.setContentsMargins(12, 10, 12, 10); cl.setSpacing(8)
        cl.addWidget(self.lbl_summary)
        cl.addLayout(self._flow(self.chk_zoom))
        r = QHBoxLayout(); r.addWidget(QLabel("Tamaño")); r.addWidget(self.cmb_h); r.addWidget(QLabel("Calidad")); r.addWidget(self.cmb_quality); r.addStretch(1)
        cl.addLayout(r)
        lay.addSpacing(6); lay.addWidget(card)
        self.cfg, self.overlay_warnings = cfg, overlay_warnings
        self.lbl_overlay_warnings = QLabel(); self.lbl_overlay_warnings.setWordWrap(True); self.lbl_overlay_warnings.setStyleSheet("color:#c60;")
        lay.addWidget(self.lbl_overlay_warnings)
        for c in (self.chk_metro, self.chk_chords, self.chk_next, self.chk_speed, self.chk_section):
            c.toggled.connect(lambda _on: self._warn_about_overlay())
        self._warn_about_overlay()
        btns = QHBoxLayout(); ok = QPushButton("Exportar…"); ok.setDefault(True); cancel = QPushButton("Cancelar")
        self.btn_ok = ok
        ok.clicked.connect(self.accept); cancel.clicked.connect(self.reject)
        btns.addStretch(); btns.addWidget(cancel); btns.addWidget(ok); lay.addLayout(btns)
        self.spin_speed.valueChanged.connect(self._update_len)
        for sb in (self.bar_from, self.bar_to):
            sb.valueChanged.connect(self._bars_edited)
        for le in (self.t_from, self.t_to):
            le.textEdited.connect(self._time_edited)
            le.editingFinished.connect(self._time_finished)
        self._cut_changed(self.cut.currentIndex())
        self._speed_mode()
        self._update_len()

    @property
    def zoom(self) -> Optional[Zoom]:
        """La zona del vídeo que se exporta; None = el vídeo entero (no había zoom o se ha desmarcado la opción)."""
        return self.view_zoom if self.view_zoom is not None and self.chk_zoom.isChecked() else None

    def _exported_info(self) -> VideoInfo:
        """El tamaño de lo que se exporta: la zona (en píxeles reales) si el zoom está marcado, o el vídeo entero."""
        z = self.zoom
        if z is None:
            return self.info
        _x, _y, w, h = crop_box(z, self.info.width, self.info.height)
        return dataclasses.replace(self.info, width=w, height=h)

    def _fill_sizes(self) -> None:
        """Las opciones de tamaño de lo que se exporta (nunca se ofrece ampliar), conservando lo que la persona prefería si sigue valiendo."""
        info = self._exported_info()
        self.cmb_h.blockSignals(True)
        self.cmb_h.clear()
        self.cmb_h.addItem(f"Original ({info.width}×{info.height})", None)
        for h in (1080, 720):
            if h < info.height:
                w, _ = target_size(info, h)
                self.cmb_h.addItem(f"{h}p ({w}×{h})", h)
        i = self.cmb_h.findData(self._want_height)
        self.cmb_h.setCurrentIndex(i if i >= 0 else 0)
        self.cmb_h.blockSignals(False)

    @property
    def preferred_height(self) -> Optional[int]:
        """El alto que la persona eligió (o tenía guardado), aunque con la zona marcada no se ofrezca: es lo que se recuerda para la próxima vez."""
        return self._want_height

    def _warn_about_overlay(self) -> None:
        """Lo que no cabe o se pisa con lo que se va a exportar (no impide exportar)."""
        messages = []
        if self.overlay_warnings is not None:
            cfg = export_config(self.cfg, metro=self.chk_metro.isChecked(), chords=self.chk_chords.isChecked(), nxt=self.chk_next.isChecked(),
                                speed_label=self.chk_speed.isChecked(), section=self.chk_section.isChecked())
            messages = self.overlay_warnings(cfg)
        self.lbl_overlay_warnings.setText("\n".join("⚠ " + m for m in messages))
        self.lbl_overlay_warnings.setVisible(bool(messages))

    def sync_overlay(self, cfg: OverlayConfig) -> None:
        """Vuelve a leer las etiquetas de la superposición tras cambiarla en sus ajustes."""
        self.cfg = cfg
        for c, on in ((self.chk_metro, cfg.enabled), (self.chk_chords, cfg.chord_enabled), (self.chk_next, cfg.chord_next or cfg.chord_beats),
                      (self.chk_speed, cfg.speed_enabled), (self.chk_section, cfg.show_section)):
            if c.isEnabled() or c is self.chk_next:
                c.setChecked(on)
        self._warn_about_overlay()

    @staticmethod
    def _row(a: str, wa, b: str, wb) -> QWidget:
        w = QWidget(); l = QHBoxLayout(w); l.setContentsMargins(0, 0, 0, 0); l.setSpacing(8)
        for x in (QLabel(a), wa, QLabel(b), wb):
            l.addWidget(x)
        l.addStretch(1)
        return w

    @staticmethod
    def _flow(*widgets) -> QHBoxLayout:
        r = QHBoxLayout(); r.setSpacing(8)
        for w in widgets:
            r.addWidget(w)
        r.addStretch(1)
        return r

    def _cut_changed(self, i: int) -> None:
        self.fields.setCurrentIndex(i)
        self.fields.setVisible(i >= self.SECTION)
        self.multi_area.setVisible(i == self.SECTIONS)
        self.adjustSize()
        self._update_len()

    def _speed_mode(self, *_) -> None:
        ramp = self.btn_ramp.isChecked()
        self.speed_pages.setCurrentIndex(1 if ramp else 0)
        self.spin_speed.setEnabled(not ramp)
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

    def _chosen(self) -> list[int]:
        """Índices de las secciones marcadas en «Varias secciones», en el orden de la canción."""
        return [i for i, c in enumerate(self.section_chips) if c.isChecked()]

    def _range(self) -> tuple[float, Optional[float]]:
        """(inicio, fin) del tramo elegido; fin None = hasta el final del vídeo. (nan, nan) si no es válido."""
        if self.r_loop.isChecked() and self.loop:
            return float(self.loop[0]), float(self.loop[1])
        if self.r_section.isChecked() and self.sections:
            a_, b_, _name = self.cmb_section.currentData()
            return float(a_), min(float(b_), self.info.duration)
        if self.r_sections.isChecked() and self.sections:
            chosen = self._chosen()
            if not chosen:
                return float("nan"), float("nan")
            return float(self.sections[chosen[0]][1]), min(float(self.sections[chosen[-1]][2]), self.info.duration)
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
    def is_multi(self) -> bool:
        """Dos o más secciones marcadas: se exporta un vídeo con todas seguidas."""
        return self.r_sections.isChecked() and len(self._chosen()) >= 2

    @property
    def pieces(self) -> list[tuple[float, float, str]]:
        """Los tramos a exportar, en el orden del vídeo: [(inicio, fin, nombre)]. Uno solo salvo con varias secciones."""
        if self.is_multi:
            return [(float(self.sections[i][1]), min(float(self.sections[i][2]), self.info.duration), self.sections[i][3]) for i in self._chosen()]
        a, b = self._range()
        return [(a, self.info.duration if b is None else b, self.label)]

    @property
    def valid(self) -> bool:
        return self._range()[0] == self._range()[0]

    def _update_len(self, *_):
        """Cuánto durará el vídeo exportado y qué cubre (o el aviso si lo elegido no vale)."""
        if not hasattr(self, "btn_ok"):
            return
        a, b = self._range()
        if a != a:
            msg = ("Marca al menos una sección." if self.r_sections.isChecked() else
                   "Revisa las marcas de tiempo: la segunda debe ser posterior a la primera y estar dentro del vídeo.")
            self.lbl_summary.setText(f"<span style='color:#e0a030'>⚠ {msg}</span>")
            self.btn_ok.setEnabled(False)
            return
        self.btn_ok.setEnabled(True)
        spans = [(p[0], p[1]) for p in self.pieces]
        bold = lambda t: f"<b style='color:#d7d9de'>{t}</b>"
        if self.ramp:
            steps = self.ramp_plan.steps()
            total = sum(self.ramp_plan.laps * (y - x) / (v / 100) for x, y in spans for v in steps)
            what = f"Subida de {len(steps)} escalones" + (f" en {len(spans)} secciones" if len(spans) > 1 else "")
            tail = "" if len(spans) > 1 else f" &nbsp;·&nbsp; tramo del original {format_time(spans[0][0])} – {format_time(spans[0][1])}"
            self.lbl_summary.setText(f"{what}: durará {bold(format_time(total))}{tail}")
            return
        total = sum((y - x) / self.speed for x, y in spans)
        if len(spans) > 1:
            self.lbl_summary.setText(f"Durará {bold(format_time(total))} &nbsp;·&nbsp; {len(spans)} secciones seguidas")
        else:
            self.lbl_summary.setText(f"Durará {bold(format_time(total))} &nbsp;·&nbsp; tramo del original "
                                     f"{format_time(spans[0][0])} – {format_time(spans[0][1])}")

    @property
    def label(self) -> str:
        """Texto corto del tramo para el nombre del archivo."""
        if self.r_sections.isChecked() and self.sections and self._chosen():
            names = [self.sections[i][3].replace("/", "-").replace(":", ".") for i in self._chosen()]
            return "+".join(names) if len(names) <= 3 else f"{len(names)} secciones"
        if self.r_section.isChecked() and self.sections:
            return self.cmb_section.currentData()[2].replace("/", "-").replace(":", ".")
        if self.r_bars.isChecked() and self.spans:
            lo, hi = sorted((self.bar_from.value(), self.bar_to.value()))
            return f"compases {lo}" if lo == hi else f"compases {lo}-{hi}"
        if self.r_time.isChecked() or self.r_loop.isChecked():
            a, b = self._range()
            return span_label(a, b)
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
    def show_section(self) -> bool:
        return self.chk_section.isChecked()

    @property
    def click(self) -> bool:
        return self.chk_click.isChecked()

    @property
    def use_stems(self) -> bool:
        return self.btn_stems.isChecked()

    @property
    def ramp(self) -> bool:
        return self.btn_ramp.isChecked() and self.ramp_plan is not None

    @property
    def chords(self) -> bool:
        return self.chk_chords.isChecked()

    @property
    def next_chord(self) -> bool:
        return self.chk_next.isChecked()
