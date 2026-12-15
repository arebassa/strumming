"""Cambios de acorde y tramos de acorde (lógica pura, sin interfaz). Ver ADR 0002."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np

from .models import Chord

NC = "N.C."
MIN_GAP = 0.05          # dos cambios a menos de esto se consideran el mismo

COMMON = ["C", "D", "E", "F", "G", "A", "B",
          "Am", "Bm", "Cm", "Dm", "Em", "Fm", "Gm",
          "A7", "B7", "C7", "D7", "E7", "G7",
          "Am7", "Dm7", "Em7", "Cmaj7", "Fmaj7", "Gmaj7",
          "Csus2", "Dsus2", "Dsus4", "Asus2", "Asus4", "Esus4",
          "Cadd9", "G/B", "D/F#", "C/G", "F#m", "Bb", "Eb", "Ab", NC]


@dataclass
class Segment:
    index: int                 # posición entre TODOS los cambios ordenados
    start: float
    end: float
    name: Optional[str]
    n: int = 0                 # número de tramo (desde 1) contando solo los posteriores al inicio; 0 si es previo
    prior: bool = False        # anterior al inicio de la canción fijado por el usuario

    @property
    def label(self) -> str:
        if self.prior:
            return self.name or "antes del inicio"
        return self.name or f"Acorde {self.n}"


def sorted_chords(chords: list[Chord]) -> list[Chord]:
    return sorted(chords, key=lambda c: c.time)


def auto_start(strums, chords: list[Chord]) -> float:
    """Inicio automático: lo primero que ocurre (primer rasgueo o primer cambio de acorde); 0 si no hay nada."""
    cands = [min(s.time for s in strums)] if strums else []
    if chords:
        cands.append(min(c.time for c in chords))
    return float(min(cands)) if cands else 0.0


def effective_start(start: Optional[float], strums, chords: list[Chord]) -> float:
    return float(start) if start is not None else auto_start(strums, chords)


def first_valid(chords: list[Chord], start: Optional[float]) -> int:
    """Índice (entre los ordenados) del primer cambio que no es anterior al inicio fijado."""
    if start is None:
        return 0
    return sum(1 for c in chords if c.time < start - 1e-6)


def segments(chords: list[Chord], duration: float, start: Optional[float] = None, include_prior: bool = False) -> list[Segment]:
    """Tramos entre cambios. El último llega al final del vídeo.

    Con el inicio fijado (`start`), los cambios anteriores a él quedan fuera (o, con `include_prior`,
    se devuelven marcados como `prior`); lo anterior a la primera marca posterior cuenta como sin acorde
    y no es un tramo."""
    cs = sorted_chords(chords)
    k0 = first_valid(cs, start)
    out = []
    for i, c in enumerate(cs):
        if i < k0 and not include_prior:
            continue
        end = cs[i + 1].time if i + 1 < len(cs) else max(duration, c.time)
        out.append(Segment(i, c.time, end, c.name, n=0 if i < k0 else i - k0 + 1, prior=i < k0))
    return out


def segment_at(chords: list[Chord], duration: float, t: float, start: Optional[float] = None) -> Optional[Segment]:
    """Tramo que contiene t; None si t es anterior a la primera marca válida (sin acorde)."""
    cur = None
    for sg in segments(chords, duration, start):
        if sg.start <= t + 1e-6:
            cur = sg
        else:
            break
    return cur


def next_segment(chords: list[Chord], duration: float, t: float, start: Optional[float] = None) -> Optional[Segment]:
    segs = segments(chords, duration, start)
    cur = segment_at(chords, duration, t, start)
    i = 0 if cur is None else segs.index(cur) + 1
    return segs[i] if i < len(segs) else None


def snap_time(t: float, kmin: int, ktimes) -> float:
    """Instante de la posición de la cuadrícula más cercana a t (t si no hay cuadrícula)."""
    if ktimes is None or len(ktimes) == 0:
        return t
    kt = np.asarray(ktimes, dtype=float)
    j = int(np.searchsorted(kt, t))
    cands = [kt[x] for x in (j - 1, j) if 0 <= x < len(kt)]
    return float(min(cands, key=lambda x: abs(x - t))) if cands else t


FOLLOW_TOL = 0.045            # un cambio a menos de esto (s) de un pulso se considera puesto en él


def follow_beats(chords: list[Chord], beat_times, tol: float = FOLLOW_TOL) -> list:
    """Instantes de los cambios (en el orden de `sorted_chords`) tras pegar al pulso los que están a menos de `tol` s de uno.

    No toca los demás, ni los que al moverse quedarían a menos de MIN_GAP de otro cambio. Devuelve la lista completa de instantes."""
    cs = sorted_chords(chords)
    times = [c.time for c in cs]
    if beat_times is None or len(beat_times) == 0:
        return times
    bt = np.asarray(beat_times, dtype=float)
    for i, t in enumerate(times):
        j = int(np.searchsorted(bt, t))
        cands = [bt[x] for x in (j - 1, j) if 0 <= x < len(bt)]
        b = float(min(cands, key=lambda x: abs(x - t)))
        if b == t or abs(b - t) > tol:
            continue
        if any(abs(o - b) < MIN_GAP for k, o in enumerate(times) if k != i):
            continue
        times[i] = b
    return times


def shift_by_beats(chords: list[Chord], i: int, direction: int, cascade: bool, beat_times,
                   duration: float) -> Optional[list]:
    """Instantes nuevos tras mover el cambio `i` al pulso de la izquierda (-1) o de la derecha (+1).

    Si está entre dos pulsos va al más próximo en esa dirección; si ya está en uno, al vecino. Con `cascade` se mueven igual
    (los mismos pulsos y fracciones de pulso) todos los cambios posteriores, así conservan su posición relativa.
    Devuelve la lista completa de instantes (en el orden de `chords`, que debe ir ordenado) o None si no se puede:
    no hay cuadrícula, el cambio rebasaría a su vecino (sin cascada), o se saldría del vídeo."""
    bt = np.asarray(beat_times, dtype=float)
    if len(bt) < 2 or not (0 <= i < len(chords)) or direction not in (-1, 1):
        return None
    idx = np.arange(len(bt), dtype=float)
    t = np.array([c.time for c in chords])
    p = np.interp(t, bt, idx)
    if not (bt[0] <= t[i] <= bt[-1]):
        return None
    eps = 0.02
    f = p[i]
    target = (np.floor(f + eps) if f - np.floor(f) > eps else f - 1) if direction < 0 else \
             (np.ceil(f - eps) if np.ceil(f) - f > eps else f + 1)
    delta = float(target - f)
    moved = range(i, len(chords)) if cascade else [i]
    out = list(t)
    for j in moved:
        q = p[j] + delta
        if q < 0 or q > len(bt) - 1:
            return None
        out[j] = float(np.interp(q, idx, bt))
    lo = out[i - 1] + MIN_GAP if i > 0 else 0.0
    hi = (out[moved[-1] + 1] - MIN_GAP) if moved[-1] + 1 < len(chords) else duration
    if out[i] < lo or out[moved[-1]] > hi:
        return None
    return out


def add_change(chords: list[Chord], t: float) -> Optional[Chord]:
    """Añade un cambio; si ya hay uno a menos de MIN_GAP no hace nada y devuelve None."""
    if any(abs(c.time - t) < MIN_GAP for c in chords):
        return None
    c = Chord(time=float(t))
    chords.append(c)
    chords.sort(key=lambda c: c.time)
    return c


def suggestions(chords: list[Chord]) -> list[str]:
    """Orden de sugerencias: primero los acordes ya usados en la canción (el más reciente
    —por posición en el vídeo— antes) y luego los comunes que faltan."""
    used: list[str] = []
    for c in reversed(sorted_chords(chords)):
        if c.name and c.name not in used:
            used.append(c.name)
    return used + [x for x in COMMON if x not in used]


def next_unnamed(chords: list[Chord], index: int, start: Optional[float] = None) -> Optional[int]:
    """Índice del siguiente tramo sin asignar después de `index` (da la vuelta al final)."""
    cs = sorted_chords(chords)
    k0 = first_valid(cs, start)
    valid = list(range(k0, len(cs)))
    if not valid:
        return None
    pos = valid.index(index) if index in valid else -1
    for step in range(1, len(valid) + 1):
        j = valid[(pos + step) % len(valid)]
        if not cs[j].name:
            return j
    return None


def place_first_chord(chords: list[Chord], t: float, reuse_within: float = 0.3) -> Chord:
    """Pone el primer acorde en el inicio `t`: reutiliza el primer cambio que haya entre t y t+reuse_within
    (lo mueve a t) o, si no hay, crea uno."""
    near = [c for c in sorted_chords(chords) if t - 1e-6 <= c.time <= t + reuse_within]
    if near:
        near[0].time = float(t)
        chords.sort(key=lambda c: c.time)
        return near[0]
    c = Chord(time=float(t))
    chords.append(c)
    chords.sort(key=lambda c: c.time)
    return c


def glue_to_beats(chords: list[Chord], beat_times, tol: float = FOLLOW_TOL) -> bool:
    """Pega a su pulso los cambios que están a pocos milisegundos de uno (modifica `chords`, que queda ordenada).
    Devuelve si movió alguno."""
    if not chords or beat_times is None:
        return False
    cs = sorted_chords(chords)
    new = follow_beats(chords, beat_times, tol)
    if all(abs(c.time - t) < 1e-9 for c, t in zip(cs, new)):
        return False
    for c, t in zip(cs, new):
        c.time = t
    chords.sort(key=lambda c: c.time)
    return True


def remove_before(chords: list[Chord], start: Optional[float]) -> list[Chord]:
    """Borra de `chords` los cambios anteriores al inicio de la canción y los devuelve."""
    if start is None:
        return []
    prior = [c for c in chords if c.time < start - 1e-6]
    for c in prior:
        chords.remove(c)
    return prior


def free_time(chords: list[Chord], t: float, duration: float, snap=None, fallback_exact: bool = False) -> Optional[float]:
    """Instante en el que se puede añadir un cambio pedido en `t` (ajustado con `snap` si se da), o None si ya hay uno ahí.

    `fallback_exact`: si el instante ajustado está ocupado, se usa `t` tal cual en vez de rechazarlo."""
    t0 = max(0.0, min(t, duration))
    ts = snap(t) if snap else t
    ts = max(0.0, min(ts, duration))
    taken = lambda x: any(abs(c.time - x) < MIN_GAP for c in chords)
    if taken(ts) and fallback_exact:
        ts = t0
    return None if taken(ts) else ts

