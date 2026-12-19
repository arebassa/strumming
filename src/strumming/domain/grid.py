"""Estimación de cuadrícula y cuantización del patrón de rasgueo."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Optional

import numpy as np

from .models import DOWN, FANTASMA, Grid, SONORO, Strum, UP


def _fit_period(times: np.ndarray, lo: float = 0.07, hi: float = 0.6):
    """Periodo base P y fase t0 de la rejilla que mejor encaja con los eventos.

    Si los eventos caen en múltiplos de P, también encajan igual de bien P/2, P/3…
    (subarmónicos). Se elige el periodo MÁS LARGO entre los máximos locales que
    puntúan casi igual que el mejor, para no partir cada rasgueo en dos posiciones.
    """
    Ps = np.arange(lo, hi, 0.001)
    scores = np.array([abs(np.exp(2j * np.pi * times / P).sum()) for P in Ps])
    top = scores.max()
    peaks = [i for i in range(len(Ps))
             if scores[i] >= 0.9 * top
             and scores[i] >= scores[max(i - 1, 0)] and scores[i] >= scores[min(i + 1, len(Ps) - 1)]]
    P = float(Ps[max(peaks)])
    t0 = float(np.angle(np.exp(2j * np.pi * times / P).sum()) / (2 * np.pi) * P)
    # refinado por mínimos cuadrados: t = t0 + n*P
    for _ in range(3):
        n = np.round((times - t0) / P)
        A = np.vstack([np.ones_like(n), n]).T
        (t0, P), *_ = np.linalg.lstsq(A, times, rcond=None)
    return float(P), float(t0)


def estimate_grid(strums: list[Strum], beats_per_bar: int = 4,
                  max_bpm: float = 160.0) -> Optional[Grid]:
    """Estima BPM, subdivisiones y primer pulso. None si hay pocos datos.

    Hay una ambigüedad de octava inherente (¿corcheas o semicorcheas?); se elige
    la que deja el BPM <= `max_bpm`, y el usuario puede ajustarla.
    """
    if len(strums) < 8:
        return None
    times = np.array([s.time for s in strums])
    P, t0 = _fit_period(times)
    subs = 2
    while 60.0 / (subs * P) > max_bpm:
        subs *= 2
    beat = subs * P
    slots_bar = beats_per_bar * subs
    # compás: la posición del compás con más rasgueos sonoros hacia abajo es el "1"
    tmp = Grid(bpm=60.0 / beat, beats_per_bar=beats_per_bar, first_beat=t0, subdivisions=subs)
    votes = Counter()
    for s, k in zip(strums, assign_slots(strums, tmp)):
        if s.kind == SONORO and s.direction == DOWN:
            votes[k % slots_bar] += 1
    k0 = votes.most_common(1)[0][0] if votes else 0
    first = t0 + k0 * P
    while first - slots_bar * P >= 0:
        first -= slots_bar * P
    return Grid(bpm=round(60.0 / beat, 2), beats_per_bar=beats_per_bar,
                first_beat=float(first), subdivisions=subs)


SLOT_NAMES = {
    1: ["{b}"],
    2: ["{b}", "y"],
    3: ["{b}", "y", "a"],
    4: ["{b}", "e", "y", "a"],
}


def slot_label(grid: Grid, pos: int) -> str:
    beat, sub = divmod(pos, grid.subdivisions)
    names = SLOT_NAMES.get(grid.subdivisions, ["{b}"] + [str(i) for i in range(1, grid.subdivisions)])
    return names[sub].format(b=beat + 1)


@dataclass
class Slot:
    bar: int
    pos: int          # posición dentro del compás
    strum: Strum
    dt: float         # error de cuantización (s)


def assign_slots(strums: list[Strum], grid: Grid) -> list[int]:
    """Índice de posición (entero, desde `first_beat`) de cada rasgueo.

    Sigue la deriva del tempo: el índice se acumula de un rasgueo al siguiente
    según el intervalo entre ellos y un periodo local adaptativo. Una cuadrícula
    lineal global desalinea la paridad abajo/arriba en cuanto el pulso fluctúa.
    """
    nominal = grid.beat_s / grid.subdivisions
    P = nominal
    # rasgueo continuo: la mano alterna abajo/arriba casi siempre -> la dirección
    # fija la paridad del salto entre posiciones (impar si cambia, par si no)
    pairs = [(a.direction, b.direction) for a, b in zip(strums[:-1], strums[1:])
             if a.direction and b.direction]
    continuous = bool(pairs) and sum(a != b for a, b in pairs) / len(pairs) >= 0.85
    out: list[int] = []
    prev_t = None
    prev_d = None
    since = 0      # posiciones avanzadas desde el último rasgueo CON dirección
    for s in strums:
        m = 0
        if prev_t is None:
            n = int(round((s.time - grid.first_beat) / nominal))
        else:
            dt = s.time - prev_t
            m = max(1, int(round(dt / P)))
            if continuous and prev_d and s.direction:
                # la dirección fija la paridad del salto; el candidato más cercano a
                # dt/P gana. Un salto 0 (misma dirección, muy seguido) es un movimiento
                # partido en dos: comparte posición en vez de desplazar todo lo siguiente.
                # La paridad cuenta desde el último rasgueo con dirección: los que solo se
                # oyeron (sin dirección) en medio ya han avanzado `since` posiciones.
                x = dt / P
                want = 1 if prev_d != s.direction else 0
                cands = [c for c in range((want - since) % 2, int(x) + 4, 2)]
                m = min(cands, key=lambda c: abs(c - x))
            n = out[-1] + m
            local = dt / m if m else P
            if m and abs(local - P) < 0.3 * P:
                P = min(max(0.8 * P + 0.2 * local, 0.75 * nominal), 1.25 * nominal)
        out.append(n)
        prev_t = s.time
        if s.direction:
            prev_d, since = s.direction, 0
        else:
            since += m
    return out


def quantize(strums: list[Strum], grid: Grid) -> list[Slot]:
    spb = grid.beats_per_bar * grid.subdivisions
    step = grid.beat_s / grid.subdivisions
    order = sorted(strums, key=lambda s: s.time)
    idx = assign_slots(order, grid)
    base = bar_base(idx, grid)
    out = [Slot(k // spb - base, k % spb, s, s.time - (grid.first_beat + k * step))
           for s, k in zip(order, idx)]
    return [sl for sl in out if sl.bar >= 0] if grid.anchored else out   # lo anterior al inicio fijado no cuenta


def bar_base(idx, grid: Grid) -> int:
    """Compás (índice absoluto) que se numera como 1.

    Con el inicio fijado por el usuario es el que empieza en `first_beat`; si no,
    el primero que tiene rasgueos.
    """
    if grid.anchored or not len(idx):
        return 0
    return int(min(idx)) // (grid.beats_per_bar * grid.subdivisions)


def pattern_symbol(s: Optional[Strum]) -> str:
    if s is None:
        return "·"
    arrow = {DOWN: "↓", UP: "↑", None: "?"}[s.direction]
    return arrow if s.kind == SONORO else f"({arrow})"


def bar_pattern(slots: list[Slot], grid: Grid, bar: int) -> list[Optional[Strum]]:
    spb = grid.beats_per_bar * grid.subdivisions
    row: list[Optional[Strum]] = [None] * spb
    for sl in slots:
        if sl.bar == bar:
            cur = row[sl.pos]
            if cur is None or not (cur.kind == SONORO and sl.strum.kind == FANTASMA):
                row[sl.pos] = sl.strum   # si comparten posición, gana el sonoro
    return row


def dominant_pattern(slots: list[Slot], grid: Grid) -> list[Optional[Strum]]:
    """El patrón que más se repite.

    En cada posición del compás: hay rasgueo si aparece en >=40 % de los compases;
    su dirección es la más frecuente, y es sonoro si suena en la mayoría de ellos.
    """
    spb = grid.beats_per_bar * grid.subdivisions
    per_pos: list[list[Strum]] = [[] for _ in range(spb)]
    bars = {sl.bar for sl in slots}
    for sl in slots:
        per_pos[sl.pos].append(sl.strum)
    n = max(len(bars), 1)
    row: list[Optional[Strum]] = []
    for items in per_pos:
        if not items or len(items) / n < 0.4:
            row.append(None)
            continue
        d = Counter(s.direction for s in items).most_common(1)[0][0]
        sounded = sum(s.kind == SONORO for s in items) / len(items)
        row.append(Strum(0.0, SONORO if sounded >= 0.5 else FANTASMA, d))
    return row


def format_pattern(row: list[Optional[Strum]], grid: Grid) -> tuple[str, str]:
    """Devuelve (línea de subdivisiones, línea de símbolos), alineadas."""
    labels = [slot_label(grid, i) for i in range(len(row))]
    syms = [pattern_symbol(s) for s in row]
    w = max(len(x) for x in labels + syms)
    return (" ".join(x.center(w) for x in labels), " ".join(x.center(w) for x in syms))


def bar_spans(slots: list[Slot], grid: Grid) -> dict[int, tuple[float, float]]:
    """(inicio, fin) en segundos de cada compás que tiene rasgueos.

    Se deducen de los propios rasgueos (no de la cuadrícula ideal) para seguir la
    deriva del tempo: el inicio es la mediana de `tiempo - posición*paso`.
    """
    spb = grid.beats_per_bar * grid.subdivisions
    step = grid.beat_s / grid.subdivisions
    starts: dict[int, list[float]] = {}
    for sl in slots:
        starts.setdefault(sl.bar, []).append(sl.strum.time - sl.pos * step)
    bars = sorted(starts)
    st = {b: max(0.0, float(np.median(starts[b]))) for b in bars}  # el vídeo puede empezar a mitad de compás
    out = {}
    for i, b in enumerate(bars):
        nominal_end = st[b] + spb * step
        end = min(st[bars[i + 1]], nominal_end * 1.0 + 0.25 * spb * step) if i + 1 < len(bars) else nominal_end
        out[b] = (st[b], max(end, st[b] + step))
    return out


def bar_at(spans: dict[int, tuple[float, float]], t: float) -> Optional[int]:
    """Compás que contiene el instante t (o el último que ya empezó)."""
    best = None
    for b, (a, e) in spans.items():
        if a <= t + 1e-6:
            best = b
        if a <= t < e:
            return b
    return best


def running_median(x: np.ndarray, size: int = 9) -> np.ndarray:
    """Mediana móvil de ventana impar `size`; los bordes repiten el último valor (igual que scipy `median_filter(mode="nearest")`)."""
    h = size // 2
    padded = np.pad(np.asarray(x, dtype=float), h, mode="edge")
    return np.median(np.lib.stride_tricks.sliding_window_view(padded, size), axis=1)


def slot_timeline(strums: list[Strum], grid: Grid, duration: float):
    """Tiempo real de cada posición de la cuadrícula, siguiendo la deriva del tempo.

    Devuelve (k_min, tiempos) con tiempos[j] = instante de la posición k_min + j.
    Una cuadrícula a tempo fijo se separa de lo que suena en cuanto el pulso
    fluctúa (en un vídeo real, 0,4 s a los 22 s), así que el desfase de cada
    posición respecto a la rejilla nominal se estima con los propios rasgueos
    (mediana móvil) y se interpola.
    """
    step = grid.beat_s / grid.subdivisions
    spb = grid.beats_per_bar * grid.subdivisions
    order = sorted(strums, key=lambda s: s.time)
    idx = np.array(assign_slots(order, grid)) if order else np.array([], dtype=int)
    k_lo = int(np.floor(-grid.first_beat / step)) - spb
    k_hi = int(np.ceil((duration - grid.first_beat) / step)) + spb
    if len(idx):
        k_lo, k_hi = min(k_lo, int(idx.min()) - spb), max(k_hi, int(idx.max()) + spb)
    ks = np.arange(k_lo, k_hi + 1)
    nominal = grid.first_beat + ks * step
    if not len(idx):
        return k_lo, nominal
    t = np.array([s.time for s in order])
    off = t - (grid.first_beat + idx * step)
    uk = np.unique(idx)
    uo = np.array([off[idx == k].mean() for k in uk])
    uo = running_median(uo, 9)
    offs = np.interp(ks, uk, uo)  # fuera del rango de datos se mantiene el último desfase
    times = nominal + offs
    return k_lo, np.maximum.accumulate(times)  # monótono


@dataclass
class BeatPosition:
    bar: int        # compás (1 = el primero con rasgueos, igual que la lista; <1 antes de él)
    beat: int       # pulso dentro del compás, desde 1
    sub: int        # subdivisión dentro del pulso, desde 0
    k: int          # índice absoluto de la posición
    since: float    # segundos desde que empezó esta posición
    phase: float    # 0..1 dentro de la posición
    section: Optional[str] = None   # nombre de la sección en la que cae (lo pone quien dibuja la superposición)


def position_at(kmin: int, ktimes, grid: Grid, base: int, t: float) -> Optional[BeatPosition]:
    """Posición de la cuadrícula (compás, pulso, subdivisión) en el instante t.

    Usa la misma `slot_timeline` que la línea de tiempo, así que sigue la deriva
    del tempo y numera los compases igual que la lista.
    """
    n = len(ktimes)
    if n < 2 or t < ktimes[0] or t >= ktimes[-1]:
        return None
    j = int(np.searchsorted(ktimes, t, side="right")) - 1
    k = kmin + j
    if grid.anchored and k < 0:
        return None          # el metrónomo empieza donde el usuario lo indicó
    width = max(float(ktimes[j + 1] - ktimes[j]), 1e-6)
    spb, subs = grid.beats_per_bar * grid.subdivisions, grid.subdivisions
    pos = k % spb
    since = float(t - ktimes[j])
    return BeatPosition(bar=k // spb - base + 1, beat=pos // subs + 1, sub=pos % subs, k=k,
                        since=since, phase=min(1.0, since / width))
