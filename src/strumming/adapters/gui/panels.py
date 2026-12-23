"""Paneles del inspector y barras de la ventana principal: cada uno construye sus controles y su disposición.

Son vistas: no conocen el análisis ni el reproductor. Los controles que la ventana necesita conectar se exponen como atributos
(`EXPOSED`) y las acciones propias del panel (menú de «Inicio», confirmar un nombre…) salen como señales."""
from __future__ import annotations

from PySide6.QtCore import QSize, QStringListModel, Qt, QTimer, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QCheckBox, QCompleter, QComboBox, QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QListView, QMenu, QPushButton, QSizePolicy, QSlider, QSpinBox, QToolButton, QVBoxLayout,
                               QWidget)

from ...domain import chords as chordlib
from ...domain.speeds import MAX_PCT, MIN_PCT
from . import icons
from .tables import RowItem, RowTable, SegTable
from .widgets import hbox, icon_button, shrinkable, tool_button


class Panel(QWidget):
    """Base: un widget con una lista `EXPOSED` de los controles que la ventana conecta."""
    EXPOSED: tuple = ()

    def exposed(self) -> dict:
        return {n: getattr(self, n) for n in self.EXPOSED}


MODE_QUALITY, MODE_FAST = 0, 1          # las dos entradas del selector de modo de «Velocidad»: renderizado previo / tiempo real


class SpeedPanel(Panel):
    """Sección «Velocidad»: modo, casilla en %, ajustes gruesos, aplicar y vaciar caché."""
    EXPOSED = ("mode", "speed", "speed_steps", "btn_apply", "btn_clear")

    def __init__(self):
        super().__init__()
        self.mode = QComboBox(); self.mode.setView(QListView())
        self.mode.addItems(["Calidad (renderizado previo)", "Rápido (tiempo real)"])
        self.speed = QSpinBox(); self.speed.setRange(MIN_PCT, MAX_PCT); self.speed.setSuffix(" %"); self.speed.setValue(100)
        self.speed.setSingleStep(1); self.speed.setKeyboardTracking(True); self.speed.setFixedWidth(96)
        self.speed.setToolTip("Velocidad en %. Escribe un valor o usa ↑ ↓ (de 1 en 1)")
        self.btn_apply = QPushButton("Aplicar velocidad")
        self.btn_clear = QPushButton("Vaciar caché")
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(8)
        lay.addWidget(self.mode)
        step = QHBoxLayout(); step.setSpacing(4); step.addStretch(1)
        self.speed_steps = []
        for d in (-10, -5, None, 5, 10):                      # ajustes gruesos a cada lado de la casilla
            if d is None:
                step.addWidget(self.speed); continue
            b = QPushButton(f"{d:+d}".replace("-", "−")); b.setFixedWidth(40)
            b.setToolTip(f"{'Bajar' if d < 0 else 'Subir'} la velocidad {abs(d)} puntos")
            b.clicked.connect(lambda _=False, d=d: self.speed.setValue(self.speed.value() + d))
            step.addWidget(b); self.speed_steps.append(b)
        step.addStretch(1)
        lay.addLayout(step)
        lay.addLayout(hbox(self.btn_apply, self.btn_clear))


class AnalysisPanel(Panel):
    """Sección «Análisis»: analizar, marcar la mano, reanalizar."""
    EXPOSED = ("btn_analyze", "btn_roi", "btn_reanalyze")

    def __init__(self):
        super().__init__()
        self.btn_analyze = QPushButton("Analizar")
        self.btn_reanalyze = QPushButton("Reanalizar")
        self.btn_reanalyze.setToolTip("Vuelve a analizar el audio conservando las correcciones que ya hiciste a mano")
        self.btn_roi = QPushButton("Mano…")
        self.btn_roi.setToolTip("Marcar mano…: dibuja la zona del vídeo donde está la mano que rasguea, para analizar solo esa parte")
        shrinkable(self.btn_analyze, self.btn_roi, self.btn_reanalyze)
        lay = hbox(self.btn_analyze, self.btn_roi, self.btn_reanalyze)
        lay.setContentsMargins(0, 0, 0, 0)
        self.setLayout(lay)


class GridPanel(Panel):
    """Sección «Cuadrícula e inicio»: BPM, pulsos, subdivisiones, primer pulso y los botones de inicio de la canción."""
    EXPOSED = ("bpm", "bar", "subs", "first", "btn_first", "btn_start0", "btn_start_strum", "btn_unanchor", "chk_quant")

    def __init__(self):
        super().__init__()
        self.bpm = QDoubleSpinBox(); self.bpm.setRange(30, 300); self.bpm.setDecimals(1)
        self.bar = QSpinBox(); self.bar.setRange(1, 12); self.bar.setValue(4)
        self.subs = QSpinBox(); self.subs.setRange(1, 4); self.subs.setValue(2)
        self.first = QDoubleSpinBox(); self.first.setRange(-10, 3600); self.first.setDecimals(2); self.first.setSingleStep(0.01)
        self.btn_first = QPushButton("🏁 La canción empieza aquí")
        self.btn_first.setToolTip("Fija la posición actual como el inicio de la canción (tecla I): pulso 1 del compás 1, "
                                  "arranque del metrónomo —sonoro y visual— y comienzo del primer acorde. "
                                  "Se puede arrastrar la bandera «Inicio» de la línea de tiempo.")
        self.btn_start0 = QPushButton("0 s")
        self.btn_start0.setToolTip("Al principio del vídeo: la canción empieza en el segundo 0 (sin pausa previa)")
        self.btn_start_strum = QPushButton("1.er rasgueo")
        self.btn_start_strum.setToolTip("En el primer rasgueo: la canción empieza en el primer rasgueo detectado")
        self.btn_unanchor = QPushButton("Auto")
        self.btn_unanchor.setToolTip("Inicio automático. Quita el inicio fijado: la canción empieza en lo primero que ocurre (rasgueo o acorde)")
        self.chk_quant = QCheckBox("Cuantizada"); self.chk_quant.setChecked(True)
        self.chk_quant.setToolTip("Vista cuantizada: dibuja cada rasgueo en su posición de la cuadrícula")
        shrinkable(self.btn_first, self.btn_start0, self.btn_start_strum, self.btn_unanchor)
        shrinkable(self.bpm, self.bar, self.subs, self.first, minw=62)
        gr = QGridLayout(); gr.setSpacing(6)
        for col, (t, tip, w) in enumerate((("BPM", "Pulsos por minuto", self.bpm), ("Pulsos", "Pulsos por compás", self.bar),
                                           ("Subdiv.", "Subdivisiones por pulso", self.subs),
                                           ("1.er pulso", "Instante del primer pulso (s)", self.first))):
            lb = QLabel(t); lb.setToolTip(tip); w.setToolTip(tip)
            gr.addWidget(lb, 0, col); gr.addWidget(w, 1, col)
        gv = QVBoxLayout(self); gv.setContentsMargins(0, 0, 0, 0); gv.setSpacing(8); gv.addLayout(gr)
        gv.addWidget(self.btn_first)
        gv.addLayout(hbox(self.btn_start0, self.btn_start_strum, self.btn_unanchor, self.chk_quant))


class BlockEditPanel(Panel):
    """Sección «Ajustar en bloque»: invertir direcciones, mover el inicio de los compases, desplazar los rasgueos 10 ms."""
    EXPOSED = ("btn_flip", "btn_bar_l", "btn_bar_r", "btn_sh_l", "btn_sh_r")

    def __init__(self):
        super().__init__()
        self.btn_flip = QPushButton("↑↓")
        self.btn_flip.setToolTip("Invertir ↑↓: cambia ↑ por ↓ (y al revés) en todos los rasgueos, o solo en el bucle si hay uno")
        self.btn_bar_l = QPushButton("◀ compás"); self.btn_bar_r = QPushButton("compás ▶")
        for b in (self.btn_bar_l, self.btn_bar_r):
            b.setToolTip("Mueve el inicio de los compases una posición de la cuadrícula")
        self.btn_sh_l = QPushButton("◀ 10 ms"); self.btn_sh_r = QPushButton("10 ms ▶")
        for b in (self.btn_sh_l, self.btn_sh_r):
            b.setToolTip("Desplaza en bloque los rasgueos (todos, o solo los del bucle si hay uno)")
        shrinkable(self.btn_flip, self.btn_bar_l, self.btn_bar_r, self.btn_sh_l, self.btn_sh_r)
        self.btn_flip.setMaximumWidth(46)
        lay = hbox(self.btn_flip, self.btn_bar_l, self.btn_bar_r, self.btn_sh_l, self.btn_sh_r)
        lay.setContentsMargins(0, 0, 0, 0)
        self.setLayout(lay)


class BarsPanel(Panel):
    """Sección «Compases»: tabla de compases con su patrón."""
    EXPOSED = ("bars",)

    def __init__(self):
        super().__init__()
        self.bars = RowTable(["Compás", "Inicio"], stretch=1)       # dos columnas a la izquierda, como se leen
        self.bars.setFont(QFont("Menlo", 11))
        self.bars.setMinimumHeight(84)
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(6); lay.addWidget(self.bars, 1)


class PatternLabel(QLabel):
    """Patrón dominante en letra de ancho fijo y seleccionable."""

    def __init__(self):
        super().__init__("")
        f = QFont("Menlo"); f.setPointSize(13); self.setFont(f)
        self.setTextInteractionFlags(Qt.TextSelectableByMouse)

    def set_pattern(self, top: str, bottom: str, slots: int, per_line: int) -> None:
        """Patrón en dos líneas alineadas (`slots` casillas); si no cabe en una fila del panel se parte en bloques de `per_line` casillas, uno bajo otro."""
        if slots <= per_line or slots < 1:
            self.setText(f"{top}\n{bottom}"); return
        w = (len(top) + 1) // slots - 1                     # ancho de cada casilla (van separadas por un espacio)
        step = (w + 1) * per_line
        blocks = [f"{top[i:i + step - 1]}\n{bottom[i:i + step - 1]}" for i in range(0, len(top), step)]
        self.setText("\n\n".join(blocks))


class MarkPanel(Panel):
    """Sección «Marcar cambios»: Marcar · Imán · Inicio ▾."""
    EXPOSED = ("btn_mark", "chk_snap", "btn_start")
    startHere = Signal()
    startAtZero = Signal()
    startAtFirstStrum = Signal()

    def __init__(self, snap_on: bool = True):
        super().__init__()
        self.btn_mark = tool_button("dot", "Marcar un cambio de acorde en este instante (C)", "picomark", color="#ffffff")
        self.chk_snap = tool_button("grid", "Imán: los cambios se pegan al pulso más cercano", checkable=True)
        self.chk_snap.setChecked(snap_on)
        self.btn_start = tool_button("flag", "Fija el inicio de la canción (I)")
        self.btn_start.setPopupMode(QToolButton.InstantPopup)
        for b, txt in ((self.btn_mark, "Marcar"), (self.chk_snap, "Imán"), (self.btn_start, "Inicio  ▾")):
            b.setText(txt); b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        menu = QMenu(self.btn_start)
        for txt, sig in (("Aquí, en la posición actual del vídeo  (I)", self.startHere),
                         ("Al principio del vídeo (0 s)", self.startAtZero),
                         ("En el primer rasgueo detectado", self.startAtFirstStrum)):
            menu.addAction(txt).triggered.connect(lambda _c=False, s=sig: s.emit())
        self.btn_start.setMenu(menu)
        row = QHBoxLayout(self); row.setContentsMargins(0, 0, 0, 0); row.setSpacing(6)
        for b in (self.btn_mark, self.chk_snap, self.btn_start):
            row.addWidget(b)
        row.addStretch(1)


class NamePanel(Panel):
    """Sección «Nombrar»: campo con autocompletado, N.C., cuánto después del inicio se ve el tramo y «siguiente sin asignar»."""
    EXPOSED = ("name_edit", "name_model", "completer", "btn_nc", "spin_peek", "btn_unnamed")
    commitRequested = Signal()

    def __init__(self, peek_s: float = 0.30):
        super().__init__()
        self.name_edit = QLineEdit(); self.name_edit.setPlaceholderText("Acorde (Am, G7, Fmaj7, N.C.…) y Enter")
        self.name_edit.setMinimumWidth(120)
        self.name_model = QStringListModel(chordlib.COMMON)
        self.completer = QCompleter(self.name_model, self)
        self.completer.setCaseSensitivity(Qt.CaseInsensitive); self.completer.setFilterMode(Qt.MatchStartsWith)
        self.completer.setCompletionMode(QCompleter.PopupCompletion)
        self.name_edit.setCompleter(self.completer)
        self.name_edit.returnPressed.connect(self.commitRequested)
        self.completer.activated.connect(lambda _t: self.commitRequested.emit())
        self.btn_nc = QPushButton("N.C."); self.btn_nc.setToolTip("Sin acorde")
        self.btn_nc.clicked.connect(lambda: (self.name_edit.setText(chordlib.NC), self.commitRequested.emit()))
        self.spin_peek = QDoubleSpinBox(); self.spin_peek.setRange(0.0, 1.5); self.spin_peek.setSingleStep(0.05)
        self.spin_peek.setDecimals(2); self.spin_peek.setSuffix(" s"); self.spin_peek.setValue(peek_s)
        self.spin_peek.setToolTip("Al elegir un tramo para nombrarlo, el vídeo se detiene esta fracción de segundo DESPUÉS de "
                                  "su inicio, cuando la mano ya ha llegado al acorde (en el instante exacto del cambio "
                                  "suele verse todavía el acorde anterior). El bucle sigue abarcando todo el tramo.")
        self.btn_unnamed = QPushButton("Siguiente sin asignar (⌘U)")
        nb = QVBoxLayout(self); nb.setContentsMargins(0, 0, 0, 0); nb.setSpacing(8)
        nb.addLayout(hbox(self.name_edit, self.btn_nc, stretch=0))
        nb.addLayout(hbox(QLabel("Ver el tramo desde +"), self.spin_peek)); nb.addWidget(self.btn_unnamed)


class SegmentsPanel(Panel):
    """Lista de tramos de acorde con su cabecera, resumen y botones de insertar / borrar."""
    EXPOSED = ("segs_label", "seg_now", "segs_list", "chk_cascade", "btn_insert", "btn_delete", "btn_del_prior")

    def __init__(self):
        super().__init__()
        self.segs_label = QLabel("Tramos de acorde (clic para ir)"); self.segs_label.setWordWrap(True)
        self.segs_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.segs_label.setObjectName("listsummary")
        self.seg_now = QLabel("")
        self.seg_now.setStyleSheet("font-weight:bold;"); self.seg_now.setWordWrap(True)
        self.seg_now.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.segs_list = SegTable(["", "Nº", "Acorde", "C/P", "Tiempo", "Mover"], stretch=2, tooltips={
            3: "C/P: compás y pulso de la cuadrícula donde empieza el tramo (6.2 = compás 6, pulso 2)",
            4: "Instante del vídeo en el que empieza el tramo",
            5: "Mueve el cambio de acorde al pulso anterior (‹) o siguiente (›)"}, right=(1, 3, 4), resizable=True)
        self.segs_list.setFont(QFont("Menlo", 11)); self.segs_list.setMinimumHeight(180)
        self.segs_list.setStyleSheet("QTreeWidget{border-bottom-left-radius:0;border-bottom-right-radius:0;}")
        self.chk_cascade = QCheckBox("Arrastrar los siguientes")
        self.chk_cascade.setToolTip("Al mover un cambio con ‹ ›, mueve igual todos los posteriores: conservan su posición relativa. "
                                    "No se recuerda al cerrar la aplicación.")
        self.btn_insert = tool_button("plus", "Insertar un cambio de acorde en la posición actual del vídeo (ajustado a la "
                                              "cuadrícula si esa opción está activa). Divide el tramo en el que estás", "segbtn")
        self.btn_delete = tool_button("trash", "Borrar el cambio de acorde elegido (⌫): su tramo se une al anterior. "
                                               "Se puede deshacer con ⌘Z", "segbtn")
        self.btn_del_prior = QPushButton("Borrar los cambios anteriores al inicio")
        self.btn_del_prior.setVisible(False)
        self.btn_del_prior.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        sc = QVBoxLayout(self); sc.setContentsMargins(0, 0, 0, 0); sc.setSpacing(6)
        head = QHBoxLayout(); head.setSpacing(6)
        t = QLabel("TRAMOS DE ACORDE"); t.setObjectName("sectionTitle")
        head.addWidget(t, 1); head.addWidget(self.btn_insert); head.addWidget(self.btn_delete)
        foot = QFrame(); foot.setObjectName("listfoot")                     # resumen pegado bajo la lista
        fl = QHBoxLayout(foot); fl.setContentsMargins(10, 4, 10, 4); fl.addWidget(self.segs_label, 1)
        sc.addLayout(head)
        sc.addWidget(self.seg_now); sc.addWidget(self.btn_del_prior); sc.addWidget(self.chk_cascade); sc.addWidget(self.segs_list, 1)
        sc.addSpacing(-6); sc.addWidget(foot)
        self.where_of = lambda sg: "–"       # «compás.pulso» de un tramo (la ventana lo configura)
        self.fmt = lambda t: f"{t:.2f}"      # formato del instante
        self.current = -2                    # índice del tramo que suena ahora (-1 sin acorde aún, -3 antes del inicio)

    nudgeRequested = Signal(int, int)        # (índice del cambio entre todos, -1 | +1)

    def cells(self, sg, where=None) -> list:
        """Celdas de una fila: ▶ (suena ahora) · nº · acorde · compás.pulso · tiempo."""
        where = self.where_of(sg) if where is None else where
        return ["▶" if sg.index == self.current else " ", str(sg.n), sg.name or "(sin asignar)", where, self.fmt(sg.start)]

    def fill(self, segs, k0: int, selected: int, can_nudge) -> None:
        """Rellena la lista con los tramos; `can_nudge(sg)` dice si su fila lleva los botones ‹ ›."""
        t = self.segs_list
        t.blockSignals(True)
        t.clear()
        for sg in segs:
            it = RowItem(self.cells(sg), right=(1, 3, 4))
            if not sg.name:
                it.setForeground(Qt.gray)
            t.addItem(it)
        t.fit_once({5: 56})
        self._add_nudge_buttons(segs, can_nudge)
        row = selected - k0
        if 0 <= row < len(segs):
            t.setCurrentRow(row)
        t.blockSignals(False)

    def _add_nudge_buttons(self, segs, can_nudge) -> None:
        """Botones ‹ › de la columna «Mover»: mueven el cambio de acorde de esa fila al pulso anterior o siguiente."""
        t = self.segs_list
        for r, sg in enumerate(segs):
            it = t.item(r)
            if it is None:
                continue
            if not can_nudge(sg):
                t.setItemWidget(it, 5, None)
                continue
            box = QWidget(); h = QHBoxLayout(box); h.setContentsMargins(2, 0, 2, 0); h.setSpacing(2); h.setAlignment(Qt.AlignVCenter)
            for text, d, tip in (("‹", -1, "Mover este cambio al pulso anterior"), ("›", 1, "Mover este cambio al pulso siguiente")):
                b = QToolButton(); b.setText(text); b.setProperty("nudge", "true")
                b.setToolTip(tip + " (con «Arrastrar los siguientes», también los posteriores)")
                b.setFixedSize(20, 16); b.setCursor(Qt.PointingHandCursor); b.setFocusPolicy(Qt.NoFocus)
                b.clicked.connect(lambda _=False, i=sg.index, d=d: QTimer.singleShot(0, lambda: self.nudgeRequested.emit(i, d)))
                h.addWidget(b)
            t.setItemWidget(it, 5, box)

    def mark_current(self, old: int, new: int, segs_by_index: dict, k0: int, text: str) -> None:
        """Mueve el ▶ del tramo que sonaba al que suena ahora y escribe «Ahora suena…» arriba."""
        self.current = new
        for j in (old, new):
            if j in segs_by_index and 0 <= j - k0 < self.segs_list.count():
                self.segs_list.item(j - k0).setCells(self.cells(segs_by_index[j]))
        self.seg_now.setText(text)

    def set_summary(self, total: int, unnamed: int, prior: int) -> None:
        self.segs_label.setText(f"Tramos: {total}  ·  sin asignar: {unnamed}" + (f"  ·  {prior} antes del inicio" if prior else ""))
        self.segs_label.setToolTip("Tramos que tienes, los que aún no tienen acorde asignado y los cambios marcados antes del inicio "
                                   "de la canción (se ven atenuados y no cuentan como tramos).")

    def set_prior_button(self, prior: int, visible: bool) -> None:
        self.btn_del_prior.setVisible(prior > 0 and visible)
        self.btn_del_prior.setText(f"Borrar los {prior} cambios anteriores al inicio" if prior != 1 else "Borrar el cambio anterior al inicio")
        self.btn_del_prior.setToolTip("Borra los cambios de acorde marcados antes del inicio de la canción (los que se ven atenuados)")


class NowPanel(Panel):
    """Sección «Ahora»: acorde actual, el siguiente y el compás."""
    EXPOSED = ("now_chord", "now_next", "now_bar")

    def __init__(self):
        super().__init__()
        self.now_chord = QLabel("—"); self.now_chord.setObjectName("nowchord")
        self.now_next = QLabel(""); self.now_next.setObjectName("hint")
        self.now_bar = QLabel(""); self.now_bar.setObjectName("hint")
        now = QVBoxLayout(self); now.setContentsMargins(0, 0, 0, 0); now.setSpacing(2)
        now.addWidget(self.now_chord); now.addWidget(self.now_next); now.addWidget(self.now_bar)


class TransportStrip(QFrame):
    """Franja bajo el vídeo: reproducir y saltos, tiempo, posición | repetición y clic | volumen | línea de tiempo."""
    skipRequested = Signal(float)
    startRequested = Signal()
    jumpChanged = Signal(float, float)                      # (retroceder, avanzar)
    JUMPS = (0.25, 0.5, 1.0, 2.0, 5.0, 10.0)               # tamaños de salto que se pueden elegir (s)
    speedPillClicked = Signal()
    EXPOSED = ("btn_play", "btn_home", "btn_back", "btn_fwd", "lbl_time", "speed_pill", "pos_slider", "btn_repeat", "repeat_dots",
               "vol", "chk_mute", "btn_timeline", "lbl_vol")

    def __init__(self, volume: int = 100, muted: bool = False, jump_back: float = 1.0, jump_fwd: float = 1.0):
        super().__init__()
        self.setObjectName("strip")
        self.jump_back = jump_back if jump_back in self.JUMPS else 1.0
        self.jump_fwd = jump_fwd if jump_fwd in self.JUMPS else 1.0
        self.btn_play = QPushButton(); self.btn_play.setObjectName("round"); self.btn_play.setFixedSize(36, 36)
        self.btn_play.setIconSize(QSize(18, 18)); self.btn_play.setCursor(Qt.PointingHandCursor); self.btn_play.setFocusPolicy(Qt.NoFocus)
        self.btn_play.setIcon(icons.icon("play", "#ffffff"))
        self.pos_slider = QSlider(Qt.Horizontal)
        self.lbl_time = QLabel("0:00.0 / 0:00.0"); self.lbl_time.setObjectName("mono")
        self.vol = QSlider(Qt.Horizontal); self.vol.setRange(0, 100); self.vol.setFixedWidth(110)
        self.vol.setToolTip("Volumen de la reproducción"); self.vol.setValue(volume)
        self.chk_mute = icon_button("mute", "Silenciar", True); self.chk_mute.setChecked(muted)
        self.lbl_vol = QLabel("")
        # modo de repetición: sin repetir · repetir todo el vídeo · bucle de tramo (este último lo fija el tramo elegido)
        self.btn_repeat = icon_button("repeat_off", "Sin repetir"); self.btn_repeat.setAccessibleName("Modo de repetición")
        self.repeat_dots = QLabel(); self.repeat_dots.setTextFormat(Qt.RichText)
        self.btn_timeline = icon_button("panel_bottom", "Mostrar u ocultar la línea de tiempo (⌥⌘T)", True)
        self.speed_pill = QToolButton(); self.speed_pill.setObjectName("speedpill"); self.speed_pill.setCursor(Qt.PointingHandCursor)
        self.speed_pill.setFocusPolicy(Qt.NoFocus); self.speed_pill.clicked.connect(self.speedPillClicked)
        lr = QHBoxLayout(self); lr.setContentsMargins(12, 6, 12, 6); lr.setSpacing(10)
        self.btn_home = icon_button("to_start", "Ir al principio del vídeo (o del bucle)")
        self.btn_back = self._jump_button("rewind", -1); self.btn_fwd = self._jump_button("forward", 1)
        self._refresh_jump()
        lr.addWidget(self.btn_home); lr.addWidget(self.btn_back); lr.addWidget(self.btn_play); lr.addWidget(self.btn_fwd)
        self.btn_home.clicked.connect(lambda: self.startRequested.emit())
        lr.addWidget(self.lbl_time); lr.addWidget(self.speed_pill); lr.addWidget(self.pos_slider, 1)
        sep = QFrame(); sep.setObjectName("vsep"); sep.setFixedHeight(22)
        lr.addWidget(self.btn_repeat); lr.addWidget(self.repeat_dots)
        lr.addWidget(sep)
        vi = QLabel(); vi.setPixmap(icons.icon("volume").pixmap(18, 18))
        lr.addWidget(vi); lr.addWidget(self.vol); lr.addWidget(self.chk_mute); lr.addWidget(self.btn_timeline)

    def _jump_button(self, icon: str, sign: int) -> QToolButton:
        """Retroceder / avanzar: el icono salta; la flechita abre los tamaños de salto (cada botón tiene el suyo)."""
        b = QToolButton(); b.setObjectName("skip"); b.setIcon(icons.icon(icon, "#d7d9de", 18)); b.setIconSize(QSize(18, 18))
        b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon); b.setCursor(Qt.PointingHandCursor); b.setFocusPolicy(Qt.NoFocus)
        b.setPopupMode(QToolButton.MenuButtonPopup)
        menu = QMenu(b)
        for secs in self.JUMPS:
            act = menu.addAction(f"{self._lab(secs)} s"); act.setCheckable(True)
            act.triggered.connect(lambda _c=False, v=secs, sg=sign: self.set_jump(sg, v))
        b.setMenu(menu)
        b.clicked.connect(lambda _=False, sg=sign: self.skipRequested.emit(sg * (self.jump_fwd if sg > 0 else self.jump_back)))
        return b

    @staticmethod
    def _lab(secs: float) -> str:
        return f"{secs:g}".replace(".", ",")

    def set_jump(self, sign: int, secs: float) -> None:
        """Cambia el salto de uno de los dos botones (sign < 0: retroceder, > 0: avanzar)."""
        if secs not in self.JUMPS:
            return
        old = (self.jump_back, self.jump_fwd)
        if sign < 0:
            self.jump_back = secs
        else:
            self.jump_fwd = secs
        self._refresh_jump()
        if (self.jump_back, self.jump_fwd) != old:
            self.jumpChanged.emit(self.jump_back, self.jump_fwd)

    def _refresh_jump(self) -> None:
        for b, verb, secs in ((self.btn_back, "Retroceder", self.jump_back), (self.btn_fwd, "Avanzar", self.jump_fwd)):
            lab = self._lab(secs)
            b.setText(f"{lab} s"); b.setToolTip(f"{verb} {lab} s")
            for act in b.menu().actions():
                act.setChecked(act.text() == f"{lab} s")

    def exposed(self) -> dict:
        return {n: getattr(self, n) for n in self.EXPOSED}


class TopBar(QFrame):
    """Barra superior: abrir, deshacer/rehacer, modos de trabajo, superposición, exportar y mostrar el panel."""
    modeSelected = Signal(str)
    EXPOSED = ("btn_open", "btn_undo_icon", "btn_redo_icon", "mode_group", "mode_buttons", "chk_overlay", "chk_chords_hud",
               "chk_next", "chk_metro", "btn_lyrics", "btn_settings", "btn_export", "btn_panel")

    def __init__(self, modes, overlay_cfg):
        super().__init__()
        self.setObjectName("topbar"); self.setFixedHeight(50)
        self.btn_open = icon_button("open", "Abrir… (⌘O)")
        self.btn_undo_icon = icon_button("undo", "Deshacer (⌘Z)")
        self.btn_redo_icon = icon_button("redo", "Rehacer (⇧⌘Z)")
        self.chk_overlay = icon_button("metro", "Metrónomo visual sobre el vídeo", True); self.chk_overlay.setChecked(overlay_cfg.enabled)
        self.chk_chords_hud = icon_button("note", "Acordes sobre el vídeo", True); self.chk_chords_hud.setChecked(overlay_cfg.chord_enabled)
        self.chk_next = icon_button("next", "Avisar del acorde siguiente y los pulsos que faltan (solo si el siguiente tramo tiene nombre)", True)
        self.chk_next.setChecked(overlay_cfg.chord_next)
        self.chk_metro = icon_button("click", "Clic: metrónomo sonoro al reproducir", True)
        self.btn_settings = icon_button("gear", "Ajustes: superposición y clic")
        self.btn_lyrics = icon_button("lyrics", "Ventana de la letra: tenerla delante desde cualquier modo")
        self.btn_lyrics.setEnabled(False)                      # se enciende al abrir un vídeo (lyrics.py)
        self.btn_export = icon_button("export", "Exporta un vídeo con el metrónomo y los acordes dibujados, para practicar en el móvil o el iPad (⌘E)")
        self.btn_panel = icon_button("panel", "Mostrar u ocultar el panel de opciones (⌥⌘P)", True)
        from PySide6.QtWidgets import QButtonGroup
        top = QHBoxLayout(self); top.setContentsMargins(10, 0, 12, 0); top.setSpacing(4)
        top.addWidget(self.btn_open); top.addWidget(self.btn_export)                       # el vídeo: abrir y exportar
        top.addSpacing(6); top.addWidget(self._vsep()); top.addSpacing(6)
        top.addWidget(self.btn_undo_icon); top.addWidget(self.btn_redo_icon)
        top.addStretch(1)
        self.mode_group = QButtonGroup(self); self.mode_group.setExclusive(True)
        self.mode_buttons = {}
        for i, (key, label) in enumerate(modes):
            b = QPushButton(label); b.setObjectName("tab"); b.setCheckable(True); b.setProperty("workmode", key)
            b.setToolTip(f"Modo «{label}» (⌘{i + 1})"); b.setCursor(Qt.PointingHandCursor); b.setFocusPolicy(Qt.NoFocus)
            self.mode_group.addButton(b); top.addWidget(b); self.mode_buttons[key] = b
        self.mode_group.buttonClicked.connect(lambda b: self.modeSelected.emit(b.property("workmode")))
        top.addStretch(1)
        top.addWidget(self.chk_overlay); top.addWidget(self.chk_chords_hud); top.addWidget(self.chk_next)
        for w in (self.chk_metro, self.btn_lyrics, self.btn_settings):               # sobre el vídeo | lo que se oye | ventanas | ajustes
            top.addSpacing(8); top.addWidget(self._vsep()); top.addSpacing(8); top.addWidget(w)
        sep = QFrame(); sep.setObjectName("vsep"); sep.setFixedHeight(22)
        top.addSpacing(6); top.addWidget(sep); top.addSpacing(6)
        top.addWidget(self.btn_panel)

    @staticmethod
    def _vsep() -> QFrame:
        f = QFrame(); f.setObjectName("vsep"); f.setFixedHeight(22)
        return f

    def exposed(self) -> dict:
        return {n: getattr(self, n) for n in self.EXPOSED}
