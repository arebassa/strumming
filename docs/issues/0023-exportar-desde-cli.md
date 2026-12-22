# Fases del PRD 0023 — exportar desde la línea de comandos

Estado a 2026-12-22: implementadas y fusionadas en `main` (2026-12-22) y cerradas las cinco. Padre: `docs/prd/0023-exportar-desde-cli.md`. Archivo local (`README.md`).

| # | Fase | Tipo | Bloqueada por | Historias | Estado |
|---|------|------|---------------|-----------|--------|
| 1 | Primera exportación desde la CLI | AFK | — | 1–5, 8, 11 | Hecha |
| 2 | Opciones y ejecución desatendida | AFK | 1 | 6, 7, 9, 10 | Hecha |
| 3 | Metadatos `.export.json` | AFK | 1 | 12, 13 | Hecha |
| 4 | Documentación y exportaciones de referencia | HITL | 2, 3 | 15 | Hecha |
| 5 | Configuración explícita (`--config`) | AFK | 3 | 14 | Hecha |

## 1. Primera exportación desde la CLI
`strumming export <vídeo> --output … [--speed] [--start] [--end] [--analysis]`, con la configuración efectiva. La preparación de la exportación sale de la ventana y la usan las dos.

- [x] Genera el vídeo sin ventanas ni preguntas, al 60 % y en un fragmento.
- [x] La ventana exporta a través de la misma preparación y sus pruebas siguen en verde.
- [x] Mismo proyecto y ajustes: misma configuración y mismos estados por fotograma en las dos.
- [x] Sin análisis, error claro y código 1.
- [x] El proyecto y los ajustes quedan como estaban.

## 2. Opciones y ejecución desatendida
`--max-height`, `--quality`, `--no-*`, `--click`, `--force`, progreso y códigos de salida.

- [x] No sobrescribe sin `--force`.
- [x] Un fallo o una interrupción no dejan el archivo de salida ni su temporal.
- [x] Los códigos 0, 1, 2 y 130 se comprueban.

## 3. Metadatos
- [x] `--metadata` escribe el `.export.json` con los datos de la historia 12, también si falla.
- [x] Sin Git disponible, el commit queda vacío y la exportación sigue.

## 4. Documentación y referencia
- [x] README con sintaxis, ejemplos, códigos y errores; `AGENTS.md` con cuándo y cómo generar vídeos de prueba.
- [x] «Les dotze van tocant» al 60 %, al 100 % y un fragmento con cambios de acorde y cruces de compás, generados desde la CLI.
- [x] Una persona (o el auditor) los da por buenos frente a la exportación de la ventana.

## 5. Configuración explícita
- [x] `--config` cambia solo lo que nombra y rechaza campos desconocidos.
- [x] La configuración de un `.export.json` sirve como `--config` y reproduce la exportación.

## Resultados de la auditoría externa (2026-12-22, revisión `7e73bf0`)

Sin defectos en la CLI ni en la fila en lo auditado. Pruebas que pedía, con «Les dotze van tocant» (análisis con SHA-256 `bc05571e26ec7d448017112e0e11c78279c375186b265f0b82deed1b255343fc`), en `exports/auditoria/`; las órdenes acabaron con código 0, sin interacción:

1. **Cruce del compás 8 al 9** (18–21 s al 60 %): entre los fotogramas 41 y 42 el contador pasa de 2 a 1 y la fila vuelve a empezar; el actual no se mueve ni destella. Correcto.
2. **Fila abajo** (`--config` con `chord_row_joined: false`, `chord_row_x: 0.5`, `chord_row_y: 0.93`): se ven los dedos sin mover el grupo. Falta juzgarlo en el móvil.
3. **Marca G → C en 9,488 s, sobre una copia del análisis:** el cambio pasa al fotograma 175 (antes, 188). Falta verificar de oído ese instante y los demás; el proyecto no se ha tocado.
4. **Ventana contra CLI** (6–18 s al 60 %, mismos análisis y ajustes, sobre una copia del vídeo): 600 fotogramas y el audio idénticos (`framemd5`, 0 diferencias).

