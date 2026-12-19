"""La tarjeta de audio con PortAudio (`sounddevice`): una corriente dúplex en la que cada bloque de entrada y de salida comparten
reloj (ADR 0005). Cumple el puerto `DuplexAudio`; la interfaz solo lo conoce por `bootstrap`."""
from __future__ import annotations

from typing import Optional

import numpy as np

from ..application.errors import AudioError
from ..application.ports import AudioCallback, AudioCard


def _sd():
    """`sounddevice` se importa al usarlo: sin PortAudio en el sistema la app arranca igual y el modo lo explica."""
    try:
        import sounddevice
    except (ImportError, OSError) as e:
        raise AudioError(f"No se pudo cargar el audio de la tarjeta (PortAudio): {e}") from e
    return sounddevice


class _Stream:
    """Una corriente abierta; envuelve la de PortAudio y nunca deja que una excepción de la llamada de audio la rompa."""

    def __init__(self, sd, device: Optional[int], sample_rate: int, in_channel: Optional[int], n_out: int, callback: AudioCallback, on_close=None):
        self.sample_rate = int(sample_rate)
        self._on_close = on_close
        self.errors = 0                                    # llamadas de audio que fallaron (se sigue con silencio)
        self._cb = callback
        self._in = in_channel
        self._n_out = n_out
        try:
            if in_channel is None:
                self._stream = sd.OutputStream(samplerate=sample_rate, device=device, channels=n_out, dtype="float32", latency="low",
                                               callback=self._out_only)
            else:
                self._stream = sd.Stream(samplerate=sample_rate, device=(device, device), channels=(in_channel + 1, n_out), dtype="float32",
                                         latency="low", callback=self._duplex)
        except (sd.PortAudioError, ValueError) as e:
            raise AudioError(f"No se pudo abrir la tarjeta de audio: {e}") from e
        lat = self._stream.latency
        self.latency = float(sum(lat)) if isinstance(lat, (tuple, list)) else float(lat)

    # ---- lo que PortAudio llama (en su propio hilo: solo copiar y mezclar) ----
    def _fill(self, outdata, guitar, frames, status):
        try:
            out = np.asarray(self._cb(guitar, frames, bool(status)), dtype=np.float32)
            outdata[:] = out[:, None] if out.ndim == 1 else out
        except Exception:                                  # una llamada rota no puede tumbar el audio: silencio y se anota
            self.errors += 1
            outdata.fill(0)

    def _duplex(self, indata, outdata, frames, _time, status):
        self._fill(outdata, indata[:, self._in], frames, status)

    def _out_only(self, outdata, frames, _time, status):
        self._fill(outdata, None, frames, status)

    @property
    def active(self) -> bool:
        try:
            return bool(self._stream.active)
        except Exception:                                  # una corriente cerrada por el sistema ya no contesta
            return False

    def start(self) -> None:
        try:
            self._stream.start()
        except Exception as e:
            raise AudioError(f"No se pudo empezar el audio: {e}") from e

    def stop(self) -> None:
        try:
            self._stream.stop()
        except Exception:
            pass

    def close(self) -> None:
        self.stop()
        try:
            self._stream.close()
        except Exception:
            pass
        if self._on_close is not None:
            self._on_close(self)


_LIVE: set = set()                                         # las corrientes abiertas ahora (de todo el programa: `bootstrap` puede crear otro adaptador)


class PortAudioDuplex:
    def _forget(self, stream) -> None:
        _LIVE.discard(stream)

    def cards(self) -> list[AudioCard]:
        """Las tarjetas con entrada y salida. PortAudio solo se entera de las que se conectan o quitan al reiniciarse, y reiniciarlo
        corta las corrientes abiertas: por eso se reinicia solo si no hay ninguna abierta."""
        try:
            sd = _sd()
            if not _LIVE:
                try:
                    sd._terminate(); sd._initialize()
                except Exception:
                    pass
            devices = sd.query_devices()
        except Exception:
            return []
        out = []
        for d in devices:
            if d["max_input_channels"] > 0 and d["max_output_channels"] > 0 and not any(c.name == d["name"] for c in out):
                out.append(AudioCard(str(d["name"]), int(d["max_input_channels"]), int(d["max_output_channels"]), int(d["default_samplerate"])))
        return out

    def open(self, card: Optional[str], in_channel: Optional[int], callback: AudioCallback) -> _Stream:
        sd = _sd()
        try:
            if card is None:
                info = sd.query_devices(kind="output")
                device = None
            else:
                match = [(i, d) for i, d in enumerate(sd.query_devices()) if d["name"] == card and d["max_output_channels"] > 0]
                if not match:
                    raise AudioError(f"No encuentro la tarjeta de audio «{card}». ¿Está conectada?")
                device, info = match[0]
        except (sd.PortAudioError, ValueError) as e:
            raise AudioError(f"No hay salida de audio disponible: {e}") from e
        if in_channel is not None and int(info["max_input_channels"]) <= in_channel:
            raise AudioError(f"La tarjeta «{info['name']}» no tiene la entrada {in_channel + 1}.")
        stream = _Stream(sd, device, int(info["default_samplerate"]), in_channel, min(2, int(info["max_output_channels"])), callback, self._forget)
        _LIVE.add(stream)
        return stream
