"""Niveles de calidad/velocidad del procesado (Ralentizar, Exportar y Analizar).

Tres niveles preestablecidos. «Máxima calidad» es el comportamiento original y el valor por defecto; los otros dos cambian
calidad por tiempo (medidas con el vídeo de prueba HEVC 10 bits 1080p de 84 s en un Mac de 10 núcleos):

| nivel            | Ralentizar     | Exportar      | Analizar                             |
|------------------|----------------|---------------|--------------------------------------|
| Máxima calidad   | fast + dup.    | medium        | OpenCV (resultado de referencia)     |
| Equilibrado      | faster, sin dup| faster        | seguimiento con ffmpeg (≈3× rápido)  |
| Rápido           | veryfast, s/dup| veryfast      | todo con ffmpeg (≈7× rápido)         |

Siempre, en todos los niveles, el audio se estira en paralelo al vídeo (no cambia el resultado).
"""
from __future__ import annotations

MAX, BALANCED, FAST = "max", "balanced", "fast"
LEVELS = (MAX, BALANCED, FAST)
DEFAULT = MAX
LABELS = {MAX: "Máxima calidad", BALANCED: "Equilibrado", FAST: "Rápido"}
TIPS = {
    MAX: "El procesado original: la mejor calidad, el más lento.",
    BALANCED: "Calidad prácticamente igual (diferencias imperceptibles) en bastante menos tiempo.",
    FAST: "El más rápido: algo menos de detalle en el vídeo y un análisis menos fiel.",
}

_EXPORT_PRESET = {MAX: "medium", BALANCED: "faster", FAST: "veryfast"}
_SLOW_PRESET = {MAX: "fast", BALANCED: "faster", FAST: "veryfast"}


def normalize(level) -> str:
    """Un nivel válido (el valor por defecto si no lo es)."""
    return level if level in LEVELS else DEFAULT


def export_preset(level: str) -> str:
    return _EXPORT_PRESET[normalize(level)]


def slow_preset(level: str) -> str:
    return _SLOW_PRESET[normalize(level)]


def slow_duplicates_frames(level: str) -> bool:
    """Máxima calidad conserva el vídeo ralentizado a fps constante (repitiendo fotogramas), como siempre."""
    return normalize(level) == MAX


def track_decoder(level: str) -> str:
    """Lector de fotogramas del seguimiento de la mano ("opencv" = referencia, "auto" = ffmpeg con VideoToolbox)."""
    return "opencv" if normalize(level) == MAX else "auto"


def roi_decoder(level: str) -> str:
    """Lector de fotogramas para localizar la región de la mano: solo «Rápido» deja OpenCV."""
    return "auto" if normalize(level) == FAST else "opencv"
