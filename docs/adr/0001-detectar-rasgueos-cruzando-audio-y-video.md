---
status: accepted
---

# Detectar rasgueos cruzando audio y vídeo

Cada rasgueo se clasifica cruzando dos fuentes: el audio fija el instante de los rasgueos sonoros (ataques) y el vídeo de la mano fija la dirección y detecta los rasgueos fantasma (movimiento sin ataque en el audio). Se descarta usar solo audio como primera versión porque el audio no deja rastro de los fantasmas, y sin ellos el patrón de rasgueo queda incompleto, que es justo lo que el usuario necesita para aprender canciones.

## Considered Options

- **Solo audio:** más simple y robusto, pero no ve los rasgueos fantasma ni la dirección.
- **Solo vídeo:** ve todo el movimiento, pero el instante de cada rasgueo es impreciso (30 fps) y no distingue sonoro de fantasma.

## Consequences

- Los vídeos deben tener encuadre estable con la mano de rasgueo entera a la vista (los graba el usuario).
- El seguimiento de la mano pasa a ser parte central del producto, no un añadido. Se implementó con **flujo óptico** en una región de la mano (automática o marcada a mano), no con MediaPipe: en un vídeo real de prueba la mano sale grande, muy desenfocada y cortada por el encuadre, y es justo donde un detector de manos pierde el seguimiento. MediaPipe no se probó sobre ese vídeo; sigue siendo una alternativa si el flujo óptico falla con otros encuadres.
- El audio manda en el tiempo; el vídeo solo aporta dirección y presencia de movimiento, por lo que 30 fps es el mínimo viable y 60 fps lo recomendado.
