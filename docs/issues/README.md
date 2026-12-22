# Fases (tracer bullets) del PRD 0001 y su estado

> Las fases del PRD 0002 (acordes y pasadas) están en `0002-acordes-y-pasadas.md`; las del PRD 0003 (clic) en `0003-clic-del-metronomo.md`, las del 0004 (saltos y atajos) en `0004-saltos-y-ayuda-de-atajos.md` las del 0005 (indicador de velocidad) en `0005-indicador-de-velocidad.md`, las del 0008 (Práctica con stems) en `0008-practica-con-stems.md` las del 0009 (secciones) en `0009-secciones.md` las del 0010 (cifrado de acordes) en `0010-cifrado-de-acordes.md` las del 0011 (letra y ChordPro) en `0011-chordpro-y-letra.md` las del 0012 (proyectos y versiones) en `0012-proyectos-y-versiones.md` las del 0013 (recorte) en `0013-recorte.md` las del 0014 (progreso de las tareas largas) en `0014-progreso-de-tareas-largas.md` las del 0015 (nuevo proyecto) en `0015-nuevo-proyecto.md` las del 0016 (caché de ralentización) en `0016-cache-de-ralentizacion.md` las del 0017 (bucles como secciones) en `0017-bucles-como-secciones.md` las del 0018 (zoom del vídeo) en `0018-zoom-del-video.md` las del 0019 (tonalidad y grados) en `0019-tonalidad-y-grados.md`, las del 0020 (pulso) en `0020-pulso.md` las del 0021 (lectura estable de los acordes) en `0021-lectura-estable-de-acordes.md` las del 0023 (exportar desde la línea de comandos) en `0023-exportar-desde-cli.md` y la 0024 (trazabilidad de la exportación) en `0024-trazabilidad-de-la-exportacion.md`.

Estado a 2026-12-13. «Verificado» = hay prueba automática o se comprobó con datos reales.
HITL = necesita que una persona lo juzgue; se deja implementado pero **sin validar a ojo/oído**.

| # | Fase | Tipo | Estado |
|---|------|------|--------|
| 1 | Ralentizar en modo calidad (CLI) | AFK | Hecha y verificada: duración correcta, tono conservado (FFT) y caché reutilizada (`tests/test_slowdown.py`) |
| 2 | Reproductor PySide6 con vídeo ralentizado | HITL | Hecha. Flujo verificado sin pantalla (abrir, renderizar al 50 %, seek). **No visto ni oído en pantalla real** |
| 3 | Rasgueos sonoros en la línea de tiempo | AFK | Hecha y verificada (`test_analyzer.py`, `test_ui.py`) |
| 4 | `.strum.json` junto al vídeo | AFK | Hecha y verificada (guardar, cargar, reanalizar conservando correcciones) |
| 5 | Bucle y navegación entre rasgueos | AFK | Hecha. Bucle verificado; ←/→ y `L` solo implementados |
| 6 | Dirección y fantasmas con el vídeo | HITL | Hecha con flujo óptico. Verificada con vídeo sintético y medida en un vídeo real (alternación abajo/arriba 96 %), **sin verdad de referencia** |
| 7 | Región manual / respaldo | HITL | Hecha: «Marcar mano…» dibuja un cuadro sobre la mano y se usa como **semilla** (se localiza todo su recorrido). Si en la zona marcada no hay mano, avisa y no sustituye el análisis. No se usó MediaPipe (ver ADR 0001) |
| 8 | Cuadrícula y patrón cuantizado | HITL | Hecha y verificada con datos sintéticos (incluida deriva de tempo). **Metrónomo no oído**; ambigüedad de octava (corcheas/semicorcheas) ajustable a mano |
| 9 | Corrección manual | AFK | Hecha. Añadir verificado; mover, borrar y cambiar tipo/dirección solo implementados |
| 10 | Modo rápido en tiempo real | HITL | Hecha con `QMediaPlayer.setPlaybackRate`. **No se ha verificado que conserve el tono**: depende del backend de Qt; si no lo hace, hay que sustituirlo |

## Pendiente de validar por una persona
- Que el vídeo y el audio se vean y suenen bien en la ventana real (fase 2).
- Que las flechas de la línea de tiempo coincidan con lo que se ve y se oye en tus vídeos (fases 6 y 8).
- Que el modo rápido no cambie el tono (fase 10).

## Verificado con `Quan Somrius.MOV` (HEVC 10 bits HDR, girado 180°, 84,5 s)
- Análisis reproducible: 407 rasgueos (307 sonoros, 100 fantasma), 144,9 bpm, patrón `↓ ↑ ↓ ↑ ↓ ↑ ↓ ↑`.
- Ralentizado al 60 %: dura 140,9 s (correcto), conserva orientación y color, y el tono se mantiene (correlación de croma 0,991; afinación a 4 cents). Tarda unos 50 s la primera vez; luego sale de la caché.
- El reproductor abre el vídeo real y reproduce, resaltando el compás en curso.
- Nota: el archivo estuvo vaciado por iCloud (`dataless`) durante la sesión; tras rehidratarlo funciona.
