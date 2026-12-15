"""Sesión de Práctica: las reglas de la subida progresiva, la mezcla y el transporte sobre un motor `LivePlayer`.

No sabe nada de ventanas ni de la salida de sonido: quien la usa (la GUI) le dice cuánto audio hay en cola, cuál es el bucle
marcado y cuándo pasa el tiempo (`tick`), y ella decide qué cambia (velocidad, vuelta, final). Así se prueba sin Qt."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

from ..domain.practice import MixState, StairPlan, Stairs, StemSet
from .live_player import LivePlayer

MIN_SPEED, MAX_SPEED = 0.25, 1.5
DEFAULT_SPEED = 0.7


@dataclass(frozen=True)
class Tick:
    position: float          # posición audible (s del original)
    laps: int                # vueltas completadas desde el tick anterior
    ended: bool              # el audio llegó al final (sin bucle)
    stepped: bool            # cambió la velocidad por completar una vuelta


class PracticeSession:
    def __init__(self, engine: LivePlayer, stems: StemSet, saved: Optional[dict] = None):
        saved = saved or {}
        self.engine, self.stems = engine, stems
        self.mix = MixState.from_dict(saved.get("mix", {}), stems.present)
        self.plan = StairPlan.from_dict(saved.get("plan", {}))
        self.stairs = Stairs(self.plan)
        self.ramp = False
        self.speed = DEFAULT_SPEED
        self._wraps = engine.wraps

    # ------------------------------------------------------------------ estado
    def state(self) -> dict:
        return {"mix": self.mix.to_dict(), "plan": self.plan.to_dict()}

    def start(self, position: float, speed_pct: int, loop, clicks: list) -> None:
        """Deja el motor listo: velocidad (la actual de la ventana, o 70 % si estaba al 100 %), mezcla, clic y posición."""
        self.speed = max(MIN_SPEED, min(MAX_SPEED, speed_pct / 100)) if speed_pct != 100 else DEFAULT_SPEED
        self.engine.set_speed(self.speed)
        self.engine.set_gains(self.mix.gains())
        self.engine.set_clicks(clicks)
        self.engine.set_loop(self.effective_loop(loop))
        self.engine.seek(position)
        self._wraps = self.engine.wraps

    # ------------------------------------------------------------------ mezcla
    def set_stem(self, name: str, on: bool, volume: int) -> bool:
        if name not in self.mix.channels:
            return False
        self.mix.set_on(name, on); self.mix.set_volume(name, volume)
        self.engine.set_gains(self.mix.gains())
        return True

    def toggle_solo(self, name: str) -> Optional[str]:
        """Alterna «solo este». Devuelve el canal en solitario (o None)."""
        self.mix.toggle_solo(name)
        self.engine.set_gains(self.mix.gains())
        return self.mix.solo

    def set_clicks(self, events: list) -> None:
        self.engine.set_clicks(events)

    # ------------------------------------------------------------------ velocidad y escalones
    @property
    def speed_pct(self) -> int:
        return int(round(self.speed * 100))

    def apply_speed(self, pct: int) -> None:
        self.speed = max(0.1, pct / 100)
        self.engine.set_speed(self.speed)

    def edit_speed(self, pct: int) -> None:
        """Velocidad cambiada a mano: deja la subida si la había."""
        if self.ramp:
            self.ramp = False
        self.apply_speed(pct)

    def set_plan(self, plan: StairPlan) -> None:
        self.plan = plan
        if not self.ramp:
            self.stairs = Stairs(plan)

    def stairs_view(self) -> tuple[list, int, str]:
        """(velocidades, escalón actual o -1, texto de la escalera)."""
        s = self.stairs
        if self.ramp:
            return s.speeds, s.index, s.label()
        return s.speeds, -1, f"{len(s.speeds)} escalones: {s.speeds[0]} % → {s.speeds[-1]} %"

    def ramp_note(self) -> Optional[str]:
        return f"escalón {self.stairs.index + 1}/{len(self.stairs.speeds)}" if self.ramp else None

    def effective_loop(self, user_loop):
        """El bucle marcado o, durante la subida sin bucle, la canción entera (una vuelta)."""
        if user_loop:
            return user_loop
        return (0.0, self.engine.duration) if self.ramp else None

    def loop_changed(self, user_loop) -> None:
        loop = self.effective_loop(user_loop)
        self.engine.set_loop(loop)
        if loop and not (loop[0] <= self.position() < loop[1]):
            self.engine.seek(loop[0])

    def begin_ramp(self, user_loop) -> None:
        """Empieza la subida desde el primer escalón, al principio de la vuelta."""
        self.stairs = Stairs(self.plan)
        self.ramp = True
        self.apply_speed(self.stairs.pct)
        loop = self.effective_loop(user_loop)
        self.engine.set_loop(loop)
        self.engine.seek(loop[0])
        self._wraps = self.engine.wraps

    def end_ramp(self, user_loop) -> None:
        self.ramp = False
        if not user_loop:
            self.engine.set_loop(None)

    def skip(self) -> bool:
        if not self.ramp:
            return False
        self.apply_speed(self.stairs.skip())
        return True

    def restart(self, user_loop) -> bool:
        if not self.ramp:
            return False
        self.apply_speed(self.stairs.restart())
        self.engine.seek(self.effective_loop(user_loop)[0])
        self._wraps = self.engine.wraps
        return True

    # ------------------------------------------------------------------ transporte
    def position(self, buffered_s: float = 0.0) -> float:
        """Posición que se oye ahora: la del motor menos lo que aún está en cola de la salida de sonido."""
        return max(0.0, self.engine.position - buffered_s * self.engine.speed)

    @property
    def playing(self) -> bool:
        return self.engine.playing

    def seek(self, t: float) -> None:
        self.engine.seek(t)

    def pause(self) -> None:
        self.engine.pause()

    def play(self, user_loop, count_in_clicks: Optional[list] = None, bar_s: float = 0.0, buffered_s: float = 0.0) -> None:
        loop = self.effective_loop(user_loop)
        if loop and not (loop[0] <= self.position(buffered_s) < loop[1]):
            self.engine.seek(loop[0])
        if count_in_clicks:
            self.engine.count_in(count_in_clicks, bar_s)
        self.engine.play()

    def count_in(self, bpm: float, beats_per_bar: int, sound_at: Callable[[int], str]) -> tuple[list, float]:
        """Un compás de clics al tempo de la cuadrícula y a la velocidad actual: ([(retraso, sonido, fuerza)], duración)."""
        beat_real = 60.0 / bpm / self.speed
        clicks = [(k * beat_real, sound_at(k), 100 if k == 0 else 80) for k in range(beats_per_bar)]
        return clicks, beats_per_bar * beat_real

    def tick(self, buffered_s: float = 0.0) -> Tick:
        """Mira el motor: vueltas completadas (y el escalón que sigue) y si terminó."""
        e = self.engine
        laps, self._wraps = e.wraps - self._wraps, e.wraps
        stepped = False
        if self.ramp:
            for _ in range(laps):
                pct = self.stairs.lap_done()
                if pct != self.speed_pct:
                    self.apply_speed(pct)
                    stepped = True
        return Tick(self.position(buffered_s), laps, e.ended, stepped)
