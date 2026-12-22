"""La plantilla del texto del cuadro de acordes (PRD 0019, ver CONTEXT.md): texto con {etiquetas} que dice qué se escribe sobre el vídeo.

Por ejemplo `{current}->{next} // {grade}` se escribe «Am->F // vi». Cada línea de la plantilla es una línea del cuadro, y lo que va entre [corchetes]
es una parte opcional: solo se escribe si todas las etiquetas que tiene dentro tienen valor (`{current}[->{next}]` no deja un «->» colgando en el último
acorde). Lógica pura, sin Qt."""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Mapping, NamedTuple, Optional

TAGS = ("current", "grade", "next", "next_grade", "in", "beats")
ELEMENT_TAGS = {"current": ("current", "grade"), "next": ("next", "next_grade"), "beats": ("in", "beats")}     # las de cada elemento (PRD 0021)
DEFAULTS = {"current": "{current}", "next": "{next}", "beats": "en {beats}"}
DEFAULT = "{current}"            # solo el nombre del acorde: lo que se ve si la persona no ha escrito otra
_TAG = re.compile(r"\{(\w+)\}")
_TOKEN = re.compile(r"\\([\[\]\\])|\{(\w+)\}|([\[\]])")        # una barra y un corchete (o otra barra) | una etiqueta | un corchete


class _Tag(NamedTuple):
    name: str                       # una de TAGS, con las mayúsculas con que se escribió


class _Part(NamedTuple):
    nodes: tuple                    # lo que hay entre corchetes


class _Stray(str):
    """Un corchete que se quedó sin su pareja: se escribe tal cual (y se cuenta, para avisar de la errata)."""


@lru_cache(maxsize=256)
def _parse(line: str) -> tuple:
    """Una línea de la plantilla como texto (`str`), etiquetas (`_Tag`) y partes opcionales (`_Part`, que pueden llevar otras dentro)."""
    levels: list = [[]]                 # lo de la línea y, encima, lo de cada corchete que sigue abierto
    pos = 0
    for m in _TOKEN.finditer(line):
        if m.start() > pos:
            levels[-1].append(line[pos:m.start()])
        pos = m.end()
        escaped, tag, bracket = m.groups()
        if escaped is not None:
            levels[-1].append(escaped)
        elif tag is not None:
            levels[-1].append(_Tag(tag) if tag.lower() in TAGS else m.group(0))       # lo que no es una etiqueta es texto
        elif bracket == "[":
            levels.append([])
        elif len(levels) > 1:
            part = _Part(tuple(levels.pop()))
            levels[-1].append(part)
        else:
            levels[-1].append(_Stray("]"))
    if pos < len(line):
        levels[-1].append(line[pos:])
    while len(levels) > 1:              # un «[» que no se cerró se escribe tal cual y lo que lleva detrás, como si no estuviera entre corchetes
        inner = levels.pop()
        levels[-1].append(_Stray("["))
        levels[-1].extend(inner)
    return tuple(levels[0])


def _value(values: Mapping[str, Optional[str]], tag: str) -> str:
    return values.get(tag.lower()) or ""


def _tags(nodes: tuple) -> list[str]:
    """Todas las etiquetas de una línea, estén donde estén."""
    out: list[str] = []
    for node in nodes:
        if isinstance(node, _Tag):
            out.append(node.name)
        elif isinstance(node, _Part):
            out.extend(_tags(node.nodes))
    return out


def _write(nodes: tuple, values: Mapping[str, Optional[str]]) -> str:
    out: list[str] = []
    for node in nodes:
        if isinstance(node, _Tag):
            out.append(_value(values, node.name))
        elif isinstance(node, _Part):
            if all(_value(values, n.name) for n in node.nodes if isinstance(n, _Tag)):        # cada corchete mira las etiquetas que tiene directamente dentro
                out.append(_write(node.nodes, values))
        else:
            out.append(node)
    return "".join(out)


def unknown_tags(template: Optional[str], allowed: tuple = TAGS) -> list[str]:
    """Las etiquetas entre llaves que no valen en esta plantilla, tal como se escribieron y sin repetir (para avisar de una errata)."""
    out: list[str] = []
    for m in _TAG.finditer(template or ""):
        name = m.group(1)
        if name.lower() not in allowed and name.lower() not in [o.lower() for o in out]:
            out.append(name)
    return out


def render(template: Optional[str], values: Mapping[str, Optional[str]]) -> list[str]:
    """Las líneas que se escriben en el cuadro (siempre al menos una).

    Una etiqueta sin valor se escribe vacía, y una línea cuyas etiquetas no tienen ninguna valor no se escribe (así «→ {next}» no sale al final de la
    canción). Lo que va entre [corchetes] solo se escribe si todas sus etiquetas tienen valor; `\\[` y `\\]` son corchetes de verdad y uno sin pareja se
    escribe tal cual. Las etiquetas que no existen se dejan como texto. Si no queda nada que escribir, se escribe el nombre del acorde."""
    lines: list[str] = []
    for raw in (template or "").splitlines():
        nodes = _parse(raw)
        used = _tags(nodes)
        if used and not any(_value(values, t) for t in used):
            continue
        text = _write(nodes, values).strip()
        if text:
            lines.append(text)
    return lines or [_value(values, "current")]


def render_one(template: Optional[str], values: Mapping[str, Optional[str]]) -> str:
    """El texto de un solo acorde (el de cada uno en la fila de los del compás): la primera línea de la plantilla."""
    lines = (template or "").splitlines()
    return render(lines[0] if lines else "", values)[0]


def unpaired_brackets(template: Optional[str]) -> int:
    """Cuántos corchetes de la plantilla se quedaron sin su pareja (cada línea por su cuenta): se escriben tal cual, así que casi seguro es una errata."""
    return sum(isinstance(node, _Stray) for raw in (template or "").splitlines() for node in _parse(raw))      # (solo hay sueltos al nivel de la línea)


def split_legacy(template: str) -> tuple[str, str, str, bool]:
    """La plantilla única de antes repartida en (actual, siguiente, pulsos, mezclada). Cada línea va al elemento de sus etiquetas; si alguna
    mezcla elementos no se puede repartir: el actual queda con el nombre (y el grado si lo usaba) y los demás, por defecto."""
    parts: dict[str, list[str]] = {"current": [], "next": [], "beats": []}
    mixed = False
    for raw in (template or "").splitlines():
        used = {t.lower() for t in _tags(_parse(raw))}
        where = [k for k, tags in ELEMENT_TAGS.items() if used & set(tags)] or ["current"]
        if len(where) > 1:
            mixed = True
        else:
            parts[where[0]].append(raw)
    if mixed:
        grade = "{grade}" in (template or "").lower()
        return (DEFAULTS["current"] + ("[ {grade}]" if grade else ""), DEFAULTS["next"], DEFAULTS["beats"], True)
    return tuple("\n".join(parts[k]) or DEFAULTS[k] for k in ("current", "next", "beats")) + (False,)
