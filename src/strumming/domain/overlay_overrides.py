"""La superposición propia de cada canción (ADR 0006): la canción guarda solo lo que difiere de la configuración global, atributo a atributo,
como {elemento: {atributo: valor}}. Lógica pura."""
from __future__ import annotations

# Lo que puede ser propio de una canción, agrupado como se restablece en la interfaz. Cada campo es «elemento_atributo».
BLOCKS = {
    "group": ("chord_x", "chord_y", "chord_anchor", "chord_next_side", "chord_beats_with"),
    "row": ("chord_row_x", "chord_row_y", "chord_row_joined", "chord_bars"),
    "sizes": ("chord_size", "chord_row_size", "chord_next_scale", "chord_beats_scale"),
}
PER_SONG = tuple(f for fields in BLOCKS.values() for f in fields)


def differences(effective: dict, base: dict) -> dict:
    out: dict = {}
    for f in PER_SONG:
        if effective[f] != base[f]:
            element, attribute = f.split("_", 1)
            out.setdefault(element, {})[attribute] = effective[f]
    return out


def flatten(overrides: dict) -> dict:
    """{campo: valor} de lo que se reconoce; lo demás se ignora."""
    out = {}
    for element, attributes in (overrides or {}).items():
        for attribute, value in (attributes or {}).items():
            if f"{element}_{attribute}" in PER_SONG:
                out[f"{element}_{attribute}"] = value
    return out
