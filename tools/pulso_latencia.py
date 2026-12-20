#!/usr/bin/env python3
"""Mide la latencia de ida y vuelta de una tarjeta de audio con un cable de la salida a la entrada y la compara con la que declara.

Para qué: el modo «Pulso» da por buena la latencia que declara la tarjeta (más la «Corrección (ms)»). Esta comprobación dice cuánto se
desvía de la real y cuánto varía entre arranques (ADR 0005).

Uso:
    venv/bin/python tools/pulso_latencia.py                              lista las tarjetas con entrada y salida
    venv/bin/python tools/pulso_latencia.py "Nombre de la tarjeta" [entrada] [arranques]

Conecta con un cable la salida de la tarjeta a la entrada que vas a usar (la guitarra, desconectada) y baja el volumen de salida si el
cable hace que sature. Cada arranque abre la corriente, manda unos pitidos cortos y mide cuánto tardan en volver."""
from __future__ import annotations

import statistics
import sys
import time
from pathlib import Path
from typing import Callable, Optional

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

IMPULSES = 8                 # pitidos por arranque
GAP_S = 0.5                  # entre un pitido y el siguiente
FIRST_S = 0.4                # hasta el primero (la corriente tarda un poco en estabilizarse)
WINDOW_S = 0.25              # lo que se espera a que vuelva cada pitido
OK_DIFF_MS, OK_SPREAD_MS = 2.0, 1.0


def burst(sr: int) -> np.ndarray:
    """Un pitido de 3 ms con el ataque en la primera muestra (que sea fácil ver cuándo empieza)."""
    t = np.arange(int(0.003 * sr)) / sr
    return (0.6 * np.sin(2 * np.pi * 2000 * t + 0.5) * np.exp(-t / 0.0006)).astype(np.float32)


def delays_ms(recorded: np.ndarray, starts: list, sr: int, rel: float = 0.2) -> list:
    """Para cada pitido (la muestra en la que salió), los ms hasta que llega a la entrada; None si no vuelve nada."""
    out = []
    for s in starts:
        seg = np.abs(recorded[s: s + int(WINDOW_S * sr)])
        if seg.size == 0 or float(seg.max()) < 0.01:
            out.append(None)
        else:
            out.append(float(np.argmax(seg >= rel * float(seg.max()))) / sr * 1000.0)
    return out


def run_once(duplex, card: str, channel: int, wait: Callable = None) -> tuple:
    """Un arranque: (latencia declarada en ms, los retardos medidos en ms)."""
    wait = wait or (lambda stream, s: time.sleep(s))
    state = {"pos": 0, "rec": [], "sr": 0, "wave": None}
    starts: list = []

    def callback(guitar, frames, glitch):
        out = np.zeros(frames, np.float32)
        pos, wave = state["pos"], state["wave"]
        if guitar is not None:
            state["rec"].append(np.asarray(guitar, np.float32).copy())
        if wave is not None:
            sr = state["sr"]
            for k in range(IMPULSES):
                s = int((FIRST_S + k * GAP_S) * sr)
                if s + len(wave) > pos and s < pos + frames:               # el pitido cae (en parte) en este bloque
                    a, b = max(s, pos), min(s + len(wave), pos + frames)
                    out[a - pos: b - pos] = wave[a - s: b - s]
                    if s >= pos and s not in starts:
                        starts.append(s)
        state["pos"] = pos + frames
        return out

    stream = duplex.open(card, channel, callback)
    state["sr"] = int(stream.sample_rate); state["wave"] = burst(state["sr"])
    stream.start()
    try:
        wait(stream, FIRST_S + IMPULSES * GAP_S + WINDOW_S + 0.2)
    finally:
        stream.stop(); stream.close()
    recorded = np.concatenate(state["rec"]) if state["rec"] else np.zeros(0, np.float32)
    return float(stream.latency) * 1000.0, delays_ms(recorded, sorted(starts), state["sr"])


def verdict(declared: float, runs: list) -> str:
    means = [statistics.fmean(r) for r in runs]
    mean, spread = statistics.fmean(means), (max(means) - min(means)) if len(means) > 1 else 0.0
    diff = mean - declared
    if abs(diff) <= OK_DIFF_MS and spread <= OK_SPREAD_MS:
        return f"La latencia que declara la tarjeta basta (diferencia {diff:+.1f} ms, variación entre arranques {spread:.1f} ms): corrección 0."
    if spread <= OK_SPREAD_MS:
        return (f"La latencia medida es estable pero difiere {diff:+.1f} ms de la declarada: pon {diff:+.1f} en «Corrección (ms)» "
                f"(variación entre arranques {spread:.1f} ms).")
    return (f"La latencia cambia {spread:.1f} ms entre arranques (más de {OK_SPREAD_MS:g} ms): una corrección fija no basta; "
            "se propone «Calibrar con cable» como fase aparte.")


def report(card: str, channel: int, declared: float, runs: list, sr: Optional[int] = None) -> str:
    lines = [f"Tarjeta «{card}», entrada {channel + 1}" + (f", {sr} Hz" if sr else ""), f"Declarada (ida y vuelta): {declared:.2f} ms"]
    for i, r in enumerate(runs, 1):
        lines.append(f"Arranque {i}: {statistics.fmean(r):.2f} ms (entre pitidos, de {min(r):.2f} a {max(r):.2f})")
    means = [statistics.fmean(r) for r in runs]
    lines.append(f"Medida: media {statistics.fmean(means):.2f} ms · de {min(means):.2f} a {max(means):.2f} entre arranques")
    lines.append(verdict(declared, runs))
    return "\n".join(lines)


def main(argv: list) -> int:
    from strumming.adapters.portaudio_duplex import PortAudioDuplex
    from strumming.application.errors import AudioError

    duplex = PortAudioDuplex()
    if len(argv) < 2:
        cards = duplex.cards()
        print("Tarjetas con entrada y salida:" if cards else "No hay ninguna tarjeta con entrada y salida conectada.")
        for c in cards:
            print(f"  {c.name}  ({c.inputs} entradas, {c.outputs} salidas, {c.sample_rate} Hz)")
        return 0 if cards else 1
    card, channel = argv[1], (int(argv[2]) - 1 if len(argv) > 2 else 0)
    n = int(argv[3]) if len(argv) > 3 else 5
    runs, declared = [], 0.0
    for i in range(n):
        try:
            declared, delays = run_once(duplex, card, channel)
        except AudioError as e:
            print(e)
            return 1
        good = [d for d in delays if d is not None]
        if len(good) < IMPULSES // 2:
            print(f"Arranque {i + 1}: no vuelven los pitidos (¿está el cable de la salida a la entrada {channel + 1}? ¿el permiso del micrófono?).")
            return 1
        runs.append(good)
        time.sleep(0.5)
    print(report(card, channel, declared, runs))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
