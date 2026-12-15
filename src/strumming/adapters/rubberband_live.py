"""Adaptador `StreamStretcher` con la librería Rubber Band (API en C, por ctypes): estirado en tiempo real, motor fino.

Es la misma librería que usa la herramienta `rubberband`, pero en modo flujo: se le va dando audio y se cambia la velocidad con el
audio sonando. Con el motor fino la calidad es idéntica a la del estirado por archivo (medido); la latencia ronda los 46 ms."""
from __future__ import annotations

import ctypes as C
import ctypes.util
import os
from pathlib import Path
from typing import Optional

import numpy as np

REALTIME, ENGINE_FINER, CHANNELS_TOGETHER = 0x1, 0x20000000, 0x10000000
_CANDIDATES = ["/opt/homebrew/lib/librubberband.dylib", "/usr/local/lib/librubberband.dylib",
               "/opt/homebrew/lib/librubberband.so", "/usr/lib/librubberband.so"]
_lib = None


def library_path() -> Optional[str]:
    env = os.environ.get("STRUMMING_RUBBERBAND_LIB")
    for p in ([env] if env else []) + _CANDIDATES:
        if p and Path(p).exists():
            return p
    return ctypes.util.find_library("rubberband")


def available() -> bool:
    return library_path() is not None


def _load():
    global _lib
    if _lib is not None:
        return _lib
    path = library_path()
    if path is None:
        raise RuntimeError("No se encuentra la librería de Rubber Band (brew install rubberband).")
    lib = C.CDLL(path)
    P = C.POINTER(C.POINTER(C.c_float))
    lib.rubberband_new.restype = C.c_void_p
    lib.rubberband_new.argtypes = [C.c_uint, C.c_uint, C.c_int, C.c_double, C.c_double]
    lib.rubberband_delete.argtypes = [C.c_void_p]
    lib.rubberband_reset.argtypes = [C.c_void_p]
    lib.rubberband_set_time_ratio.argtypes = [C.c_void_p, C.c_double]
    lib.rubberband_process.argtypes = [C.c_void_p, P, C.c_uint, C.c_int]
    lib.rubberband_retrieve.argtypes = [C.c_void_p, P, C.c_uint]
    lib.rubberband_retrieve.restype = C.c_uint
    lib.rubberband_available.argtypes = [C.c_void_p]
    lib.rubberband_available.restype = C.c_int
    lib.rubberband_get_samples_required.argtypes = [C.c_void_p]
    lib.rubberband_get_samples_required.restype = C.c_uint
    lib.rubberband_get_latency.argtypes = [C.c_void_p]
    lib.rubberband_get_latency.restype = C.c_uint
    _lib = lib
    return lib


class RubberBandStream:
    def __init__(self, sample_rate: int = 44100, channels: int = 2):
        self._lib = _load()
        self.ch = channels
        self._st = self._lib.rubberband_new(sample_rate, channels, REALTIME | ENGINE_FINER | CHANNELS_TOGETHER, 1.0, 1.0)
        self.latency = int(self._lib.rubberband_get_latency(self._st))

    def __del__(self):
        try:
            self._lib.rubberband_delete(self._st)
        except Exception:
            pass

    def set_time_ratio(self, ratio: float) -> None:
        self._lib.rubberband_set_time_ratio(self._st, float(ratio))

    def required(self) -> int:
        return int(self._lib.rubberband_get_samples_required(self._st))

    def push(self, block: np.ndarray) -> None:
        planar = np.ascontiguousarray(block.T, dtype=np.float32)
        ptrs = (C.POINTER(C.c_float) * self.ch)(*[planar[c].ctypes.data_as(C.POINTER(C.c_float)) for c in range(self.ch)])
        self._lib.rubberband_process(self._st, ptrs, planar.shape[1], 0)

    def available(self) -> int:
        return max(int(self._lib.rubberband_available(self._st)), 0)

    def pull(self, frames: int) -> np.ndarray:
        planar = np.zeros((self.ch, frames), np.float32)
        ptrs = (C.POINTER(C.c_float) * self.ch)(*[planar[c].ctypes.data_as(C.POINTER(C.c_float)) for c in range(self.ch)])
        n = int(self._lib.rubberband_retrieve(self._st, ptrs, frames))
        return np.ascontiguousarray(planar[:, :n].T)

    def reset(self) -> None:
        self._lib.rubberband_reset(self._st)


class RubberBandStreams:
    """Cumple `StreamStretcherFactory`."""

    @staticmethod
    def available() -> bool:
        return available()

    @staticmethod
    def create(sample_rate: int = 44100, channels: int = 2) -> RubberBandStream:
        return RubberBandStream(sample_rate, channels)
