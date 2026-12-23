# PRD: Ver los compases que vienen

Estado: implementado en la rama `compases-visibles`, sin validar a ojo. Sale de una sesión de preguntas con la persona que usa la app. Amplía el PRD 0021. Vocabulario: `CONTEXT.md` («Fila del compás», «Secuencia de reproducción»). Guardado por canción: ADR 0006.

## Problem Statement

Mientras practico solo veo los acordes del compás que suena, así que el siguiente me llega de golpe. Además, con un bucle activo, el «acorde siguiente» anuncia el que viene en la canción y no el que voy a tocar.

## Solution

La fila del compás puede enseñar de 1 a 4 compases, uno debajo de otro: el que suena arriba y los que vienen debajo, atenuados. Lo que «viene» (filas, acorde siguiente y pulsos restantes) sale de la **secuencia de reproducción**: la canción, el bucle dando vueltas o lo que contiene el vídeo exportado. Con 1 compás y sin bucle, todo se ve como ahora.

## User Stories

1. Como guitarrista, quiero elegir cuántos compases veo, de 1 a 4, para anticipar lo que necesite.
2. Quiero que el valor de entrada sea 1, para que nada cambie si no lo toco.
3. Quiero un valor global y otro propio por canción, para que las canciones difíciles enseñen más.
4. Quiero restablecer el propio de la canción como el resto de la superposición, y usarlo como predeterminado.
5. Quiero que el compás que suena esté siempre arriba, para no buscarlo.
6. Quiero que el compás que suena siga donde hoy tengo colocada la fila, cambie o no el número de compases.
7. Quiero los pulsos alineados en vertical, para comparar compases de un vistazo.
8. Quiero los compases futuros atenuados y separados con una línea, para no confundirlos con el actual.
9. Quiero que solo se resalten el acorde y el pulso que suenan.
10. Quiero que las filas suban de golpe al cambiar de compás, sin animación y sin cambiar a mitad de compás.
11. Quiero que el ancho de las casillas sea el mismo en todas las filas y en toda la canción.
12. Quiero que al acabar la canción las filas sobrantes queden vacías sin que el conjunto encoja.
13. Quiero que el grupo del acorde actual, siguiente y pulsos no se mueva por añadir compases.
14. Quiero que, si el conjunto se sale del vídeo, se desplace solo el conjunto, sin cambiar lo que guardé.
15. Quiero que se me avise si no cabe o se solapa, y poder usar «Ajustar al vídeo».
16. Quiero arrastrar el conjunto de compases como hoy arrastro la fila.
17. Quiero que con un bucle activo las filas den la vuelta, para ver el primer compás antes de volver a él.
18. Quiero que un bucle más corto que las filas visibles repita sus compases hasta llenarlas.
19. Quiero que el acorde siguiente y los pulsos restantes sigan el bucle, para que no contradigan a las filas.
20. Quiero que de un compás que el bucle corta solo se vea la parte que suena, en su sitio.
21. Quiero que con «Repetir todo» el final anticipe el principio.
22. Quiero que el vídeo exportado siga la secuencia que contiene: nada después de su final.
23. Quiero que al exportar un bucle con subida de velocidad cada pasada anticipe la siguiente, y la última no.
24. Quiero que exportar desde la línea de comandos dé el mismo vídeo que desde la app.
25. Quiero ver en el `.export.json` cuántos compases se usaron.
26. Quiero que mis proyectos anteriores se abran igual que antes.

## Implementation Decisions

### Ajuste
- «Número de compases visibles», 1–4, por defecto 1, en los ajustes de Acordes junto a la fila. Se guarda por canción como diferencia sobre la global, en el bloque de la fila. No hace nada con la fila apagada.

### Secuencia de reproducción
- Lista ordenada de tramos del vídeo original, circular o no. Canción: el vídeo entero, no circular. Bucle activo (temporal o sección) con la reproducción dentro: ese tramo, circular. «Repetir todo»: la canción, circular (vuelve al inicio de la canción). Exportación: los tramos que se exportan, en su orden y con sus repeticiones, no circular.
- La secuencia se parte en trozos de compás. Tramos contiguos se unen; un trozo más corto que la tolerancia de la fila se descarta.
- Las filas son el trozo actual y los siguientes de la secuencia.
- El acorde siguiente es el primer cambio por delante en la secuencia. El salto del final al principio cuenta como cambio solo si el nombre del acorde es distinto; si no hay ninguno distinto, no hay siguiente. Los pulsos restantes se cuentan a través del salto.
- Si tras el salto cambia el acorde, el destello y el «desde cuándo» cuentan desde el inicio del tramo.

### Dibujo
- Cada fila es la actual de hoy (casillas, `›`, línea de duración, subdivisiones según el ajuste). El subrayado de pulso y el resaltado, solo en la primera.
- Un único fondo para el conjunto, con el alto de todas las filas, también las vacías. Línea horizontal entre filas.
- Un trozo parcial deja en blanco (sin punto ni línea) los pulsos que no suenan; su primera casilla audible lleva el acorde vigente.
- Con más de un compás, un compás sin nombres se dibuja igual (puntos); con uno solo se mantiene lo de hoy.
- La atenuación de las filas futuras es fija, sin ajuste.

### Colocación
- La posición guardada de la fila sigue siendo un centro: el de la **primera** fila. Las demás crecen hacia abajo.
- Unida: debajo del grupo; si el conjunto entero no cabe debajo, encima.
- La corrección de borde, los avisos y «Ajustar al vídeo» usan el conjunto entero.
- El sitio reservado se calcula para la canción y la secuencia vigente: puede recalcularse al cambiar de bucle, nunca durante la reproducción.

### Lo que no cambia
Detección, cuadrícula, marcas y el archivo de la canción salvo el ajuste nuevo. Los metadatos de exportación ya llevan la superposición efectiva: incluirán el parámetro.

## Testing Decisions

Se prueba lo que se ve en un instante, no cómo se calcula.
- **Puro:** «qué se ve en el instante t de esta secuencia» (filas, siguiente, pulsos): sin bucle, circular, bucle de un compás, bucle que corta compases por los dos lados, tramos repetidos, final sin nada.
- **Qt sin pantalla:** el rectángulo del compás actual y el del acorde actual no cambian entre 1 y 4 compases; filas vacías conservan la altura; con 1 compás y sin bucle el dibujo es idéntico, píxel a píxel, al de antes.
- **Pantalla = exportado = CLI** con 3 compases.
- Antecedentes: pruebas de la fila, de la colocación de acordes, de la superposición por canción y de la exportación por CLI. Vídeo antes/después según `AGENTS.md`.

## Out of Scope

Animaciones; disposición horizontal de varios compases; atenuación configurable; una opción de bucle en la CLI; cambios en detección, cuadrícula o marcas.

## Further Notes

- Otro cambio deliberado: un fragmento exportado que empieza o acaba a mitad de compás solo dibuja la parte de ese compás que contiene.
- Cambio deliberado respecto a hoy, también con 1 compás: el final de un fragmento exportado ya no anuncia el acorde que viene después.
- Falta juzgar a ojo (solo la persona): legibilidad con 3–4 filas en el móvil, grado de atenuación y que no tapen las manos.
