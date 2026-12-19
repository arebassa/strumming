"""El paquete de la app lleva lo que necesita el modo «Pulso»: la biblioteca nativa de PortAudio y el texto del permiso de micrófono.
No se construye nada (eso lo pide la persona): se lee el `.spec` y se comprueba que la biblioteca está donde el `.spec` la va a buscar."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = (ROOT / "packaging" / "Strumming.spec").read_text(encoding="utf-8")


def test_the_spec_declares_the_microphone_permission_with_a_text_that_says_what_it_is_for():
    m = re.search(r'"NSMicrophoneUsageDescription":\s*"([^"]+)"', SPEC)
    assert m and "guitarra" in m.group(1) and "tarjeta de audio" in m.group(1)


def test_the_spec_collects_only_the_macos_portaudio_library_and_the_modules_that_load_it():
    assert "collect_dynamic_libs(\"_sounddevice_data\")" in SPEC and "endswith(\".dylib\")" in SPEC and "binaries=portaudio" in SPEC
    assert '"sounddevice"' in SPEC and '"_sounddevice_data"' in SPEC


def test_the_library_the_spec_collects_exists_in_this_environment():
    from PyInstaller.utils.hooks import collect_dynamic_libs
    libs = [(src, dest) for src, dest in collect_dynamic_libs("_sounddevice_data") if src.endswith(".dylib")]
    assert [Path(s).name for s, _d in libs] == ["libportaudio.dylib"] and all(Path(s).is_file() for s, _d in libs)
    assert {d for _s, d in libs} == {"_sounddevice_data/portaudio-binaries"}                         # donde `sounddevice` la busca dentro del paquete
