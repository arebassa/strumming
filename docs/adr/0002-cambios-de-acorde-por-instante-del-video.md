---
status: accepted
---

# Guardar los cambios de acorde por instante del vídeo, no por posición en la cuadrícula

Cada cambio de acorde se guarda como un instante del vídeo original (segundos), no como una posición de la cuadrícula (compás, pulso, subdivisión). El compás y el pulso que se muestran se calculan siempre a partir de ese instante con la cuadrícula vigente. Se hace así porque el cambio es un hecho que ocurre en el vídeo, mientras que la cuadrícula es una interpretación que el usuario corrige con frecuencia (mueve el inicio del compás, cambia el tempo, reanaliza).

## Considered Options

- **Por posición en la cuadrícula:** la marca cae siempre exactamente en una posición, pero se mueve con la cuadrícula. Corregir el inicio del compás medio pulso desplazaría todas las marcas ya hechas y obligaría a rehacerlas.

## Consequences

- El ajuste a la cuadrícula ocurre una sola vez, al marcar: la marca se coloca en el instante de la posición más cercana. Después se puede arrastrar (mientras se arrastra es libre; con el imán activo, al soltarlo se pega al pulso más cercano, y un clic de menos de 4 px no cuenta como arrastre), o volver a ajustar con los botones ‹ ›. Puede desactivarse para cambios que caen fuera de la cuadrícula.
- Si el usuario corrige luego la cuadrícula, una marca puede quedar entre dos posiciones; no se mueve sola.
- Reanalizar el vídeo no toca los acordes: no dependen de los rasgueos detectados.
- Como todo lo demás (rasgueos, bucles, cuadrícula), los instantes están en tiempo del vídeo **original**, así que son consistentes a cualquier velocidad de reproducción.
- Los acordes se guardan en el mismo fichero `.strum.json` que el resto del análisis; el formato debe seguir cargando ficheros anteriores sin acordes.
