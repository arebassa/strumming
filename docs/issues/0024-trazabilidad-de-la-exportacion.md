# Fase única — trazabilidad de la exportación (`.export.json`)

Estado a 2026-12-22: implementada en la rama `metadatos-trazabilidad`, sin fusionar. Tipo: **AFK**. Amplía el PRD 0023. Archivo local (`README.md`).

## Qué

Un auditor tiene que poder saber qué usó de verdad el exportador, para distinguir un error de los datos originales, de la preparación o del dibujo. `--metadata` añade, sin cambiar lo que ya escribía:

| Campo | Qué es |
|---|---|
| `git_dirty` | si el código tenía cambios sin commitear, contando archivos nuevos no ignorados; `null` si no se puede saber. `commit` sigue igual |
| `analysis_sha256` | huella del fichero de análisis tal como se leyó |
| `snap_chords` | si el imán estaba activo |
| `chords` | las marcas usadas, después de los ajustes en memoria (mismo formato que en el análisis) |
| `grid` | la cuadrícula del análisis más `song_start`, `kmin`, `bar_base` y `times`: el instante, en el vídeo original, de cada subdivisión; `times[j]` es un pulso si `(kmin + j)` es múltiplo de `subdivisions`. `null` sin cuadrícula |

## Criterios

- [x] La huella es la del fichero leído.
- [x] Con el imán, `chords` lleva los instantes pegados al pulso; sin él, los originales.
- [x] Los campos anteriores no cambian y `--config` sigue aceptando un `.export.json`.
- [x] El proyecto no se modifica.
- [x] `git_dirty` distingue limpio, modificado y desconocido.
