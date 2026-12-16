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
from ...application.practice_session import PracticeSession
from ...domain.practice import CLICK, SILENCE_DB, MixState, export_mix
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
        self.session: Optional[PracticeSession] = None     # las reglas (sin Qt): motor, mezcla, escalones, transporte
        self.sink = None
        self.stems = None
        self.show_video = s.value("practice/show_video", True, type=bool)
        self.count_in = s.value("practice/count_in", False, type=bool)
        self._worker = None
        self._saved: dict = {}
        self.timer = QTimer(self)
        self.timer.setInterval(TICK_MS)
        self.timer.timeout.connect(self._tick)
        p = self.panel
        p.stemChanged.connect(self._stem_changed); p.soloRequested.connect(self._solo)
        p.speedChanged.connect(self._speed_edited); p.planChanged.connect(self._plan_changed)
        p.startRamp.connect(self.start_ramp); p.skipStep.connect(self._skip); p.restartRamp.connect(self._restart)
        p.prepareRequested.connect(self.prepare)
        p.silenceChanged.connect(self._silence_changed); p.videoToggled.connect(self.set_show_video); p.countInToggled.connect(self._count_in_toggled)

    # lo que la ventana y las pruebas consultan, delegado en la sesión
    @property
    def engine(self):
        return self.session.engine if self.session else None

    @property
    def mix(self) -> Optional[MixState]:
        return self.session.mix if self.session else None

    @property
    def ramp(self) -> bool:
        return bool(self.session and self.session.ramp)

    @property
    def stairs(self):
        return self.session.stairs if self.session else None

    @property
    def speed(self) -> float:
        return self.session.speed if self.session else 1.0

    def _floor(self) -> float:
        return float(self.win.settings.value("practice/silence_db", int(SILENCE_DB), type=int))

    def _with_floor(self, stems):
        """Los stems con el umbral de silencio elegido en «Avanzado» (que decide cuáles se muestran)."""
        if stems is not None:
            stems.floor = self._floor()
        return stems

    def _silence_changed(self, db: int) -> None:
        """Otro umbral: se guarda y, si la Práctica está en marcha, se vuelve a montar el mezclador con los stems que toquen."""
        self.win.settings.setValue("practice/silence_db", int(db))
        if self.stems is None or self._with_floor(self.stems) is None:
            return
        if self.active:
            self._save_state()
            self._release()
            self._ready(self.stems)

    def _buffered(self) -> float:
        return self.sink.buffered_s() if self.sink else 0.0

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
        self.win.tasks.begin("Preparando el audio", False, cancel=self._cancel)
        w = StemsWorker(self.win.video, install, self._services(), self)
        w.progress.connect(lambda text, frac: (self.panel.set_progress(text, frac), self.win.tasks.progress(text, frac)))
        w.done.connect(self._separated); w.failed.connect(self._separation_failed); w.cancelled.connect(self._separation_cancelled)
        w.finished.connect(self._worker_finished)
        self._worker = w
        w.start()

    def _worker_finished(self):
        self.win.tasks.end()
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
        self.win.tasks.end()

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
        self.stems = self._with_floor(stems)
        names = stems.present
        if not names:
            self.panel.set_message("No se detectó sonido en ningún stem de este vídeo.")
            return
        w.setCursor(Qt.WaitCursor)
        try:
            tracks, sr = self._load_tracks(names)
            engine = self._make_player(tracks, sr)
            self.sink = self._make_sink(engine, sr)
        except Exception as e:               # falta de memoria, archivo dañado, dispositivo de sonido…
            w.unsetCursor()
            self.panel.set_message(f"No se pudo preparar el sonido de la Práctica:\n{e}", "Reintentar")
            return
        w.unsetCursor()
        self.session = PracticeSession(engine, stems, self._load_state())
        self.panel.set_stems(names + [CLICK], self.session.mix)
        self.panel.set_levels(stems.levels_db, stems.floor)
        self.panel.set_plan(self.session.plan)
        self.panel.chk_practice_video.setChecked(self.show_video)
        self.panel.chk_count_in.setChecked(self.count_in)
        self._show_stairs()
        t = w.orig_pos()
        self._saved = {"media_speed": w.media_speed, "source": w.player.source()}
        if w.media_speed != 1.0:             # el vídeo de la Práctica es el original; vuelve al ralentizado al salir
            w.set_media(w.video, int(t * 1000))
            w.media_speed = 1.0
        w.player.pause()
        self.active = True
        self.session.start(t, w.speed.value(), w.timeline.loop, w._click_events(0.0, None))
        self.panel.set_speed_silently(self.session.speed_pct)
        w.audio.setMuted(True)
        w.player.setPlaybackRate(self.speed)
        w.vv.video_item.setVisible(self.show_video)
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
        if self.session:
            self.session.ramp = False
            self.session.pause()
        self.panel.set_ramp_running(False)
        if self.sink:
            self.sink.close()
        self.sink = self.session = None
        self.active = False
        w.vv.video_item.setVisible(True)
        w._volume_changed()
        ms = self._saved.get("media_speed", 1.0)
        if ms != 1.0:
            w.set_media(self._saved["source"].toLocalFile(), int(t / ms * 1000))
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
        if self.session is None:
            return
        self.win.settings.setValue(self._key(), json.dumps(self.session.state()))
        self.win.settings.setValue("practice/show_video", self.show_video)
        self.win.settings.setValue("practice/count_in", self.count_in)

    # ------------------------------------------------------------------ mezcla
    def _stem_changed(self, name: str, on: bool, volume: int) -> None:
        if self.session and self.session.set_stem(name, on, volume):
            self._save_state()

    def _solo(self, name: str) -> None:
        if self.session is None:
            return
        self.panel.show_solo(self.session.toggle_solo(name))
        self._save_state()

    def refresh_clicks(self) -> None:
        """Vuelve a calcular los disparos del clic (tras cambiar la cuadrícula o sus ajustes)."""
        if self.session:
            self.session.set_clicks(self.win._click_events(0.0, None))

    def export_selection(self):
        """(mezcla para exportar {WAV: ganancia}, texto que la resume) con los stems y volúmenes de la Práctica, o None si la
        canción aún no tiene stems separados. No hace falta estar en el modo Práctica."""
        if not self.win.video:
            return None
        stems = self._with_floor(self.stems or self._services().stems.cached(self.win.video))
        if stems is None or not stems.present:
            return None
        mix = self.mix or MixState.from_dict(self._load_state().get("mix", {}), stems.present)
        return export_mix(stems, mix)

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
        return self.session.speed_pct if self.session else 100

    def _apply_speed(self, pct: int) -> None:
        if self.session is not None:
            self.session.apply_speed(pct)
            self._show_speed()

    def _show_speed(self) -> None:
        """Lleva la velocidad de la sesión al vídeo, al panel y a la etiqueta."""
        self.win.player.setPlaybackRate(self.speed)
        self.panel.set_speed_silently(self.speed_pct())
        self.win._update_speed_ui()

    def _speed_edited(self, pct: int) -> None:
        if self.session is None:
            return
        if self.ramp:                         # tocar la velocidad a mano deja la subida
            self._stop_ramp()
        self._apply_speed(pct)

    def _plan_changed(self) -> None:
        if self.session is not None:
            self.session.set_plan(self.panel.plan())
            self._show_stairs()
        self._save_state()

    def _show_stairs(self) -> None:
        if self.session is not None:
            speeds, index, label = self.session.stairs_view()
            self.panel.set_stairs(speeds, index, label)

    def ramp_note(self) -> Optional[str]:
        return self.session.ramp_note() if self.session else None

    def loop_changed(self) -> None:
        if self.active:
            self.session.loop_changed(self.win.timeline.loop)

    def start_ramp(self) -> None:
        if not self.active:
            return
        if self.ramp:                         # el mismo botón la para
            self._stop_ramp()
            return
        self.session.begin_ramp(self.win.timeline.loop)
        self.panel.set_ramp_running(True)
        self._show_speed()
        self._show_stairs()
        self._play(count_in=True)

    def _stop_ramp(self) -> None:
        self.session.end_ramp(self.win.timeline.loop)
        self.panel.set_ramp_running(False)
        self._show_stairs()
        self.win._update_speed_ui()

    def _skip(self) -> None:
        if self.active and self.session.skip():
            self._show_speed()
            self._show_stairs()

    def restart_ramp(self) -> None:
        """La subida (si está en marcha) vuelve a su primer escalón."""
        self._restart()

    def _restart(self) -> None:
        if self.active and self.session.restart(self.win.timeline.loop):
            self._show_speed()
            self._show_stairs()

    # ------------------------------------------------------------------ transporte
    def position(self) -> float:
        return self.session.position(self._buffered()) if self.session else 0.0

    @property
    def playing(self) -> bool:
        return bool(self.session and self.session.playing)

    def seek(self, t: float) -> None:
        if not self.session:
            return
        self.session.seek(t)
        t = self.position()
        if self.show_video:
            self.win.player.setPosition(int(t * 1000))
        self.win._advance(t)

    def toggle(self) -> None:
        if self.playing:
            self.pause()
        else:
            self._play(count_in=self.count_in)

    def pause(self) -> None:
        self.session.pause()
        if self.sink:
            self.sink.stop()
        self.win.player.pause()
        self.win._update_play_icon()

    def _play(self, count_in: bool) -> None:
        w = self.win
        clicks, bar = self._count_in_clicks() if count_in else (None, 0.0)
        self.session.play(w.timeline.loop, clicks, bar, self._buffered())
        if self.sink:
            self.sink.start()
        w.timeline.resume_follow()
        w._update_play_icon()
        self._tick()

    def _count_in_clicks(self):
        """Los clics del compás de cuenta atrás con el sonido de cada pulso de los ajustes del clic."""
        a = self.win.analysis
        g = a.grid if a else None
        if not g:
            return None, 0.0
        s = self.win._click_settings()

        def sound_at(k: int) -> str:
            cell = s.at(k, 0) if s is not None else None
            return cell.sound if cell and cell.sound != clickmod.SILENCE else "clic"
        return self.session.count_in(g.bpm, g.beats_per_bar, sound_at)

    # ------------------------------------------------------------------ reloj
    def _tick(self) -> None:
        if not self.active or self.session is None:
            return
        w, e = self.win, self.engine
        tk = self.session.tick(self._buffered())
        w._advance(tk.position)
        if tk.laps and self.ramp:
            if tk.stepped:
                self._show_speed()
            self._show_stairs()
        if tk.ended:
            if w.repeat_all and not w.timeline.loop:
                e.seek(0.0); e.play()
            else:
                self.pause()
                if self.ramp:
                    self._stop_ramp()
            return
        self._sync_video(tk.position)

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
