"""Ventana principal: reproductor, línea de tiempo y patrón."""
from __future__ import annotations

import dataclasses
import functools
import inspect
import json
import math
import os
import struct
import sys
import tempfile
import wave
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QEvent, QObject, QPoint, QSettings, QSize, QStringListModel, Qt, QUrl, QTimer, Signal
from PySide6.QtGui import QActionGroup, QColor, QPalette, QAction, QFont, QKeySequence, QShortcut
from PySide6.QtMultimedia import QAudio, QAudioOutput, QMediaPlayer, QSoundEffect
from PySide6.QtWidgets import (QAbstractItemView, QAbstractSpinBox, QApplication, QTextEdit, QFrame, QGridLayout, QSizePolicy, QLayout, QScrollArea, QSplitter, QButtonGroup, QCheckBox, QComboBox, QCompleter, QLineEdit, QDoubleSpinBox, QFileDialog,
                               QHBoxLayout, QLabel, QListView, QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QProgressBar, QDialog,
                               QMenu, QPushButton, QScrollBar, QSlider, QSpinBox, QToolButton, QToolTip, QVBoxLayout, QWidget)

from . import icons
from .theme import stylesheet
from .panels import (AnalysisPanel, BarsPanel, BlockEditPanel, GridPanel, MarkPanel, NamePanel, NowPanel, PatternLabel, SegmentsPanel,
                     SpeedPanel, TopBar, TransportStrip)
from .widgets import section
from ...domain import chords as chordlib
from ...domain.chord_reading import chord_info, song_start
from ... import __version__, bootstrap
from ... import app as boot
from ...domain.grid import (bar_at, bar_pattern, bar_spans, dominant_pattern,
                    format_pattern, pattern_symbol, quantize, slot_label)
from ...domain import click as clickmod
from ...domain.click import ClickSettings
from ...domain.models import DOWN, UP, Analysis, Chord, Grid, Strum
from ...application.edit_history import EditHistory
from ...application.slow_video import SlowVideo
from ...domain import quality as Q
from ...domain.timecodes import frame_times
from .click_dialog import ClickDialog
from .exporter import ExportDialog, ExportWorker
from .overlay import ANCHORS, OverlayConfig, OverlayDialog, SpeedInfo, VideoView, speed_pct
from .shortcuts import ShortcutsDialog, tip_with_key
from .tables import RowItem, RowTable, SegTable
from .timeline import Timeline
from .timeline_bar import DEFAULT_HEIGHT, MIN_HEIGHT, ResizeGrip, ZoomRow
from .workers import AnalyzeWorker, SlowWorker

MODE_QUALITY, MODE_FAST = 0, 1
VIDEO_EXTS = (".mov", ".mp4", ".m4v", ".avi", ".mkv")
MAX_RECENT = 8
# modos de trabajo (pasadas): clave, texto del botón
WORK_MODES = [("ver", "Ver"), ("ralentizar", "Ralentizar"), ("rasgueos", "Rasgueos"),
              ("marcar", "Marcar acordes"), ("nombrar", "Nombrar acordes")]
DEFAULT_MODE = "rasgueos"
MODE_ICONS = {"ver": "👁", "ralentizar": "🐢", "rasgueos": "🎸", "marcar": "📍", "nombrar": "🏷"}
def undoable(label: str, key: Optional[str] = None):
    """La acción completa cuenta como UN paso del historial (aunque guarde varias veces por dentro)."""
    def deco(fn):
        params = list(inspect.signature(fn).parameters.values())[1:]            # sin «self»
        variadic = any(p.kind == p.VAR_POSITIONAL for p in params)
        npos = sum(p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD) for p in params)

        @functools.wraps(fn)
        def wrapper(self, *a, **k):
            if not variadic:
                a = a[:npos]                 # las señales de Qt envían argumentos de más (valor, «checked»…)
            self.history.depth += 1
            try:
                return fn(self, *a, **k)
            finally:
                self.history.depth -= 1
                if self.history.depth == 0:
                    self._record(label, key)
        return wrapper
    return deco




class MainWindow(QMainWindow):
    def __init__(self, video: Optional[str] = None):
        super().__init__()
        self.setWindowTitle("Strumming")
        self.resize(1320, 880)
        self.setMinimumSize(1060, 700)
        self.setStyleSheet(stylesheet())
        self.video: Optional[Path] = None
        self.analysis: Optional[Analysis] = None
        self.media_speed = 1.0      # velocidad del archivo cargado (modo calidad)
        self._worker = None
        self._last_beat = -1
        self._acts, self._tip_bound = {}, {}          # acciones del menú por nombre; widget -> (acción, tooltip sin atajo)
        self._seeking = False
        self._spans: dict = {}
        self._bar_items: dict = {}
        self._cur_bar = None
        self.history = EditHistory()      # historial único de ediciones del análisis (ver application/edit_history.py)
        self._sel_seg = -1
        self._cur_seg = -2          # tramo que suena ahora (-1 = sin acorde aún, -3 = antes del inicio)
        self._k0 = 0                # nº de cambios anteriores al inicio fijado (no son tramos)
        self._last_commit = (0.0, "")
        self._orphans: list = []    # tareas abandonadas al cambiar de vídeo (siguen hasta terminar)
        self.settings = QSettings()
        for _k in (bootstrap.STRETCH, bootstrap.TEMPO):              # motores elegidos la última vez
            bootstrap.select(_k, self.settings.value(f"engine/{_k}"))
        self.setAcceptDrops(True)

        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.overlay_cfg = OverlayConfig.load(self.settings)
        self.vv = VideoView(self.overlay_cfg)
        self.vv.overlayMoved.connect(lambda: self._overlay_changed())
        self.player.setVideoOutput(self.vv.video_item)
        self._overlay_dlg = None
        self.vv.doubleClicked.connect(self._video_double_click)
        self.vv.clicked.connect(self._video_click)
        bar = self.vv.bar
        bar.markStart.connect(self._set_first)
        bar.shiftStart.connect(self._shift_bar_start)
        bar.sizeStep.connect(self._overlay_size_step)
        bar.nextAnchor.connect(self._overlay_next_anchor)
        bar.toggleHud.connect(lambda: self.chk_overlay.setChecked(not self.overlay_cfg.enabled))
        bar.openSettings.connect(self.open_overlay_settings)
        self.player.positionChanged.connect(self._on_position)
        self.player.mediaStatusChanged.connect(self._media_status)
        self.player.durationChanged.connect(self._on_duration)
        self.player.playbackStateChanged.connect(self._on_state)

        # el clic: un efecto de sonido por timbre, con su volumen propio (no depende del volumen general del vídeo)
        self._click_fx: dict[str, QSoundEffect] = {}
        self._click_dir = Path(tempfile.mkdtemp(prefix="strumming_click_"))
        self._click_global = self._load_click_default()

        # --- controles: cada panel construye los suyos (panels.py); aquí solo se conectan a la ventana ---
        self.top = TopBar(WORK_MODES, self.overlay_cfg)
        self.transport = TransportStrip(int(self.settings.value("volume", 100)), self.settings.value("muted", False, type=bool))
        self.speed_panel, self.analysis_panel, self.grid_panel = SpeedPanel(), AnalysisPanel(), GridPanel()
        self.block_panel, self.bars_panel, self.pattern = BlockEditPanel(), BarsPanel(), PatternLabel()
        self.mark_panel = MarkPanel(self.settings.value("snap_chords", True, type=bool))
        self.name_panel = NamePanel(float(self.settings.value("peek_s", 0.30)))
        self.segs_panel, self.now_panel = SegmentsPanel(), NowPanel()
        for p in (self.top, self.transport, self.speed_panel, self.analysis_panel, self.grid_panel, self.block_panel, self.bars_panel,
                  self.mark_panel, self.name_panel, self.segs_panel, self.now_panel):
            vars(self).update(p.exposed())              # los controles quedan accesibles como atributos de la ventana
        self.repeat_all = False
        self.btn_undo = QPushButton("Deshacer (⌘Z)")
        self.status = QLabel("Abre un vídeo para empezar.")
        self._wire_controls()

        self.timeline = Timeline()
        self.timeline.seekRequested.connect(self.seek_orig)
        self.timeline.loopChanged.connect(self._loop_changed)
        self.timeline.loopSet.connect(lambda on: self._update_repeat_ui())
        self.timeline.strumsEdited.connect(self._edited)
        self.timeline.viewChanged.connect(self._sync_scrollbar)
        self.tl_scroll = QScrollBar(Qt.Horizontal)
        self.tl_scroll.valueChanged.connect(lambda v: self.timeline.set_view_start(v / 100.0))

        # --- disposición: barra superior, vídeo + panel de opciones del modo, línea de tiempo, pie ---
        self._panels: dict = {}

        def sec(title, content, *modes, stretch=0):
            f = section(title, content)
            self._panels[f] = set(modes)
            return f, stretch

        insp = QVBoxLayout(); insp.setContentsMargins(10, 8, 10, 8); insp.setSpacing(8)
        for f, stretch in (sec("Ahora", self.now_panel, "ver"),
                           sec("Velocidad", self.speed_panel, "ralentizar"),
                           sec("Análisis", self.analysis_panel, "rasgueos"),
                           sec("Cuadrícula e inicio", self.grid_panel, "rasgueos"),
                           sec("Ajustar en bloque", self.block_panel, "rasgueos"),
                           sec("Patrón dominante · ( ) = fantasma", self.pattern, "rasgueos"),
                           sec("Compases (clic para ir)", self.bars_panel, "ver", "ralentizar", "rasgueos", stretch=1),
                           sec("Marcar cambios", self.mark_panel, "marcar"),
                           sec("Nombrar", self.name_panel, "nombrar"),
                           sec("", self.segs_panel, "marcar", "nombrar", stretch=1)):
            insp.addWidget(f, stretch)
        insp.addStretch(0)
        insp_w = QWidget(); insp_w.setObjectName("inspector"); insp_w.setLayout(insp)
        self.inspector = QScrollArea(); self.inspector.setWidgetResizable(True); self.inspector.setWidget(insp_w)
        self.inspector.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.inspector.setMinimumWidth(360); self.inspector.setMaximumWidth(540)
        self.split = QSplitter(Qt.Horizontal); self.split.addWidget(self.vv); self.split.addWidget(self.inspector)
        self.split.setStretchFactor(0, 1); self.split.setStretchFactor(1, 0); self.split.setSizes([880, 420]); self.split.setHandleWidth(1)
        self.split.setChildrenCollapsible(False)

        self.grip = ResizeGrip(); self.grip.current_height = self.timeline.height
        self.grip.resized.connect(self._set_timeline_height); self.grip.released.connect(self._save_timeline_height)
        self.grip.reset.connect(lambda: (self._set_timeline_height(DEFAULT_HEIGHT), self._save_timeline_height()))
        self.zoom_row = ZoomRow(self.timeline, self.tl_scroll)
        self._set_timeline_height(int(float(self.settings.value("timeline_h", DEFAULT_HEIGHT))))
        set_pal = self.timeline.palette(); set_pal.setColor(QPalette.Window, QColor("#17181b")); set_pal.setColor(QPalette.WindowText, QColor("#d7d9de"))
        self.timeline.setPalette(set_pal)
        self.lbl_vol.setParent(self); self.lbl_vol.hide(); self.btn_undo.setParent(self); self.btn_undo.hide()
        self.status.setContentsMargins(10, 0, 10, 4)
        root = QVBoxLayout(); root.setContentsMargins(0, 0, 0, 0); root.setSpacing(0)
        root.addWidget(self.top); root.addWidget(self.split, 1); root.addWidget(self.transport); root.addWidget(self.grip)
        root.addWidget(self.timeline); root.addWidget(self.zoom_row); root.addWidget(self.status)
        c = QWidget(); c.setLayout(root); self.setCentralWidget(c)
        _vis = self.settings.value("inspector_visible", True)
        self.btn_panel.setChecked(_vis not in (False, "false", "0", 0))
        self.inspector.setVisible(self.btn_panel.isChecked())
        self._tl_extras = [self.grip, self.zoom_row]          # lo que se oculta con la línea de tiempo
        _tv = self.settings.value("timeline_visible", True)
        self.btn_timeline.setChecked(_tv not in (False, "false", "0", 0))
        self._build_menu()
        self._bind_tips()
        self.btn_repeat.setAccessibleName("Modo de repetición")
        self._acts["Quitar el bucle"].changed.connect(lambda *_: self._update_repeat_ui())
        self._update_repeat_ui()
        self._volume_changed()

        self.timeline.chordsEdited.connect(self._chords_edited)
        self.timeline.chordSelected.connect(lambda i: self._select_segment(i, True))
        self.timeline.startChanged.connect(lambda t: self.set_song_start(t))
        self.timeline.snap_chords = self.chk_snap.isChecked()
        self._mode_changed()
        m = self.settings.value("workmode", DEFAULT_MODE)
        self.set_workmode(m if m in dict(WORK_MODES) else DEFAULT_MODE)
        if video:
            self.open_video(video)

    def _wire_controls(self):
        """Conecta los controles de los paneles con las acciones de la ventana."""
        self.btn_open.clicked.connect(self.open_dialog)
        self.btn_undo.clicked.connect(self.undo)
        self.btn_undo_icon.clicked.connect(self.undo)
        self.btn_redo_icon.clicked.connect(self.redo)
        self.top.modeSelected.connect(self.set_workmode)
        self.chk_overlay.toggled.connect(self._overlay_toggled)
        self.chk_chords_hud.toggled.connect(self._chord_hud_toggled)
        self.chk_next.toggled.connect(self._chord_next_toggled)
        self.btn_overlay.clicked.connect(self.open_overlay_settings)
        self.btn_export.clicked.connect(self.export_dialog)
        self.btn_cancel_export.clicked.connect(self._cancel_export)
        self.btn_panel.toggled.connect(self._set_inspector)
        self.btn_timeline.toggled.connect(self._set_timeline)
        # transporte
        self.btn_play.clicked.connect(self.toggle_play)
        self.transport.skipRequested.connect(self.skip)
        self.transport.speedPillClicked.connect(lambda: self.set_workmode("ralentizar"))
        self.pos_slider.sliderPressed.connect(lambda: setattr(self, "_seeking", True))
        self.pos_slider.sliderReleased.connect(self._slider_released)
        self.vol.valueChanged.connect(self._volume_changed)
        self.chk_mute.toggled.connect(self._volume_changed)
        self.btn_repeat.clicked.connect(self._click_repeat)
        self.btn_click_cfg.clicked.connect(self.open_click_settings)
        self.chk_metro.customContextMenuRequested.connect(lambda *_: self.open_click_settings())
        # velocidad y análisis
        self.mode.currentIndexChanged.connect(self._mode_changed)
        self.speed.valueChanged.connect(self._speed_label)
        self.btn_apply.clicked.connect(self.apply_speed)
        self.btn_clear.clicked.connect(self.clear_cache_clicked)
        self.btn_analyze.clicked.connect(lambda: self.analyze(False))
        self.btn_reanalyze.clicked.connect(lambda: self.analyze(True))
        self.btn_roi.clicked.connect(self.mark_roi)
        # cuadrícula y ajuste en bloque
        for w in (self.bpm, self.bar, self.subs, self.first):
            w.valueChanged.connect(self._grid_edited)
        self.btn_first.clicked.connect(self._set_first)
        self.btn_start0.clicked.connect(self._start_at_zero)
        self.btn_start_strum.clicked.connect(self._start_at_first_strum)
        self.btn_unanchor.clicked.connect(self._unanchor)
        self.chk_quant.toggled.connect(self._quant_toggled)
        self.btn_flip.clicked.connect(self._flip_directions)
        for b, d in ((self.btn_bar_l, -1), (self.btn_bar_r, 1)):
            b.clicked.connect(lambda _=False, d=d: self._shift_bar_start(d))
        for b, d in ((self.btn_sh_l, -1), (self.btn_sh_r, 1)):
            b.clicked.connect(lambda _=False, d=d: self._shift_strums(d * 0.010))
        self.bars.itemClicked.connect(self._bar_clicked)
        # acordes
        self.btn_mark.clicked.connect(self._mark_chord)
        self.chk_snap.toggled.connect(self._snap_toggled)
        self.mark_panel.startHere.connect(self._set_first)
        self.mark_panel.startAtZero.connect(self._start_at_zero)
        self.mark_panel.startAtFirstStrum.connect(self._start_at_first_strum)
        self._start_trio_mark = (self.btn_start,)
        self.name_panel.commitRequested.connect(self._commit_name)
        self.spin_peek.valueChanged.connect(lambda v: self.settings.setValue("peek_s", v))
        self.btn_unnamed.clicked.connect(self._goto_unnamed)
        self.segs_list.itemClicked.connect(lambda it: self._select_segment(self.segs_list.row(it) + self._k0, True))
        self.segs_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.segs_list.customContextMenuRequested.connect(self._segs_menu)
        self.segs_list.deleteRequested.connect(self._delete_selected_chord)
        self.btn_insert.clicked.connect(self._insert_chord_here)
        self.btn_delete.clicked.connect(self._delete_selected_chord)
        self.btn_del_prior.clicked.connect(self._delete_prior_chords)

    # ---------- utilidades de tiempo ----------
    def _factor(self) -> float:
        """Segundos de vídeo original por segundo de archivo cargado."""
        return self.media_speed if self.mode.currentIndex() == MODE_QUALITY else 1.0

    def orig_pos(self) -> float:
        return self.player.position() / 1000.0 * self._factor()

    def seek_orig(self, t: float):
        self.player.setPosition(int(t / self._factor() * 1000))

    @property
    def duration(self) -> float:
        return self.analysis.duration if self.analysis else self.player.duration() / 1000.0 * self._factor()

    @staticmethod
    def _fmt(t):
        return f"{int(t // 60)}:{t % 60:04.1f}"

    # ---------- abrir / analizar ----------
    def _build_menu(self):
        mb = self.menuBar()

        def add(menu, text, slot, shortcut=None, checkable=False):
            act = QAction(text, self)
            self._acts[text] = act
            if shortcut is not None:
                act.setShortcut(shortcut if not isinstance(shortcut, str) else QKeySequence(shortcut))
            act.setCheckable(checkable)
            act.triggered.connect(slot)
            menu.addAction(act)
            return act

        def link(act, btn):
            """Acción de menú marcable ↔ botón de la barra: siempre muestran lo mismo."""
            act.setChecked(btn.isChecked())
            act.toggled.connect(btn.setChecked)
            btn.toggled.connect(act.setChecked)

        m = mb.addMenu("Archivo")
        add(m, "Abrir vídeo…", self.open_dialog, QKeySequence.Open)
        self.menu_recent = m.addMenu("Abrir reciente")
        self._fill_recent()
        m.addSeparator()
        add(m, "Exportar vídeo con la superposición…", self.export_dialog, "Ctrl+E")
        m.addSeparator()
        add(m, "Vaciar la caché de ralentización", self.clear_cache_clicked)
        mq = m.addMenu("Calidad de procesado")
        mq.setToolTipsVisible(True)
        qgrp = QActionGroup(self); qgrp.setExclusive(True)
        self.quality_actions = {}
        for lv in Q.LEVELS:
            act = add(mq, Q.LABELS[lv], lambda *_, k=lv: self._set_quality(k), checkable=True)
            act.setToolTip(Q.TIPS[lv]); qgrp.addAction(act); self.quality_actions[lv] = act
        self.quality_actions[self.quality].setChecked(True)
        self.engine_actions = {}
        for kind, title in ((bootstrap.STRETCH, "Motor de estirado del audio"), (bootstrap.TEMPO, "Método de tempo")):
            me = m.addMenu(title); me.setToolTipsVisible(True)
            egrp = QActionGroup(self); egrp.setExclusive(True)
            for eng in bootstrap.choices(kind):
                act = add(me, eng.label, lambda *_, k=kind, n=eng.name: self._set_engine(k, n), checkable=True)
                act.setToolTip(eng.tip); egrp.addAction(act); self.engine_actions[(kind, eng.name)] = act
            self.engine_actions[(kind, bootstrap.selected(kind))].setChecked(True)
        m.addSeparator()
        add(m, "Cerrar ventana", self.close, "Ctrl+W")
        quit_act = add(m, "Salir de Strumming", QApplication.quit, "Ctrl+Q")
        quit_act.setMenuRole(QAction.QuitRole)               # en macOS va al menú de la aplicación, con su ⌘Q de siempre

        m = mb.addMenu("Edición")
        self.act_undo = add(m, "Deshacer", self.undo, QKeySequence.Undo)
        self.act_redo = add(m, "Rehacer", self.redo, QKeySequence.Redo)
        m.addSeparator()
        self.mode_only = {"marcar": [], "marcar+nombrar": [], "nombrar": []}      # elementos que solo valen en ciertos modos
        self.mode_only["marcar"].append(add(m, "Marcar cambio de acorde", self._key_mark, "C"))
        self.mode_only["marcar+nombrar"] += [
            add(m, "Insertar cambio de acorde aquí", self._insert_chord_here),
            add(m, "Borrar el cambio de acorde elegido", self._delete_selected_chord)]
        m.addSeparator()
        self.mode_only["nombrar"] += [
            add(m, "Nombrar: ir al siguiente sin asignar", self._goto_unnamed, "Ctrl+U")]
        m.addSeparator()
        add(m, "La canción empieza aquí", self._set_first, "I")
        add(m, "Inicio automático de la canción", self._unanchor)
        add(m, "Invertir direcciones ↑↓", self._flip_directions)

        m = mb.addMenu("Modo")
        grp = QActionGroup(self); grp.setExclusive(True)
        self.mode_actions = {}
        for i, (key, label) in enumerate(WORK_MODES):
            act = add(m, label, lambda *_, k=key: self.set_workmode(k), f"Ctrl+{i + 1}", checkable=True)
            grp.addAction(act); self.mode_actions[key] = act

        m = mb.addMenu("Visualización")
        link(add(m, "Metrónomo visual", lambda *_: None, checkable=True), self.chk_overlay)
        link(add(m, "Acordes sobre el vídeo", lambda *_: None, checkable=True), self.chk_chords_hud)
        link(add(m, "Avisar del acorde siguiente", lambda *_: None, checkable=True), self.chk_next)
        add(m, "Ajustes de la superposición…", self.open_overlay_settings)
        m.addSeparator()
        link(add(m, "Vista cuantizada de los rasgueos", lambda *_: None, checkable=True), self.chk_quant)
        self.act_inspector = add(m, "Mostrar el panel de opciones", self._set_inspector, "Ctrl+Alt+P", checkable=True)
        self.act_inspector.setChecked(self.inspector.isVisibleTo(self) if False else self.btn_panel.isChecked())
        self.act_timeline = add(m, "Mostrar la línea de tiempo", self._set_timeline, "Ctrl+Alt+T", checkable=True)
        self.act_timeline.setChecked(self.btn_timeline.isChecked())
        tl = self.timeline
        a_in = add(m, "Acercar la línea de tiempo", lambda *_: tl.zoom_by(1 / 1.5))
        a_in.setShortcuts([QKeySequence("Ctrl+="), QKeySequence("Ctrl++")])
        add(m, "Alejar la línea de tiempo", lambda *_: tl.zoom_by(1.5), "Ctrl+-")
        add(m, "Ver todo el vídeo en la línea de tiempo", lambda *_: tl.zoom_fit(), "Ctrl+0")
        self.act_zoom_loop = add(m, "Ajustar la línea de tiempo al bucle", lambda *_: tl.zoom_to_loop())
        self.act_zoom_loop.setEnabled(False)
        tl.loopSet.connect(lambda on: (self.act_zoom_loop.setEnabled(on), self.zoom_row.btn_loop.setEnabled(on)))
        self.zoom_row.btn_loop.setEnabled(False)
        m.addSeparator()
        add(m, "Pantalla completa", lambda *_: self.showNormal() if self.isFullScreen() else self.showFullScreen(), "Ctrl+Meta+F")

        m = mb.addMenu("Reproducción")
        add(m, "Reproducir / Pausa", self.toggle_play, "Space")
        add(m, "Rasgueo anterior", lambda *_: self.step_strum(-1), "Left")
        add(m, "Rasgueo siguiente", lambda *_: self.step_strum(1), "Right")
        m.addSeparator()
        add(m, "Quitar el bucle", self._clear_loop, "L")
        m.addSeparator()
        for secs, mods in ((0.5, "Alt+Shift"), (1.0, "Alt"), (5.0, "Shift")):
            lab = f"{secs:g}".replace(".", ",")
            add(m, f"Retroceder {lab} s", lambda *_, d=-secs: self._skip_key(d), f"{mods}+Left")
            add(m, f"Avanzar {lab} s", lambda *_, d=secs: self._skip_key(d), f"{mods}+Right")
        m.addSeparator()
        link(add(m, "Silenciar", lambda *_: None, checkable=True), self.chk_mute)
        m.addSeparator()
        link(add(m, "Clic (metrónomo sonoro)", lambda *_: None, checkable=True), self.chk_metro)
        add(m, "Ajustes del clic…", self.open_click_settings)

        m = mb.addMenu("Ventana")
        add(m, "Minimizar", self.showMinimized, "Ctrl+M")
        add(m, "Zoom", lambda *_: self.showNormal() if self.isMaximized() else self.showMaximized())

        m = mb.addMenu("Ayuda")
        add(m, "Atajos de teclado…", self._show_shortcuts, "Ctrl+/")
        add(m, "Acerca de Strumming", self._show_about)
        self._update_history_buttons()

    @property
    def quality(self) -> str:
        """Nivel de calidad/velocidad de Ralentizar, Exportar y Analizar (guardado en los ajustes)."""
        return Q.normalize(self.settings.value("quality", Q.DEFAULT))

    def _set_engine(self, kind: str, name: str):
        """Elige el motor (estirado de audio o método de tempo) y lo recuerda; vale desde la próxima tarea."""
        name = bootstrap.select(kind, name)
        self.settings.setValue(f"engine/{kind}", name)
        if hasattr(self, "engine_actions"):
            self.engine_actions[(kind, name)].setChecked(True)

    def _set_quality(self, level: str):
        level = Q.normalize(level)
        self.settings.setValue("quality", level)
        if hasattr(self, "quality_actions"):
            self.quality_actions[level].setChecked(True)

    def _show_shortcuts(self):
        """Ayuda de atajos (no modal: se puede dejar abierta mientras se practica). Se genera desde las acciones del menú."""
        d = getattr(self, "_shortcuts_dlg", None)
        if d is None:
            d = self._shortcuts_dlg = ShortcutsDialog(self)
        d.show(); d.raise_(); d.activateWindow(); d.search.setFocus()

    def _show_about(self):
        QMessageBox.about(self, "Strumming", f"Strumming {__version__}\n\nAprende canciones de guitarra: ralentiza el vídeo sin cambiar el tono, "
                                             "deduce los rasgueos y marca los acordes.")

    # ---------- modos de trabajo (pasadas) ----------
    @property
    def workmode(self) -> str:
        b = self.mode_group.checkedButton()
        return b.property("workmode") if b else DEFAULT_MODE

    def set_workmode(self, key: str):
        self.mode_buttons[key].setChecked(True)
        if hasattr(self, "mode_actions"):
            self.mode_actions[key].setChecked(True)
            for scope, acts in self.mode_only.items():
                for a_ in acts:
                    a_.setEnabled(key in scope.split("+"))
        self.settings.setValue("workmode", key)
        for w, modes in self._panels.items():
            w.setVisible(key in modes)
        self.btn_insert.setVisible(key == "nombrar")                 # en Marcar, el botón ● ya hace lo mismo
        self._apply_chord_row()
        if key == "nombrar":
            self._refresh_segments()
            segs = self._segments()
            if segs and not any(sg.index == self._sel_seg for sg in segs):
                self._select_segment(segs[0].index, False)
        if key == "ver" and self.video:
            self._update_overlay()

    def _apply_chord_row(self):
        k = self.workmode
        self.timeline.show_chords = k in ("marcar", "nombrar") or bool(self.timeline.chords)
        self.timeline.edit_chords = k == "marcar"
        self.timeline.update()

    def _video_double_click(self):
        if self.workmode == "rasgueos":
            self._set_first()

    def _video_click(self):
        if self.workmode == "marcar":
            self._mark_chord()

    def _key_mark(self):
        if self.workmode == "marcar" and not isinstance(QApplication.focusWidget(), QLineEdit):
            self._mark_chord()

    # ---------- acordes ----------
    def _ensure_analysis(self) -> bool:
        if self.analysis is not None:
            return True
        if not self.video:
            self.status.setText("Abre un vídeo primero.")
            return False
        dur = max(self.player.duration() / 1000.0 * self._factor(), 0.0)
        self.set_analysis(Analysis(str(self.video), dur, 30.0, []))
        return True

    @undoable("marcar cambio de acorde")
    def _mark_chord(self):
        if not self._ensure_analysis():
            return
        t = self.orig_pos()
        c = self.timeline.add_chord_at(t, snap=self.chk_snap.isChecked())
        if c is None:
            self.status.setText("Ya hay un cambio de acorde ahí.")
            return

    @undoable("mover cambio de acorde")
    def _nudge_chord(self, i: int, direction: int, cascade: bool = False):
        """Mueve el cambio `i` (entre todos, ordenados) al pulso de la izquierda (-1) o la derecha (+1); con `cascade`, también los siguientes."""
        a = self.analysis
        bt = self.timeline.chord_beat_times()
        if not a or bt is None:
            self.status.setText("Hace falta una cuadrícula para mover los cambios por pulsos.")
            return
        new = chordlib.shift_by_beats(chordlib.sorted_chords(a.chords), i, direction, cascade, bt, a.duration)
        if new is None:
            self.status.setText("No se puede mover más en esa dirección." if not cascade else
                                "No se puede mover más en esa dirección: algún cambio saldría del vídeo.")
            return
        self._sel_seg = i
        self.timeline.set_chord_times(new, select=i)
        self.seek_orig(new[i])

    def _snap_toggled(self, on):
        self.timeline.snap_chords = on
        self.settings.setValue("snap_chords", on)
        if on and self._follow_grid():
            self._save("ajustar cambios a la cuadrícula")

    def _follow_grid(self) -> bool:
        """Con el imán activo, los cambios que están a unos milisegundos de un pulso se pegan a él (la cuadrícula sigue la deriva del
        tempo y se mueve un poco al reanalizar o editar). Devuelve si movió alguno; el que llama guarda."""
        if not (self.analysis and self.chk_snap.isChecked()):
            return False
        if not chordlib.glue_to_beats(self.analysis.chords, self.timeline.chord_beat_times()):
            return False
        self.timeline.update()
        return True

    # ---------- historial (deshacer / rehacer) ----------
    HISTORY_MAX = EditHistory.MAX
    COALESCE_S = EditHistory.COALESCE_S

    @property
    def _undo(self) -> list:
        return self.history.undo_stack

    @property
    def _redo(self) -> list:
        return self.history.redo_stack

    def _snapshot(self):
        return self.history.snapshot(self.analysis)

    def _reset_history(self):
        self.history.reset(self.analysis)
        self._update_history_buttons()

    def _record(self, label: str, key: Optional[str] = None):
        """Llamar DESPUÉS de una edición: si algo cambió, queda un paso (con el estado anterior) y se vacía «rehacer»."""
        if self.history.record(self.analysis, label, key):
            self._update_history_buttons()

    def _after_history_step(self):
        self.set_analysis(self.analysis, keep_history=True)
        self.timeline.sel_chord = -1
        self._save(record=False)
        self._update_history_buttons()

    def undo(self):
        label = self.history.undo(self.analysis) if self.analysis else None
        if label is not None:
            self._after_history_step()
            self.status.setText(f"Deshecho: {label}")

    def redo(self):
        label = self.history.redo(self.analysis) if self.analysis else None
        if label is not None:
            self._after_history_step()
            self.status.setText(f"Rehecho: {label}")

    def _update_history_buttons(self):
        u, r = self.history.undo_label, self.history.redo_label
        for b in (self.btn_undo_icon, self.btn_undo):
            b.setEnabled(u is not None)
        self.btn_redo_icon.setEnabled(r is not None)
        tip_u = f"Deshacer: {u}" if u else "Nada que deshacer"
        tip_r = f"Rehacer: {r}" if r else "Nada que rehacer"
        self._set_tip(self.btn_undo_icon, tip_u); self._set_tip(self.btn_undo, tip_u)
        self._set_tip(self.btn_redo_icon, tip_r)
        if hasattr(self, "act_undo"):
            self.act_undo.setEnabled(u is not None); self.act_redo.setEnabled(r is not None)
            self.act_undo.setText(f"Deshacer: {u}" if u else "Deshacer")
            self.act_redo.setText(f"Rehacer: {r}" if r else "Rehacer")

    def _chords_edited(self, save: bool = True, label: str = "editar acordes"):
        self._apply_chord_row()
        self._refresh_segments()
        self._update_start_flag()
        self._update_overlay()
        if save:
            self._save(label)
    def _song_start(self) -> float:
        return song_start(self.analysis)

    def _update_start_flag(self):
        a = self.analysis
        self.timeline.set_start(a.start if a else None, chordlib.auto_start(a.strums, a.chords) if a else 0.0)

    def _segments(self):
        """Tramos válidos (posteriores al inicio fijado)."""
        a = self.analysis
        return chordlib.segments(a.chords, a.duration, a.start) if a else []
    def _refresh_segments(self):
        a = self.analysis
        segs = self._segments()
        self._k0 = chordlib.first_valid(chordlib.sorted_chords(a.chords), a.start) if a else 0
        self.segs_list.blockSignals(True)
        self.segs_list.clear()
        for sg in segs:
            pos = self.timeline.position_at(sg.start + 1e-4)
            where = f"{pos.bar}.{pos.beat}" if pos is not None and pos.bar >= 1 else "–"
            it = RowItem(self._seg_cells(sg, where), right=(1, 3, 4))
            if not sg.name:
                it.setForeground(Qt.gray)
            self.segs_list.addItem(it)
        self.segs_list.fit_once({5: 56})
        self._add_nudge_buttons(segs)
        row = self._sel_seg - self._k0
        if 0 <= row < len(segs):
            self.segs_list.setCurrentRow(row)
        self.segs_list.blockSignals(False)
        self._cur_seg = -2
        self._highlight_segment(self.orig_pos())
        prior = f"  ·  {self._k0} antes del inicio" if self._k0 else ""
        self.segs_label.setText(f"Tramos: {len(segs)}  ·  sin asignar: {sum(not s.name for s in segs)}{prior}")
        self.segs_label.setToolTip("Tramos que tienes, los que aún no tienen acorde asignado y los cambios marcados antes del inicio "
                                   "de la canción (se ven atenuados y no cuentan como tramos).")
        self.name_model.setStringList(chordlib.suggestions(a.chords) if a else chordlib.COMMON)
        self.btn_del_prior.setVisible(self._k0 > 0 and self.workmode in ('marcar', 'nombrar'))
        self.btn_del_prior.setText(f"Borrar los {self._k0} cambios anteriores al inicio" if self._k0 != 1 else "Borrar el cambio anterior al inicio")
        self.btn_del_prior.setToolTip("Borra los cambios de acorde marcados antes del inicio de la canción (los que se ven atenuados)")
        self.btn_delete.setEnabled(bool(segs)); 
    def _add_nudge_buttons(self, segs):
        """Botones ‹ › de la columna «Mover»: mueven el cambio de acorde de esa fila al pulso anterior o siguiente."""
        t = self.segs_list
        have_grid = self.timeline.chord_beat_times() is not None
        start = self._song_start()
        for r, sg in enumerate(segs):
            it = t.item(r)
            if it is None:
                continue
            if not have_grid or sg.start <= start + chordlib.MIN_GAP:        # el cambio del propio inicio no se mueve
                t.setItemWidget(it, 5, None)
                continue
            box = QWidget(); h = QHBoxLayout(box); h.setContentsMargins(2, 0, 2, 0); h.setSpacing(2); h.setAlignment(Qt.AlignVCenter)
            for text, d, tip in (("‹", -1, "Mover este cambio al pulso anterior"), ("›", 1, "Mover este cambio al pulso siguiente")):
                b = QToolButton(); b.setText(text); b.setProperty("nudge", "true"); b.setToolTip(tip + " (con «Arrastrar los siguientes», también los posteriores)")
                b.setFixedSize(20, 16); b.setCursor(Qt.PointingHandCursor); b.setFocusPolicy(Qt.NoFocus)
                b.clicked.connect(lambda _=False, i=sg.index, d=d: QTimer.singleShot(0, lambda: self._nudge_chord(i, d, self.chk_cascade.isChecked())))
                h.addWidget(b)
            t.setItemWidget(it, 5, box)

    def _seg_cells(self, sg, where=None) -> list[str]:
        """Celdas de una fila de la tabla de tramos: ▶ (suena ahora) · nº · acorde · compás.pulso · tiempo."""
        if where is None:
            pos = self.timeline.position_at(sg.start + 1e-4)
            where = f"{pos.bar}.{pos.beat}" if pos is not None and pos.bar >= 1 else "–"
        return ["▶" if sg.index == self._cur_seg else " ", str(sg.n), sg.name or "(sin asignar)", where, self._fmt(sg.start)]
    def _highlight_segment(self, t: float):
        """Marca con ▶ el tramo que suena ahora (distinto del elegido para nombrar) y lo dice arriba."""
        a = self.analysis
        if not (a and a.chords):
            self._cur_seg = -2
            self.seg_now.setText("")
            return
        if t < self._song_start() - 1e-6:
            sg, idx = None, -3
        else:
            sg = chordlib.segment_at(a.chords, a.duration, t, a.start)
            idx = sg.index if sg else -1
        if idx == self._cur_seg:
            return
        old, self._cur_seg = self._cur_seg, idx
        segs = {s.index: s for s in self._segments()}
        for j in (old, idx):
            if j in segs and 0 <= j - self._k0 < self.segs_list.count():
                self.segs_list.item(j - self._k0).setCells(self._seg_cells(segs[j]))
        if idx == -3:
            self.seg_now.setText("Ahora: antes del inicio de la canción")
        elif sg is None:
            self.seg_now.setText("Ahora suena: N.C. (antes del primer cambio)")
        else:
            self.seg_now.setText(f"Ahora suena: tramo {sg.n} · {sg.label}")
    def _select_segment(self, i: int, seek: bool):
        """`i` = posición entre todos los cambios ordenados (no la fila de la lista)."""
        segs = self._segments()
        sg = next((x for x in segs if x.index == i), None)
        if sg is None:
            return
        self._sel_seg = i
        self.timeline.sel_chord = i
        self.timeline.update()
        self.segs_list.blockSignals(True); self.segs_list.setCurrentRow(i - self._k0); self.segs_list.blockSignals(False)
        if seek:
            # al nombrar se enseña el acorde ya asentado, no el instante exacto del cambio (ver «Ver el tramo desde»)
            peek = min(self.spin_peek.value(), (sg.end - sg.start) * 0.5) if self.workmode == "nombrar" else 0.0
            self.seek_orig(sg.start + peek)
        if self.workmode == "nombrar":
            self.name_edit.setText(sg.name or "")
            self.name_edit.setFocus(); self.name_edit.selectAll()
        self.timeline.update()
    @undoable("nombrar acorde")
    def _commit_name(self):
        """Enter: guarda el nombre del tramo elegido y pasa al siguiente."""
        import time as _time
        text = self.name_edit.text().strip()
        now = _time.monotonic()
        if now - self._last_commit[0] < 0.15 and text == self._last_commit[1]:
            return          # Enter + «activated» del completer a la vez: una sola confirmación
        self._last_commit = (now, text)
        cs = chordlib.sorted_chords(self.analysis.chords) if self.analysis else []
        i = self._sel_seg
        if not self._k0 <= i < len(cs):
            return
        if text and cs[i].name != text:
            cs[i].name = text
            self._chords_edited()
        if i + 1 < len(cs):
            self._select_segment(i + 1, True)
        else:
            self._refresh_segments()
            self.status.setText("Último tramo nombrado." + ("" if all(c.name for c in cs[self._k0:]) else " Quedan tramos sin asignar (⌘U)."))

    def _goto_unnamed(self):
        if self.workmode != "nombrar" or not self.analysis:
            return
        j = chordlib.next_unnamed(self.analysis.chords, self._sel_seg, self.analysis.start)
        if j is None:
            self.status.setText("Todos los tramos tienen nombre.")
            return
        self._select_segment(j, True)

    @undoable("borrar cambio de acorde")
    def _delete_selected_chord(self):
        """Borra el cambio de acorde elegido (en la lista o en la línea de tiempo); su tramo se une al anterior."""
        a = self.analysis
        cs = chordlib.sorted_chords(a.chords) if a else []
        i = self._sel_seg if self._sel_seg >= 0 else self.timeline.sel_chord
        if not 0 <= i < len(cs):
            self._say_near(self.btn_delete, "Elige primero un tramo de la lista.")
            return
        was = cs[i]
        self.timeline.delete_chord(i)                         # deshacer, guardado y refresco por las señales
        segs = self._segments()
        self._sel_seg = -1
        if segs:
            nxt = next((sg for sg in reversed(segs) if sg.start < was.time), segs[0])    # el tramo que lo absorbe
            self._select_segment(nxt.index, False)
        self.status.setText(f"Cambio de acorde en {self._fmt(was.time)} borrado (⌘Z lo recupera).")

    @undoable("borrar cambios anteriores al inicio")
    def _delete_prior_chords(self):
        a = self.analysis
        if not (a and a.start is not None):
            return
        prior = chordlib.remove_before(a.chords, a.start)
        if not prior:
            return
        self._sel_seg = -1
        self.timeline.sel_chord = -1
        self._chords_edited()
        self.status.setText(f"{len(prior)} cambios anteriores al inicio borrados (⌘Z los recupera).")

    @undoable("insertar cambio de acorde")
    def _insert_chord_here(self):
        """Inserta un cambio de acorde en la posición actual (divide el tramo en el que estás)."""
        if not self._ensure_analysis():
            return
        a = self.analysis
        t = self.orig_pos()
        if a.start is not None and t < a.start - 1e-6:
            self._say_near(self.btn_insert, "Esa posición es anterior al inicio de la canción: no se puede insertar un cambio ahí.")
            return
        c = self.timeline.add_chord_at(t, snap=self.chk_snap.isChecked(), fallback_exact=True)
        if c is None:
            self._say_near(self.btn_insert, "Ya hay un cambio de acorde en esta posición: mueve el vídeo a otro punto.")
            return
        idx = chordlib.sorted_chords(a.chords).index(c)
        self._select_segment(idx, False)

    def _say_near(self, widget, text: str):
        """Aviso junto al botón pulsado (la barra de estado, abajo, pasa desapercibida) y también en ella."""
        self.status.setText(text)
        QToolTip.showText(widget.mapToGlobal(QPoint(0, widget.height())), text, widget)

    def _segs_menu(self, pos):
        it = self.segs_list.itemAt(pos)
        m = QMenu(self)
        a_ins = m.addAction("Insertar un cambio en la posición actual")
        a_del = a_name = None
        if it is not None:
            self._select_segment(self.segs_list.row(it) + self._k0, False)
            a_name = m.addAction("Quitar nombre")
            m.addSeparator()
            a_del = m.addAction("Borrar este cambio de acorde")
        a_prior = m.addAction(f"Borrar los {self._k0} cambios anteriores al inicio") if self._k0 else None
        r = m.exec(self.segs_list.viewport().mapToGlobal(pos))
        if r is None:
            return
        if r is a_ins:
            self._insert_chord_here()
        elif r is a_del:
            self._delete_selected_chord()
        elif r is a_name:
            chordlib.sorted_chords(self.analysis.chords)[self._sel_seg].name = None
            self._chords_edited()
        elif r is a_prior:
            self._delete_prior_chords()

    def _chord_hud_toggled(self, on):
        self.overlay_cfg.chord_enabled = on
        self.overlay_cfg.save(self.settings)
        if self._overlay_dlg is not None:
            self._overlay_dlg._load_into_widgets()
        self.vv.viewport().update()

    def _chord_next_toggled(self, on):
        self.overlay_cfg.chord_next = on
        self.overlay_cfg.save(self.settings)
        if self._overlay_dlg is not None:
            self._overlay_dlg._load_into_widgets()
        self.vv.viewport().update()

    def _sync_next_checkbox(self, on):
        self.chk_next.blockSignals(True); self.chk_next.setChecked(on); self.chk_next.blockSignals(False)

    def _chord_info(self, t: float):
        return chord_info(self.analysis, self.timeline.gt, t)

    def _set_inspector(self, on=None):
        """Muestra u oculta el panel de opciones (en cualquier modo); la elección se recuerda."""
        on = (not self.inspector.isVisibleTo(self)) if on is None else bool(on)
        self.inspector.setVisible(on)
        for w_ in (self.btn_panel, getattr(self, "act_inspector", None)):
            if w_ is not None and w_.isChecked() != on:
                w_.blockSignals(True); w_.setChecked(on); w_.blockSignals(False)
        self.settings.setValue("inspector_visible", on)

    def _set_timeline_height(self, h: int):
        """Altura de la línea de tiempo, entre el mínimo y la mitad de la ventana."""
        mx = max(MIN_HEIGHT, int(self.centralWidget().height() * 0.5)) if self.centralWidget() is not None and self.centralWidget().height() > 0 else 10_000
        self.timeline.setFixedHeight(int(min(max(h, MIN_HEIGHT), mx)))

    def _save_timeline_height(self):
        self.settings.setValue("timeline_h", self.timeline.height())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.timeline.height() > max(MIN_HEIGHT, int(self.centralWidget().height() * 0.5)):
            self._set_timeline_height(self.timeline.height())          # ventana más baja: la línea de tiempo no se come el vídeo

    def _set_timeline(self, on=None):
        """Muestra u oculta la línea de tiempo con su barra, su asa y su zoom (para dar todo el sitio al vídeo); se recuerda."""
        on = (not self.timeline.isVisibleTo(self)) if on is None else bool(on)
        for w_ in (self.timeline, *self._tl_extras):
            w_.setVisible(on)
        for w_ in (self.btn_timeline, getattr(self, "act_timeline", None)):
            if w_ is not None and w_.isChecked() != on:
                w_.blockSignals(True); w_.setChecked(on); w_.blockSignals(False)
        self.settings.setValue("timeline_visible", on)

    def _overlay_toggled(self, on):
        self.overlay_cfg.enabled = on
        self.overlay_cfg.save(self.settings)
        if self._overlay_dlg is not None:
            self._overlay_dlg._load_into_widgets()
        self.vv.viewport().update()

    def _overlay_changed(self):
        self.overlay_cfg.save(self.settings)
        if self._overlay_dlg is not None:
            self._overlay_dlg._load_into_widgets()
        self.vv.viewport().update()

    def _overlay_size_step(self, d):
        c = self.overlay_cfg
        c.size = min(max(c.size + 10 * d, 30), 400)
        if not c.enabled:
            c.enabled = True; self.chk_overlay.blockSignals(True); self.chk_overlay.setChecked(True); self.chk_overlay.blockSignals(False)
        self._overlay_changed()

    def _overlay_next_anchor(self):
        c = self.overlay_cfg
        c.anchor = ANCHORS[(ANCHORS.index(c.anchor) + 1) % len(ANCHORS)]
        c.metro_x = c.metro_y = -1.0
        self._overlay_changed()

    def open_overlay_settings(self):
        if self._overlay_dlg is None:
            self._overlay_dlg = OverlayDialog(self.vv, self)
            self._overlay_dlg.finished.connect(lambda _: self.chk_overlay.setChecked(self.overlay_cfg.enabled))
            self._overlay_dlg.chk_enabled.toggled.connect(self.chk_overlay.setChecked)
            self._overlay_dlg.chk["chord_next"].toggled.connect(self._sync_next_checkbox)
        self._overlay_dlg.show(); self._overlay_dlg.raise_()

    # ---------- clic (metrónomo sonoro) ----------
    def _load_click_default(self) -> Optional[ClickSettings]:
        raw = self.settings.value("click_default", "")
        try:
            return ClickSettings.from_dict(json.loads(raw)) if raw else None
        except (TypeError, ValueError):
            return None

    def _click_settings(self) -> Optional[ClickSettings]:
        """Ajustes que suenan ahora (los de la canción o, si no tiene, la preferencia global), o None sin cuadrícula.
        No se modifican: para editar se copian."""
        a = self.analysis
        g = a.grid if a else None
        if not g:
            return None
        base = a.click or self._click_global
        if base is not None and (base.beats, base.subs) == (g.beats_per_bar, g.subdivisions) and len(base.cells) == base.per_bar:
            return base
        return clickmod.effective(a.click, self._click_global, g.beats_per_bar, g.subdivisions)

    def _play_sound(self, sound: str, volume: int):
        if sound == clickmod.SILENCE or volume <= 0:
            return
        fx = self._click_fx.get(sound)
        if fx is None:
            wav = clickmod.write_wav(self._click_dir / f"{sound}.wav", clickmod.synth(sound))
            fx = QSoundEffect(self)
            fx.setSource(QUrl.fromLocalFile(str(wav)))
            self._click_fx[sound] = fx
        fx.setVolume(min(1.0, max(0.0, volume / 100)))
        fx.play()

    def _play_click(self, k: int):
        s = self._click_settings()
        if s is not None:
            c = s.cell(k)
            self._play_sound(c.sound, c.volume)

    def _click_events(self, t0: float, t1):
        """Disparos del clic de [t0, t1) del vídeo original, para mezclarlos al exportar."""
        a = self.analysis
        s = self._click_settings()
        if not (a and a.grid and s and self.timeline.gt.ready):
            return []
        return clickmod.click_events(self.timeline.gt.ktimes, self.timeline.gt.kmin, s, anchored=a.grid.anchored,
                                     song_start=self._song_start(), t0=t0, t1=a.duration if t1 is None else t1)

    def open_click_settings(self):
        a = self.analysis
        s = self._click_settings()
        dlg = ClickDialog(s or ClickSettings.default(), has_grid=bool(a and a.grid), parent=self)
        dlg.edited.connect(self._click_edited)
        dlg.previewRequested.connect(self._play_sound)
        dlg.resetRequested.connect(lambda: (self._click_reset(), dlg.set_settings(self._click_settings() or ClickSettings.default())))
        dlg.defaultRequested.connect(self._click_make_default)
        self._click_dlg = dlg
        dlg.exec()

    def _click_edited(self, s: ClickSettings):
        if self.analysis is None:
            return
        self.analysis.click = s.copy()
        self._save("ajustes del clic", key="click")

    def _click_reset(self):
        if self.analysis is not None and self.analysis.click is not None:
            self.analysis.click = None
            self._save("restablecer el clic")

    def _click_make_default(self, s: ClickSettings):
        self._click_global = s.copy()
        self.settings.setValue("click_default", json.dumps(s.to_dict()))
        self.status.setText("Ajustes del clic guardados como predeterminados (para las canciones sin ajustes propios).")

    def _overlay_state(self, t: float):
        """(posición de la cuadrícula, información de acorde) en el instante t del vídeo original.
        Lo usan la pantalla y la exportación, para que dibujen exactamente lo mismo."""
        g = self.analysis.grid if self.analysis else None
        started = t >= self._song_start() - 1e-6        # antes del inicio de la canción no se dibuja nada
        pos = self.timeline.position_at(t) if (g and started) else None
        return pos, self._chord_info(t)

    def _real_speed(self) -> float:
        """Velocidad con la que suena ahora: la del archivo cargado (Calidad) o la de la casilla (Rápido, tiempo real)."""
        return self.media_speed if self.mode.currentIndex() == MODE_QUALITY else self.speed.value() / 100

    def _pending_speed(self) -> Optional[float]:
        """Velocidad pedida en la casilla que aún no se ha aplicado (solo en Calidad: ahí hay que pulsar «Aplicar»)."""
        if self.mode.currentIndex() != MODE_QUALITY:
            return None
        want = self.speed.value() / 100
        return want if abs(want - self.media_speed) > 1e-6 else None

    def _speed_info(self) -> SpeedInfo:
        return SpeedInfo(self._real_speed(), self._pending_speed())

    def _update_speed_ui(self):
        """Pastilla de la franja y etiqueta sobre el vídeo: la velocidad real, y la pendiente si la hay."""
        v, pend = self._real_speed(), self._pending_speed()
        slow = abs(v - 1.0) > 1e-6
        self.speed_pill.setText(speed_pct(v) + (f"  ·  {speed_pct(pend)} pendiente" if pend is not None else ""))
        self.speed_pill.setToolTip("Velocidad con la que suena ahora" + (f". Pedida: {speed_pct(pend)}, sin aplicar todavía" if pend is not None else "")
                                   + ". Clic: ir a Ralentizar")
        if self.speed_pill.property("slow") != slow:
            self.speed_pill.setProperty("slow", slow)
            self.speed_pill.style().unpolish(self.speed_pill); self.speed_pill.style().polish(self.speed_pill)
        self.vv.set_speed(self._speed_info())

    def _update_overlay(self, t: Optional[float] = None):
        g = self.analysis.grid if self.analysis else None
        t = self.orig_pos() if t is None else t
        pos, chord = self._overlay_state(t)
        self.vv.set_position(pos, g.beats_per_bar if g else 4, g.subdivisions if g else 1)
        self.vv.set_chord(chord)
        self._update_now(pos, chord)
        self._update_speed_ui()
        return pos

    def _update_now(self, pos, chord):
        """Bloque «Ahora» del modo Ver: lo mismo que dibuja la capa, pero grande y siempre legible."""
        if getattr(self, "workmode", None) != "ver":
            return
        self.now_chord.setText(chord.label if chord else "—")
        self.now_next.setText(f"Siguiente: {chord.next_label} · en {chord.next_in}" if chord and chord.next_label else "")
        self.now_bar.setText(f"Compás {pos.bar} · pulso {pos.beat}" if pos else "")

    def _recent(self) -> list:
        r = self.settings.value("recent", [])
        return [r] if isinstance(r, str) else list(r or [])

    def _remember(self, path):
        r = [str(path)] + [x for x in self._recent() if x != str(path)]
        self.settings.setValue("recent", r[:MAX_RECENT])
        self.settings.setValue("last_dir", str(Path(path).parent))
        self._fill_recent()

    def _fill_recent(self):
        self.menu_recent.clear()
        r = self._recent()
        for p in r:
            act = self.menu_recent.addAction(Path(p).name)
            act.setToolTip(p); act.setStatusTip(p)
            act.triggered.connect(lambda _=False, p=p: self.open_video(p))
        if r:
            self.menu_recent.addSeparator()
            self.menu_recent.addAction("Borrar lista").triggered.connect(
                lambda: (self.settings.setValue("recent", []), self._fill_recent()))
        self.menu_recent.setEnabled(bool(r))

    def _volume_changed(self, *_):
        v = self.vol.value() / 100
        self.audio.setVolume(QAudio.convertVolume(v, QAudio.VolumeScale.LogarithmicVolumeScale,
                                                   QAudio.VolumeScale.LinearVolumeScale))
        self.audio.setMuted(self.chk_mute.isChecked())
        self.lbl_vol.setText(f"{self.vol.value()} %")
        self.settings.setValue("volume", self.vol.value())
        self.settings.setValue("muted", self.chk_mute.isChecked())

    def dragEnterEvent(self, e):
        if any(u.isLocalFile() and u.toLocalFile().lower().endswith(VIDEO_EXTS) for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            if u.isLocalFile() and u.toLocalFile().lower().endswith(VIDEO_EXTS):
                self.open_video(u.toLocalFile())
                e.acceptProposedAction()
                return

    def open_dialog(self):
        start = str(self.video.parent) if self.video else self.settings.value("last_dir", str(Path.home()))
        if not Path(start).is_dir():
            start = str(Path.home())
        p, _ = QFileDialog.getOpenFileName(self, "Abrir vídeo", start,
                                           "Vídeo (" + " ".join("*" + x for x in VIDEO_EXTS) + ")")
        if p:
            self.open_video(p)

    def closeEvent(self, e):
        """Al cerrar, las tareas en segundo plano se detienen antes: un hilo destruido en marcha aborta toda la aplicación."""
        ws = ([self._worker] if self._worker else []) + list(self._orphans)
        for w in ws:
            if hasattr(w, "cancel"):
                w.cancel()
            for sig in (getattr(w, "done", None), getattr(w, "failed", None), getattr(w, "progress", None)):
                try:
                    sig.disconnect()
                except (RuntimeError, TypeError, AttributeError):
                    pass
        for w in ws:
            if not w.wait(10000):                  # sin «cancel» (p. ej. ralentizar) o atascada: último recurso
                w.terminate(); w.wait(2000)
        super().closeEvent(e)

    def _abandon_worker(self) -> bool:
        """Si hay una tarea en curso pregunta si abandonarla. False = el usuario cancela."""
        w = self._worker
        if w is None:
            return True
        r = QMessageBox.question(
            self, "Strumming", "Hay una tarea en curso (análisis o renderizado).\n"
            "Si abres otro vídeo se descartará su resultado.\n\n¿Abrir el otro vídeo de todos modos?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if r != QMessageBox.Yes:
            return False
        if self._worker is not w:          # terminó mientras se mostraba el diálogo
            return True
        if hasattr(w, "cancel"):
            w.cancel()
        for sig in (w.done, w.failed, w.progress):
            try:
                sig.disconnect()
            except (RuntimeError, TypeError):
                pass
        self._orphans.append(w)
        w.finished.connect(lambda w=w: self._orphans.remove(w) if w in self._orphans else None)
        self._idle()
        return True

    def open_video(self, path):
        path = Path(path)
        if not path.is_file():
            QMessageBox.warning(self, "Strumming", f"No se encuentra el vídeo:\n{path}")
            self.settings.setValue("recent", [x for x in self._recent() if x != str(path)])
            self._fill_recent()
            return
        if not self._abandon_worker():
            return
        self._remember(path)
        self.player.pause()
        self.timeline.loop = None
        self._sel_seg = -1
        self.video = path
        self.media_speed = 1.0
        self.speed.setValue(100)
        self.player.setSource(QUrl.fromLocalFile(str(self.video)))
        self.setWindowTitle(f"Strumming — {self.video.name}")
        a = bootstrap.services().songs.open(self.video)
        if a:
            self.set_analysis(a)
        else:
            self.analysis = None
            self.timeline.set_data(0, [], None)
            self.timeline.set_chords([])
            self._sel_seg = -1
            self.timeline.set_start(None, 0.0)
            self._apply_chord_row(); self._refresh_segments(); self.vv.set_chord(None)
            self.bars.clear(); self.pattern.setText("")
            self._spans, self._bar_items, self._cur_bar = {}, {}, None
            self.status.setText("Vídeo abierto. Pulsa «Analizar» para detectar los rasgueos.")
        self.player.pause()

    def analyze(self, keep_manual: bool, roi=None):
        if not self.video or self._worker:
            return
        self._busy("Analizando…")
        w = AnalyzeWorker(self.video, roi or (self.analysis.roi if (roi is None and False) else roi), quality=self.quality)
        w.progress.connect(lambda m, f: (self.status.setText(m), self.progress.setValue(int(f * 100))))
        w.done.connect(lambda a: self._analysis_done(a, keep_manual))
        w.failed.connect(self._failed)
        self._worker = w
        w.start()

    def _confirm_replace(self, warning: str) -> bool:
        r = QMessageBox.question(
            self, "Strumming", warning + "\n\n¿Sustituir el análisis actual por este resultado?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        return r == QMessageBox.Yes

    def _analysis_done(self, a, keep_manual):
        self._idle()
        if a.warning and self.analysis is not None and self.analysis.strums and not self._confirm_replace(a.warning):
            self.status.setText("Análisis descartado: se conserva el anterior.")
            return
        a = bootstrap.services().songs.integrate(a, self.video, self.analysis, keep_manual)
        self.set_analysis(a, keep_history=True)
        self._record("reanálisis")
        n = len(a.strums); f = sum(s.kind == "fantasma" for s in a.strums)
        self.status.setText(f"{n} rasgueos ({n - f} sonoros, {f} fantasma). Guardado en {bootstrap.services().repository.location(self.video).name}"
                            + ("  ⚠ " + a.warning if a.warning else ""))

    def mark_roi(self):
        if not self.video:
            return
        from .roi_dialog import RoiDialog
        try:
            d = RoiDialog(self.video, self.orig_pos(), self)
        except RuntimeError as e:
            QMessageBox.warning(self, "Strumming", str(e)); return
        if d.exec() and d.roi():
            self.analyze(True, roi=d.roi())

    def set_analysis(self, a: Analysis, keep_history: bool = False):
        self.analysis = a
        bootstrap.services().songs.complete_grid(a, self.video)
        self._load_grid_widgets()
        self.timeline.set_data(a.duration, a.strums, a.grid)
        self.timeline.set_chords(a.chords)
        if not keep_history and self._follow_grid() and self.video:
            bootstrap.services().repository.save(a, self.video)
        self._update_start_flag()
        self._sync_scrollbar()
        self.timeline.set_quantized(self.chk_quant.isChecked() and a.grid is not None)
        self._update_pattern()
        self._sel_seg = -1
        self._apply_chord_row()
        self._refresh_segments()
        self._update_overlay()
        if not keep_history:
            self._reset_history()

    # ---------- cuadrícula / patrón ----------
    def _sync_scrollbar(self):
        """Refleja en la barra la ventana visible de la línea de tiempo (centésimas de s)."""
        tl = self.timeline
        sb = self.tl_scroll
        sb.blockSignals(True)
        sb.setRange(0, int(tl.max_start() * 100))
        sb.setPageStep(int(tl.window * 100))
        sb.setSingleStep(int(tl.window * 10))
        sb.setValue(int(tl.start * 100))
        sb.blockSignals(False)

    def _load_grid_widgets(self):
        g = self.analysis.grid if self.analysis else None
        for w in (self.bpm, self.bar, self.subs, self.first):
            w.blockSignals(True)
        if g:
            self.bpm.setValue(g.bpm); self.bar.setValue(g.beats_per_bar)
            self.subs.setValue(g.subdivisions); self.first.setValue(g.first_beat)
        for w in (self.bpm, self.bar, self.subs, self.first):
            w.blockSignals(False)

    @undoable("cambiar la cuadrícula", key="grid")
    def _grid_edited(self):
        if not self.analysis:
            return
        self.analysis.grid = Grid(self.bpm.value(), self.bar.value(), self.first.value(), self.subs.value(),
                                  anchored=self.analysis.grid.anchored if self.analysis.grid else False)
        self.timeline.grid = self.analysis.grid
        self.timeline.refresh()
        self._follow_grid()
        self._update_pattern()
        self._update_overlay()
        self._save()

    def _targets(self):
        """Rasgueos a ajustar en bloque: los del bucle si hay uno, si no todos."""
        lp = self.timeline.loop
        return [s for s in self.timeline.strums if lp is None or lp[0] <= s.time <= lp[1]]

    @undoable("invertir direcciones")
    def _flip_directions(self):
        if not self.analysis:
            return
        for s in self._targets():
            if s.direction in (DOWN, UP):
                s.direction = UP if s.direction == DOWN else DOWN
                s.manual = True
        self.timeline.refresh(); self._edited()

    @undoable("desplazar rasgueos")
    def _shift_strums(self, dt):
        if not self.analysis:
            return
        for s in self._targets():
            s.time = min(max(0.0, s.time + dt), self.analysis.duration)
            s.manual = True
        self.timeline.strums.sort(key=lambda s: s.time)
        self.timeline.refresh(); self._edited()

    @undoable("mover el inicio de los compases")
    def _shift_bar_start(self, d):
        g = self.analysis.grid if self.analysis else None
        if g is None:
            return
        a = self.analysis
        new = round(g.first_beat + d * g.beat_s / g.subdivisions, 2)
        moves_start = a.start is not None and abs(a.start - g.first_beat) < 1e-6
        old_first = g.first_beat
        if moves_start:                          # el inicio y el primer acorde que cae en él se mueven con el compás
            a.start = new
            for c in a.chords:
                if abs(c.time - old_first) < 1e-3:
                    c.time = new
            a.chords.sort(key=lambda c: c.time)
        self.first.setValue(new)
        if moves_start:
            self._chords_edited()
    def _set_first(self):
        """La canción empieza en la posición actual (tecla I, doble clic en Rasgueos, botón)."""
        self.set_song_start(None)

    def _start_at_zero(self):
        self.set_song_start(0.0)

    def _start_at_first_strum(self):
        if not (self.analysis and self.analysis.strums):
            self.status.setText("No hay rasgueos detectados: analiza el vídeo o usa «La canción empieza aquí».")
            return
        self.set_song_start(min(s.time for s in self.analysis.strums))

    @undoable("fijar el inicio de la canción")
    def set_song_start(self, t: Optional[float] = None):
        """Una sola marca: pulso 1 del compás 1, arranque del metrónomo y comienzo del primer acorde.

        Antes de ella no se dibuja nada; los cambios de acorde anteriores quedan atenuados y no cuentan
        como tramos. El primer acorde solo se crea si se trabaja con acordes (modos Marcar / Nombrar) o
        ya los hay: quien solo estudia el rasgueo no recibe una marca de acorde que no pidió."""
        if not self._ensure_analysis():
            return
        a = self.analysis
        t = round(max(0.0, self.orig_pos() if t is None else float(t)), 2)
        a.start = t
        if self.workmode in ("marcar", "nombrar") or a.chords:
            chordlib.place_first_chord(a.chords, t)
        if a.grid:
            a.grid.anchored = True
            self.first.blockSignals(True); self.first.setValue(t); self.first.blockSignals(False)
            self._grid_edited()
        self._sel_seg = -1
        self.timeline.sel_chord = -1
        self._chords_edited()
    @undoable("inicio automático")
    def _unanchor(self):
        a = self.analysis
        if a and (a.start is not None or (a.grid and a.grid.anchored)):
            a.start = None
            if a.grid:
                a.grid.anchored = False
                self._grid_edited()
            self._chords_edited()
    def _quant_toggled(self, on):
        self.timeline.set_quantized(on and self.analysis is not None and self.analysis.grid is not None)

    def _update_pattern(self):
        a = self.analysis
        if not (a and a.grid and a.strums):
            self.pattern.setText("")
            self._fill_bars(None, None)
            return
        slots = quantize(a.strums, a.grid)
        self._fill_bars(slots, a.grid)
        top, bot = format_pattern(dominant_pattern(slots, a.grid), a.grid)
        self.pattern.setText(f"{top}\n{bot}")

    def _fill_bars(self, slots, grid):
        """Lista un compás por fila (número e inicio); el patrón de cada uno se ve en la línea de tiempo."""
        self.bars.clear()
        self._bar_items, self._spans, self._cur_bar = {}, {}, None
        if not slots:
            return
        self._spans = bar_spans(slots, grid)
        for b in sorted(self._spans):
            t0 = self._spans[b][0]
            it = RowItem([b + 1, self._fmt(t0)])
            it.setData(Qt.UserRole, b)
            self.bars.addItem(it)
            self._bar_items[b] = it

    def _bar_clicked(self, item):
        b = item.data(Qt.UserRole)
        a, e = self._spans[b]
        self.seek_orig(max(0.0, a))                      # solo salta al inicio; el bucle se crea con Mayús+arrastrar

    def _highlight_bar(self, t):
        b = bar_at(self._spans, t) if self._spans else None
        if b == self._cur_bar or b is None:
            return
        self._cur_bar = b
        it = self._bar_items.get(b)
        if it:
            self.bars.setCurrentItem(it)   # no dispara itemClicked
            self.bars.scrollToItem(it, QAbstractItemView.PositionAtCenter)

    def _edited(self, label: str = "editar rasgueos"):
        self._update_pattern()
        self._update_start_flag()
        self._update_overlay()
        self._save(label)
    def _save(self, label: str = "edición", key: Optional[str] = None, record: bool = True):
        if self.analysis and self.video:
            bootstrap.services().repository.save(self.analysis, self.video)
        if record:
            self._record(label, key)

    # ---------- reproducción ----------
    def toggle_play(self):
        if self.player.playbackState() == QMediaPlayer.PlayingState:
            self.player.pause()
        else:
            self.timeline.resume_follow()
            self.player.play()

    def _on_state(self, st):
        self.btn_play.setIcon(icons.icon("pause" if st == QMediaPlayer.PlayingState else "play", "#ffffff"))

    def _on_duration(self, ms):
        self.pos_slider.setRange(0, ms)

    def _on_position(self, ms):
        t = ms / 1000.0 * self._factor()
        loop = self.timeline.loop
        if loop and self.player.playbackState() == QMediaPlayer.PlayingState and t >= loop[1]:
            self.seek_orig(loop[0])
            return
        if not self._seeking:
            self.pos_slider.setValue(ms)
        self.lbl_time.setText(f"{self._fmt(t)} / {self._fmt(self.duration)}")
        self.timeline.set_playhead(t)
        self._highlight_bar(t)
        self._highlight_segment(t)
        pos = self._update_overlay(t)
        g = self.analysis.grid if self.analysis else None
        if g and pos and self.chk_metro.isChecked() and self.player.playbackState() == QMediaPlayer.PlayingState:
            if pos.k != self._last_beat:
                if pos.k > self._last_beat and pos.since < 0.12:
                    self._play_click(pos.k)
                self._last_beat = pos.k
        elif not self.chk_metro.isChecked():
            self._last_beat = -1

    def _slider_released(self):
        self._seeking = False
        self.player.setPosition(self.pos_slider.value())

    def _skip_key(self, d: float):
        """Salto por atajo de teclado: no actúa mientras se escribe (⌥← mueve el cursor del texto, no el vídeo)."""
        if isinstance(QApplication.focusWidget(), (QLineEdit, QAbstractSpinBox, QTextEdit, QComboBox)):
            return
        self.skip(d)

    def skip(self, d: float):
        """Salta `d` segundos (negativo = atrás) del vídeo original, sin salirse de [0, duración]."""
        if not (self.video or self.analysis):
            return
        self.seek_orig(min(max(self.orig_pos() + d, 0.0), max(self.duration, 0.0)))

    # ---------- atajos en los tooltips (la fuente es la acción del menú) ----------
    def _set_tip(self, widget, base: str):
        """Tooltip `base`, con el atajo actual de la acción a la que está ligado el widget (si lo está)."""
        act, _old = self._tip_bound.get(widget, (None, None))
        if act is not None:
            self._tip_bound[widget] = (act, base)
        widget.setToolTip(tip_with_key(base, act))

    def _bind_tip(self, widget, action, base: Optional[str] = None):
        base = widget.toolTip() if base is None else base
        self._tip_bound[widget] = (action, base)
        widget.setToolTip(tip_with_key(base, action))
        action.changed.connect(lambda *_: widget.setToolTip(tip_with_key(self._tip_bound[widget][1], action)))

    def _bind_tips(self):
        A = self._acts
        self._bind_tip(self.btn_open, A["Abrir vídeo…"], "Abrir vídeo…")
        self._bind_tip(self.btn_export, A["Exportar vídeo con la superposición…"],
                       "Exporta un vídeo con el metrónomo y los acordes dibujados, para practicar en el móvil o el iPad")
        self._bind_tip(self.btn_undo_icon, self.act_undo); self._bind_tip(self.btn_undo, self.act_undo)
        self._bind_tip(self.btn_redo_icon, self.act_redo)
        self._bind_tip(self.btn_play, A["Reproducir / Pausa"], "Reproducir / Pausa")
        self._bind_tip(self.btn_panel, self.act_inspector, "Mostrar u ocultar el panel de opciones")
        self._bind_tip(self.btn_timeline, self.act_timeline, "Mostrar u ocultar la línea de tiempo")
        self._bind_tip(self.zoom_row.btn_fit, A["Ver todo el vídeo en la línea de tiempo"], "Ver todo el vídeo")
        self._bind_tip(self.zoom_row.btn_loop, self.act_zoom_loop, "Ajustar la vista al bucle")
        for key, label in WORK_MODES:
            self._bind_tip(self.mode_buttons[key], self.mode_actions[key], f"Modo «{label}»")
        self._bind_tip(self.btn_mark, A["Marcar cambio de acorde"],
                       "Marcar un cambio de acorde en este instante")
        self._bind_tip(self._start_trio_mark[0], A["La canción empieza aquí"],
                       "Fija el inicio de la canción")
        self.btn_unnamed.setText("Siguiente sin asignar")
        self._bind_tip(self.btn_unnamed, A["Nombrar: ir al siguiente sin asignar"], "Ir al siguiente tramo sin acorde asignado")
        for secs, b in self.skip_buttons.items():
            lab = f"{abs(secs):g}".replace(".", ",")
            self._bind_tip(b, A[f"{'Retroceder' if secs < 0 else 'Avanzar'} {lab} s"], f"{'Retroceder' if secs < 0 else 'Avanzar'} {lab} s")
        self._update_history_buttons()

    def step_strum(self, d):
        s = self.timeline.strums
        if not s:
            return
        t = self.orig_pos()
        if d > 0:
            nxt = next((x.time for x in s if x.time > t + 0.03), None)
        else:
            nxt = next((x.time for x in reversed(s) if x.time < t - 0.03), None)
        if nxt is not None:
            self.seek_orig(nxt)

    def _loop_changed(self, loop):
        pass                                                   # el bucle ya se ve en la línea de tiempo y en el botón de repetir

    def _clear_loop(self):
        self.timeline.loop = None
        self.timeline.update()
        self._update_repeat_ui()

    # ---- modo de repetición ----
    def _repeat_mode(self) -> str:
        return "loop" if self.timeline.loop else ("all" if self.repeat_all else "off")

    def _click_repeat(self):
        """Sin bucle: alterna sin repetir ↔ repetir todo. Con bucle: lo quita y vuelve al modo de antes."""
        if self._repeat_mode() == "loop":
            self._clear_loop(); return
        self.repeat_all = not self.repeat_all
        self._update_repeat_ui()

    def _update_repeat_ui(self):
        m = self._repeat_mode()
        color = {"off": "#8d919b", "all": "#5b8def", "loop": "#f0a020"}
        self.btn_repeat.setIcon(icons.icon({"off": "repeat_off", "all": "repeat", "loop": "repeat_loop"}[m], color[m]))
        back = "repetir todo" if self.repeat_all else "sin repetir"
        tip = {"off": "Sin repetir. Clic: repetir todo el vídeo",
               "all": "Repitiendo todo el vídeo. Clic: dejar de repetir",
               "loop": f"Bucle de tramo. Clic: quitar el bucle y volver a «{back}»"}[m]
        self.btn_repeat.setToolTip(tip_with_key(tip, self._acts["Quitar el bucle"]) if m == "loop" else tip)
        self.repeat_dots.setText(" ".join(f"<span style='color:{color[k] if k == m else '#44474f'};font-size:14px;'>●</span>"
                                          for k in ("off", "all", "loop")))
        self.repeat_dots.setToolTip("Modo de repetición: sin repetir · repetir todo · bucle")

    def _media_status(self, st):
        if st == QMediaPlayer.EndOfMedia and self.repeat_all and not self.timeline.loop:
            self.player.setPosition(0); self.player.play()

    # ---------- velocidad ----------
    def _mode_changed(self):
        fast = self.mode.currentIndex() == MODE_FAST
        self.btn_apply.setVisible(not fast)
        self.btn_clear.setVisible(not fast)
        if fast and self.video:
            # volver al original y usar la velocidad en tiempo real
            pos = self.orig_pos()
            self.media_speed = 1.0
            self.player.setSource(QUrl.fromLocalFile(str(self.video)))
            self.player.setPosition(int(pos * 1000))
            self.player.setPlaybackRate(self.speed.value() / 100)
        else:
            self.player.setPlaybackRate(1.0)
        self._update_speed_ui()

    def _speed_label(self, v):
        if self.mode.currentIndex() == MODE_FAST:
            self.player.setPlaybackRate(v / 100)
        self._update_speed_ui()

    def apply_speed(self):
        if not self.video or self._worker:
            return
        speed = self.speed.value() / 100
        if abs(speed - 1.0) < 1e-6:
            pos = self.orig_pos()
            self.media_speed = 1.0
            self.player.setSource(QUrl.fromLocalFile(str(self.video)))
            self.player.setPosition(int(pos * 1000))
            self._update_speed_ui()
            return
        self._busy("Renderizando a %d %%…" % self.speed.value())
        self.progress.setRange(0, 0)  # indeterminado
        w = SlowWorker(self.video, speed, quality=self.quality)
        w.progress.connect(self.status.setText)
        w.done.connect(self._slow_done)
        w.failed.connect(self._failed)
        self._worker = w
        w.start()

    def _slow_done(self, path, speed):
        self._idle()
        pos = self.orig_pos()
        self.media_speed = speed
        self.player.setSource(QUrl.fromLocalFile(path))
        self.player.setPosition(int(pos / speed * 1000))
        self.status.setText(f"Reproduciendo a {int(speed * 100)} % (tono conservado)")
        self._update_speed_ui()

    # ---------- exportar ----------
    def export_dialog(self):
        if not self.video:
            self.status.setText("Abre un vídeo primero.")
            return
        if self._worker:
            self.status.setText("Hay una tarea en curso: espera a que termine.")
            return
        a = self.analysis
        dlg = ExportDialog(self.video, self.speed.value(), self.timeline.loop, self.overlay_cfg,
                           bool(a and a.grid), bool(a and a.chords), self.settings, self,
                           spans=self._spans, current=self.orig_pos(), has_click=bool(a and a.grid))
        if dlg.exec() != QDialog.Accepted:
            return
        self.settings.setValue("export_height", dlg.max_height if dlg.max_height else "")
        pct = int(round(dlg.speed * 100))
        tramo = f" - {dlg.label}" if dlg.label else ""
        default = self.video.with_name(f"{self.video.stem}{tramo} - práctica {pct}%.mp4")
        path, _ = QFileDialog.getSaveFileName(self, "Exportar vídeo con la superposición", str(default), "Vídeo MP4 (*.mp4)")
        if not path:
            return
        self._set_quality(dlg.quality)
        self.start_export(Path(path if path.lower().endswith(".mp4") else path + ".mp4"), dlg.speed, dlg.start, dlg.end,
                          dlg.max_height, dlg.metro, dlg.chords, dlg.next_chord, dlg.click, dlg.speed_label)

    def start_export(self, out: Path, speed: float, start: float, end, max_height, metro: bool, chords: bool, nxt=None,
                     click: bool = False, speed_label: Optional[bool] = None):
        """Calcula la capa de cada fotograma en el hilo principal y lanza la exportación en segundo plano."""
        info = bootstrap.services().probe.info(self.video)
        times = frame_times(info, speed, start, end)
        cfg = dataclasses.replace(self.overlay_cfg, enabled=metro, chord_enabled=chords, chord_next=nxt if nxt is not None else self.overlay_cfg.chord_next,
                                  speed_enabled=self.overlay_cfg.speed_enabled if speed_label is None else speed_label)
        states = [self._overlay_state(t) for t in times]
        if not chords:
            states = [(p, None) for p, _c in states]
        g = self.analysis.grid if self.analysis else None
        self._busy("Exportando…")
        self.btn_cancel_export.setVisible(True)
        w = ExportWorker(self.video, out, speed, start, end, max_height, cfg, states,
                         g.beats_per_bar if g else 4, g.subdivisions if g else 1,
                         click=self._click_events(start, end) if click else None,
                         speed_info=SpeedInfo(speed) if cfg.speed_enabled else None, quality=self.quality)
        w.progress.connect(lambda f, m: (self.status.setText("Exportando: " + m), self.progress.setValue(int(f * 100))))
        w.done.connect(self._export_done)
        w.failed.connect(self._export_failed)
        w.cancelled.connect(self._export_cancelled)
        self._worker = w
        w.start()

    def _cancel_export(self):
        if isinstance(self._worker, ExportWorker):
            self._worker.cancel()
            self.status.setText("Cancelando la exportación…")

    def _export_finished_ui(self):
        self.btn_cancel_export.setVisible(False)
        self._idle()

    def _export_done(self, path: str):
        self._export_finished_ui()
        self.status.setText(f"Exportado: {path}")
        box = QMessageBox(self)
        box.setWindowTitle("Strumming"); box.setText(f"Vídeo exportado:\n{path}")
        show = box.addButton("Mostrar en el Finder", QMessageBox.ActionRole); box.addButton(QMessageBox.Ok)
        box.exec()
        if box.clickedButton() is show:
            bootstrap.services().desktop.reveal(Path(path))

    def _export_failed(self, msg: str):
        self._export_finished_ui()
        self.status.setText("Error al exportar")
        QMessageBox.warning(self, "Strumming", msg)

    def _export_cancelled(self):
        self._export_finished_ui()
        self.status.setText("Exportación cancelada.")

    def clear_cache_clicked(self):
        n = SlowVideo.clear_cache()
        self.status.setText(f"Caché vaciada ({n} archivos)")

    # ---------- estado ----------
    def _busy(self, msg):
        self.status.setText(msg)
        self.progress.setVisible(True); self.progress.setRange(0, 100); self.progress.setValue(0)
        for w in (self.btn_analyze, self.btn_reanalyze, self.btn_apply, self.btn_roi):
            w.setEnabled(False)

    def _idle(self):
        self._worker = None
        self.progress.setVisible(False)
        for w in (self.btn_analyze, self.btn_reanalyze, self.btn_apply, self.btn_roi):
            w.setEnabled(True)

    def _failed(self, msg):
        self._idle()
        self.status.setText("Error: " + msg)
        QMessageBox.warning(self, "Strumming", msg)


class _FileOpenFilter(QObject):
    """«Abrir con» / arrastrar un vídeo sobre el icono: macOS lo entrega como un evento de apertura de fichero."""
    def __init__(self, win):
        super().__init__(win); self.win = win

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.FileOpen and ev.file():
            self.win.open_video(ev.file())
            return True
        return False


def run(video: Optional[str] = None) -> int:
    from PySide6.QtCore import QCoreApplication, QSettings
    boot.prepare_environment()
    app = QApplication.instance() or QApplication(sys.argv)
    if not QCoreApplication.organizationName():                  # ajustes propios: «Strumming» (en tests ya vienen puestos)
        QCoreApplication.setOrganizationName("Strumming"); QCoreApplication.setApplicationName("Strumming")
        boot.migrate_legacy_settings(QSettings())
    win = MainWindow(video)
    app.installEventFilter(_FileOpenFilter(win))
    win.show()
    miss = boot.missing_tools()
    if miss:
        QTimer.singleShot(400, lambda: QMessageBox.warning(win, "Strumming", boot.install_hint(miss)))
    return app.exec()
