"""Salida de sonido de la Práctica: un QAudioSink que pide bloques al motor (`LivePlayer.render`)."""
from __future__ import annotations

from PySide6.QtCore import QIODevice, QObject
from PySide6.QtMultimedia import QAudioFormat, QAudioSink, QMediaDevices

BUFFER_S = 0.06          # lo que el sistema acumula antes de sonar: menos = menos retraso, más = menos riesgo de cortes


class _Pump(QIODevice):
    """Dispositivo de lectura: cada vez que el sistema pide audio, se lo pide al motor."""

    def __init__(self, player, parent=None):
        super().__init__(parent)
        self.player = player

    def isSequential(self):
        return True

    def bytesAvailable(self):
        return (1 << 20) + super().bytesAvailable()

    def readData(self, maxlen):
        frames = int(maxlen) // 8                         # float32 estéreo = 8 bytes por muestra
        if frames <= 0:
            return b""
        return self.player.render(frames).tobytes()

    def writeData(self, data):
        return -1


class AudioSink(QObject):
    def __init__(self, player, sample_rate: int, volume: float = 1.0, parent=None):
        super().__init__(parent)
        self.player, self.sr = player, sample_rate
        fmt = QAudioFormat()
        fmt.setSampleRate(sample_rate); fmt.setChannelCount(2); fmt.setSampleFormat(QAudioFormat.Float)
        self.sink = QAudioSink(QMediaDevices.defaultAudioOutput(), fmt, self)
        self.sink.setBufferSize(int(sample_rate * BUFFER_S) * 8)
        self.sink.setVolume(volume)
        self.pump = _Pump(player, self)
        self.pump.open(QIODevice.ReadOnly)
        self.running = False

    def start(self) -> None:
        if not self.running:
            self.sink.start(self.pump)
            self.running = True

    def stop(self) -> None:
        if self.running:
            self.sink.stop()
            self.running = False

    def set_volume(self, v: float) -> None:
        self.sink.setVolume(max(0.0, min(1.0, v)))

    def buffered_s(self) -> float:
        """Audio ya entregado al sistema que todavía no ha sonado (segundos)."""
        if not self.running:
            return 0.0
        queued = self.sink.bufferSize() - self.sink.bytesFree()
        return max(queued, 0) / 8 / self.sr

    def close(self) -> None:
        self.stop()
        self.pump.close()
