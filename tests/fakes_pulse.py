"""Una tarjeta de audio falsa para las pruebas del modo «Pulso»: la corriente no espera el tiempo real, sino que se le pide que «pase» tantas
muestras como se quiera, y lo que entra por la guitarra lo pone la prueba (en posiciones exactas de la corriente)."""
from __future__ import annotations

from typing import Callable, Optional

import numpy as np

from strumming.application.errors import AudioError
from strumming.application.ports import AudioCard

SR = 48000


class FakeStream:
    def __init__(self, owner: "FakeDuplex", card: Optional[str], in_channel: Optional[int], callback, sample_rate: int, latency: float):
        self.owner, self.card, self.in_channel, self.callback = owner, card, in_channel, callback
        self.sample_rate, self.latency = sample_rate, latency
        self.pos = 0                                   # muestras que ha pedido ya la «tarjeta»
        self.started = self.closed = False
        self.active = True                             # False = la tarjeta se ha ido
        self._out: list[np.ndarray] = []

    def start(self) -> None:
        self.started = True

    def stop(self) -> None:
        self.started = False

    def close(self) -> None:
        self.started, self.closed = False, True

    def run(self, frames: int, block: int = 480) -> None:
        """La tarjeta pide `frames` muestras seguidas, en bloques de `block` (lo que tarde en pasar da igual)."""
        done = 0
        while done < frames and self.active:
            n = min(block, frames - done)
            guitar = None
            if self.in_channel is not None:
                src = self.owner.source
                guitar = np.asarray(src(self.pos, n), dtype=np.float32) if src else np.zeros(n, np.float32)
            out = np.asarray(self.callback(guitar, n, False), dtype=np.float32)
            self._out.append(out if out.ndim == 1 else out[:, 0])
            self.pos += n
            done += n

    def seconds(self, s: float, block: int = 480) -> None:
        self.run(int(round(s * self.sample_rate)), block)

    @property
    def output(self) -> np.ndarray:
        """Todo lo que ha entregado la aplicación a la salida (el primer canal), desde que se abrió la corriente."""
        return np.concatenate(self._out) if self._out else np.zeros(0, np.float32)

    def unplug(self) -> None:
        """La tarjeta se desconecta a mitad."""
        self.active = False


class FakeDuplex:
    """Cumple el puerto `DuplexAudio`. `source(inicio, n)` da el bloque de la guitarra que entra en esa posición de la corriente."""

    def __init__(self, cards: Optional[list] = None, sample_rate: int = SR, latency: float = 0.012,
                 source: Optional[Callable[[int, int], np.ndarray]] = None):
        self.card_list = [AudioCard("Tarjeta falsa", 2, 2, sample_rate)] if cards is None else list(cards)
        self.sample_rate, self.latency, self.source = sample_rate, latency, source
        self.fail: Optional[str] = None                # texto del error al abrir
        self.opened: list[tuple] = []
        self.stream: Optional[FakeStream] = None

    def cards(self) -> list[AudioCard]:
        return list(self.card_list)

    def open(self, card, in_channel, callback) -> FakeStream:
        if self.fail:
            raise AudioError(self.fail)
        if card is not None and card not in [c.name for c in self.card_list]:
            raise AudioError(f"No encuentro la tarjeta de audio «{card}». ¿Está conectada?")
        self.opened.append((card, in_channel))
        self.stream = FakeStream(self, card, in_channel, callback, self.sample_rate, self.latency)
        return self.stream


class FakeWriter:
    """El audio de una toma en memoria: cumple `TakeWriter`."""

    def __init__(self, sample_rate: int, fail_after: Optional[int] = None):
        self.sample_rate, self.blocks, self.closed, self.fail_after = sample_rate, [], False, fail_after

    def write(self, block: np.ndarray) -> None:
        if self.closed:
            raise ValueError("cerrado")
        if self.fail_after is not None and len(self.blocks) >= self.fail_after:
            raise OSError("No queda espacio en el disco")
        self.blocks.append(np.array(block, dtype=np.float32))

    def close(self) -> None:
        self.closed = True

    @property
    def audio(self) -> np.ndarray:
        return np.concatenate(self.blocks) if self.blocks else np.zeros(0, np.float32)


class FakeStore:
    """Cumple `TakeStore` sin tocar el disco: apunta lo que se le pide."""

    def __init__(self, fail_begin: Optional[str] = None, fail_after: Optional[int] = None):
        self.fail_begin, self.fail_after = fail_begin, fail_after
        self.begun, self.discarded, self.saved = [], [], []

    def begin(self, sample_rate: int) -> FakeWriter:
        if self.fail_begin:
            raise OSError(self.fail_begin)
        w = FakeWriter(sample_rate, self.fail_after)
        self.begun.append(w)
        return w

    def discard(self, writer) -> None:
        self.discarded.append(writer)

    def save(self, name, writer, analysis, folder) -> str:
        self.saved.append((name, writer, analysis, folder))
        return f"{folder}/{name}.pulso.json"


class FakeReader:
    """El audio de una toma en memoria: cumple `AudioReader`."""

    def __init__(self, samples, sample_rate: int = SR):
        self.samples = np.asarray(samples, dtype=np.float32)
        self.sample_rate, self.frames, self.closed = sample_rate, len(self.samples), False

    def read(self, start: int, count: int) -> np.ndarray:
        out = np.zeros(count, np.float32)
        a, b = max(0, start), min(self.frames, start + count)
        if b > a:
            out[a - start: b - start] = self.samples[a:b]
        return out

    def close(self) -> None:
        self.closed = True
