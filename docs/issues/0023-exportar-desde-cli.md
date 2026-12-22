# Fases del PRD 0023 — exportar desde la línea de comandos

Estado a 2026-12-22: implementadas en la rama `exportar-cli`, sin fusionar; falta dar por buenas las exportaciones de referencia (fase 4). Padre: `docs/prd/0023-exportar-desde-cli.md`. Archivo local (`README.md`).

| # | Fase | Tipo | Bloqueada por | Historias | Estado |
|---|------|------|---------------|-----------|--------|
| 1 | Primera exportación desde la CLI | AFK | — | 1–5, 8, 11 | Hecha |
| 2 | Opciones y ejecución desatendida | AFK | 1 | 6, 7, 9, 10 | Hecha |
| 3 | Metadatos `.export.json` | AFK | 1 | 12, 13 | Hecha |
| 4 | Documentación y exportaciones de referencia | HITL | 2, 3 | 15 | Hecha, sin validar a ojo |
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
- [ ] Una persona (o el auditor) los da por buenos frente a la exportación de la ventana.

## 5. Configuración explícita
- [x] `--config` cambia solo lo que nombra y rechaza campos desconocidos.
- [x] La configuración de un `.export.json` sirve como `--config` y reproduce la exportación.
