"""El adaptador de PortAudio en lo que no necesita una tarjeta de verdad: listar las tarjetas y dar mensajes claros cuando algo falla."""
import numpy as np
import pytest

from strumming.adapters.portaudio_duplex import PortAudioDuplex
from strumming.application.errors import AudioError


def test_listing_the_cards_never_fails_and_only_gives_the_ones_with_input_and_output():
    cards = PortAudioDuplex().cards()                                      # en un Mac sin entrada de audio la lista queda vacía
    assert isinstance(cards, list)
    assert all(c.inputs > 0 and c.outputs > 0 and c.sample_rate > 0 and c.name for c in cards)
    assert len({c.name for c in cards}) == len(cards)


def test_opening_a_card_that_is_not_there_says_which_one_in_a_message_to_show():
    with pytest.raises(AudioError, match="Tarjeta que no existe"):
        PortAudioDuplex().open("Tarjeta que no existe", 0, lambda guitar, frames, glitch: np.zeros(frames, np.float32))


def test_the_card_list_is_only_refreshed_when_no_stream_is_open_because_refreshing_cuts_the_open_ones(monkeypatch):
    import sounddevice as sd
    from strumming.adapters import portaudio_duplex as pa
    calls = []
    monkeypatch.setattr(sd, "_terminate", lambda: calls.append("t")); monkeypatch.setattr(sd, "_initialize", lambda: calls.append("i"))
    PortAudioDuplex().cards()
    assert calls == ["t", "i"]
    monkeypatch.setattr(pa, "_LIVE", {object()})                                        # hay una corriente abierta (de este u otro adaptador)
    calls.clear()
    PortAudioDuplex().cards()
    assert calls == []


def test_the_package_asks_macos_for_the_microphone_with_a_text_that_says_what_for():
    from pathlib import Path
    spec = (Path(__file__).resolve().parents[1] / "packaging" / "Strumming.spec").read_text(encoding="utf-8")
    assert '"NSMicrophoneUsageDescription"' in spec
    text = spec.split('"NSMicrophoneUsageDescription"', 1)[1].split("\n", 1)[0]
    assert "guitarra" in text and "pulso" in text.lower()
