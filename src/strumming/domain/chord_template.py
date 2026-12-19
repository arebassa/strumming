"""La plantilla del texto del cuadro de acordes (PRD 0019, ver CONTEXT.md): texto con {etiquetas} que dice qué se escribe sobre el vídeo.

Por ejemplo `{current}->{next} // {grade}` se escribe «Am->F // vi». Cada línea de la plantilla es una línea del cuadro. Lógica pura, sin Qt."""
from __future__ import annotations

import re
from typing import Mapping, Optional

TAGS = ("current", "grade", "next", "next_grade", "in")
DEFAULT = "{current}"            # solo el nombre del acorde: lo que se ve si la persona no ha escrito otra
_TAG = re.compile(r"\{(\w+)\}")


def unknown_tags(template: Optional[str]) -> list[str]:
    """Las etiquetas entre llaves que no existen, tal como se escribieron y sin repetir (para avisar de una errata)."""
    out: list[str] = []
    for m in _TAG.finditer(template or ""):
        name = m.group(1)
        if name.lower() not in TAGS and name.lower() not in [o.lower() for o in out]:
            out.append(name)
    return out


def _value(values: Mapping[str, Optional[str]], tag: str) -> str:
    return values.get(tag.lower()) or ""


def render(template: Optional[str], values: Mapping[str, Optional[str]]) -> list[str]:
    """Las líneas que se escriben en el cuadro (siempre al menos una).

    Una etiqueta sin valor se escribe vacía, y una línea cuyas etiquetas no tienen ninguna valor no se escribe (así «→ {next}» no sale al final de la
    canción). Las etiquetas que no existen se dejan como texto. Si no queda nada que escribir, se escribe el nombre del acorde."""
    lines: list[str] = []
    for raw in (template or "").splitlines():
        used = [m.group(1) for m in _TAG.finditer(raw) if m.group(1).lower() in TAGS]
        if used and not any(_value(values, t) for t in used):
            continue
        text = _TAG.sub(lambda m: _value(values, m.group(1)) if m.group(1).lower() in TAGS else m.group(0), raw).strip()
        if text:
            lines.append(text)
    return lines or [_value(values, "current")]


def render_one(template: Optional[str], values: Mapping[str, Optional[str]]) -> str:
    """El texto de un solo acorde (el de cada uno en la fila de los del compás): la primera línea de la plantilla."""
    lines = (template or "").splitlines()
    return render(lines[0] if lines else "", values)[0]
