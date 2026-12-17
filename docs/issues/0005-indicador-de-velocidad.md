# Fases del PRD 0005 (indicador de velocidad) y su estado

Estado a 2026-12-17. «Verificado» = hay prueba automática. HITL = necesita que una persona lo juzgue.

| # | Fase | Tipo | Bloqueada por | Estado |
|---|------|------|---------------|--------|
| 1 | Pastilla de la velocidad real en la franja de transporte (real, pendiente solo en Calidad, ámbar si no es 100 %, tooltip, clic → Ralentizar; desde la fase 7, desplegable cuando se puede) | AFK | — | Hecha y verificada (`tests/test_speed_indicator.py`) |
| 2 | Etiqueta de velocidad sobre el vídeo: tercer elemento de la superposición, abajo a la derecha, `60 %` / `60 % → 75 %`, solo si no es 100 % o hay pendiente | AFK | 1 | Hecha y verificada (`tests/test_overlay_drag.py`, `tests/test_speed_indicator.py`) |
| 3 | Pestañas en «Ajustes de la superposición…» y ajustes propios de la velocidad (posición, aspecto, mostrar a 100 %, avisar de la pendiente, color; sin destello) | AFK | 2 | Hecha y verificada |
| 4 | Arrastrar la etiqueta y vista previa tenue con el ratón encima del vídeo | AFK | 2 | Hecha y verificada |
| 5 | Etiqueta en el vídeo exportado: casilla «Velocidad» que parte de la configuración, velocidad de la exportación, sin etiqueta a 100 % | AFK | 2 | Hecha y verificada (extremo a extremo en `tests/test_export.py`) |
| 6 | Validación a ojo con un vídeo real | HITL | 2, 3, 5, 7 | **Pendiente**: aspecto de la etiqueta sobre vídeo real y con distintas luces, legibilidad del ámbar sobre fondos claros, que la pastilla no apriete la barra de posición con avisos largos; del desplegable, el aspecto de la flecha y el corte al cambiar de velocidad sonando |
| 7 | Pastilla desplegable (2026-12-17): el 100 % y las velocidades en caché con la calidad actual, de la más rápida a la más lenta y con la actual marcada; elegir una la aplica al momento en el mismo punto (sigue sonando si sonaba, en pausa si estaba en pausa) y deja la casilla de Ralentizar en ese valor; «Otra velocidad…» → Ralentizar; solo en Calidad, con vídeo, sin tarea, sin recortes sin aplicar y fuera de la Práctica | AFK | 1 | Hecha y verificada (`tests/test_speeds.py`, `tests/test_cached_speeds.py`, `tests/test_speed_menu.py`, `tests/test_video_frame.py`) |

Las fases 3, 4 y 5 son independientes entre sí. Documentación (historia 38) hecha: `CONTEXT.md` (la superposición tiene tres elementos) y README.

Decisiones tomadas al implementar (no estaban en el PRD):
- Fase 7: cambiar a otro archivo de vídeo perdía la posición (el reproductor descarta la pedida antes de que cargue); se arregla al cargar, y vale también para «Aplicar velocidad».
- Fase 7: la lista del desplegable comprueba cada porcentaje del rango de la casilla (25 a 150 %, 126 pasos) contra la caché, sin guardar un índice, para que nunca esté desfasada.
- En modo Rápido no hay velocidad pendiente (la casilla se aplica al instante); al volver a Calidad con la casilla en otro valor, la pastilla dice «100 % · N % pendiente».
- Un fondo activado lleva un borde del color de acento cuando la velocidad no es normal.
