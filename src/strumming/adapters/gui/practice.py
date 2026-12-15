"""Control del modo Práctica: junta el motor de audio, la salida de sonido, el vídeo mudo y el panel.

Mientras está activo (`active`), el audio propio es el reloj: la ventana pregunta aquí la posición, el play/pausa, los saltos y
la velocidad, y el vídeo (si se ve) sigue al audio. Antes de estar activo (separando o instalando) la ventana funciona normal."""
from __future__ import annotations

import hashlib
import json
from typing import Optional

from PySide6.QtCore import QObject, Qt, QTimer, QUrl
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtWidgets import QMessageBox

from ... import bootstrap
from ...domain import click as clickmod
from ...domain.practice import CLICK, MixState, StairPlan, Stairs, stem_label
from .workers import StemsWorker

TICK_MS = 33
DRIFT_S = 0.08            # desfase entre vídeo y audio a partir del cual se corrige el vídeo


class PracticeController(QObject):
    def __init__(self, win):
        super().__init__(win)
        self.win, self.panel = win, win.practice_panel
        s = win.settings
        self.entered = False                 # el modo Práctica está elegido
        self.active = False                  # hay audio propio sonando como reloj
        self.engine = None
        self.sink = None
        self.stems = None
        self.mix: Optional[MixState] = None
        self.stairs: Optional[Stairs] = None
        self.ramp = False
        self.speed = 1.0
        self.show_video = s.value("practice/show_video", True, type=bool)
        self.count_in = s.value("practice/count_in", False, type=bool)
        self._wraps = 0
        self._worker = None
        self._saved: dict = {}
        self.timer = QTimer(self)
        self.timer.setInterval(TICK_MS)
        self.timer.timeout.connect(self._tick)
        p = self.panel
        p.stemChanged.connect(self._stem_changed); p.soloRequested.connect(self._solo)
        p.speedChanged.connect(self._speed_edited); p.planChanged.connect(self._plan_changed)
        p.startRamp.connect(self.start_ramp); p.skipStep.connect(self._skip); p.restartRamp.connect(self._restart)
        p.prepareRequested.connect(self.prepare); p.cancelRequested.connect(self._cancel)
        p.videoToggled.connect(self.set_show_video); p.countInToggled.connect(self._count_in_toggled)

    # ------------------------------------------------------------------ piezas que las pruebas sustituyen
    def _services(self):
        return bootstrap.services()

    def _load_tracks(self, names: list[str]):
        sv = self._services()
        tracks, sr = {}, 44100
        for n in names:
            tracks[n], sr = sv.audio_files.load(self.stems.tracks[n])
        return tracks, sr

    def _make_player(self, tracks, sr):
        return self._services().live.create(tracks, sr)

    def _make_sink(self, engine, sr):
        from .audio_sink import AudioSink
        return AudioSink(engine, sr, self.win.vol.value() / 100)

    # ------------------------------------------------------------------ entrar y salir
    def _key(self) -> str:
        return "practice/" + hashlib.sha1(str(self.win.video).encode()).hexdigest()[:12]

    def enter(self) -> None:
        w = self.win
        self.entered = True
        if self.active:
            return
        if not w.video:
            self.panel.set_message("Abre un vídeo para practicar.")
            return
        sv = self._services()
        if not sv.live.available():
            self.panel.set_message("La Práctica necesita Rubber Band en tiempo real: instálalo con «brew install rubberband».")
            return
        if self._worker is not None:
            return
        hit = sv.stems.cached(w.video)
        if hit is not None:
            self._ready(hit)
        elif sv.stem_installer.installed():
            self._separate(install=False)
        else:
            self.panel.set_message(
                "Para practicar solo con la guitarra hay que separar el audio en stems. La primera vez hace falta descargar "
                f"{sv.stem_installer.size_hint()} (se guardan en la carpeta de la aplicación; el resto de modos no los necesita).",
                "Instalar y separar…")

    def leave(self) -> None:
        self.entered = False
        if self.active:
            self._release()

    def before_video_change(self) -> None:
        """Se va a abrir otro vídeo: la Práctica del anterior se acaba."""
        self._cancel_worker(wait=True)
        if self.active:
            self._release()
        self.stems = None
        self.mix = None
        self.panel.set_ready(False)

    def after_video_change(self) -> None:
        """Ya está abierto el nuevo: si el modo Práctica sigue elegido, se prepara para él."""
        if self.entered:
            self.enter()

    def apply_volume(self, linear: float) -> None:
        """Volumen general (el deslizador de la franja) sobre la salida propia."""
        if self.sink:
            self.sink.set_volume(linear)

    def shutdown(self) -> None:
        self._cancel_worker(wait=True)
        if self.active:
            self._release()

    # ------------------------------------------------------------------ preparar (instalar y separar)
    def prepare(self) -> None:
        sv = self._services()
        if not sv.stem_installer.installed():
            r = QMessageBox.question(
                self.win, "Strumming", f"Para separar el audio en stems hay que descargar {sv.stem_installer.size_hint()}.\n"
                "Se instalan en la carpeta de la aplicación y solo se usan en la Práctica.\n\n¿Descargar e instalar ahora?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                return
            self._separate(install=True)
        else:
            self._separate(install=False)

    def _separate(self, install: bool) -> None:
        if self._worker is not None or not self.win.video:
            return
        self.panel.set_message("Preparando…", busy=True)
        w = StemsWorker(self.win.video, install, self)
        w.progress.connect(self.panel.set_progress)
        w.done.connect(self._separated); w.failed.connect(self._separation_failed); w.cancelled.connect(self._separation_cancelled)
        w.finished.connect(self._worker_finished)
        self._worker = w
        w.start()

    def _worker_finished(self):
        w, self._worker = self._worker, None
        if w is not None:
            w.deleteLater()

    def _cancel(self) -> None:
        if self._worker is not None:
            self._worker.cancel()
            self.panel.set_message("Cancelando…", busy=True)

    def _cancel_worker(self, wait: bool = False) -> None:
        w = self._worker
        if w is None:
            return
        w.cancel()
        for sig in (w.done, w.failed, w.progress, w.cancelled):
            try:
                sig.disconnect()
            except (RuntimeError, TypeError):
                pass
        if wait and not w.wait(15000):
            w.terminate(); w.wait(2000)
        self._worker = None

    def _separated(self, stems) -> None:
        if self.entered and self.win.video:
            self._ready(stems)

    def _separation_failed(self, msg: str) -> None:
        self.panel.set_message("No se pudo separar el audio:\n" + msg + "\n\nPuedes seguir con los demás modos.", "Reintentar")

    def _separation_cancelled(self) -> None:
        self.panel.set_message("Se canceló la preparación del audio.", "Preparar el audio")

    # ------------------------------------------------------------------ activar el motor
    def _ready(self, stems) -> None:
        w = self.win
        self.stems = stems
        names = stems.present
        if not names:
            self.panel.set_message("No se detectó sonido en ningún stem de este vídeo.")
            return
        w.setCursor(Qt.WaitCursor)
        try:
            tracks, sr = self._load_tracks(names)
            self.engine = self._make_player(tracks, sr)
            self.sink = self._make_sink(self.engine, sr)
        except Exception as e:               # falta de memoria, archivo dañado, dispositivo de sonido…
            w.unsetCursor()
            self.panel.set_message(f"No se pudo preparar el sonido de la Práctica:\n{e}", "Reintentar")
            return
        w.unsetCursor()
        saved = self._load_state()
        self.mix = MixState.from_dict(saved.get("mix", {}), names)
        self.panel.set_stems(names + [CLICK], self.mix)
        self.panel.set_plan(StairPlan.from_dict(saved.get("plan", {})))
        self.panel.chk_practice_video.setChecked(self.show_video)
        self.panel.chk_count_in.setChecked(self.count_in)
        self.stairs = Stairs(self.panel.plan())
        self._show_stairs()
        t = w.orig_pos()
        self._saved = {"media_speed": w.media_speed, "source": w.player.source()}
        if w.media_speed != 1.0:             # el vídeo de la Práctica es el original; vuelve al ralentizado al salir
            w.player.setSource(QUrl.fromLocalFile(str(w.video)))
            w.media_speed = 1.0
        w.player.pause()
        self.active = True
        self.speed = max(0.25, min(1.5, w.speed.value() / 100)) if w.speed.value() != 100 else 0.7
        self.panel.set_speed_silently(int(round(self.speed * 100)))
        self.engine.set_speed(self.speed)
        self.engine.set_gains(self._gains())
        self.refresh_clicks()
        self.engine.set_loop(self._effective_loop())
        self.engine.seek(t)
        self._wraps = self.engine.wraps
        w.audio.setMuted(True)
        w.player.setPlaybackRate(self.speed)
        w.vv.video_item.setVisible(self.show_video)
        self.panel.latency.setText(f"Retraso del audio: {self.engine.latency_s * 1000:.0f} ms (compensado en el vídeo).")
        w.status.setText("Práctica lista: solo suena lo que elijas en el mezclador.")
        w._update_play_icon()
        w._update_speed_ui()
        self.timer.start()
        self._tick()

    def _release(self) -> None:
        w = self.win
        self.timer.stop()
        t = self.position()
        playing = self.engine.playing if self.engine else False
        self.ramp = False
        self.panel.set_ramp_running(False)
        if self.engine:
            self.engine.pause()
        if self.sink:
            self.sink.close()
        self.sink = self.engine = None
        self.active = False
        w.vv.video_item.setVisible(True)
        w._volume_changed()
        ms = self._saved.get("media_speed", 1.0)
        if ms != 1.0:
            w.player.setSource(self._saved["source"])
            w.media_speed = ms
        w.player.pause()
        w._mode_changed()                    # velocidad y modo de reproducción de antes
        w.seek_orig(t)
        w._update_play_icon()
        w._update_speed_ui()

    # ------------------------------------------------------------------ estado guardado por canción
    def _load_state(self) -> dict:
        try:
            return json.loads(self.win.settings.value(self._key(), "{}") or "{}")
        except (TypeError, ValueError):
            return {}

    def _save_state(self) -> None:
        if self.mix is None:
            return
        self.win.settings.setValue(self._key(), json.dumps({"mix": self.mix.to_dict(), "plan": self.panel.plan().to_dict()}))
        self.win.settings.setValue("practice/show_video", self.show_video)
        self.win.settings.setValue("practice/count_in", self.count_in)

    # ------------------------------------------------------------------ mezcla
    def _gains(self) -> dict:
        return self.mix.gains() if self.mix else {}

    def _stem_changed(self, name: str, on: bool, volume: int) -> None:
        if self.mix is None or name not in self.mix.channels:
            return
        self.mix.set_on(name, on); self.mix.set_volume(name, volume)
        if self.engine:
            self.engine.set_gains(self._gains())
        self._save_state()

    def _solo(self, name: str) -> None:
        if self.mix is None:
            return
        self.mix.toggle_solo(name)
        self.panel.show_solo(self.mix.solo)
        if self.engine:
            self.engine.set_gains(self._gains())
        self._save_state()

    def refresh_clicks(self) -> None:
        """Vuelve a calcular los disparos del clic (tras cambiar la cuadrícula o sus ajustes)."""
        if self.engine:
            self.engine.set_clicks(self.win._click_events(0.0, None))

    def export_selection(self):
        """(mezcla para exportar {WAV: ganancia}, texto que la resume) con los stems y volúmenes de la Práctica, o None si la
        canción aún no tiene stems separados. No hace falta estar en el modo Práctica."""
        if not self.win.video:
            return None
        stems = self.stems or self._services().stems.cached(self.win.video)
        if stems is None or not stems.present:
            return None
        mix = self.mix if (self.mix is not None and self.stems is not None) else MixState.from_dict(
            self._load_state().get("mix", {}), stems.present)
        gains = {stems.tracks[n]: g for n, g in mix.gains().items() if n != CLICK and g > 0 and n in stems.tracks}
        if not gains:
            return None
        label = ", ".join(f"{stem_label(n)} {round(g * 100)} %" for n, g in mix.gains().items() if n != CLICK and g > 0 and n in stems.tracks)
        return gains, label

    # ------------------------------------------------------------------ opciones
    def set_show_video(self, on: bool) -> None:
        self.show_video = bool(on)
        w = self.win
        if self.active:
            w.vv.video_item.setVisible(self.show_video)
            if not self.show_video:
                w.player.pause()
            else:
                w.player.setPosition(int(self.position() * 1000))
        self._save_state()

    def _count_in_toggled(self, on: bool) -> None:
        self.count_in = bool(on)
        self._save_state()

    # ------------------------------------------------------------------ velocidad y escalones
    def speed_pct(self) -> int:
        return int(round(self.speed * 100))

    def _apply_speed(self, pct: int) -> None:
        self.speed = max(0.1, pct / 100)
        if self.engine:
            self.engine.set_speed(self.speed)
        self.win.player.setPlaybackRate(self.speed)
        self.panel.set_speed_silently(pct)
        self.win._update_speed_ui()

    def _speed_edited(self, pct: int) -> None:
        if self.ramp:                         # tocar la velocidad a mano deja la subida
            self._stop_ramp()
        self._apply_speed(pct)

    def _plan_changed(self) -> None:
        if not self.ramp:
            self.stairs = Stairs(self.panel.plan())
            self._show_stairs()
        self._save_state()

    def _show_stairs(self) -> None:
        if self.stairs is not None:
            self.panel.set_stairs(self.stairs.speeds, self.stairs.index if self.ramp else -1,
                                  self.stairs.label() if self.ramp else f"{len(self.stairs.speeds)} escalones: {self.stairs.speeds[0]} % → {self.stairs.speeds[-1]} %")

    def ramp_note(self) -> Optional[str]:
        return f"escalón {self.stairs.index + 1}/{len(self.stairs.speeds)}" if (self.ramp and self.stairs) else None

    def _effective_loop(self):
        loop = self.win.timeline.loop
        if loop:
            return loop
        return (0.0, self.engine.duration) if (self.ramp and self.engine) else None

    def loop_changed(self) -> None:
        if not self.active:
            return
        self.engine.set_loop(self._effective_loop())
        loop = self._effective_loop()
        if loop and not (loop[0] <= self.position() < loop[1]):
            self.seek(loop[0])

    def start_ramp(self) -> None:
        if not self.active:
            return
        if self.ramp:                         # el mismo botón la para
            self._stop_ramp()
            return
        self.stairs = Stairs(self.panel.plan())
        self.ramp = True
        self.panel.set_ramp_running(True)
        self._apply_speed(self.stairs.pct)
        self.engine.set_loop(self._effective_loop())
        self.seek(self._effective_loop()[0])
        self._wraps = self.engine.wraps
        self._show_stairs()
        self._play(count_in=True)

    def _stop_ramp(self) -> None:
        self.ramp = False
        self.panel.set_ramp_running(False)
        self._show_stairs()
        self.win._update_speed_ui()
        if self.engine and not self.win.timeline.loop:
            self.engine.set_loop(None)

    def _skip(self) -> None:
        if self.active and self.ramp and self.stairs:
            self._apply_speed(self.stairs.skip())
            self._show_stairs()

    def _restart(self) -> None:
        if self.active and self.ramp and self.stairs:
            self._apply_speed(self.stairs.restart())
            self.seek(self._effective_loop()[0])
            self._wraps = self.engine.wraps
            self._show_stairs()

    def _lap_done(self) -> None:
        pct = self.stairs.lap_done()
        if pct != self.speed_pct():
            self._apply_speed(pct)
        self._show_stairs()

    # ------------------------------------------------------------------ transporte
    def position(self) -> float:
        if not self.engine:
            return 0.0
        back = self.sink.buffered_s() * self.engine.speed if self.sink else 0.0
        return max(0.0, self.engine.position - back)

    @property
    def playing(self) -> bool:
        return bool(self.engine and self.engine.playing)

    def seek(self, t: float) -> None:
        if not self.engine:
            return
        self.engine.seek(t)
        t = self.position()
        w = self.win
        if self.show_video:
            w.player.setPosition(int(t * 1000))
        w._advance(t)

    def toggle(self) -> None:
        if self.playing:
            self.pause()
        else:
            self._play(count_in=self.count_in)

    def pause(self) -> None:
        self.engine.pause()
        if self.sink:
            self.sink.stop()
        self.win.player.pause()
        self.win._update_play_icon()

    def _play(self, count_in: bool) -> None:
        w, e = self.win, self.engine
        loop = self._effective_loop()
        if loop and not (loop[0] <= self.position() < loop[1]):
            e.seek(loop[0])
        if count_in:
            self._queue_count_in()
        e.play()
        if self.sink:
            self.sink.start()
        w.timeline.resume_follow()
        w._update_play_icon()
        self._tick()

    def _queue_count_in(self) -> None:
        """Un compás de clics, al tempo de la cuadrícula y a la velocidad actual, antes de empezar."""
        a = self.win.analysis
        g = a.grid if a else None
        if not g:
            return
        s = self.win._click_settings()
        beat_real = 60.0 / g.bpm / self.speed
        clicks = []
        for k in range(g.beats_per_bar):
            cell = s.at(k, 0) if s is not None else None
            sound = cell.sound if cell and cell.sound != clickmod.SILENCE else "clic"
            clicks.append((k * beat_real, sound, 100 if k == 0 else 80))
        self.engine.count_in(clicks, g.beats_per_bar * beat_real)

    # ------------------------------------------------------------------ reloj
    def _tick(self) -> None:
        if not self.active or self.engine is None:
            return
        w, e = self.win, self.engine
        t = self.position()
        w._advance(t)
        if e.wraps != self._wraps:
            n, self._wraps = e.wraps - self._wraps, e.wraps
            if self.ramp and self.stairs:
                for _ in range(n):
                    self._lap_done()
        if e.ended:
            if w.repeat_all and not w.timeline.loop:
                e.seek(0.0); e.play()
            else:
                self.pause()
                if self.ramp:
                    self._stop_ramp()
            return
        self._sync_video(t)

    def _sync_video(self, t: float) -> None:
        pl, e = self.win.player, self.engine
        if not self.show_video:
            if pl.playbackState() == QMediaPlayer.PlayingState:
                pl.pause()
            return
        want = e.playing and not e.counting
        if want and pl.playbackState() != QMediaPlayer.PlayingState:
            pl.setPlaybackRate(self.speed); pl.setPosition(int(t * 1000)); pl.play()
        elif not want and pl.playbackState() == QMediaPlayer.PlayingState:
            pl.pause(); pl.setPosition(int(t * 1000))
        elif want and abs(pl.position() / 1000 - t) > DRIFT_S:
            pl.setPosition(int(t * 1000))
