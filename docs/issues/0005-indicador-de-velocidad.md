# Fases del PRD 0005 (indicador de velocidad) y su estado

Estado a 2026-12-14. «Verificado» = hay prueba automática. HITL = necesita que una persona lo juzgue.

| # | Fase | Tipo | Bloqueada por | Estado |
|---|------|------|---------------|--------|
| 1 | Pastilla de la velocidad real en la franja de transporte (real, pendiente solo en Calidad, ámbar si no es 100 %, tooltip, clic → Ralentizar) | AFK | — | Hecha y verificada (`tests/test_speed_indicator.py`) |
| 2 | Etiqueta de velocidad sobre el vídeo: tercer elemento de la superposición, abajo a la derecha, `60 %` / `60 % → 75 %`, solo si no es 100 % o hay pendiente | AFK | 1 | Hecha y verificada (`tests/test_overlay_drag.py`, `tests/test_speed_indicator.py`) |
| 3 | Pestañas en «Ajustes de la superposición…» y ajustes propios de la velocidad (posición, aspecto, mostrar a 100 %, avisar de la pendiente, color; sin destello) | AFK | 2 | Hecha y verificada |
| 4 | Arrastrar la etiqueta y vista previa tenue con el ratón encima del vídeo | AFK | 2 | Hecha y verificada |
| 5 | Etiqueta en el vídeo exportado: casilla «Velocidad» que parte de la configuración, velocidad de la exportación, sin etiqueta a 100 % | AFK | 2 | Hecha y verificada (extremo a extremo en `tests/test_export.py`) |
| 6 | Validación a ojo con un vídeo real | HITL | 2, 3, 5 | **Pendiente**: aspecto de la etiqueta sobre vídeo real y con distintas luces, legibilidad del ámbar sobre fondos claros, que la pastilla no apriete la barra de posición con avisos largos |

Las fases 3, 4 y 5 son independientes entre sí. Documentación (historia 38) hecha: `CONTEXT.md` (la superposición tiene tres elementos) y README.

Decisiones tomadas al implementar (no estaban en el PRD):
- En modo Rápido no hay velocidad pendiente (la casilla se aplica al instante); al volver a Calidad con la casilla en otro valor, la pastilla dice «100 % · N % pendiente».
- Un fondo activado lleva un borde del color de acento cuando la velocidad no es normal.
