# Fases del PRD 0023 — exportar desde la línea de comandos

Estado a 2026-12-22: ninguna empezada. Padre: `docs/prd/0023-exportar-desde-cli.md`. Archivo local (`README.md`).

| # | Fase | Tipo | Bloqueada por | Historias | Estado |
|---|------|------|---------------|-----------|--------|
| 1 | Primera exportación desde la CLI | AFK | — | 1–5, 8, 11 | Pendiente |
| 2 | Opciones y ejecución desatendida | AFK | 1 | 6, 7, 9, 10 | Pendiente |
| 3 | Metadatos `.export.json` | AFK | 1 | 12, 13 | Pendiente |
| 4 | Documentación y exportaciones de referencia | HITL | 2, 3 | 15 | Pendiente |
| 5 | Configuración explícita (`--config`) | AFK | 3 | 14 | Pendiente |

## 1. Primera exportación desde la CLI
`strumming export <vídeo> --output … [--speed] [--start] [--end] [--analysis]`, con la configuración efectiva. La preparación de la exportación sale de la ventana y la usan las dos.

- [ ] Genera el vídeo sin ventanas ni preguntas, al 60 % y en un fragmento.
- [ ] La ventana exporta a través de la misma preparación y sus pruebas siguen en verde.
- [ ] Mismo proyecto y ajustes: misma configuración y mismos estados por fotograma en las dos.
- [ ] Sin análisis, error claro y código 1.
- [ ] El proyecto y los ajustes quedan como estaban.

## 2. Opciones y ejecución desatendida
`--max-height`, `--quality`, `--no-*`, `--click`, `--force`, progreso y códigos de salida.

- [ ] No sobrescribe sin `--force`.
- [ ] Un fallo o una interrupción no dejan el archivo de salida ni su temporal.
- [ ] Los códigos 0, 1, 2 y 130 se comprueban.

## 3. Metadatos
- [ ] `--metadata` escribe el `.export.json` con los datos de la historia 12, también si falla.
- [ ] Sin Git disponible, el commit queda vacío y la exportación sigue.

## 4. Documentación y referencia
- [ ] README con sintaxis, ejemplos, códigos y errores; `AGENTS.md` con cuándo y cómo generar vídeos de prueba.
- [ ] «Les dotze van tocant» al 60 %, al 100 % y un fragmento con cambios de acorde y cruces de compás, generados desde la CLI.
- [ ] Una persona (o el auditor) los da por buenos frente a la exportación de la ventana.

## 5. Configuración explícita
- [ ] `--config` cambia solo lo que nombra y rechaza campos desconocidos.
- [ ] La configuración de un `.export.json` sirve como `--config` y reproduce la exportación.
