"""Revisar las tomas del modo «Pulso»: la lista de la carpeta, abrir una, verla (cursor, tramo, zoom), oírla y borrarla.

La ventana la crea el controlador del modo (`PulseController.review`). Las reglas viven en el dominio (`take`) y en `application` (`takes`, `take_player`);
aquí solo se conectan con la pantalla y con la salida de sonido."""
from __future__ import annotations

from bisect import bisect_right
from datetime import datetime
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtMultimedia import QAudio
from PySide6.QtWidgets import QMessageBox

from ... import bootstrap
from ...application.take_player import TakePlayer
from ...application.takes import TakeEntry, list_takes, open_audio, open_take
from ...domain.pulse import live_stats
from ...domain.take import (bpm_at, fmt_clock, hits_between, list_subtitle, list_title, plan_text, selection_text, slot_columns, step_rows,
                            summary_text)
from .click_dialog import sub_name

TICK_MS = 33                       # el cursor se mueve unas 30 veces por segundo mientras suena
CLOUD_POLL_MS = 2000               # cada cuánto se mira si iCloud ya ha bajado el audio
CLOUD_TRIES = 150                  # …y cuántas veces (5 minutos) antes de rendirse
LIVE_SECTIONS = ("Tarjeta de audio", "Metrónomo", "Objetivo", "Plan de práctica")      # lo que se esconde al revisar (el panel «Revisión» ocupa su sitio)
RUNNING = "Hay una toma en marcha: párala antes de abrir otra."
NO_FOLDER = "Aún no hay tomas: se guardarán en la carpeta que elijas al parar la primera."
NO_TAKES = "No hay ninguna toma en esta carpeta todavía."
GONE = "Esa toma ya no está en la carpeta."
NO_AUDIO = "Esta toma no tiene audio: se ve y suena el clic, pero no tu guitarra."
CLOUD_NOTE = "El audio de esta toma está solo en iCloud: se está descargando…"
CLOUD_GAVE_UP = "El audio de esta toma sigue sin bajar de iCloud: vuelve a abrirla más tarde."
BROKEN_AUDIO = "No se puede leer el audio de esta toma: se ve y suena el clic, pero no tu guitarra."


class PulseReview(QObject):
    def __init__(self, ctl):
        super().__init__(ctl)
        self.ctl, self.win = ctl, ctl.win
        w = self.win
        self.panel, self.takes_panel, self.screen, self.transport = w.pulse_review, w.pulse_takes, w.pulse_screen, w.pulse_transport
        self.entry: Optional[TakeEntry] = None          # la toma abierta (None = no se está revisando)
        self.player: Optional[TakePlayer] = None
        self.reader = None
        self.sink = None
        self.selection: Optional[tuple] = None          # el tramo elegido en la línea (desde, hasta) en s de la toma
        self.listed: list = []                          # las tomas que hay ahora en la carpeta
        self._ts: list = []                             # cuándo cayó cada rasgueo de la toma abierta (para buscar el último antes del cursor)
        self._shown_n = -1                              # rasgueos que refleja la franja ahora
        self._tries = 0
        self._frames: Optional[dict] = None             # las secciones del panel, por título (la ventana las monta después que este controlador)
        self.timer = QTimer(self); self.timer.setInterval(TICK_MS); self.timer.timeout.connect(self._tick)
        self.cloud_timer = QTimer(self); self.cloud_timer.setInterval(CLOUD_POLL_MS); self.cloud_timer.timeout.connect(self._poll_cloud)
        self.takes_panel.takeActivated.connect(self.open)
        pr = self.panel
        pr.backRequested.connect(self.close); pr.revealRequested.connect(self.reveal)
        pr.deleteAudioRequested.connect(self.delete_audio); pr.deleteRequested.connect(self.delete)
        tl = self.screen.take_line
        tl.cursorRequested.connect(self._cursor_requested); tl.selectionChanged.connect(self._selection_changed)
        self.transport.guitarToggled.connect(self._guitar_toggled); self.transport.clickToggled.connect(self._click_toggled)
        self._guitar_on, self._click_on = True, True
        app = QGuiApplication.instance()
        if app is not None:
            app.applicationStateChanged.connect(self._app_state)      # al volver del Finder, la lista es la de la carpeta de ahora

    # ------------------------------------------------------------------ lo que la ventana y las pruebas consultan
    @property
    def active(self) -> bool:
        return self.entry is not None

    @property
    def frames(self) -> dict:
        if self._frames is None:
            self._frames = {f.property("titulo"): f for f in self.win._panels}
        return self._frames

    @property
    def take(self):
        return self.entry.take if self.entry is not None else None

    @property
    def playing(self) -> bool:
        return bool(self.player is not None and self.player.playing)

    def _store(self):
        return bootstrap.services().takes

    def _now(self) -> datetime:
        return self.ctl._now()

    def _say(self, text: str) -> None:
        self.ctl._say(text)

    # ------------------------------------------------------------------ la lista (la carpeta es la lista)
    def refresh(self) -> None:
        """Vuelve a mirar la carpeta: lo que se mueva o se borre desde el Finder se nota al volver al modo."""
        folder = self.ctl._folder()
        self.listed = list_takes(self._store(), folder) if folder else []
        now = self._now()
        rows = []
        for e in self.listed:
            sub = list_subtitle(e.take) + {"missing": " · sin audio", "cloud": " · en iCloud"}.get(e.audio_state, "")
            rows.append((e.path, list_title(e.take, now), sub, e.name))
        self.takes_panel.set_takes(rows, self.entry.path if self.entry else "", NO_TAKES if folder else NO_FOLDER)
        self.takes_panel.set_list_enabled(not self.ctl.running, RUNNING)

    def _app_state(self, state) -> None:
        if state == Qt.ApplicationActive and self.ctl.entered and not self.ctl.running:
            self.refresh()

    def set_busy(self, busy: bool) -> None:
        """Con una toma en marcha, las de la lista no se abren."""
        self.takes_panel.set_list_enabled(not busy, RUNNING)

    # ------------------------------------------------------------------ abrir y cerrar
    def open(self, path: str) -> None:
        if self.ctl.running:
            self._say(RUNNING)
            return
        entry = open_take(self._store(), path)
        if entry is None:
            self._say(GONE)
            self.refresh()
            return
        self._release()
        was_open = self.active
        self.entry, self.selection = entry, None
        self._ts = [h.t for h in entry.take.hits]
        self._shown_n = -1
        if not was_open:
            for title in LIVE_SECTIONS:
                self.frames[title].setVisible(False)
            self.frames["Revisión"].setVisible(True)
            self.screen.set_review(True)
            self.transport.set_review(True)
        self._attach_audio()
        self._show()
        self.takes_panel.set_selected(entry.path)
        self._say(f"Revisando la toma · {list_title(entry.take, self._now())}")

    def sync(self) -> None:
        """Si se está revisando, vuelve a poner las secciones como las quiere la revisión (la ventana las reparte por modo al elegir el modo)."""
        if self.active:
            for title in LIVE_SECTIONS:
                self.frames[title].setVisible(False)
            self.frames["Revisión"].setVisible(True)

    def close(self, leaving: bool = False) -> None:
        """«← Volver a tocar»: la pantalla vuelve a ser la de tocar. `leaving`: se deja el modo, y las secciones ya las reparte la ventana."""
        if not self.active:
            return
        self._release()
        self.entry, self.player, self.selection = None, None, None
        if not leaving:
            for title in LIVE_SECTIONS:
                self.frames[title].setVisible(True)
            self.frames["Revisión"].setVisible(False)
        self.screen.set_review(False)
        self.transport.set_review(False)
        self.ctl._show_idle()
        self.ctl._show_last_take()
        self.ctl._apply_start_state()
        self.takes_panel.set_selected("")
        self.refresh()

    def shutdown(self) -> None:
        self._release()

    def _release(self) -> None:
        """Calla lo que suene y suelta el audio y la salida de sonido."""
        self.timer.stop(); self.cloud_timer.stop()
        if self.player is not None:
            self.player.playing = False
        self._close_sink()
        if self.reader is not None:
            self.reader.close()
            self.reader = None

    def _close_sink(self) -> None:
        if self.sink is not None:
            self.sink.close()
            self.sink = None

    # ------------------------------------------------------------------ el audio
    def _attach_audio(self, keep_position: bool = False) -> None:
        """Abre el audio de la toma (si está) y arma lo que suena; si falta, se dice por qué."""
        pos, playing = (self.player.pos, self.player.playing) if (keep_position and self.player is not None) else (0, False)
        if self.reader is not None:
            self.reader.close()
            self.reader = None
        e = self.entry
        store = self._store()
        note = ""
        if e.audio_state == "cloud":
            store.request_download(e.path)
            note = CLOUD_NOTE
            self._tries = 0
            self.cloud_timer.start()
        else:
            self.cloud_timer.stop()
            self.reader = open_audio(store, e)
            if self.reader is None:
                note = NO_AUDIO if e.audio_state == "missing" else BROKEN_AUDIO
        if e.take.note and not note:
            note = e.take.note
        elif e.take.note:
            note += " " + e.take.note
        self.player = TakePlayer(e.take, self.reader)
        self.player.guitar, self.player.click = self._guitar_on and self.reader is not None, self._click_on
        self.player.pos, self.player.playing = pos, playing
        has = self.reader is not None
        self.transport.chk_guitar.setEnabled(has)
        self.transport.chk_guitar.setToolTip("Oír tu guitarra, tal como se grabó" if has else "Esta toma no tiene audio de la guitarra")
        self.panel.set_note(note)
        self.panel.set_actions(audio=e.audio_state != "missing")
        self.transport.set_status("el clic se regenera con el tempo de cada escalón" if e.take.plan is not None else "el clic se regenera con el tempo de la toma")

    def _poll_cloud(self) -> None:
        """Mientras el audio está solo en iCloud: mira si ya ha bajado."""
        if not self.active:
            self.cloud_timer.stop()
            return
        self._tries += 1
        fresh = open_take(self._store(), self.entry.path)
        if fresh is not None and fresh.audio_state != "cloud":
            self.entry = fresh
            self._attach_audio(keep_position=True)
            if self.player.playing and self.sink is None:
                self._start_sink()
            return
        if self._tries >= CLOUD_TRIES:
            self.cloud_timer.stop()
            self.panel.set_note(CLOUD_GAVE_UP)

    def _guitar_toggled(self, on: bool) -> None:
        self._guitar_on = on
        if self.player is not None:
            self.player.guitar = on and self.reader is not None

    def _click_toggled(self, on: bool) -> None:
        self._click_on = on
        if self.player is not None:
            self.player.click = on

    def _volume(self) -> float:
        w = self.win
        if w.chk_mute.isChecked():
            return 0.0
        return QAudio.convertVolume(w.vol.value() / 100, QAudio.VolumeScale.LogarithmicVolumeScale, QAudio.VolumeScale.LinearVolumeScale)

    def apply_volume(self, linear: float) -> None:
        """Volumen general (el deslizador de la franja) sobre lo que suena."""
        if self.sink is not None:
            self.sink.set_volume(linear)

    def _make_sink(self, engine, sr):
        from .audio_sink import AudioSink
        return AudioSink(engine, sr, self._volume())

    def _start_sink(self) -> None:
        if self.sink is None:
            self.sink = self._make_sink(self.player, self.player.sr)
        self.sink.start()

    # ------------------------------------------------------------------ oír la toma
    def toggle_play(self) -> None:
        if self.active:
            self.pause() if self.playing else self.play()

    def play(self) -> None:
        """Oír desde el cursor (si ya se acabó, desde el principio)."""
        p = self.player
        if p is None:
            return
        if p.finished:
            p.seek(-p.line.lead)
        p.playing = True
        self._start_sink()
        self.transport.set_playing(True)
        self.timer.start()

    def pause(self) -> None:
        if self.player is not None:
            self.player.playing = False
        self._close_sink()
        self.timer.stop()
        self.transport.set_playing(False)
        self._show_cursor()

    def _tick(self) -> None:
        self._show_cursor()
        if self.player is not None and not self.player.playing:          # se acabó la toma
            self._close_sink()
            self.timer.stop()
            self.transport.set_playing(False)

    # ------------------------------------------------------------------ lo que se ve
    def _show(self) -> None:
        """Todo lo de la toma abierta: su cabecera, sus números, la tabla, la línea, el tramo, los huecos y el cursor."""
        e = self.entry
        t, o = e.take, e.take.objective
        self.panel.set_head(list_title(t, self._now()), plan_text(t))
        self.panel.set_summary(t.summary(), o)
        self.screen.set_objective(o)
        self.screen.set_take(t.hits, o, t.spans, t.duration, False, summary_text(t.duration, t.summary()))
        self.screen.set_take_text("Toma del " + t.when.strftime("%d/%m/%Y") + " · clic en la línea para colocar el cursor · arrastra para elegir un tramo "
                                  "· Mayús + rueda para acercar · doble clic para volver a verla entera")
        self._show_selection()
        self._show_cursor()

    def _show_selection(self) -> None:
        """Lo que depende del tramo elegido: la tabla por escalón, el texto de arriba y los huecos."""
        t = self.take
        o = t.objective
        self.panel.set_steps(step_rows(t, self.selection), o)
        self.screen.take_line.set_selection(self.selection)
        self.screen.set_selection_text(selection_text(t, *self.selection) if self.selection else "Toda la toma")
        m = t.meter
        names = [sub_name(m.subs, i % m.subs, i // m.subs + 1) for i in range(m.per_bar)]
        hits = hits_between(t.hits, *self.selection) if self.selection else t.hits
        self.screen.set_gap_dots(slot_columns(hits, m.per_bar), o, names)

    def _show_cursor(self) -> None:
        """El cursor, el tiempo, el tempo de ahí y la franja con los 16 rasgueos anteriores a él."""
        t, p = self.take, self.player
        sec = max(0.0, min(t.duration, p.seconds))
        self.screen.take_line.set_cursor(sec)
        self.screen.take_line.follow(sec)
        self.transport.set_review_time(sec, t.duration)
        self.transport.set_bpm(bpm_at(t, sec))
        n = bisect_right(self._ts, sec)
        if n != self._shown_n:
            self._shown_n = n
            hits = t.hits[max(0, n - 16):n]
            self.screen.set_live(live_stats(hits, t.objective) if hits else None, t.objective)

    # ------------------------------------------------------------------ la línea de la toma
    def _cursor_requested(self, seconds: float) -> None:
        if self.active:
            self.player.seek(seconds)
            self._show_cursor()

    def _selection_changed(self, sel) -> None:
        if not self.active:
            return
        self.selection = tuple(sel) if sel else None
        if self.selection is not None and not self.playing:
            self.player.seek(self.selection[0])                          # ▶ empieza donde empieza el tramo
        self._show_selection()
        self._show_cursor()

    # ------------------------------------------------------------------ qué hacer con la toma
    def _confirm(self, title: str, text: str) -> bool:
        box = QMessageBox(self.win)
        box.setIcon(QMessageBox.Warning); box.setWindowTitle("Strumming"); box.setText(title); box.setInformativeText(text)
        yes = box.addButton("Borrar", QMessageBox.DestructiveRole)
        box.addButton("Cancelar", QMessageBox.RejectRole)
        box.exec()
        return box.clickedButton() is yes

    def reveal(self) -> None:
        if self.active:
            bootstrap.services().desktop.reveal(Path(self.entry.path))

    def delete_audio(self) -> None:
        """Se queda solo el análisis: la toma se sigue viendo pero ya no se oye."""
        if not self.active or self.entry.audio_state == "missing":
            return
        if not self._confirm("¿Borrar el audio de esta toma?",
                             "Te quedas solo con el análisis: la toma se seguirá viendo, pero ya no se podrá oír. No se puede deshacer."):
            return
        path = self.entry.path
        self.pause()
        if self.reader is not None:
            self.reader.close()
            self.reader = None
        self._store().delete_audio(path)
        fresh = open_take(self._store(), path)
        if fresh is None:
            self.close()
            return
        self.entry = fresh
        self._attach_audio(keep_position=True)
        self.refresh()
        self._say("Audio borrado: se conserva el análisis de la toma.")

    def delete(self) -> None:
        if not self.active:
            return
        if not self._confirm("¿Borrar esta toma?", "Se borran su audio y su análisis. No se puede deshacer."):
            return
        path = self.entry.path
        self._release()
        self._store().delete(path)
        self.close()
        self._say("Toma borrada.")
