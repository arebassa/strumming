# 0025 — Alargar o acortar una sección arrastrando sus bordes

Estado: implementada en la rama `ajustar-bordes-bucle`, sin probar en la app real. Amplía el PRD 0017, que lo dejaba fuera.

## Qué hace

Arrastrar el borde izquierdo o derecho de un bloque de la franja de las secciones (en cualquier modo de la app donde se vea).

- La sección **conserva su tipo**: la de compases salta de raya en raya; la de segundos obedece al Modo de los bucles en vigor.
- El borde **se frena** contra la sección vecina y los extremos del vídeo.
- Mínimo: un compás, un pulso o (Libre) 0,15 s.
- En pausa, el vídeo enseña por dónde va el borde y al soltar vuelve a donde estaba; sonando, no salta.
- Si era el bucle que se repite, adopta los extremos nuevos al soltar; si la reproducción queda fuera, va al inicio.
- Sin moverse, pulsar un borde es el clic de siempre. ⌘Z deshace el arrastre entero.
- Solo los bordes: el bloque entero no se desplaza.
