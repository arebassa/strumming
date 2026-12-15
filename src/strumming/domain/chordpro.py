"""ChordPro: la cabecera de una canción y los bloques de acordes de una sección (lógica pura). Ver «Letra» en CONTEXT.md.

La app no interpreta ni valida el texto: solo sabe escribir estas piezas para que el usuario las pegue en su letra."""
from __future__ import annotations

from typing import Optional

INLINE, GRID = "en línea", "rejilla"
MODES = (INLINE, GRID)
DEFAULT_PER_LINE = 2
LINE_RANGE = (1, 8)

_CHORUS = {"estribillo", "coro", "chorus"}
_BRIDGE = {"puente", "bridge"}


def kind_of(section_name: str) -> str:
    """Tipo de directiva ChordPro de una sección: chorus (estribillo, coro), bridge (puente) o verse (el resto)."""
    first = (section_name.strip().split() or [""])[0].casefold()
    return "chorus" if first in _CHORUS else "bridge" if first in _BRIDGE else "verse"


def header(title: str, bpm: Optional[float] = None, beats_per_bar: Optional[int] = None) -> str:
    """Cabecera de una canción nueva: título y, si hay cuadrícula, compás (N/4) y tempo."""
    lines = [f"{{title: {title}}}"]
    if beats_per_bar:
        lines.append(f"{{time: {beats_per_bar}/4}}")
    if bpm:
        lines.append(f"{{tempo: {round(bpm)}}}")
    return "\n".join(lines) + "\n"


def block(name: str, bars: list[list[str]], per_line: int = DEFAULT_PER_LINE, mode: str = INLINE) -> str:
    """El bloque de una sección. `bars` = los acordes de cada compás en orden (`[['C'], ['G'], ['Am', 'G']]`).

    En línea: una línea por `per_line` compases con los acordes entre corchetes, para escribir la letra encima. Un acorde igual al anterior de
    la misma línea no se repite. Rejilla: una fila `| C | G |` por `per_line` compases."""
    per = max(LINE_RANGE[0], min(LINE_RANGE[1], int(per_line)))
    rows = []
    for k in range(0, len(bars), per):
        chunk = bars[k:k + per]
        if mode == GRID:
            rows.append("| " + " | ".join(" ".join(b) for b in chunk) + " |")
        else:
            seq: list[str] = []
            for b in chunk:
                for c in b:
                    if not seq or seq[-1] != c:
                        seq.append(c)
            rows.append("  ".join(f"[{c}]" for c in seq))
    if mode == GRID:
        start, end = f"{{start_of_grid: {name}}}", "{end_of_grid}"
    else:
        kind = kind_of(name)
        start, end = f"{{start_of_{kind}: {name}}}", f"{{end_of_{kind}}}"
    return "\n".join([start, *rows, end]) + "\n"
