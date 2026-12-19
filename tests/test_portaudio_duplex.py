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
