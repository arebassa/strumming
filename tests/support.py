"""Atajos de los tests hacia los casos de uso (conectados con los adaptadores reales por `bootstrap`)."""
from pathlib import Path

from strumming import bootstrap


def analyze(*a, **k):
    return bootstrap.services().analyze.run(*a, **k)


def slow_video(*a, **k):
    return bootstrap.services().slow_video.run(*a, **k)


def export_video(*a, **k):
    return bootstrap.services().export_video.run(*a, **k)


def probe_info(video):
    return bootstrap.services().probe.info(video)


def cache_key(video, speed, quality=None):
    s = bootstrap.services().slow_video
    return s.cache_key(Path(video), speed) if quality is None else s.cache_key(Path(video), speed, quality)
