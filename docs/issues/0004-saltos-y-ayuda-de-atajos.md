# Fases del PRD 0004 (saltos, ayuda de atajos y tooltips) y su estado

Estado a 2026-12-14. «Verificado» = hay prueba automática. HITL = necesita que una persona lo juzgue.
Desglose propuesto a posteriori, a partir del PRD ya implementado.

| # | Fase | Tipo | Bloqueada por | Estado |
|---|------|------|---------------|--------|
| 1 | Saltos de reproducción: seis botones `−5 −1 −0,5 [▶] +0,5 +1 +5` y acciones con atajos (⌥ 1 s, ⇧ 5 s, ⌥⇧ 0,5 s), con límites 0 y duración y sin actuar al escribir en un cuadro de texto | AFK | — | Hecha y verificada (`tests/test_menus_layout.py`) |
| 2 | Ayuda de atajos con formato profesional, generada desde las acciones del menú: tarjetas por menú, teclas dibujadas, búsqueda, ⌘/, no modal, sección del ratón | AFK | — | Hecha y verificada |
| 3 | Atajos en los tooltips, desde la acción de cada botón (y que sobrevivan a los textos dinámicos de deshacer y rehacer) | AFK | 1 | Hecha y verificada |
| 4 | Validación a ojo y a mano con tu Mac | HITL | 1, 2, 3 | **Pendiente**: aspecto de los botones de salto en la franja, comodidad de los atajos con modificadores, choques con atajos del sistema, «Rehacer» como ⇧⌘Z |

Las fases 2 y 3 son independientes entre sí. README actualizado (historia 32).

Decisiones tomadas al implementar (no estaban en el PRD):
- Los atajos de salto no actúan con el foco en un cuadro de texto, un campo numérico o un desplegable; los botones sí, porque no dependen del foco (se detectó con teclas reales). Actualizado el 2026-12-19: el editor de la Letra (varias líneas) también cuenta, y ⇧←/⇧→ con el cursor en un texto lo seleccionan en vez de saltar (en el Mac las flechas llegan con la bandera de teclado numérico y Qt no las daba por del texto; ahora se comprueba con pulsaciones de teclas reales).
- «Siguiente sin asignar» pierde el atajo en su texto y lo lleva en el tooltip.
