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
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QFrame, QGridLayout, QSizePolicy, QLayout, QScrollArea, QSplitter, QButtonGroup, QCheckBox, QComboBox, QCompleter, QLineEdit, QDoubleSpinBox, QFileDialog,
                               QHBoxLayout, QLabel, QListView, QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QDialog,
                               QMenu, QPushButton, QScrollBar, QSlider, QSpinBox, QToolButton, QToolTip, QVBoxLayout, QWidget)

from . import diagnostics, icloud, icons, text_keys
from .theme import stylesheet
from .menus import build_menu
from .modes import DEFAULT_MODE, MODE_ICONS, WORK_MODES
from .practice import PracticeController
from .practice_panel import PracticePanel
from .pulse import PulseController
from .pulse_panel import CardPanel, MetronomePanel, ObjectivePanel, PlanPanel, ReviewPanel, TakesPanel
from .pulse_view import PulseScreen, PulseTransport
from .panels import (MODE_FAST, MODE_QUALITY, AnalysisPanel, BarsPanel, BlockEditPanel, GridPanel, MarkPanel, NamePanel, NowPanel, PatternLabel,
                     SegmentsPanel, SpeedPanel, TopBar, TransportStrip)
from .speed_menu import SpeedMenu
from .widgets import section
from ...domain import chords as chordlib
from ...domain.chord_reading import chord_info, song_start
from ...domain.playback_sequence import Sequence
from ... import __version__, bootstrap
from ... import app as boot
from ...domain.grid import (bar_at, bar_pattern, bar_spans, dominant_pattern,
                    format_pattern, pattern_symbol, quantize, slot_label)
from ...domain import click as clickmod
from ...domain.click import ClickSettings
from ...domain.metronome import Plan
from ...domain.song_key import chord_grades, proposal as key_proposal
from ...domain.models import DOWN, UP, Analysis, Chord, Grid, Strum
from ...application import export_plan
from ...application.edit_history import EditHistory
from ...application.slow_video import SlowVideo
from ...domain import quality as Q
from ...domain.timecodes import frame_times
from .click_dialog import ClickDialog
from .click_player import ClickPlayer
from .recent_files import MAX_RECENT, RecentFiles
from .lyrics_export import LyricsExportController
from .projects import ProjectsController
from .recorte import BLOCKED as CUTS_BLOCKED, CutsController
from .recorte_panel import RecortePanel
from .bucle_panel import BuclePanel
from .loop_mode_panel import LoopModePanel
from .tasks import TaskProgress
from .export_controller import ExportController
from .settings_window import SettingsWindow
from .key_page import KeyPage
from .overlay import OverlayConfig, OverlayDialog, SpeedInfo, VideoView, other_boxes, speed_pct
from .shortcuts import ShortcutsDialog, tip_with_key
from .tables import RowItem, RowTable, SegTable
from .timeline import Timeline
from .timeline_bar import DEFAULT_HEIGHT, MIN_HEIGHT, ResizeGrip, ZoomRow
from ...domain.practice import SILENCE_DB
from .sections import SectionsController
from .letra_panel import LetraPanel
from .lyrics import LyricsController
from .sections_panel import SectionsPanel
from .workers import AnalyzeWorker, SlowWorker

VIDEO_EXTS = (".mov", ".mp4", ".m4v", ".avi", ".mkv")
MAX_RECENT = 8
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
        text_keys.install()                          # las teclas de editar son del campo de texto, no de los atajos
        self.setWindowTitle("Strumming")
        self.resize(1320, 880)
        self.setMinimumSize(1060, 700)
        self.setStyleSheet(stylesheet())
        self.video: Optional[Path] = None
        self.analysis: Optional[Analysis] = None
        self.media_speed = 1.0      # velocidad del archivo cargado (modo calidad)
        self._seek_when_loaded: Optional[int] = None    # ms a los que ir en cuanto cargue el archivo que acaba de pedir `set_media`
        self._setting_source = False                    # dentro de `setSource`: Qt avisa al instante de lo anterior (posición 0, «cargado»), que no es del archivo nuevo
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
        self.recent_files = RecentFiles(self.settings)
        for _k in (bootstrap.STRETCH, bootstrap.TEMPO):              # motores elegidos la última vez
            bootstrap.select(_k, self.settings.value(f"engine/{_k}"))
        self.setAcceptDrops(True)

        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.overlay_cfg = OverlayConfig.load(self.settings)
        self.vv = VideoView(self.overlay_cfg)
        self.vv.ghost_allowed = self._ghost_allowed
        self.vv.song_hint = self._song_hint
        self.vv.guides = self._configuring_overlay
        self.vv.overlayMoved.connect(lambda: self._overlay_changed())
        self.player.setVideoOutput(self.vv.video_item)
        self._overlay_dlg = None
        self._click_dlg = None
        self._key_page: Optional[KeyPage] = None
        self._settings_win = None
        self.vv.doubleClicked.connect(self._video_double_click)
        self.vv.clicked.connect(self._video_click)
        bar = self.vv.bar
        bar.markStart.connect(self._set_first)
        bar.flagToggled.connect(self._bar_flag)
        bar.openSettings.connect(self.open_overlay_settings)
        self.player.positionChanged.connect(self._on_position)
        self.player.mediaStatusChanged.connect(self._media_status)
        self.player.errorOccurred.connect(self._player_error)
        self._icloud_path = None
        self._load_watch = QTimer(self); self._load_watch.setSingleShot(True); self._load_watch.setInterval(6000)
        self._load_watch.timeout.connect(self._load_stalled)
        self.player.durationChanged.connect(self._on_duration)
        self.player.playbackStateChanged.connect(self._on_state)

        self.exporter = ExportController(self)
        self.lyrics_export = LyricsExportController(self)
        self.projects = ProjectsController(self)          # carpeta de proyectos, versiones anteriores y paquetes (PRD 0012)
        self.diagnostics = diagnostics.DiagnosticsController(self)
        self.click_player = ClickPlayer(self.settings, self)     # el clic: un efecto de sonido por timbre, con su volumen propio

        # --- controles: cada panel construye los suyos (panels.py); aquí solo se conectan a la ventana ---
        self.top = TopBar(WORK_MODES, self.overlay_cfg)
        self.transport = TransportStrip(int(self.settings.value("volume", 100)), self.settings.value("muted", False, type=bool),
                                        float(self.settings.value("jump_back", 1.0)), float(self.settings.value("jump_fwd", 1.0)))
        self.speed_panel, self.analysis_panel, self.grid_panel = SpeedPanel(), AnalysisPanel(), GridPanel()
        self.block_panel, self.bars_panel, self.pattern = BlockEditPanel(), BarsPanel(), PatternLabel()
        self.mark_panel = MarkPanel(self.settings.value("snap_chords", True, type=bool))
        self.name_panel = NamePanel(float(self.settings.value("peek_s", 0.30)))
        self.segs_panel, self.now_panel = SegmentsPanel(), NowPanel()
        self.sections_panel = SectionsPanel()
        self.recorte_panel = RecortePanel()
        self.bucle_panel = BuclePanel()
        self.loop_mode_panel = LoopModePanel()          # los tres iconos del modo de los bucles (tras una raya), siempre a la vista bajo la línea de tiempo
        self.letra_panel = LetraPanel(int(self.settings.value("letra/per_line", 2)), str(self.settings.value("letra/mode", "en línea")))
        self.practice_panel = PracticePanel(self.settings.value("practice/show_video", True, type=bool),
                                            self.settings.value("practice/count_in", False, type=bool),
                                            self.settings.value("practice/silence_db", int(SILENCE_DB), type=int))
        self.pulse_metronome = MetronomePanel(float(self.settings.value("pulso/bpm", 80.0)), self.settings.value("pulso/beats", 4, type=int),
                                              self.settings.value("pulso/subs", 2, type=int), self.settings.value("pulso/count_in", True, type=bool))
        _ps = self.settings
        try:
            _obj_values = json.loads(_ps.value("pulso/obj_values", "{}"))
        except (TypeError, ValueError):
            _obj_values = {}
        self.pulse_takes = TakesPanel(str(_ps.value("pulso/takes_folder", "")))
        self.pulse_review = ReviewPanel()               # la toma que se está revisando (solo se ve al abrir una de la lista)
        self.pulse_card = CardPanel(_ps.value("pulso/correction", 0.0, type=float))
        self.pulse_objective = ObjectivePanel(str(_ps.value("pulso/obj_kind", "sobre")), _obj_values if isinstance(_obj_values, dict) else {})
        self.pulse_plan = PlanPanel(Plan(_ps.value("pulso/plan_start", 60, type=int), _ps.value("pulso/plan_end", 100, type=int),
                                         _ps.value("pulso/plan_step", 5, type=int), _ps.value("pulso/plan_bars", 8, type=int)))
        self.pulse_screen = PulseScreen()               # la pantalla del modo Pulso: ocupa el sitio del vídeo (PRD 0020)
        self.pulse_transport = PulseTransport()         # y su franja de transporte, el del transporte del vídeo
        for p in (self.top, self.transport, self.speed_panel, self.analysis_panel, self.grid_panel, self.block_panel, self.bars_panel,
                  self.mark_panel, self.name_panel, self.segs_panel, self.now_panel):
            vars(self).update(p.exposed())              # los controles quedan accesibles como atributos de la ventana
        self.repeat_all = False
        self.btn_undo = QPushButton("Deshacer (⌘Z)")
        self.status = diagnostics.LoggedLabel("Abre un vídeo para empezar.")
        self.segs_panel.where_of, self.segs_panel.fmt = self._where, self._fmt
        self._wire_controls()
        self.sections = SectionsController(self)        # secciones de la canción: guardar, navegar, editar
        self.tasks = TaskProgress(self)                 # el progreso de las tareas largas sobre el vídeo (PRD 0014)
        self.cutter = CutsController(self)              # el recorte del vídeo (modo «Recortar»)
        self.lyrics = LyricsController(self)            # la letra de la canción y «Pegar acordes»
        self.practice = PracticeController(self)        # el modo Práctica: audio propio, mezclador y subida de velocidad
        self.pulse = PulseController(self)              # el modo Pulso: metrónomo propio y, con una tarjeta de audio, lo que tocas
        self.speed_menu = SpeedMenu(self)               # la pastilla de velocidad como desplegable (velocidades en caché)
        self.tasks.changed.connect(self._update_speed_ui)   # con una tarea en curso la pastilla no cambia la velocidad

        self.timeline = Timeline()
        self.timeline.seekRequested.connect(self.seek_orig)
        self.timeline.loopChanged.connect(self._loop_changed)
        self.timeline.loop_snap = self.sections.place            # Mayús+arrastrar se pega a los pulsos o a los compases según el modo de los bucles
        self.timeline.sectionClicked.connect(self.sections.strip_clicked)       # la franja de las secciones: elegir, repetir y menú
        self.timeline.sectionActivated.connect(self.sections.practice)
        self.timeline.edgeDragStarted.connect(self.sections.begin_resize)
        self.timeline.edgeDragged.connect(self.sections.drag_resize)
        self.timeline.edgeDragEnded.connect(self.sections.end_resize)
        self.timeline.sectionMenuRequested.connect(self.sections.show_menu)
        self.timeline.loopSet.connect(lambda on: self._update_repeat_ui())
        self.timeline.strumsEdited.connect(self._edited)
        self.timeline.viewChanged.connect(self._sync_scrollbar)
        self.tl_scroll = QScrollBar(Qt.Horizontal)
        self.tl_scroll.valueChanged.connect(lambda v: self.timeline.set_view_start(v / 100.0))

        # --- disposición: barra superior, vídeo + panel de opciones del modo, línea de tiempo, pie ---
        self._panels: dict = {}

        def sec(title, content, *modes, stretch=0):
            f = section(title, content)
            f.setProperty("titulo", title)                          # para el informe de depuración
            self._panels[f] = set(modes)
            return f, stretch

        insp = QVBoxLayout(); insp.setContentsMargins(10, 8, 10, 8); insp.setSpacing(8)
        for f, stretch in (sec("Ahora", self.now_panel, "ver"),
                           sec("Velocidad", self.speed_panel, "ralentizar"),
                           sec("Análisis", self.analysis_panel, "rasgueos"),
                           sec("Cuadrícula e inicio", self.grid_panel, "rasgueos"),
                           sec("Ajustar en bloque", self.block_panel, "rasgueos"),
                           sec("Patrón dominante · ( ) = fantasma", self.pattern, "rasgueos"),
                           sec("", self.practice_panel, "practica"),
                           sec("Tarjeta de audio", self.pulse_card, "pulso"),
                           sec("Metrónomo", self.pulse_metronome, "pulso"),
                           sec("Objetivo", self.pulse_objective, "pulso"),
                           sec("Plan de práctica", self.pulse_plan, "pulso"),
                           sec("Revisión", self.pulse_review),                       # sin modo: la enseña el controlador al abrir una toma
                           sec("Tomas", self.pulse_takes, "pulso"),
                           sec("Secciones", self.sections_panel, "ver", "ralentizar", "rasgueos", "practica"),
                           sec("Letra", self.letra_panel, "letra", stretch=1),
                           sec("Compases (clic para ir)", self.bars_panel, "ver", "ralentizar", "rasgueos", "practica", stretch=1),
                           sec("Marcar cambios", self.mark_panel, "marcar"),
                           sec("Nombrar", self.name_panel, "nombrar"),
                           sec("", self.segs_panel, "marcar", "nombrar", stretch=1)):
            insp.addWidget(f, stretch)
        insp.addStretch(0)
        insp_w = QWidget(); insp_w.setObjectName("inspector"); insp_w.setLayout(insp)
        self.inspector = QScrollArea(); self.inspector.setWidgetResizable(True); self.inspector.setWidget(insp_w)
        self.inspector.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.inspector.setFixedWidth(self.INSPECTOR_W)             # ancho fijo (luego `_fit_inspector` lo ajusta a las fuentes): enseña siempre todos los controles, se redimensione lo que se redimensione
        self.split = QSplitter(Qt.Horizontal); self.split.addWidget(self.vv); self.split.addWidget(self.pulse_screen); self.split.addWidget(self.inspector)
        self.split.setStretchFactor(0, 1); self.split.setStretchFactor(1, 1); self.split.setStretchFactor(2, 0)
        self.split.setSizes([880, 0, 420]); self.split.setHandleWidth(1)
        self.split.setChildrenCollapsible(False)
        self.pulse_screen.hide()                                   # solo se ve en el modo Pulso, en el sitio del vídeo
        for i in (1, 2):
            self.split.handle(i).setEnabled(False)                 # el asa no se arrastra: el panel no cambia de ancho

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
        root.addWidget(self.timeline); root.addWidget(self.zoom_row); root.addWidget(self.pulse_transport)
        self.pulse_transport.hide()
        footer = QHBoxLayout(); footer.setContentsMargins(0, 0, 10, 0)             # pie: el estado a la izquierda y, en «Recortar», cuánto durará el resultado a la derecha
        footer.addWidget(self.status, 1); footer.addWidget(self.recorte_panel.lbl_lock); footer.addSpacing(16); footer.addWidget(self.recorte_panel.lbl_summary)
        root.addLayout(footer)
        c = QWidget(); c.setLayout(root); self.setCentralWidget(c)
        _vis = self.settings.value("inspector_visible", True)
        self.btn_panel.setChecked(_vis not in (False, "false", "0", 0))
        self.inspector.setVisible(self.btn_panel.isChecked())
        self.zoom_row.attach_cuts(self.recorte_panel)
        self.zoom_row.attach_loops(self.bucle_panel)
        self.zoom_row.attach_mode(self.loop_mode_panel)           # el último: queda pegado a «Ajustar la vista al bucle», delante de las herramientas
        self._tl_extras = [self.grip, self.zoom_row]          # lo que se oculta con la línea de tiempo
        _tv = self.settings.value("timeline_visible", True)
        self.btn_timeline.setChecked(_tv not in (False, "false", "0", 0))
        build_menu(self)
        self._bind_tips()
        self.btn_repeat.setAccessibleName("Modo de repetición")
        self._acts["Quitar el bucle"].changed.connect(lambda *_: self._update_repeat_ui())
        self._update_repeat_ui()
        self._volume_changed()

        self.timeline.chordsEdited.connect(self._chords_edited)
        self.timeline.cutSelected.connect(self.cutter.refresh)
        self.timeline.cutMenuRequested.connect(self.cutter.show_menu)
        self.timeline.chordSelected.connect(lambda i: self._select_segment(i, True))
        self.timeline.startChanged.connect(lambda t: self.set_song_start(t))
        self.timeline.snap_chords = self.chk_snap.isChecked()
        self._mode_changed()
        m = self.settings.value("workmode", DEFAULT_MODE)
        m = m if m in dict(WORK_MODES) else DEFAULT_MODE
        self._mode_after_open = None
        if video or m == "pulso":
            self.set_workmode(m, remember=bool(video))              # «Pulso» es el único modo que no necesita vídeo: si fue el último, se arranca en él
        else:
            self.set_workmode("ver", remember=False)                # sin vídeo no se puede hacer nada: se enseña «Ver»…
            self._mode_after_open = m                               # …y al abrir el primero se vuelve al último modo usado
        self.cutter.apply_lock()                                    # sin vídeo, los modos y exportar están desactivados
        self.sections.update_save_state()                           # y los botones de los bucles y la franja vacía lo dicen (sin vídeo no se puede marcar)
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
        self.btn_lyrics.clicked.connect(lambda: self.lyrics.window.bring_up())
        self.btn_settings.clicked.connect(lambda: self.open_settings_window())
        self.btn_export.clicked.connect(self.export_dialog)
        self.btn_panel.toggled.connect(self._set_inspector)
        self.btn_timeline.toggled.connect(self._set_timeline)
        # transporte
        self.btn_play.clicked.connect(self.toggle_play)
        self.transport.skipRequested.connect(self.skip)
        self.transport.startRequested.connect(self.go_start)
        self.transport.jumpChanged.connect(lambda b, f: (self.settings.setValue("jump_back", b), self.settings.setValue("jump_fwd", f)))
        self.transport.speedPillClicked.connect(lambda: self.speed_menu.pill_clicked())
        self.pos_slider.sliderPressed.connect(lambda: setattr(self, "_seeking", True))
        self.pos_slider.sliderReleased.connect(self._slider_released)
        self.vol.valueChanged.connect(self._volume_changed)
        self.chk_mute.toggled.connect(self._volume_changed)
        self.btn_repeat.clicked.connect(self._click_repeat)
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
        self.segs_panel.nudgeRequested.connect(lambda i, d: self._nudge_chord(i, d, self.chk_cascade.isChecked()))

    # ---------- utilidades de tiempo ----------
    def _factor(self) -> float:
        """Segundos de vídeo original por segundo de archivo cargado."""
        if self.practice.active:                 # en la Práctica el vídeo es siempre el original
            return 1.0
        return self.media_speed if self.mode.currentIndex() == MODE_QUALITY else 1.0

    def orig_pos(self) -> float:
        if self.practice.active:                 # manda el audio propio
            return self.practice.position()
        ms = self.player.position() if self._seek_when_loaded is None else self._seek_when_loaded       # recién cambiado de archivo: el punto pedido, no el 0 de antes de cargar
        return ms / 1000.0 * self._factor()

    def seek_orig(self, t: float):
        if self.practice.active:
            self.practice.seek(t)
            return
        self.player.setPosition(int(t / self._factor() * 1000))

    @property
    def duration(self) -> float:
        """Lo que dura el vídeo (s del original): lo sabe el análisis; sin analizar (aunque ya tenga guardados sus bucles), el reproductor."""
        return self.analysis.duration if (self.analysis and self.analysis.analyzed) else self.player.duration() / 1000.0 * self._factor()

    @staticmethod
    def _fmt(t):
        return f"{int(t // 60)}:{t % 60:04.1f}"

    # ---------- abrir / analizar ----------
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

    def set_workmode(self, key: str, remember: bool = True):
        if hasattr(self, "cutter") and self.cutter.pending and key != "recortar":
            self.status.setText(CUTS_BLOCKED)                       # con recortes sin aplicar solo se puede recortar
            key = "recortar"
        self.mode_buttons[key].setChecked(True)
        if hasattr(self, "mode_actions"):
            self.mode_actions[key].setChecked(True)
            for scope, acts in self.mode_only.items():
                for a_ in acts:
                    a_.setEnabled(key in scope.split("+"))
        if remember:
            self._mode_after_open = None                            # una elección explícita manda sobre el «último modo»
        if key != "recortar" and remember:
            self.settings.setValue("workmode", key)                 # la app no arranca en «Recortar»
        self.inspector.setVisible(key != "recortar" and self.btn_panel.isChecked())      # «Recortar» no tiene panel: todo está en la línea de tiempo
        for w, modes in self._panels.items():
            w.setVisible(key in modes)
        self.vv.bar.set_mark_visible(key == "rasgueos")             # «la canción empieza aquí» solo tiene sentido al ajustar la cuadrícula
        self.vv.drag_moves_zone = key != "marcar"                   # en «Marcar acordes» pulsar marca un acorde al instante: ahí la zona del zoom se mueve con ⌥ + arrastrar
        self.btn_insert.setVisible(key == "nombrar")                 # en Marcar, el botón ● ya hace lo mismo
        if key == "letra" and hasattr(self, "lyrics"):
            self.lyrics.refresh()                                    # al entrar: secciones y acordes tal como están ahora
        self._apply_chord_row()
        if key == "nombrar":
            self._refresh_segments()
            segs = self._segments()
            if segs and not any(sg.index == self._sel_seg for sg in segs):
                self._select_segment(segs[0].index, False)
        if key == "ver" and self.video:
            self._update_overlay()
        if hasattr(self, "cutter"):
            self.cutter.enter() if key == "recortar" else self.cutter.leave()
        self._update_recorte_bar()
        self.timeline.set_sections_always(key == "practica")        # en la Práctica la franja de bucles se ve siempre: ahí se marcan
        if key != "practica":
            self.sections.cancel_mark()
        if key != "pulso" and self.pulse.entered:
            self.pulse.leave()                                      # antes de entrar en otro modo: el vídeo y su línea de tiempo vuelven a su sitio
        if key == "practica":
            self.practice.enter()
        elif self.practice.entered:
            self.practice.leave()
        if key == "pulso":
            self.pulse.enter()

    def _apply_chord_row(self):
        k = self.workmode
        self.timeline.show_chords = k in ("marcar", "nombrar") or bool(self.timeline.chords)
        self.timeline.edit_chords = k == "marcar"
        self.timeline.edit_strums = k == "rasgueos"                  # los rasgueos solo se editan en Rasgueos: así un clic o un doble clic de más en otro modo no los toca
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
        diagnostics.LOG.add("acción", f"marcar acorde en {round(t, 4)} (imán {'sí' if self.chk_snap.isChecked() else 'no'}): "
                                      f"{'ya había uno' if c is None else round(c.time, 4)}")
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
            diagnostics.LOG.add("acción", f"mover acorde {i} ({'‹' if direction < 0 else '›'}): sin cuadrícula")
            return
        cs = chordlib.sorted_chords(a.chords)
        before = cs[i].time if 0 <= i < len(cs) else None
        new = chordlib.shift_by_beats(cs, i, direction, cascade, bt, a.duration)
        diagnostics.LOG.add("acción", f"mover acorde {i} «{cs[i].name if 0 <= i < len(cs) else '?'}» con {'‹' if direction < 0 else '›'}"
                                      f"{' (y los siguientes)' if cascade else ''}: {before} → {None if new is None else round(new[i], 4)}"
                                      f"{' (no se pudo)' if new is None else ''}")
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
        if self.workmode == "recortar":                             # en «Recortar» se deshacen los cortes, no el análisis
            self.cutter.undo()
            return
        label = self.history.undo(self.analysis) if self.analysis else None
        if label is not None:
            self._after_history_step()
            self.status.setText(f"Deshecho: {label}")

    def redo(self):
        if self.workmode == "recortar":
            self.cutter.redo()
            return
        label = self.history.redo(self.analysis) if self.analysis else None
        if label is not None:
            self._after_history_step()
            self.status.setText(f"Rehecho: {label}")

    def _update_history_buttons(self):
        u, r = self.history.undo_label, self.history.redo_label
        if getattr(self, "cutter", None) is not None and self.workmode == "recortar" and self.cutter.cuts is not None:
            u, r = self.cutter.cuts.undo_label, self.cutter.cuts.redo_label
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
        self._sync_key_page()                                       # la tonalidad que propone la app sale de los acordes con nombre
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
    def _where(self, sg) -> str:
        pos = self.timeline.position_at(sg.start + 1e-4)
        return f"{pos.bar}.{pos.beat}" if pos is not None and pos.bar >= 1 else "–"

    def _refresh_segments(self):
        a = self.analysis
        segs = self._segments()
        self._k0 = chordlib.first_valid(chordlib.sorted_chords(a.chords), a.start) if a else 0
        start, have_grid = self._song_start(), self.timeline.chord_beat_times() is not None
        # el cambio del propio inicio no se mueve, y sin cuadrícula no hay pulsos a los que moverlos
        self.segs_panel.current = self._cur_seg
        self.segs_panel.fill(segs, self._k0, self._sel_seg, lambda sg: have_grid and sg.start > start + chordlib.MIN_GAP)
        self._cur_seg = -2
        self.segs_panel.current = -2
        self._highlight_segment(self.orig_pos())
        self.segs_panel.set_summary(len(segs), sum(not s.name for s in segs), self._k0)
        self.name_model.setStringList(chordlib.suggestions(a.chords) if a else chordlib.COMMON)
        self.segs_panel.set_prior_button(self._k0, self.workmode in ('marcar', 'nombrar'))
        self.btn_delete.setEnabled(bool(segs))

    def _highlight_segment(self, t: float):
        """Marca con ▶ el tramo que suena ahora (distinto del elegido para nombrar) y lo dice arriba."""
        a = self.analysis
        if not (a and a.chords):
            self._cur_seg = -2
            self.segs_panel.current = -2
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
        text = ("Ahora: antes del inicio de la canción" if idx == -3 else
                "Ahora suena: N.C. (antes del primer cambio)" if sg is None else f"Ahora suena: tramo {sg.n} · {sg.label}")
        self.segs_panel.mark_current(old, idx, {s.index: s for s in self._segments()}, self._k0, text)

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

    def _set_overlay_flag(self, name: str, on: bool):
        """Cambia un ajuste de la superposición desde la barra superior y deja el diálogo (si está abierto) al día."""
        setattr(self.overlay_cfg, name, on)
        if name == "chord_next":                      # el botón rápido manda en el siguiente y en sus pulsos; por separado, en los ajustes
            self.overlay_cfg.chord_beats = on
        self._overlay_changed()

    def _chord_hud_toggled(self, on):
        self._set_overlay_flag("chord_enabled", on)

    def _chord_next_toggled(self, on):
        self._set_overlay_flag("chord_next", on)

    def _sync_next_checkbox(self, on):
        self.chk_next.blockSignals(True); self.chk_next.setChecked(on); self.chk_next.blockSignals(False)

    def _ghost_allowed(self, key: str) -> bool:
        """Los ejemplos tenues del vídeo solo salen si la canción tiene lo que representan: sin análisis, sin acordes o sin secciones no
        se inventa «Compás 1 · Pulso 1», «Am» ni «Estribillo». La velocidad se coloca desde los ajustes (su etiqueta sale al cambiarla)."""
        a = self.analysis
        if a is None:
            return False
        return {"metro": bool(a.grid), "chord": bool(a.chords), "section": bool(a.sections)}.get(key, False)

    def _chord_info(self, t: float):
        return chord_info(self.analysis, self.timeline.gt, t)

    INSPECTOR_W = 430                  # ancho mínimo del panel lateral; se amplía si con las fuentes de esta pantalla hace falta más (`_fit_inspector`)
    INSPECTOR_MAX_W = 760

    def _fit_inspector(self) -> None:
        """Ancho FIJO del panel lateral: el de la sección más ancha de cualquier modo (con las fuentes reales de esta pantalla), para que se vean todos los controles
        y no cambie al cambiar de modo ni al redimensionar el visor."""
        need = 0
        for f in self._panels:
            for child in [f, *f.findChildren(QWidget)]:
                child.ensurePolished()
            need = max(need, f.minimumSizeHint().width())
        lay = self.inspector.widget().layout().contentsMargins()
        scrollbar = self.inspector.verticalScrollBar().sizeHint().width()
        width = max(self.INSPECTOR_W, min(need + lay.left() + lay.right() + scrollbar + 6, self.INSPECTOR_MAX_W))
        if self.inspector.width() != width or self.inspector.maximumWidth() != width:
            self.inspector.setFixedWidth(width)

    def showEvent(self, e) -> None:
        super().showEvent(e)
        self._fit_inspector()                                   # con la ventana ya visible los estilos y las fuentes son los definitivos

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
        self._update_recorte_bar()

    def _update_recorte_bar(self):
        """Las herramientas de «Recortar» y las de los bucles de la Práctica van en la fila del zoom, bajo la línea de tiempo, cada una solo en su modo."""
        shown = self.timeline.isVisibleTo(self)
        self.recorte_panel.setVisible(self.workmode == "recortar" and shown)
        self.bucle_panel.setVisible(self.workmode == "practica" and shown)

    def _overlay_toggled(self, on):
        self._set_overlay_flag("enabled", on)

    def _bind_overlay(self) -> None:
        """La superposición efectiva es la global con lo propio de la canción abierta (ADR 0006)."""
        self.overlay_cfg.bind(self.analysis.overlay if self.analysis else None)
        self.vv.bar.sync(self.overlay_cfg)
        if self._overlay_dlg is not None:
            self._overlay_dlg._load_into_widgets()

    def _save_song_overlay(self) -> None:
        if self.analysis is not None and self.overlay_cfg.bound:
            own = self.overlay_cfg.overrides()
            if own != self.analysis.overlay:
                self.analysis.overlay = own
                self._save("colocar la superposición", key="overlay")

    def _song_hint(self):
        """Lo de la canción abierta, para dar su tamaño a los ejemplos y comprobar si todo cabe."""
        if not (self.analysis and self.analysis.chords):
            return None
        from ...domain.chord_reading import song_chords
        return song_chords(self.analysis, self.timeline.gt)

    def _configuring_overlay(self) -> bool:
        w = self._settings_win
        return bool(w is not None and w.isVisible() and w.current_key() == "chords")

    def overlay_warnings(self, cfg=None) -> list:
        """Lo que no cabe o se pisa con esta configuración (por defecto, la de pantalla), en el vídeo abierto."""
        cfg = cfg or self.overlay_cfg
        size = self.vv.video_item.size()
        song = self._song_hint()
        if song is None or size.isEmpty() or not cfg.chord_enabled:
            return []
        from .chord_overlay import composition_warnings
        return composition_warnings(cfg, song, size.width(), size.height(), other_boxes(cfg, size.width(), size.height(), self.analysis))

    def _fit_overlay(self, dry: bool = False) -> dict:
        size = self.vv.video_item.size()
        song = self._song_hint()
        if song is None or size.isEmpty():
            return {}
        from .chord_overlay import fit_to_video
        return fit_to_video(self.overlay_cfg, song, size.width(), size.height())

    def _overlay_changed(self):
        self._save_song_overlay()
        self.overlay_cfg.save(self.settings)
        self.vv.bar.sync(self.overlay_cfg)
        if self._overlay_dlg is not None:
            self._overlay_dlg._load_into_widgets()
        if self.analysis is not None:
            self._update_overlay()                       # los compases visibles cambian lo que hay que enseñar
        self.vv.viewport().update()

    def _bar_flag(self, name: str, on: bool):
        """Un interruptor de la botonera sobre el vídeo: igual que el de la barra superior (que se actualiza con él)."""
        self._set_overlay_flag(name, on)
        for flag, btn in (("enabled", self.chk_overlay), ("chord_enabled", self.chk_chords_hud)):
            if flag == name and btn.isChecked() != on:
                btn.blockSignals(True); btn.setChecked(on); btn.blockSignals(False)

    def _ensure_settings_window(self) -> SettingsWindow:
        """La ventana «Ajustes» (superposición y clic en pestañas): una sola, creada la primera vez."""
        if self._settings_win is None:
            a = self.analysis
            self._overlay_dlg = OverlayDialog(self.vv, self)
            self._overlay_dlg.warnings, self._overlay_dlg.fit = self.overlay_warnings, self._fit_overlay
            self._overlay_dlg.refresh_song_state()
            overlay_pages, bar_combo, overlay_reset = self._overlay_dlg.detach_pages()
            self._click_dlg = ClickDialog(self._click_settings() or ClickSettings.default(), has_grid=bool(a and a.grid), parent=self)
            self._overlay_dlg.chk_enabled.toggled.connect(self.chk_overlay.setChecked)
            self._overlay_dlg.chk["chord_next"].toggled.connect(self._sync_next_checkbox)
            d = self._click_dlg
            d.edited.connect(self._click_edited)
            d.previewRequested.connect(self._play_sound)
            d.resetRequested.connect(lambda: (self._click_reset(), self._sync_click_tab()))
            d.defaultRequested.connect(self._click_make_default)
            self._key_page = KeyPage()
            self._key_page.keyChosen.connect(self._key_chosen)
            self._settings_win = SettingsWindow(overlay_pages, bar_combo, overlay_reset, d, self._key_page, self)
            self._settings_win.finished.connect(lambda _: self.chk_overlay.setChecked(self.overlay_cfg.enabled))
            self._settings_win.pageChanged.connect(self._settings_page_changed)
        return self._settings_win

    def _settings_page_changed(self, key: str) -> None:
        """Las páginas que enseñan lo de la canción abierta se ponen al día al abrirlas."""
        if key == "clic":
            self._sync_click_tab()
        elif key == "tonalidad":
            self._sync_key_page()
        elif key == "chords" and self._overlay_dlg is not None:
            self._overlay_dlg.refresh_song_state()
        self.vv.viewport().update()                  # los contornos salen solo con los ajustes de Acordes abiertos

    def _sync_click_tab(self) -> None:
        """Los ajustes del clic son de la canción abierta: la pestaña se pone al día al abrirla y al cambiar de canción."""
        if self._click_dlg is not None:
            a = self.analysis
            self._click_dlg.set_settings(self._click_settings() or ClickSettings.default(), has_grid=bool(a and a.grid))

    def _sync_key_page(self) -> None:
        """La página «Tonalidad» enseña la de la canción abierta, la que fijó la persona, la que propone la app y los acordes con su grado: se pone al día
        al abrirla, al cambiar de canción, al elegir otra tonalidad, al deshacer o rehacer y al cambiar los acordes (de los que sale todo)."""
        if self._key_page is not None:
            a = self.analysis
            self._key_page.set_state(a is not None, a.key if a is not None else None, key_proposal(a), chord_grades(a))

    def open_settings_window(self, tab: str = "superposicion") -> None:
        win = self._ensure_settings_window()
        self._sync_click_tab(); self._sync_key_page()
        win.show_tab(tab)
        win.show(); win.raise_()

    def open_overlay_settings(self):
        self.open_settings_window("superposicion")

    def open_overlay_settings_modal(self):
        """Los mismos ajustes, pero esperando a que se cierren: para abrirlos desde el diálogo de exportar, que es modal y bloquearía una ventana normal."""
        win = self._ensure_settings_window()
        self._sync_click_tab(); self._sync_key_page(); win.show_tab("superposicion")
        win.hide()
        win.exec()

    # ---------- clic (metrónomo sonoro) ----------
    @property
    def _click_fx(self) -> dict:
        return self.click_player.fx

    @property
    def _click_global(self):
        return self.click_player.global_settings

    def _click_settings(self) -> Optional[ClickSettings]:
        """Ajustes que suenan ahora (los de la canción o la preferencia global), o None sin cuadrícula."""
        return self.click_player.settings_for(self.analysis)

    def _play_sound(self, sound: str, volume: int):
        self.click_player.play(sound, volume)

    def _play_click(self, k: int):
        s = self._click_settings()
        if s is not None:
            c = s.cell(k)
            self._play_sound(c.sound, c.volume)

    def _click_events(self, t0: float, t1):
        """Disparos del clic de [t0, t1) del vídeo original, para mezclarlos al exportar."""
        return export_plan.click_events(self.analysis, self.timeline.gt, self._click_settings(), t0, t1)

    def open_click_settings(self):
        self.open_settings_window("clic")

    def open_key_settings(self):
        self.open_settings_window("tonalidad")

    def _key_chosen(self, key) -> None:
        """La persona eligió la tonalidad de la canción (o la quitó): se guarda en ella y el cuadro de acordes se repinta con los grados."""
        a = self.analysis
        if a is None:
            return
        if key != a.key:
            a.key = key
            diagnostics.LOG.add("acción", f"tonalidad: {key.label() if key else 'la de la propuesta'}")
            self._update_overlay()
            self._save("cambiar la tonalidad")
        self._sync_key_page()                                       # también si no cambió nada: la página vuelve a enseñar lo que hay

    def _click_edited(self, s: ClickSettings):
        if self.analysis is None:
            return
        self.analysis.click = s.copy()
        self._save("ajustes del clic", key="click")
        self.practice.refresh_clicks()

    def _click_reset(self):
        if self.analysis is not None and self.analysis.click is not None:
            self.analysis.click = None
            self._save("restablecer el clic")
        self.practice.refresh_clicks()

    def _click_make_default(self, s: ClickSettings):
        self.click_player.make_default(s)
        self.practice.refresh_clicks()
        self.status.setText("Ajustes del clic guardados como predeterminados (para las canciones sin ajustes propios).")

    def _overlay_state(self, t: float):
        """(posición de la cuadrícula, información de acorde) en el instante t del vídeo original.
        Lo usan la pantalla y la exportación (y «strumming export»), para que dibujen exactamente lo mismo."""
        return export_plan.overlay_state(self.analysis, self.timeline.gt, t, self._visible_bars(self.overlay_cfg), self._playback_sequence(t))

    def _playback_sequence(self, t: float) -> Optional[Sequence]:
        """Lo que va a sonar desde `t` (PRD 0027): el bucle (o la canción entera repetida) dando vueltas; None = la canción, sin más."""
        loop = self.timeline.loop
        if self.practice.active and self.practice.session:
            loop = self.practice.session.effective_loop(loop)
        if not loop and self.repeat_all and self.analysis:
            loop = (song_start(self.analysis), self.duration)
        if not loop or not loop[0] - 0.05 <= t < loop[1] + 0.05:
            return None
        return Sequence(((float(loop[0]), float(loop[1])),), True)

    @staticmethod
    def _visible_bars(cfg) -> int:
        return cfg.chord_bars if cfg.chord_bar else 1

    def _real_speed(self) -> float:
        """Velocidad con la que suena ahora: la del archivo cargado (Calidad) o la de la casilla (Rápido, tiempo real)."""
        if self.practice.active:
            return self.practice.speed
        return self.media_speed if self.mode.currentIndex() == MODE_QUALITY else self.speed.value() / 100

    def _pending_speed(self) -> Optional[float]:
        """Velocidad pedida en la casilla que aún no se ha aplicado (solo en Calidad: ahí hay que pulsar «Aplicar»)."""
        if self.practice.active or self.mode.currentIndex() != MODE_QUALITY:
            return None
        want = self.speed.value() / 100
        return want if abs(want - self.media_speed) > 1e-6 else None

    def _speed_info(self) -> SpeedInfo:
        return SpeedInfo(self._real_speed(), self._pending_speed(), self.practice.ramp_note())

    def _update_speed_ui(self):
        """Pastilla de la franja y etiqueta sobre el vídeo: la velocidad real, y la pendiente si la hay."""
        v, pend = self._real_speed(), self._pending_speed()
        slow = abs(v - 1.0) > 1e-6
        menu = self.speed_menu.sync()                     # desplegable de velocidades en caché, o enlace a Ralentizar si ahora no se puede
        self.speed_pill.setText(speed_pct(v) + (f"  ·  {speed_pct(pend)} pendiente" if pend is not None else ""))
        self.speed_pill.setToolTip("Velocidad con la que suena ahora" + (f". Pedida: {speed_pct(pend)}, sin aplicar todavía" if pend is not None else "")
                                   + (". Clic: elegir una velocidad ya renderizada, o «Otra velocidad…» para ir a Ralentizar" if menu else ". Clic: ir a Ralentizar"))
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
        return self.recent_files.paths()

    def _remember(self, path):
        self.recent_files.remember(path)
        self._fill_recent()

    def _fill_recent(self):
        self.menu_recent.clear()
        r = self._recent()
        for p in r:
            act = self.menu_recent.addAction(Path(p).name)
            act.setToolTip(p); act.setStatusTip(p)
            act.triggered.connect(lambda _=False, p=p: self.projects.request_open(p))
        if r:
            self.menu_recent.addSeparator()
            self.menu_recent.addAction("Borrar lista").triggered.connect(lambda: (self.recent_files.clear(), self._fill_recent()))
        self.menu_recent.setEnabled(bool(r))

    def _volume_changed(self, *_):
        v = self.vol.value() / 100
        self.audio.setVolume(QAudio.convertVolume(v, QAudio.VolumeScale.LogarithmicVolumeScale,
                                                   QAudio.VolumeScale.LinearVolumeScale))
        self.audio.setMuted(self.chk_mute.isChecked() or self.practice.active)     # en la Práctica suena el audio propio
        linear = 0.0 if self.chk_mute.isChecked() else QAudio.convertVolume(
            v, QAudio.VolumeScale.LogarithmicVolumeScale, QAudio.VolumeScale.LinearVolumeScale)
        self.practice.apply_volume(linear)
        if hasattr(self, "pulse"):
            self.pulse.apply_volume(linear)                     # la toma que se oye en el modo Pulso
        self.lbl_vol.setText(f"{self.vol.value()} %")
        self.settings.setValue("volume", self.vol.value())
        self.settings.setValue("muted", self.chk_mute.isChecked())

    def dragEnterEvent(self, e):
        if self.pulse.running:
            return                                                  # con una toma en marcha no se cambia de vídeo
        if any(u.isLocalFile() and u.toLocalFile().lower().endswith(VIDEO_EXTS) for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        if self.pulse.running:
            return
        for u in e.mimeData().urls():
            if u.isLocalFile() and u.toLocalFile().lower().endswith(VIDEO_EXTS):
                self.projects.request_open(u.toLocalFile())
                e.acceptProposedAction()
                return

    def open_dialog(self):
        if self.pulse.running:
            return                                                  # con una toma en marcha no se cambia de vídeo
        start = str(self.video.parent) if self.video else self.settings.value("last_dir", str(Path.home()))
        if not Path(start).is_dir():
            start = str(Path.home())
        p, _ = QFileDialog.getOpenFileName(self, "Abrir vídeo", start,
                                           "Vídeo (" + " ".join("*" + x for x in VIDEO_EXTS) + ")")
        if p:
            self.projects.request_open(p)

    def quit_app(self):
        """Salir de la aplicación: cierra la ventana (que detiene las tareas en marcha) y termina el bucle de eventos."""
        if self.close():
            QApplication.quit()

    def closeEvent(self, e):
        """Al cerrar, las tareas en segundo plano se detienen antes: un hilo destruido en marcha aborta toda la aplicación."""
        if not self.cutter.confirm_discard():                       # recortes sin aplicar: se pregunta antes de perderlos
            e.ignore()
            return
        self.practice.shutdown()
        self.pulse.shutdown()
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
        self.lyrics.window.close()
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
            self.recent_files.forget(path)
            self._fill_recent()
            return
        if not self._abandon_worker() or not self.cutter.confirm_discard():
            return
        self.cutter.reset()                                         # otro vídeo: los cortes del anterior se descartan
        self._icloud_path = None
        if icloud.is_dataless(path):                          # en iCloud y sin bajar: avisar y esperar, en vez de dejar la pantalla negra
            self._wait_for_icloud(path)
            return
        self._remember(path)
        self.practice.before_video_change()
        self.player.pause()
        self.timeline.loop = None
        self.sections.cancel_mark()
        self._sel_seg = -1
        self.video = path
        self.cutter.apply_lock()                                    # ya hay vídeo: se activan los modos
        if self._mode_after_open is not None:
            m, self._mode_after_open = self._mode_after_open, None
            self.set_workmode(m)                                    # el primer vídeo de la sesión: el último modo usado
        self.media_speed = 1.0
        self.speed.setValue(100)
        self.vv.reset_zoom()                                        # otro vídeo: se ve entero (el zoom no se guarda; al cambiar de velocidad sí se conserva)
        self.vv.cancel_picking()
        self.set_media(self.video)
        self._update_speed_ui()                                     # la pastilla: 100 % y, si se puede, desplegable (sin esperar a que suene)
        self._load_watch.start()
        self.status.setText(self.LOADING)                           # también con análisis guardado: si no, seguía el «Abre un vídeo para empezar.» del arranque
        self.setWindowTitle(f"Strumming — {self.video.name}")
        a = bootstrap.services().songs.open(self.video)
        if a:
            self.set_analysis(a)
        else:
            self.analysis = None
            self._bind_overlay()
            self.timeline.set_data(0, [], None)
            self._sync_timeline_duration()                          # el mismo vídeo otra vez: el reproductor no vuelve a avisar de su duración
            self.timeline.set_chords([])
            self._sel_seg = -1
            self.timeline.set_start(None, 0.0)
            self._apply_chord_row(); self._refresh_segments(); self.vv.set_chord(None)
            self._update_pattern()                                  # sin análisis deja vacíos el patrón y los compases, y también las secciones y el selector de la letra
            self.lyrics.load()                                      # el texto de la letra, igual: no puede quedar el de la canción anterior
            self._reset_history()                                   # y el historial: si no, deshacer el primer análisis devolvería la canción anterior
            self.status.setText(self.LOADING)
        self.player.pause()
        self.practice.after_video_change()

    LOADING = "Cargando el vídeo…"
    OPENED = "Vídeo abierto. Pulsa «Analizar» para detectar los rasgueos."

    def _wait_for_icloud(self, path: Path):
        """El archivo está solo en iCloud: pide la descarga y abre el vídeo en cuanto esté en el Mac."""
        if self._icloud_path != path:
            self._icloud_path = path
            icloud.request_download(path)
        if icloud.is_dataless(path):
            self.status.setText(f"«{path.name}» está solo en iCloud: descargándolo al Mac… (se abrirá solo al terminar)")
            QTimer.singleShot(1000, lambda: self._icloud_path == path and self._wait_for_icloud(path))
            return
        self._icloud_path = None
        self.open_video(path)

    def _load_stalled(self):
        """Pasados unos segundos sin que el reproductor tenga el vídeo: lo dice (y no deja la pantalla negra sin explicación)."""
        if self.video is not None and self.player.duration() <= 0 and self.player.error() == QMediaPlayer.NoError:
            self.status.setText("El vídeo tarda en abrirse… Si el archivo está en iCloud, puede estar descargándose.")

    def _player_error(self, _err, message: str):
        self._load_watch.stop()
        self.status.setText(f"No se ha podido abrir el vídeo: {message or 'formato no admitido'}")

    def analyze(self, keep_manual: bool, roi=None):
        if not self.video or self._worker:
            return
        self._busy("Analizando…", "Analizando el vídeo", cancel=lambda: self.cancel_worker("Análisis cancelado."))
        w = AnalyzeWorker(self.video, bootstrap.services(), roi or (self.analysis.roi if (roi is None and False) else roi), quality=self.quality)
        w.progress.connect(lambda m, f: (self.status.setText(m), self.tasks.progress(m, f)))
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
        self._bind_overlay()                                        # la superposición propia de esta canción
        if self._settings_win is not None and self._settings_win.isVisible():
            self._sync_click_tab()                                  # otra canción: la pestaña del clic enseña la suya
        self._sync_key_page()                                       # y la de la tonalidad, también tras deshacer o rehacer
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
        self.practice.refresh_clicks()
        self.lyrics.load()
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
        old = self.analysis.grid
        keep_sections = old is None or old.beats_per_bar == self.bar.value()
        self.analysis.grid = Grid(self.bpm.value(), self.bar.value(), self.first.value(), self.subs.value(),
                                  anchored=self.analysis.grid.anchored if self.analysis.grid else False)
        self.timeline.grid = self.analysis.grid
        self.timeline.refresh()
        self._follow_grid()
        if keep_sections:
            self.sections.fit_to_grid()          # con otros pulsos por compás no se toca nada: los compases se redefinen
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
            self.sections.refresh(); self.lyrics.refresh()
            return
        slots = quantize(a.strums, a.grid)
        self._fill_bars(slots, a.grid)
        top, bot = format_pattern(dominant_pattern(slots, a.grid), a.grid)
        g = a.grid
        per_line = g.subdivisions * max(1, (g.beats_per_bar + 1) // 2) if g.beats_per_bar * g.subdivisions > 8 else g.beats_per_bar * g.subdivisions     # medio compás por bloque: cabe en el panel con cualquier fuente
        self.pattern.set_pattern(top, bot, g.beats_per_bar * g.subdivisions, per_line)
        self._fit_inspector()
        self.sections.refresh(); self.lyrics.refresh()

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
        if self.workmode == "pulso":
            self.pulse.toggle()                                     # en este modo la barra espaciadora empieza y para el metrónomo
            return
        if self.practice.active:
            self.practice.toggle()
            return
        if self.player.playbackState() == QMediaPlayer.PlayingState:
            self.player.pause()
        else:
            self.timeline.resume_follow()
            self.player.play()

    def _on_state(self, st):
        if self.practice.active:                 # el vídeo mudo se para y arranca solo: el icono lo decide el audio propio
            return
        self._set_play_icon(st == QMediaPlayer.PlayingState)

    def _update_play_icon(self):
        self._set_play_icon(self.practice.playing if self.practice.active else self.player.playbackState() == QMediaPlayer.PlayingState)

    def _set_play_icon(self, playing: bool):
        self.btn_play.setIcon(icons.icon("pause" if playing else "play", "#ffffff"))

    def _sync_timeline_duration(self) -> None:
        """Sin análisis la línea de tiempo no tiene duración propia: la toma del reproductor. Sin ella un clic o un arrastre se quedaban en el
        segundo 0 (se acota a la duración) y el zoom no pasaba de 3 s."""
        dur = self.duration
        if not (self.analysis and self.analysis.analyzed) and dur > 0 and abs(self.timeline.duration - dur) > 1e-6:
            self.timeline.set_data(dur, [], None)

    def _on_duration(self, ms):
        self.pos_slider.setRange(0, ms)
        if ms > 0:
            self._sync_timeline_duration()
            self.cutter.on_duration()
            self._load_watch.stop()
            if self.status.text() in (self.LOADING,) or self.status.text().startswith("El vídeo tarda"):
                self.status.setText(self.OPENED if not (self.analysis and self.analysis.analyzed) else "")
        if not self.practice.active:
            self.lbl_time.setText(f"{self._fmt(self.orig_pos())} / {self._fmt(self.duration)}")      # el total llega con el vídeo

    def _on_position(self, ms):
        if self.practice.active:                 # en la Práctica el reloj es el audio propio (ver practice.py)
            return
        if self._setting_source or self._seek_when_loaded is not None:   # cambiando de archivo: el 0 de antes de cargar no es la posición (la línea de tiempo no salta al principio)
            return
        t = ms / 1000.0 * self._factor()
        loop = self.timeline.loop
        if loop and self.player.playbackState() == QMediaPlayer.PlayingState and t >= loop[1]:
            self.seek_orig(loop[0])
            return
        if self.cutter.preview(t):                    # «Recortar»: los segmentos eliminados no suenan ni se ven al reproducir
            return
        self._advance(t, ms, with_click=True)

    def _advance(self, t: float, ms=None, with_click: bool = False):
        """Pone al día lo que depende del instante t (original): control de posición, tiempo, línea de tiempo, capa y clic."""
        ms = int(t * 1000 / self._factor()) if ms is None else ms
        if not self._seeking:
            self.pos_slider.setValue(ms)
        self.lbl_time.setText(f"{self._fmt(t)} / {self._fmt(self.duration)}")
        self.timeline.set_playhead(t)
        self._highlight_bar(t)
        self._highlight_segment(t)
        self.sections.highlight(t)
        pos = self._update_overlay(t)
        if not with_click:
            return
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
        if self.practice.active:
            self.practice.seek(self.pos_slider.value() / 1000.0)
            return
        self.player.setPosition(self.pos_slider.value())

    def _skip_key(self, d: float):
        """Salto por atajo de teclado: no actúa mientras se escribe (⌥← mueve el cursor del texto, no el vídeo)."""
        if text_keys.is_typing():
            return
        self.skip(d)

    def go_start(self):
        """Al principio del bucle si hay uno marcado, y si no al principio del vídeo."""
        if not (self.video or self.analysis):
            return
        self.seek_orig(self.timeline.loop[0] if self.timeline.loop else 0.0)

    def _start_key(self):
        if text_keys.is_typing():
            return                                       # Inicio en un campo de texto mueve el cursor, no el vídeo
        self.go_start()

    def skip(self, d: float):
        """Salta `d` segundos (negativo = atrás) del vídeo original, sin salirse de [0, duración]."""
        if not (self.video or self.analysis):
            return
        self.seek_orig(min(max(self.orig_pos() + d, 0.0), max(self.duration, 0.0)))

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self.vv.cancel_picking():    # Esc, esté donde esté el foco, suelta la lupa del zoom del vídeo
            e.accept()
            return
        super().keyPressEvent(e)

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
        self._bind_tip(self.btn_open, A["Abrir…"], "Abrir…")
        self._bind_tip(self.btn_export, A["Exportar vídeo con la superposición…"],
                       "Exporta un vídeo con el metrónomo y los acordes dibujados, para practicar en el móvil o el iPad")
        self._bind_tip(self.btn_undo_icon, self.act_undo); self._bind_tip(self.btn_undo, self.act_undo)
        self._bind_tip(self.btn_redo_icon, self.act_redo)
        self._bind_tip(self.btn_play, A["Reproducir / Pausa"], "Reproducir / Pausa")
        self._bind_tip(self.btn_panel, self.act_inspector, "Mostrar u ocultar el panel de opciones")
        self._bind_tip(self.btn_timeline, self.act_timeline, "Mostrar u ocultar la línea de tiempo")
        self._bind_tip(self.zoom_row.btn_fit, A["Ver todo el vídeo en la línea de tiempo"], "Ver todo el vídeo")
        self._bind_tip(self.zoom_row.btn_loop, self.act_zoom_loop, "Ajustar la vista al bucle")
        bar = self.vv.bar                                                      # los botones del zoom del vídeo, sobre el vídeo
        self._bind_tip(bar.btn_in, A["Acercar el vídeo"], "Acercar el vídeo")
        self._bind_tip(bar.btn_out, A["Alejar el vídeo"], "Alejar el vídeo")
        self._bind_tip(bar.btn_all, A["Ver el vídeo entero"], "Ver el vídeo entero")
        self._bind_tip(bar.btn_pick, A["Elegir la zona del zoom"], bar.btn_pick.toolTip())
        for key, label in WORK_MODES:
            self._bind_tip(self.mode_buttons[key], self.mode_actions[key], f"Modo «{label}»")
        self._bind_tip(self.btn_mark, A["Marcar cambio de acorde"],
                       "Marcar un cambio de acorde en este instante")
        self._bind_tip(self._start_trio_mark[0], A["La canción empieza aquí"],
                       "Fija el inicio de la canción")
        self.btn_unnamed.setText("Siguiente sin asignar")
        self._bind_tip(self.btn_unnamed, A["Nombrar: ir al siguiente sin asignar"], "Ir al siguiente tramo sin acorde asignado")
        self._bind_tip(self.btn_home, A["Ir al principio"], "Ir al principio del vídeo (o del bucle)")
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
        self.sections.loop_replaced()                          # otro bucle a mano: el inicio marcado a medias se descarta y ninguna sección sigue elegida
        self.sections.update_save_state()
        self.practice.loop_changed()                           # (el bucle ya se ve en la línea de tiempo y en el botón de repetir)

    def _clear_loop(self):
        self.sections.cancel_mark()
        self.sections.release_chosen_loop()                    # si lo que se repetía era la sección elegida, ya no lo está
        self.timeline.loop = None
        self.timeline.update()
        self._update_repeat_ui()
        self.practice.loop_changed()
        self.sections.update_save_state()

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
        if getattr(self, "analysis", None) is not None and hasattr(self, "vv"):
            self._update_overlay()                       # el bucle cambia lo que viene

    def _media_status(self, st):
        if self._seek_when_loaded is not None and self.player.mediaStatus() == st:
            if st in (QMediaPlayer.LoadedMedia, QMediaPlayer.BufferingMedia, QMediaPlayer.BufferedMedia, QMediaPlayer.StalledMedia):
                ms, self._seek_when_loaded = self._seek_when_loaded, None
                self.player.setPosition(ms)                          # cargó el archivo que pidió `set_media`: ahora sí vale su posición
            elif st in (QMediaPlayer.InvalidMedia, QMediaPlayer.NoMedia):
                self._seek_when_loaded = None                        # no se pudo abrir: no hay posición que recuperar (y los eventos de posición vuelven a valer)
        if st != QMediaPlayer.EndOfMedia:
            return
        if self.repeat_all and not self.timeline.loop:
            self.player.setPosition(0); self.player.play()
        elif not self.practice.active and not self.timeline.loop:
            self.player.setPosition(0); self.player.pause()          # al acabar, el primer fotograma (con el reproductor detenido Qt deja la pantalla en negro)

    def set_media(self, path, position_ms: int = 0, play: bool = False) -> None:
        """Cambia el vídeo del reproductor y lo deja en esa posición, EN PAUSA (o sonando, con `play`: elegir otra velocidad mientras suena). Con el
        reproductor detenido Qt no dibuja ningún fotograma (el vídeo se queda en negro hasta el primer play); en pausa sí dibuja el de la posición
        pedida. Todo cambio de vídeo pasa por aquí.

        Con otro archivo Qt descarta el `setPosition` que se hace antes de que cargue (el vídeo empezaría en 0): se pide al estar cargado
        (`_media_status`) y mientras tanto `orig_pos` dice ese punto. El `play`/pausa sí se piden ya: Qt los guarda hasta que carga."""
        self._seek_when_loaded = None
        self._setting_source = True
        try:
            self.player.setSource(QUrl.fromLocalFile(str(path)))
        finally:
            self._setting_source = False
        if self.player.mediaStatus() == QMediaPlayer.LoadingMedia:
            self._seek_when_loaded = position_ms
        else:                                                        # el mismo archivo ya cargado (o uno que no se puede abrir): no hay que esperar
            self.player.setPosition(position_ms)
        self.player.play() if play else self.player.pause()

    # ---------- velocidad ----------
    def _mode_changed(self):
        fast = self.mode.currentIndex() == MODE_FAST
        self.btn_apply.setVisible(not fast)
        self.btn_clear.setVisible(not fast)
        if fast and self.video:
            # volver al original y usar la velocidad en tiempo real
            pos = self.orig_pos()
            self.media_speed = 1.0
            self.set_media(self.video, int(pos * 1000))
            self.player.setPlaybackRate(self.speed.value() / 100)
        else:
            self.player.setPlaybackRate(1.0)
        if self.video:
            self.status.setText(self._speed_message())             # el pie seguía diciendo la velocidad del modo anterior
        self._update_speed_ui()

    def _speed_label(self, v):
        if self.mode.currentIndex() == MODE_FAST:
            self.player.setPlaybackRate(v / 100)
            if self.video:
                self.status.setText(self._speed_message())
        self._update_speed_ui()

    def _speed_message(self) -> str:
        """Lo que dice el pie de la velocidad con la que suena ahora: igual tras renderizar, volver al original o cambiar de modo."""
        if self.mode.currentIndex() == MODE_FAST:
            return f"Reproduciendo a {self.speed.value()} % (en tiempo real)"
        if abs(self.media_speed - 1.0) < 1e-6:
            return "Reproduciendo a 100 % (el vídeo original)"
        return f"Reproduciendo a {speed_pct(self.media_speed)} (tono conservado)"

    def _load_speed(self, path, speed: float, play: bool = False) -> None:
        """Carga el vídeo que suena a `speed` (el original si es 1) en el mismo punto de la canción, en pausa o sonando, y lo dice en el pie."""
        pos = self.orig_pos()
        self.media_speed = speed
        self.set_media(path, int(pos / speed * 1000), play=play)
        self.status.setText(self._speed_message())
        self._update_speed_ui()

    def apply_speed(self):
        if not self.video or self._worker:
            return
        speed = self.speed.value() / 100
        if abs(speed - 1.0) < 1e-6:
            self._load_speed(self.video, 1.0)
            return
        self._busy("Renderizando a %d %%…" % self.speed.value(), f"Renderizando a {self.speed.value()} %",
                   cancel=lambda: self.cancel_worker("Renderizado cancelado."))
        w = SlowWorker(self.video, speed, bootstrap.services(), quality=self.quality)
        w.progress.connect(lambda m, f: (self.status.setText(m), self.tasks.progress(m, None if f < 0 else f)))
        w.done.connect(self._slow_done)
        w.failed.connect(self._failed)
        self._worker = w
        w.start()

    def cancel_worker(self, message: str) -> None:
        """Cancela la tarea larga en curso (la de `_worker`): para de verdad, su resultado se descarta y la ventana queda libre."""
        w = self._worker
        if w is None:
            return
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
        self.status.setText(message)

    def _slow_done(self, path, speed):
        self._idle()
        self._load_speed(path, speed)

    # ---------- exportar ----------
    def export_dialog(self):
        self.exporter.ask_and_start()

    def start_export(self, out: Path, speed: float, start: float, end, max_height, metro: bool, chords: bool, nxt=None,
                     click: bool = False, speed_label: Optional[bool] = None, stem_mix: Optional[dict] = None, zoom=None):
        self.exporter.start(out, speed, start, end, max_height, metro, chords, nxt, click, speed_label, stem_mix, zoom=zoom)

    def _cancel_export(self):
        self.exporter.cancel()

    def clear_cache_clicked(self):
        n = SlowVideo.clear_cache()
        self.status.setText(f"Caché vaciada ({n} archivos)")

    # ---------- estado ----------
    def _busy(self, msg, title: str, cancel=None):
        """Empieza una tarea larga: el mensaje del pie y su progreso sobre el vídeo (PRD 0014)."""
        self.status.setText(msg)
        self.tasks.begin(title, cancel)
        for w in (self.btn_analyze, self.btn_reanalyze, self.btn_apply, self.btn_roi):
            w.setEnabled(False)

    def _idle(self):
        self._worker = None
        self.tasks.end()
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
            self.win.projects.request_open(ev.file())
            return True
        return False


def run(video: Optional[str] = None) -> int:
    from PySide6.QtCore import QCoreApplication, QSettings
    boot.prepare_environment()
    boot.set_macos_app_name("Strumming")                         # antes de crear la aplicación: el menú dice «Strumming», no «Python»
    app = QApplication.instance() or QApplication(sys.argv)
    if not QCoreApplication.organizationName():                  # ajustes propios: «Strumming» (en tests ya vienen puestos)
        QCoreApplication.setOrganizationName("Strumming"); QCoreApplication.setApplicationName("Strumming")
        boot.migrate_legacy_settings(QSettings())
    diagnostics.install_hooks()
    win = MainWindow(video)
    app.installEventFilter(_FileOpenFilter(win))
    win.show()
    miss = boot.missing_tools()
    if miss:
        QTimer.singleShot(400, lambda: QMessageBox.warning(win, "Strumming", boot.install_hint(miss)))
    return app.exec()
