"""La tonalidad con la que se calculan los grados de una canción (lógica pura)."""
from __future__ import annotations

from typing import Optional

from .models import Analysis
from .tonality import Key


def effective_key(a: Optional[Analysis]) -> Optional[Key]:
    """La tonalidad vigente de la canción: la que fijó la persona. `None` si no hay ninguna (sin tonalidad no hay grados)."""
    return a.key if a is not None else None
