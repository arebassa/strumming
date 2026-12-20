"""El modo «Pulso» dentro de la ventana principal: conecta sus paneles, la sesión de audio, las teclas y los bloqueos.

La ventana lo crea después de sus paneles y lo llama desde `set_workmode` (entrar y salir), la barra espaciadora y el cierre. Las
reglas viven en el dominio (`metronome`) y en la sesión (`application/pulse_session`); aquí solo se conectan con la pantalla."""
from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, QTimer
from PySide6.QtWidgets import QFileDialog, QMessageBox

from ... import bootstrap
from ...application.errors import AudioError, TakeSaveError
from ...application.pulse_session import SILENCE_HINT_S, PulseSession
from ...application.takes import build_take, save_take
from ...domain.click import ClickSettings
from ...domain.metronome import FAST_SLOT_S, Meter, MetronomeLine, Plan, Segment, clamp_bpm
from ...domain.pulse import KINDS, Objective, gap_table, live_stats, summarize
from ...domain.take import Span as _Span, Take, discard_reason, fmt_clock, summary_text
from .click_dialog import ClickDialog, sub_name
from .pulse_review import PulseReview

TICK_MS = 33                       # la ventana lee el estado ~30 veces por segundo
SKIP_MARGIN_S = 0.3                # «Saltar escalón» y «Reiniciar» actúan en el primer compás que empieza al menos tanto después de lo ya entregado a la tarjeta
LOCK_TIP = "Hay una toma en marcha en el modo Pulso: párala antes con la barra espaciadora."
PENDING_TIP = "La toma anterior no se ha guardado: guárdala en otra carpeta o descártala (sección «Tomas»)."
TAKE_RUNNING = "Toma en curso · se guardará sola al parar, en la carpeta de tomas."
TAKE_RUNNING_ASK = "Toma en curso · al parar se te preguntará dónde guardar las tomas."
TAKE_HINT = "La línea de la toma irá creciendo aquí mientras tocas: cada rasgueo, su tendencia y el escalón del plan."


def default_folder() -> str:
    """La carpeta de tomas que se propone la primera vez."""
    return str(Path.home() / "Documents" / "Strumming" / "Tomas")


def ask_folder(parent, default: str, choose) -> Optional[str]:
    """El diálogo de la primera vez: usar la carpeta propuesta, elegir otra (con `choose(carpeta_de_partida)`) o dejarlo para luego (None)."""
    box = QMessageBox(parent)
    box.setWindowTitle("Strumming"); box.setIcon(QMessageBox.Question)
    box.setText("¿Dónde guardo tus tomas?")
    box.setInformativeText(f"Cada toma se guarda con su audio y su análisis. Te propongo esta carpeta (se crea si no existe):\n{default}")
    use = box.addButton("Usar esa carpeta", QMessageBox.AcceptRole)
    other = box.addButton("Elegir otra…", QMessageBox.ActionRole)
    box.addButton("Ahora no", QMessageBox.RejectRole)
    box.exec()
    if box.clickedButton() is use:
        return default
    if box.clickedButton() is other:
        return choose(str(Path.home() / "Documents"))
    return None

NO_CARDS = "No hay ninguna tarjeta de audio con entrada y salida conectada. Conecta la tuya y pulsa «Buscar tarjetas»."
PICK_CARD = "Elige la tarjeta de audio a la que has conectado la guitarra (sección «Tarjeta de audio»)."
TOO_FAST = "A este tempo los huecos duran menos de 60 ms: no se pueden distinguir los ataques, y la medida no es fiable."
NO_SIGNAL = ("No llega ninguna señal por la entrada {n}. Comprueba la guitarra y el cable y, si macOS te pidió permiso para usar el micrófono "
             "y lo negaste, concédelo en Ajustes del Sistema → Privacidad y seguridad → Micrófono.")
# las acciones de teclado que mueven el vídeo: en este modo no actúan (no se mueve nada sin querer mientras se toca)
VIDEO_KEYS = ("La canción empieza aquí", "Inicio automático de la canción", "Invertir direcciones ↑↓", "Ir al principio", "Rasgueo anterior",
              "Rasgueo siguiente", "Quitar el bucle", "Sección anterior", "Sección siguiente", "Acercar la línea de tiempo",
              "Alejar la línea de tiempo", "Ver todo el vídeo en la línea de tiempo", "Ajustar la línea de tiempo al bucle",
              "Elegir la zona del zoom", "Acercar el vídeo", "Alejar el vídeo", "Ver el vídeo entero")


class PulseController(QObject):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.metro, self.screen, self.transport = win.pulse_metronome, win.pulse_screen, win.pulse_transport
        self.plan_panel, self.card_panel, self.objective_panel = win.pulse_plan, win.pulse_card, win.pulse_objective
        self.takes_panel = win.pulse_takes
        self._shown = -1                                # cuántos rasgueos reflejan la franja y los huecos ahora
        self._line_shown = (-1, -1)                     # (rasgueos, medio segundo) que refleja la línea de la toma ahora
        self.last_take: Optional[Take] = None           # la última toma que acabó (esté guardada o no)
        self._unsaved: Optional[tuple] = None           # (toma, audio) de una toma que no se pudo guardar y espera otra carpeta
        self._take_note = ""                            # algo que contar de cómo acabó la toma en marcha (la tarjeta se fue…)
        self._closing = False                           # se está cerrando la ventana: la toma en marcha se guarda sin preguntar nada
        self.entered = False                            # el modo Pulso está elegido
        self.cards: dict = {}                           # las tarjetas con entrada y salida que hay ahora, por nombre
        self.problem = ""                               # por qué no se puede empezar ("" = se puede)
        self._hint_on = False                           # el aviso de «no llega señal» está puesto
        self.ramp = False                               # lo que suena sigue el plan de subida (y no un tempo fijo)
        self._run_plan = Plan()                         # el plan con el que empezó lo que suena
        self._fixed_bpm = 80.0                          # el tempo fijo de antes de empezar (el campo de BPM enseña el escalón mientras corre el plan)
        self._pending_c: Optional[int] = None           # compás en el que ya hay un salto de escalón pedido…
        self._pending = 0                               # …y cuántos saltos seguidos

        self.session: Optional[PulseSession] = None
        self._saved_keys: dict = {}                     # estado de las acciones de teclado del vídeo al entrar
        self._dlg: Optional[ClickDialog] = None
        self._click = self._load_click()
        self.timer = QTimer(self)
        self.timer.setInterval(TICK_MS)
        self.timer.timeout.connect(self._tick)
        self.review = PulseReview(self)                 # revisar las tomas de la carpeta: abrirlas, verlas, oírlas
        m = self.metro
        m.bpmChanged.connect(self._bpm_edited); m.meterChanged.connect(self._meter_edited); m.countInToggled.connect(self._count_in_toggled)
        m.soundsRequested.connect(self.open_sounds)
        pp = self.plan_panel
        pp.planChanged.connect(self._plan_edited); pp.startRamp.connect(self._ramp_clicked); pp.skipStep.connect(self.skip)
        pp.restartRamp.connect(self.restart)
        self.objective_panel.objectiveChanged.connect(self._objective_edited)
        tp = self.takes_panel
        tp.changeFolderRequested.connect(self._change_folder); tp.saveElsewhereRequested.connect(self._save_elsewhere)
        tp.discardRequested.connect(self._discard_unsaved)
        self.screen.set_view(str(win.settings.value("pulso/view", "franja")))
        self.screen.viewChanged.connect(self._view_changed)
        cp = self.card_panel
        cp.cardChosen.connect(self._card_picked); cp.channelChosen.connect(self._channel_picked)
        cp.correctionChanged.connect(self._correction_edited); cp.refreshRequested.connect(self.refresh_cards)
        self.transport.toggleRequested.connect(self.toggle)
        self._show_idle()
        self._show_last_take()

    # ------------------------------------------------------------------ lo que la ventana y las pruebas consultan
    @property
    def running(self) -> bool:
        return bool(self.session and self.session.running)

    @property
    def meter(self) -> Meter:
        return Meter(self.metro.spin_beats.value(), self.metro.spin_subs.value())

    @property
    def bpm(self) -> float:
        return clamp_bpm(self.metro.spin_bpm.value())

    @property
    def count_in(self) -> bool:
        return self.metro.chk_count_in.isChecked()

    @property
    def plan(self) -> Plan:
        return self.plan_panel.plan()

    @property
    def objective(self) -> Objective:
        return self.objective_panel.objective()

    def click_settings(self) -> ClickSettings:
        """Los sonidos del clic de este modo (propios: no son los de ninguna canción), ajustados al compás de ahora."""
        return self._click.fitted(self.meter.beats, self.meter.subs)

    def _audio(self):
        return bootstrap.services().duplex

    def _takes(self):
        return bootstrap.services().takes

    def _now(self) -> datetime:
        return datetime.now()

    def _say(self, text: str) -> None:
        self.win.status.setText(text)

    # ------------------------------------------------------------------ entrar y salir
    def enter(self) -> None:
        if self.entered:
            self.review.sync()                          # elegir otra vez el modo no deshace lo que enseña la revisión
            return
        self.review.refresh()                           # lo que se haya movido o borrado desde el Finder se nota al volver
        w = self.win
        self.entered = True
        w.player.pause()                                # el vídeo, si sonaba, calla; no se mueve (posición, bucle y velocidad quedan igual)
        for x in (w.vv, w.transport, w.grip, w.timeline, w.zoom_row):
            x.hide()
        w.pulse_screen.show(); w.pulse_transport.show()
        self._split_sizes(screen=True)
        for x in (w.btn_timeline, w.act_timeline):
            x.setEnabled(False)                         # la línea de tiempo del vídeo no pinta nada aquí
        acts = self._video_actions()
        self._saved_keys = {a: a.isEnabled() for a in acts}
        for a in acts:
            a.setEnabled(False)
        if w.video is None and w.status.text() == "Abre un vídeo para empezar.":
            self._say("Modo Pulso: no necesita vídeo.")                 # el aviso de arranque no vale aquí
        self.refresh_cards()                            # abre la tarjeta elegida (el medidor de nivel ya sigue la guitarra)
        self.timer.start()

    def leave(self) -> None:
        if not self.entered:
            return
        w = self.win
        self.stop()
        self.review.close(leaving=True)                 # al volver al modo se vuelve a tocar, no a la toma que se miraba
        self.timer.stop()
        self.close_session()
        self.entered = False
        w.pulse_screen.hide(); w.pulse_transport.hide()
        w.vv.show(); w.transport.show()
        self._split_sizes(screen=False)
        on = w.btn_timeline.isChecked()
        for x in (w.timeline, *w._tl_extras):
            x.setVisible(on)
        for x in (w.btn_timeline, w.act_timeline):
            x.setEnabled(True)
        driven = {a for acts in w.mode_only.values() for a in acts}          # las de cada modo las pone `set_workmode`
        for a, was in self._saved_keys.items():
            if a not in driven:
                a.setEnabled(was)
        self._saved_keys = {}
        w._update_recorte_bar()

    def _split_sizes(self, screen: bool) -> None:
        """El divisor no reparte solo el sitio de lo que se enseña de nuevo: se lo damos a la pantalla del modo o al vídeo, y el panel conserva el suyo."""
        sp, ins = self.win.split, self.win.inspector.width()
        room = max(1, sp.width() - ins)
        sp.setSizes([0, room, ins] if screen else [room, 0, ins])

    def _video_actions(self) -> list:
        acts = self.win._acts
        names = [n for n in acts if n.startswith(("Retroceder ", "Avanzar "))] + [n for n in VIDEO_KEYS if n in acts]
        return [acts[n] for n in names]

    def shutdown(self) -> None:
        """Al cerrar la ventana: se para lo que suene (la toma se guarda, sin preguntar nada) y se suelta la tarjeta."""
        self._closing = True
        self.stop()
        self.review.shutdown()
        self.timer.stop()
        self.close_session()

    # ------------------------------------------------------------------ empezar y parar
    def toggle(self) -> None:
        """La barra espaciadora: tocando, empieza y para la toma; revisando una, oye y pausa."""
        if self.review.active:
            self.review.toggle_play()
            return
        self.stop() if self.running else self.start()

    def apply_volume(self, linear: float) -> None:
        self.review.apply_volume(linear)

    def close_session(self) -> None:
        if self.session is not None:
            self.session.close()
            self.session = None
        self.card_panel.level.reset()

    def start(self, ramp: bool = False) -> bool:
        """Empieza a sonar el metrónomo (cuenta atrás incluida), a tempo fijo o con el plan de subida. False si no se pudo."""
        if self.running:
            return True
        if self.problem or self.session is None or self._unsaved is not None:
            self._say(self.problem or (PENDING_TIP if self._unsaved is not None else PICK_CARD))     # el botón explica por qué no, y la barra de estado también
            return False
        session = self.session
        self._run_plan, self._fixed_bpm, self.ramp = self.plan, self.bpm, ramp
        self._pending_c, self._pending = None, 0
        self._shown, self._take_note, self.last_take = -1, "", None
        self._line_shown = (-1, -1)
        segments = self._run_plan.segments() if ramp else [Segment(self.bpm)]
        session.start(MetronomeLine(self.meter, segments, self.count_in), self.click_settings())
        self.metro.set_locked(True, "Mientras suena no se puede cambiar: para antes con la barra espaciadora")
        self.card_panel.set_locked(True)
        self.objective_panel.set_locked(True)
        self._refresh_live()                                            # lo de la toma anterior se limpia
        self._refresh_take(0.0, [], line=session.line)
        self.takes_panel.set_status("")
        self.screen.set_take_text(TAKE_RUNNING if self._folder() else TAKE_RUNNING_ASK)
        self.plan_panel.set_running(True, ramp)
        self.transport.set_running(True)
        self.review.set_busy(True)
        self.apply_lock()
        self.timer.start()
        self._tick()
        return True

    def stop(self) -> None:
        if not self.running:
            return
        ramp = self.ramp
        run = self.session.stop()
        self.ramp = False
        self.metro.set_locked(False)
        self.metro.set_bpm_silently(self._fixed_bpm)                    # el campo vuelve a su tempo fijo (mientras corría el plan enseñaba el escalón)
        self.card_panel.set_locked(False)
        self.objective_panel.set_locked(False)
        self.plan_panel.set_running(False, False)
        self.transport.set_running(False)
        self.review.set_busy(False)
        self.apply_lock()
        self._show_idle()
        self._finish_take(run, ramp)

    def _ramp_clicked(self) -> None:
        self.stop() if self.running else self.start(ramp=True)

    # ------------------------------------------------------------------ saltar escalón y reiniciar
    def _next_bar(self) -> Optional[int]:
        """El compás en el que actúan «Saltar escalón» y «Reiniciar»: el primero que empieza algo después de lo ya entregado (nunca durante la cuenta atrás)."""
        s = self.session
        if not (self.running and self.ramp and s.line is not None):
            return None
        c = s.line.bar_line_after(s.elapsed() + SKIP_MARGIN_S)
        return c if c > 0 else None

    def skip(self) -> None:
        """Pasa al escalón siguiente al que suena en el compás que viene; pulsarlo otra vez antes de que llegue salta uno más. En el último no hace nada."""
        c = self._next_bar()
        if c is None:
            return
        line = self.session.line
        last = len(self._run_plan.steps()) - 1
        playing = line.step_at(c - 1)                                    # el escalón que suena justo antes del cambio
        pending = self._pending + 1 if c == self._pending_c else 1
        target = min(playing + pending, last)
        if playing >= last:
            return
        self._pending_c, self._pending = c, pending
        self.session.set_line(line.with_future(c, self._run_plan.segments(from_step=target)))

    def restart(self) -> None:
        """Vuelve al primer escalón en el compás que viene."""
        c = self._next_bar()
        if c is None:
            return
        self._pending_c, self._pending = None, 0
        self.session.set_line(self.session.line.with_future(c, self._run_plan.segments()))

    # ------------------------------------------------------------------ bloqueos
    def apply_lock(self) -> None:
        """Pone al día lo que se puede usar: la regla de siempre (sin vídeo, recortes sin aplicar) y, encima, la de este modo."""
        self.win.cutter.apply_lock()                    # termina llamando a `apply_running_lock`

    def apply_running_lock(self) -> None:
        """Mientras suena, los demás modos, «Abrir…» y «Nuevo…» no se pueden usar (con su motivo en la ayuda)."""
        w, running = self.win, self.running
        if "Abrir…" not in w._acts:
            return                                      # la ventana aún se está montando
        for a in (w._acts["Abrir…"], w._acts["Nuevo…"]):
            a.setEnabled(not running)
        w.menu_recent.setEnabled(not running and bool(w._recent()))        # (sin archivos recientes, ese menú está apagado de todos modos)
        w.btn_open.setEnabled(not running)
        if not running:
            return
        for key, btn in w.mode_buttons.items():
            btn.setEnabled(key == "pulso")
        for key, act in w.mode_actions.items():
            act.setEnabled(key == "pulso")
        for key, btn in w.mode_buttons.items():         # (el motivo, después de activar y desactivar: cambiar la acción repone la ayuda de siempre)
            if key != "pulso":
                btn.setToolTip(LOCK_TIP)
        w.btn_open.setToolTip(LOCK_TIP)

    # ------------------------------------------------------------------ lo que se ve
    def _show_idle(self) -> None:
        if self.review.active:
            return                                      # la pantalla es la de la toma que se mira
        m = self.meter
        self.screen.dots.set_state(m.beats, m.subs, -1, False)
        self.screen.set_state(self.problem or self._fast_warning() or "Pulsa ● o la barra espaciadora para empezar.")
        self.metro.set_warning(self._fast_warning())
        self.transport.set_time(0.0)
        self.transport.set_status("")
        self._show_plan(-1)
        self.screen.set_objective(self.objective)

    def _fast_warning(self) -> str:
        """Con este tempo y estas subdivisiones, ¿los huecos duran menos de lo que se puede distinguir?"""
        return TOO_FAST if 60.0 / self.bpm / self.meter.subs < FAST_SLOT_S else ""

    def _names(self) -> list:
        m = self.meter
        return [sub_name(m.subs, i % m.subs, i // m.subs + 1) for i in range(m.per_bar)]

    def _refresh_live(self, hits=None, k: int = -1) -> None:
        """La franja de desvío y los huecos del compás con los rasgueos de ahora (`k`: el hueco que suena, o -1)."""
        if self.review.active:
            return
        if hits is None:
            s = self.session
            hits = s.hits if s is not None else []                      # la sesión guarda los de la última toma hasta que empiece otra
        obj, per = self.objective, self.meter.per_bar
        self._shown = len(hits)
        self.screen.set_live(live_stats(hits, obj) if hits else None, obj)
        cur = max(0, k) // per
        self.screen.set_gaps(gap_table(hits, per, cur), obj, self._names(), (k % per) if k >= 0 else -1)

    def _show_plan(self, index: int) -> None:
        """La escalera y lo que dura el plan (con el escalón de ahora resaltado, o ninguno)."""
        p = self.plan
        fast = 60.0 / max(p.start, p.end) / self.meter.subs < FAST_SLOT_S
        self.plan_panel.set_stairs(p.steps(), index, p.describe(self.meter.beats) + (" · ⚠ el más rápido tiene huecos de menos de 60 ms" if fast else ""))

    def _tick(self) -> None:
        s = self.session
        if s is None:
            return
        if not s.alive:
            self._card_lost()
            return
        self.card_panel.level.set_level(s.take_peak())
        self._silence_hint(s)
        if not s.running:
            return
        line, el = s.line, s.elapsed()
        heard = el - s.latency / 2                      # lo que se oye ahora: el audio recién entregado sonará un poco después
        m = line.meter
        if heard < 0:
            self.screen.dots.set_state(m.beats, m.subs, -1, False)
            return
        counting = heard < line.lead
        k = math.floor(line.slot_at(heard))
        self.screen.dots.set_state(m.beats, m.subs, line.in_bar(k), counting)
        bpm = line.bpm_at(k)
        hits = s.hits
        if len(hits) != self._shown or self.screen.view() == "huecos":
            self._refresh_live(hits, -1 if counting else k)
        now = max(0.0, heard - line.lead)
        if (len(hits), int(now * 2)) != self._line_shown:                          # la línea de la toma: cuando hay un rasgueo nuevo o cada medio segundo
            self._refresh_take(now, hits, line=line)
        self.transport.set_time(heard - line.lead)
        self.transport.set_bpm(bpm)
        bar = line.bar_in_segment(k)
        if self.ramp:
            plan, step = self._run_plan, line.step_at(k)
            steps = plan.steps()
            self.metro.set_bpm_silently(bpm)                            # el campo de BPM enseña el escalón de ahora
            self._show_plan(step)
            nxt = f"después {steps[step + 1]} BPM" if step + 1 < len(steps) else "último escalón"
            where = f"escalón {step + 1} de {len(steps)} · compás {bar}" + (f" de {plan.bars}" if step + 1 < len(steps) else "") + f" · {nxt}"
            text = "Cuenta atrás" if counting else where
        else:
            text = "Cuenta atrás" if counting else f"Compás {bar}"
        self.screen.set_state(TOO_FAST if s.too_fast else text)
        self.transport.set_status(text)

    # ------------------------------------------------------------------ la toma
    def _apply_start_state(self) -> None:
        """El botón de empezar y el del plan: activos si hay tarjeta y no queda una toma sin guardar (si no, con el motivo en su ayuda)."""
        reason = self.problem or (PENDING_TIP if self._unsaved is not None else "")
        self.transport.set_start_enabled(not reason, reason)
        self.plan_panel.set_start_enabled(not reason, reason)

    def _refresh_take(self, now: float, hits, line=None) -> None:
        """La línea de la toma con lo tocado hasta `now` s (mientras suena)."""
        if self.review.active:
            return
        obj = self.objective
        spans = [_Span(s["step"], s["bpm"], s["start"], s["end"], s["bars"]) for s in line.spans(now)] if line is not None else []
        self.screen.set_take(hits, obj, spans, now, True, summary_text(now, summarize(hits, obj)))
        self._line_shown = (len(hits), int(now * 2))

    def _show_last_take(self) -> None:
        """La línea de la última toma que acabó (medida con el objetivo de ahora) o, si no hay, su ayuda."""
        if self.review.active:
            return
        take, obj = self.last_take, self.objective
        if take is None:
            self.screen.set_take((), obj, (), 0.0, False, TAKE_HINT)
            return
        self.screen.set_take(take.hits, obj, take.spans, take.duration, False, summary_text(take.duration, summarize(take.hits, obj)))

    def _finish_take(self, run, ramp: bool) -> None:
        """Al parar: se arma la toma y se guarda sola; si dura menos de 10 s o no tiene ningún rasgueo se descarta y se dice."""
        if run is None or run.track is None:
            return
        take = build_take(self.session, run, self.objective, self._run_plan if ramp else None, self._now(), self._take_note)
        self._take_note = ""
        self.last_take = take
        self._show_last_take()
        writer = run.track.audio
        reason = discard_reason(take.duration, len(take.hits))
        if reason:
            self._takes().discard(writer)
            self._take_result(reason + (" " + take.note if take.note else ""))
            return
        self._save(take, writer)

    def _save(self, take: Take, writer, folder: str = "") -> bool:
        """Guarda la toma en la carpeta de tomas (la primera vez se pregunta cuál). Si no se puede, la toma espera y se ofrece otra carpeta."""
        folder = folder or self._folder()
        if not folder:
            if self._closing:
                folder = default_folder()                                          # cerrando la ventana no se pregunta: esta vez va a la carpeta propuesta
            else:
                folder = self._ask_folder() or ""
                if folder:
                    self._set_folder(folder)
        if not folder:
            return self._hold(take, writer, "La toma no se ha guardado todavía: elige en qué carpeta guardar las tomas.")
        try:
            saved = save_take(self._takes(), folder, take, writer)
        except TakeSaveError as e:
            return self._hold(take, writer, f"{e} La toma sigue sin guardar: elige otra carpeta.")
        self._unsaved = None
        self.takes_panel.set_pending(False)
        self._apply_start_state()
        self.review.refresh()
        self._take_result(f"Toma guardada: {saved.name} ({fmt_clock(take.duration)})." + (f" {take.note}" if take.note else ""))
        return True

    def _hold(self, take: Take, writer, text: str) -> bool:
        """La toma no se ha podido guardar: se conserva (con su audio) y se ofrece guardarla en otra carpeta o descartarla."""
        self._unsaved = (take, writer)
        self.takes_panel.set_pending(True)
        self._apply_start_state()
        self._take_result(text)
        return False

    def _take_result(self, text: str) -> None:
        """Cómo acabó la toma: en el panel «Tomas», en el pie de la pantalla y en la barra de estado."""
        self.takes_panel.set_status(text)
        self.screen.set_take_text(text)
        self._say(text)

    def _folder(self) -> str:
        return str(self.win.settings.value("pulso/takes_folder", "") or "")

    def _set_folder(self, folder: str) -> None:
        self.win.settings.setValue("pulso/takes_folder", folder)
        self.takes_panel.set_folder(folder)
        self.review.refresh()

    def _ask_folder(self) -> Optional[str]:
        """La primera vez: dónde guardar las tomas (se propone Documentos/Strumming/Tomas). None si se deja para luego."""
        return ask_folder(self.win, default_folder(), self._choose_folder)

    def _choose_folder(self, start: str) -> Optional[str]:
        d = QFileDialog.getExistingDirectory(self.win, "Carpeta de tomas", start)
        return d or None

    def _change_folder(self) -> None:
        """«Cambiar la carpeta…»: las tomas nuevas van a la nueva (las viejas no se mueven); si había una sin guardar, se guarda ahí."""
        folder = self._choose_folder(self._folder() or str(Path.home() / "Documents"))
        if not folder:
            return
        self._set_folder(folder)
        if self._unsaved is not None:
            self._save(*self._unsaved, folder=folder)

    def _save_elsewhere(self) -> None:
        if self._unsaved is None:
            return
        folder = self._choose_folder(self._folder() or str(Path.home() / "Documents"))
        if folder:
            self._set_folder(folder)
            self._save(*self._unsaved, folder=folder)

    def _discard_unsaved(self) -> None:
        if self._unsaved is None:
            return
        _take, writer = self._unsaved
        self._takes().discard(writer)
        self._unsaved = None
        self.takes_panel.set_pending(False)
        self._apply_start_state()
        self._take_result("La toma sin guardar se ha descartado.")

    # ------------------------------------------------------------------ la tarjeta de audio
    def refresh_cards(self, lost: str = "") -> None:
        """Mira qué tarjetas hay, pone la que se usó la última vez (o dice que ya no está) y abre la corriente en ella.
        `lost` es la tarjeta que acaba de desaparecer."""
        if self.running:
            return
        self.close_session()
        self.cards = {c.name: c for c in self._audio().cards()}
        names = list(self.cards)
        saved = str(self.win.settings.value("pulso/card", "") or "")
        chosen, note = "", ""
        if lost:
            note = f"La tarjeta «{lost}» se ha desconectado. Conéctala y pulsa «Buscar tarjetas»."
        elif saved in self.cards:
            chosen = saved
        elif saved:
            note = f"La tarjeta «{saved}» ya no está conectada. Elige otra o conéctala y pulsa «Buscar tarjetas»."
        elif len(names) == 1:
            chosen = names[0]                           # con una sola tarjeta no hay nada que elegir
        self.card_panel.set_cards(names, chosen)
        self._open_card(note)

    def _card_picked(self, name: str) -> None:
        self.win.settings.setValue("pulso/card", name)
        self._open_card()

    def _channel_picked(self, channel: int) -> None:
        self.win.settings.setValue("pulso/channel", int(channel))
        self._open_card()

    def _open_card(self, note: str = "") -> None:
        """Abre la corriente en la tarjeta y la entrada que enseña el panel (o deja dicho por qué no se puede)."""
        cp = self.card_panel
        self.close_session()
        self._hint_on = False
        name = cp.cmb_card.currentData() or ""
        card = self.cards.get(name)
        cp.set_channels(card.inputs if card else 0, int(self.win.settings.value("pulso/channel", 0, type=int)))
        problem = "" if (card is not None) else (PICK_CARD if self.cards else NO_CARDS)
        if card is not None:
            try:
                s = PulseSession(self._audio(), store=self._takes())
                s.correction = cp.spin_correction.value() / 1000.0
                s.open(name, int(cp.cmb_channel.currentData() or 0))
                self.session = s
            except AudioError as e:
                problem = str(e)
        self.problem = problem
        cp.set_note(note or problem)
        self._show_latency()
        self._apply_start_state()
        self._show_idle()

    def _show_latency(self) -> None:
        s = self.session
        self.card_panel.set_latency(s.latency * 1000.0 if s else None, self.card_panel.spin_correction.value())

    def _correction_edited(self, ms: float) -> None:
        self.win.settings.setValue("pulso/correction", float(ms))
        if self.session is not None:
            self.session.correction = ms / 1000.0
        self._show_latency()

    def _silence_hint(self, s: PulseSession) -> None:
        """Si la entrada lleva segundos en silencio digital (todo ceros) lo más probable es que falte el permiso del micrófono o la conexión."""
        quiet = s.has_input and s.silent_s >= SILENCE_HINT_S
        if quiet and not self._hint_on:
            self.card_panel.set_note(NO_SIGNAL.format(n=s.in_channel + 1))
        elif not quiet and self._hint_on:
            self.card_panel.set_note("")
        self._hint_on = quiet

    def _card_lost(self) -> None:
        """La tarjeta se ha ido a mitad: se para lo que sonaba, se avisa y se enseña la lista de ahora."""
        name = (self.session.card if self.session else "") or ""
        if self.running:
            self._take_note = f"La tarjeta de audio «{name}» se desconectó: se guardó lo tocado hasta ese momento."
        self.stop()
        self.refresh_cards(lost=name)
        self._say(f"La tarjeta de audio «{name}» se ha desconectado.")

    # ------------------------------------------------------------------ los ajustes
    def _bpm_edited(self, bpm: float) -> None:
        self.win.settings.setValue("pulso/bpm", self.bpm)
        self._show_idle()

    def _objective_edited(self) -> None:
        w = self.win.settings
        w.setValue("pulso/obj_kind", self.objective_panel.kind)
        w.setValue("pulso/obj_values", json.dumps(self.objective_panel.values()))
        self._refresh_live()
        self.screen.set_objective(self.objective)
        if not self.running:
            self._show_last_take()

    def _view_changed(self, name: str) -> None:
        self.win.settings.setValue("pulso/view", name)
        self._refresh_live()

    def _plan_edited(self) -> None:
        p, s = self.plan, self.win.settings
        for key, v in (("start", p.start), ("end", p.end), ("step", p.step), ("bars", p.bars)):
            s.setValue(f"pulso/plan_{key}", v)
        self._show_plan(-1)

    def _meter_edited(self) -> None:
        m = self.meter
        self._click = self._click.fitted(m.beats, m.subs)
        w = self.win.settings
        w.setValue("pulso/beats", m.beats); w.setValue("pulso/subs", m.subs)
        self._save_click()
        if self._dlg is not None:
            self._dlg.set_settings(self._click.copy())
        self._show_idle()                                               # (y lo que dura el plan, que depende de los pulsos del compás)

    def _count_in_toggled(self, on: bool) -> None:
        self.win.settings.setValue("pulso/count_in", bool(on))

    # ------------------------------------------------------------------ los sonidos del clic
    def _load_click(self) -> ClickSettings:
        s = self.win.settings
        beats, subs = s.value("pulso/beats", 4, type=int), s.value("pulso/subs", 2, type=int)
        try:
            raw = s.value("pulso/click", "")
            loaded = ClickSettings.from_dict(json.loads(raw)) if raw else None
        except (TypeError, ValueError):
            loaded = None
        return (loaded or ClickSettings.default(beats, subs)).fitted(beats, subs)

    def _save_click(self) -> None:
        self.win.settings.setValue("pulso/click", json.dumps(self._click.to_dict()))

    def open_sounds(self) -> None:
        """«Sonidos del clic…»: el editor del clic de siempre, pero con los ajustes de este modo (no tocan los de las canciones)."""
        if self.running:
            return
        if self._dlg is None:
            d = ClickDialog(self._click.copy(), has_grid=True, parent=self.win)
            d.setWindowTitle("Sonidos del clic (Pulso)")
            d.btn_default.hide()
            d.btn_reset.setToolTip("Vuelve a los sonidos de fábrica: clic en los pulsos y silencio en las subdivisiones")
            d.edited.connect(self._click_edited)
            d.previewRequested.connect(self.win.click_player.play)
            d.resetRequested.connect(self._click_reset)
            self._dlg = d
        self._dlg.set_settings(self._click.copy(), has_grid=True)
        self._dlg.show(); self._dlg.raise_(); self._dlg.activateWindow()

    def _click_edited(self, s: ClickSettings) -> None:
        self._click = s.copy()
        self._save_click()

    def _click_reset(self) -> None:
        m = self.meter
        self._click = ClickSettings.default(m.beats, m.subs)
        self._save_click()
        if self._dlg is not None:
            self._dlg.set_settings(self._click.copy())
