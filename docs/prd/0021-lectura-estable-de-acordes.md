# PRD: Lectura estable de los acordes sobre el vídeo

Estado: **implementado** en la rama `lectura-estable-acordes` (2026-12-22), sin fusionar y sin validar a ojo. Sale de la auditoría `instructions/Strumming_auditoria_para_agente.md` y de una sesión de preguntas con la persona que usa la app. Fases: `docs/issues/0021-lectura-estable-de-acordes.md`. Decisión de guardado: `docs/adr/0006-superposicion-por-cancion-como-diferencias.md`. Vocabulario: `CONTEXT.md`. El defecto del desfase audio-vídeo va aparte: `docs/issues/0022-signo-del-desfase-audio-video.md`.

## Problem Statement

Practico rasgueo mirando la mano izquierda en un vídeo exportado, en el móvil, en un atril y con las dos manos ocupadas. El cuadro de acordes cambia de ancho y de sitio según el nombre, el acorde siguiente y el compás: el acorde que suena salta de un extremo a otro de la fila sin haber cambiado, y tengo que buscarlo. No puedo decidir por separado qué se ve ni dónde, y lo que coloco para un vídeo no vale para otro con distinto encuadre.

## Solution

La superposición de acordes pasa a ser un **grupo** (acorde actual, acorde siguiente y pulsos restantes) más una **fila del compás**. El centro del nombre del acorde actual es el **punto de referencia**: no se mueve. Cada elemento tiene un **espacio reservado** calculado para toda la canción, se enciende y apaga sin mover a los demás, y la colocación y los tamaños pueden ser propios de cada canción. La fila es una casilla por pulso, con una línea que marca la duración exacta de cada acorde.

## User Stories

1. Quiero que el acorde actual no se mueva nunca durante la canción, para no buscarlo.
2. Quiero encender y apagar por separado el acorde actual, el siguiente, los pulsos restantes, la fila y el destello.
3. Quiero tener la presentación con fila y la presentación sin fila solo cambiando ajustes.
4. Quiero una plantilla para el actual, otra para el siguiente y otra para los pulsos, con texto libre, partes opcionales y varias líneas.
5. Quiero la etiqueta `{beats}` para escribir solo el número de pulsos.
6. Quiero que mi plantilla anterior no se pierda al actualizar.
7. Quiero el siguiente a la derecha, izquierda, arriba o abajo del actual.
8. Quiero los pulsos pegados al acorde siguiente (por defecto) o al actual, y nunca entre los dos.
9. Quiero una flecha del actual al siguiente que se oriente sola y que pueda apagar.
10. Quiero arrastrar el grupo junto a la mano izquierda, y la fila unida a él o en otra zona.
11. Quiero ver en la fila en qué pulso cambia cada acorde.
12. Quiero distinguir en la fila un cambio entre pulsos de uno en el pulso.
13. Quiero ver las subdivisiones nunca, siempre o solo donde hay un cambio.
14. Quiero ver subrayado el pulso actual, y poder quitarlo.
15. Quiero que el destello señale solo el acorde que toca ahora.
16. Quiero un tamaño para el grupo y otro para la fila, y en «Avanzados» la proporción del siguiente y de los pulsos.
17. Quiero que cada canción guarde solo lo que cambié en ella y herede lo demás de mis preferencias.
18. Quiero usar la colocación de una canción como predeterminada, restablecerla por bloques y ver qué es propio.
19. Quiero que se avise si algo se solapa o no cabe, con la causa, sin que la app cambie mis tamaños.
20. Quiero «Ajustar al vídeo» cuando algo no cabe, y poder deshacerlo.
21. Quiero ver al instante y sin reproducir cómo queda, con el espacio reservado marcado.
22. Quiero que el vídeo exportado sea igual que la pantalla, sin contornos ni avisos.

## Implementation Decisions

### Elementos y plantillas
- Etiquetas disponibles: actual `{current}`, `{grade}`; siguiente `{next}`, `{next_grade}`; pulsos `{in}` (`2 pulsos`), `{beats}` (`2`). La fila usa la primera línea de la plantilla del actual.
- Por defecto: actual `{current}`, siguiente `{next}`, pulsos `en {beats}`.
- Visibilidad, plantillas, colores, opacidad, margen, fondo, destello, flecha, modo de subdivisiones y subrayado son **globales**. Los valores de fábrica de visibilidad no cambian (siguiente y fila apagados); flecha y subrayado, encendidos; subdivisiones, «solo donde hay cambios».
- El botón «Avisar del acorde siguiente», su menú y la casilla de exportar encienden y apagan a la vez siguiente y pulsos; por separado, en los ajustes.
- La presentación nueva **sustituye** a la anterior; no hay modo antiguo.

### Estabilidad y colocación
- La posición del grupo es la del punto de referencia, en proporción al ancho y alto del vídeo, no al hueco libre del cuadro.
- Lo quieto es el centro del **nombre** del acorde; grado, texto propio y líneas extra crecen a su alrededor. Sin `{current}` en la plantilla, la referencia es la primera etiqueta.
- El espacio de cada elemento es el máximo de su plantilla aplicada a toda la canción, con los tamaños vigentes. Se recalcula al editar acordes, cuadrícula o ajustes, nunca durante la reproducción.
- Elemento apagado o sin contenido: su hueco sigue. Cada elemento tiene su propio fondo, del tamaño de su hueco.
- Pulsos: debajo de su acorde; si ahí está el otro, encima. Se separan de su acorde menos de lo que se separan los acordes entre sí. Las separaciones no son ajustables. El hueco entre acordes incluye el de la flecha.
- Flecha: centrada entre ambos, solo si el siguiente está activo y tiene contenido; escala con el grupo y usa el color del texto. No toca el texto de las plantillas.
- **Borde:** si algo sobresale y cabe, se desplaza lo mínimo, una vez para toda la canción, sin cambiar lo guardado. El grupo se corrige contando **todos** sus huecos, también los apagados (así apagar no mueve nada).
- **Fila unida** (por defecto): centrada debajo del grupo; si no cabe debajo, encima. Se coloca después del grupo y nunca lo desplaza. Arrastrarla la suelta; se vuelve a unir desde los ajustes.
- Destello: solo el fondo del acorde actual, 0,40 s del vídeo original. Desaparece el destello alrededor del vídeo. Con el actual apagado no hay destello.

### Fila del compás
- Una casilla por pulso, todas del mismo ancho (el de la casilla más llena de la canción). Todos los nombres del mismo tamaño; el activo se distingue por el fondo y los demás van atenuados.
- El pulso 1 muestra el acorde vigente. Los pulsos sostenidos, un punto. Se muestra aunque haya un solo acorde.
- El nombre va en la casilla del pulso en que empieza el acorde, en orden; nunca pasa a otra por falta de sitio. Con `›` delante si entra dentro del pulso.
- **Tolerancia:** 40 ms del vídeo original, como mucho media subdivisión. Hasta 40 ms antes o después de un pulso cuenta como en el pulso, solo para casilla, `›` y subdivisiones. La línea, el resaltado, la reproducción y lo guardado usan el instante real.
- Hasta 40 ms antes del pulso 1, el acorde es del compás nuevo (en esos milisegundos la fila saliente no resalta ningún nombre, pero su línea sí muestra el tramo). Antes de eso, va en el último pulso con `›` y el compás siguiente lo muestra como vigente.
- **Línea de duración:** tramo exacto de cada acorde; cada pulso mide lo mismo en pantalla y la posición interna se calcula con la duración real de ese pulso (tempo variable). Marcas de pulso más visibles que las de subdivisión. El tramo activo, del color del resaltado y **más grueso**; los demás, grises alternos con un hueco entre ellos.
- Subdivisiones: «Ninguna», «Todas» o «Solo en pulsos con cambios» (las de todo el compás se ven desde su inicio). No cambian medidas.
- Subrayado del pulso actual: todo el ancho del pulso, bajo la línea.
- Sin cuadrícula o antes del inicio de la canción no hay fila.

### Tamaños
- Tamaño del grupo (el ajuste de tamaño actual) y de la fila. «Avanzados»: siguiente 80 % y pulsos 60 % respecto al actual, con «Restablecer proporciones». Valores provisionales.
- Nunca se reduce nada solo.

### Por canción
- La canción guarda, atributo a atributo, solo lo que difiere: posición del grupo, lado del siguiente, acorde de los pulsos, posición de la fila, unida o suelta, tamaño del grupo, tamaño de la fila, proporción del siguiente y de los pulsos.
- Cambiar uno de esos con una canción abierta lo guarda en ella; sin canción, en la global.
- Tres bloques en la interfaz, cada uno con «propio de esta canción · restablecer»: **grupo** (posición y distribución), **fila** (posición y unión), **tamaños**.
- «Usar como predeterminada» copia a la global lo efectivo de la canción y borra sus diferencias.
- Entra en deshacer, versiones, traslado y compartir. Otra instalación aplica lo propio de la canción sobre su global. Una app anterior lo pierde al guardar.
- La clave es (elemento, atributo), para poder usarlo después con otros elementos. No se hace interfaz genérica.

### Avisos
- Tres casos: corregido por el borde (sin aviso), solape entre elementos independientes (grupo, fila, metrónomo, velocidad, sección), y no cabe (cuánto y por qué: acorde, compás y pulso).
- Solo cuentan los elementos activos y las opciones de esa exportación. Se ven en los ajustes y al exportar; no impiden nada ni aparecen en el vídeo ni al practicar.
- La colocación se calcula con la canción entera aunque se exporte un fragmento.
- Contornos del espacio reservado y del punto de referencia: con los ajustes de Acordes abiertos y al arrastrar. Se previsualiza con el instante actual; si no basta, con datos de ejemplo marcados «Ejemplo».
- «Ajustar al vídeo»: solo cuando algo no cabe; reduce grupo y/o fila al mayor tamaño que cabe, manteniendo proporciones, solo en la canción actual, deshacible. No resuelve solapes.

### Compatibilidad
- Canciones anteriores: sin nada propio.
- Ajuste anterior «siguiente»: su valor pasa a siguiente y a pulsos; el de «todos los acordes del compás», a la fila.
- Posición anterior: sus proporciones pasan a ser las del punto de referencia; la corrección de borde la mete dentro.
- Plantilla anterior, línea a línea: sin etiquetas de siguiente ni `{in}`, va al actual; solo de siguiente, al siguiente; solo `{in}`, a los pulsos. Si alguna línea las mezcla, el actual queda en `{current}` (más `[ {grade}]` si lo usaba), los demás por defecto, y los ajustes muestran una vez la plantilla original para copiarla. **La plantilla original se conserva guardada.**
- Flechas escritas en una plantilla: no se tocan; con la flecha encendida, los ajustes avisan de que se verán dos.

### Decisiones adoptadas sin preguntar
Fila unida debajo del grupo; arrastrarla la suelta; corrección de borde con todos los huecos; fondo por elemento; `en {beats}` por defecto; botón rápido para siguiente y pulsos; reparto de plantillas antiguas; «Ajustar al vídeo» solo reduce; sin canción se edita la global; color y grosor del tramo activo.

## Testing Decisions

Se prueba lo que se ve y se guarda, no cómo se calcula.
- **Puro (sin Qt):** modelo de la fila (casilla, `›`, tramos, subdivisiones) con límites a ±39 y ±41 ms de un pulso y del cambio de compás, media subdivisión con tempo alto, tempo variable, 3/4 y tresillos, dos y tres cambios en un pulso; herencia y restablecimiento; reparto de plantillas antiguas; geometría de los huecos a partir de medidas dadas.
- **Qt sin pantalla:** el rectángulo del nombre del actual es idéntico en todos los instantes de una canción con nombres cortos, largos, grados y último acorde; apagar cada elemento no mueve los demás; pantalla y exportado dan el mismo dibujo (también con fragmento, zoom y altura reducida); contornos y avisos no salen en el exportado.
- **Arquitectura:** `tests/test_architecture.py` en verde.
- Antecedentes: pruebas de la fila de acordes, de la plantilla, de arrastre de la superposición y de exportación.

## Validación visual pendiente (solo la persona)
Legibilidad en el móvil en el atril; tamaños y proporciones 100/80/60 y de la fila; grosor y colores de la línea, marcas y subrayado; punto en los sostenidos; separaciones y flecha; duración del destello; que no tape las manos.

## Out of Scope
Flechas de dirección de rasgueo (habrá que distinguirlas de la flecha de acordes); colocación por canción de metrónomo, velocidad y sección; posicionamiento libre dentro del grupo; resolver solapes automáticamente; herramientas nuevas para revisar marcas.

## Further Notes
- **Las marcas de esta canción:** la auditoría las ve desplazadas. La app no lo corrige: se hace a mano con «Imán» apagado y arrastrando. Recomendación de la auditoría para marcar: el primer rasgueo audible del acorde nuevo. La fila muestra lo marcado, no lo que suena.
- Cambia la historia 11 del PRD 0019 (la fila ya no sustituye a la primera línea) y el reparto de etiquetas de su plantilla única. Compatible con los ADR 0002 (las marcas son segundos del vídeo y no se tocan) y 0003.
- Trabajo futuro: destello en segundos de reproducción; extender la colocación por canción a otros elementos.

### Decisiones tomadas al implementar

- Un elemento apagado conserva su hueco: un siguiente apagado puede seguir empujando el grupo desde un borde.
- Hasta 40 ms antes del primer pulso, la fila del compás que acaba no resalta ningún nombre: el acorde que entra ya cuenta como del compás siguiente.
- Una plantilla antigua con `{current}` y `{next}` en la misma línea no se puede separar sola: el actual queda como `{current}` (más `[ {grade}]` si usaba el grado) y la original se conserva y se enseña.
- Los avisos de la exportación se calculan con la canción entera, también al exportar un fragmento.

