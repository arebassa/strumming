# PRD: Secciones de la canción

Estado: listo para implementar (`ready-for-agent`). Archivo local, igual que los PRD anteriores (el proyecto no tiene gestor de incidencias).
Vocabulario: `CONTEXT.md` (**Sección**, Cuadrícula, Bucle, Superposición, Práctica). Origen: mejora nº 7 de la lista de mejoras propuesta
para practicar rasgueo y aprender canciones; diseño cerrado en una sesión de preguntas y con un prototipo de interfaz que se aprobó.
Sin ADR: la decisión es fácil de revertir y no resulta sorprendente leyendo el código.

## Problem Statement

Una canción tiene partes (intro, verso, estribillo, puente) y la parte que me cuesta casi nunca es la canción entera. Hoy puedo marcar
un bucle con Mayús+arrastrar, pero es libre (en segundos, a ojo), no se guarda, no tiene nombre y hay que volver a dibujarlo cada vez que
quiero practicar «el estribillo». Tampoco puedo saltar de una parte a otra sin buscar el compás a mano.

## Solution

Poder dar nombre a trozos de la canción. Marco un bucle, lo guardo como **sección** («Estribillo») y la app lo ajusta a compases. Las
secciones se ven como una franja con nombre sobre los compases de la línea de tiempo y como una lista en un panel «Secciones». Un clic
salta al inicio de una sección, un doble clic la convierte en bucle, y dos atajos saltan a la sección anterior o siguiente. En la
Práctica, elegir una sección la convierte en el bucle de la subida progresiva. En el diálogo de exportar se puede exportar una sección.
Las secciones se guardan con la canción y siguen a los compases si cambia la cuadrícula.

## User Stories

1. Como guitarrista, quiero guardar el bucle que tengo marcado como una sección con nombre, para no volver a dibujarlo.
2. Como guitarrista, quiero que los extremos de la sección se ajusten al compás más cercano, para que empiece siempre en el pulso 1.
3. Como guitarrista, quiero ver antes de guardar en qué compases quedaría el bucle, para saber qué voy a guardar.
4. Como guitarrista, quiero que el botón de guardar esté desactivado cuando no hay bucle, y que me diga por qué.
5. Como guitarrista, quiero que sin cuadrícula no se puedan crear secciones y que la app lo explique, para no guardar algo sin compases. *(Actualizado el 2026-12-18, PRD 0017: sin cuadrícula se pueden guardar bucles como secciones en segundos.)*
6. Como guitarrista, quiero que al guardar me sugiera los nombres usados y los típicos (Intro, Verso, Estribillo, Puente, Solo, Final), para escribir menos.
7. Como guitarrista, quiero poder repetir un nombre (varios «Estribillo»), para reflejar que la canción lo repite.
8. Como guitarrista, quiero que una sección no pueda cruzarse con otra, y que si lo intento me diga con cuál choca, para no tener estructuras incoherentes.
9. Como guitarrista, quiero poder dejar compases sin sección, para no tener que nombrar todo.
10. Como guitarrista, quiero ver las secciones como una franja con su nombre encima de los compases de la línea de tiempo, para ver la estructura de un vistazo.
11. Como guitarrista, quiero que las secciones con el mismo nombre (o que empiezan igual: «Estribillo» y «Estribillo final») tengan el mismo color, para reconocerlas.
12. Como guitarrista, quiero un panel «Secciones» con una fila por sección y sus compases, para tener la lista a mano.
13. Como guitarrista, quiero que la sección en la que estoy se resalte en la lista y en la franja mientras se reproduce, para saber dónde voy.
14. Como guitarrista, quiero que un clic en una sección salte a su inicio, para ir directo a esa parte.
15. Como guitarrista, quiero que un doble clic en una sección la convierta en bucle, para practicarla ya.
16. Como guitarrista, quiero atajos para ir a la sección anterior y la siguiente (`[` y `]`), para moverme sin ratón.
17. Como guitarrista, quiero esas mismas acciones en el menú, para descubrirlas y ver su atajo.
18. Como guitarrista, quiero que «sección anterior» desde la mitad de una sección me lleve primero al inicio de esa sección, como hacen los reproductores con las pistas.
19. Como guitarrista, quiero renombrar una sección, para corregir un nombre.
20. Como guitarrista, quiero ajustar el primer y el último compás de una sección, para afinarla sin volver a marcar el bucle.
21. Como guitarrista, quiero borrar una sección, para quitar la que ya no me sirve.
22. Como guitarrista, quiero poder deshacer y rehacer crear, renombrar, ajustar y borrar secciones, como todo lo demás.
23. Como guitarrista, quiero que el rótulo sobre el vídeo diga la sección («Estribillo · Compás 15 · Pulso 2»), para saber dónde estoy sin mirar la línea de tiempo.
24. Como guitarrista, quiero poder apagar el nombre de la sección en el rótulo, para dejarlo como estaba.
25. Como guitarrista, quiero que ese rótulo también salga en el vídeo exportado, con el mismo dibujo.
26. Como guitarrista, quiero que las secciones se guarden con la canción y estén al reabrirla, para no rehacerlas.
27. Como guitarrista, quiero que un fichero de una versión anterior, sin secciones, se abra igual que antes.
28. Como guitarrista, quiero que al reanalizar la canción se conserven mis secciones, como se conservan los acordes y las correcciones.
29. Como guitarrista, quiero que las secciones sigan a los compases al corregir el tempo o el inicio de la canción, para no tener que rehacerlas.
30. Como guitarrista, quiero que si la canción queda con menos compases una sección que se sale se recorte, y que se borre (con aviso) la que queda entera fuera, para no tener secciones imposibles.
31. Como guitarrista, quiero que si cambian los pulsos por compás no se toquen mis secciones, para revisarlas yo.
32. Como guitarrista, quiero, en la Práctica, elegir una sección de una lista, para que sea el bucle de la subida progresiva.
33. Como guitarrista, quiero que al elegir una sección en la Práctica la subida empiece en el primer escalón, para no arrastrar la velocidad de otra parte.
34. Como guitarrista, quiero pasar a la sección siguiente desde la Práctica con un botón, para encadenar partes sin dibujar bucles.
35. Como guitarrista, quiero exportar una sección desde el diálogo de exportar, para llevarme solo esa parte al móvil.
36. Como guitarrista, quiero que el nombre propuesto del fichero exportado incluya la sección, para reconocerlo.
37. Como guitarrista, quiero que exportar una sección admita lo mismo que cualquier otro tramo (velocidad, stems, subida completa, superposición), para no tener casos especiales.
38. Como guitarrista, quiero que la opción «Una sección» esté desactivada si no hay secciones, para no confundirme.
39. Como guitarrista, quiero que el panel de secciones no aparezca en los modos de marcar y nombrar acordes, donde estorba.
40. Como guitarrista, quiero que el bucle temporal de siempre siga funcionando igual, para no perder lo que ya uso.

## Implementation Decisions

- **Modelo de dominio:** una `Section` es nombre + primer compás + último compás (números de compás, 1 = inicio de la canción, ambos
  incluidos). Reglas puras del dominio: redondear un bucle (segundos) a compases con la cuadrícula; detectar solape; ordenar;
  buscar la sección de un compás o de un instante; vecina anterior y siguiente; recortar o eliminar al cambiar el número de compases;
  asignar color por nombre. Sin librerías externas, como el resto del dominio.
- **Anclaje a compases:** se guardan números de compás, no segundos. Al cambiar tempo, inicio de la canción o anclaje de la cuadrícula,
  la sección se mueve con ella. Si hay menos compases, se recorta o se borra con aviso en la barra de estado; si cambian los pulsos
  por compás, no se toca nada.
- **Redondeo:** el inicio se lleva al compás más cercano y el final, al compás que contiene su último instante más cercano; una sección
  ocupa al menos un compás. Sin cuadrícula no hay sección. *(Actualizado el 2026-12-18, PRD 0017: sí la hay, en segundos, para los bucles de «Marcar bucle» y «Guardar el bucle como sección…».)*
- **Datos:** `Analysis` gana una lista de secciones, guardada en el fichero de la canción. Compatibilidad hacia atrás: sin el campo, lista
  vacía. Reanalizar conserva las secciones, igual que conserva acordes y correcciones manuales.
- **Edición:** crear, renombrar, ajustar compases y borrar pasan por el historial de deshacer existente (mismo mecanismo que los acordes).
- **Línea de tiempo:** franja fina con el nombre de cada sección, sobre la regla de compases, con colores suaves; mismo nombre (o
  primera palabra igual) = mismo color; la sección actual se resalta. No sustituye a los acordes ni al bucle.
- **Panel «Secciones»:** encima de «Compases», en los modos Ver, Ralentizar, Rasgueos y Práctica. Clic = ir al inicio; doble clic =
  bucle; clic derecho = renombrar, ajustar o borrar. Botones y atajos «anterior/siguiente» (`[` y `]`) y entradas en el menú.
  Botón «Guardar el bucle como sección…» con la vista previa de compases; diálogo de nombre con sugerencias.
- **Superposición:** el rótulo del compás gana, opcionalmente, el nombre de la sección delante (activado por defecto). Es un ajuste de
  la superposición, y por tanto sale igual en el vídeo exportado.
- **Práctica:** el panel de la Práctica incluye el selector de secciones; elegir una fija el bucle de la subida (mismo camino que un
  bucle a mano) y reinicia la subida; un botón pasa a la sección siguiente. El motor no cambia.
- **Exportar:** nueva opción de tramo «Una sección» con desplegable, desactivada sin secciones; convierte la sección en un tramo
  (inicio y fin en segundos) y el resto del diálogo no cambia; el nombre propuesto incluye la sección.
- **Arquitectura:** reglas en `domain`, sin Qt; el guardado en el almacén JSON existente; la interfaz solo traduce a widgets. Lo que
  decide qué cambia (crear, validar solape, recortar tras un cambio de cuadrícula) vive en dominio o aplicación, no en la ventana.
- **Fuera del modelo:** el bucle sigue siendo libre y sin guardar; guardar una sección solo copia sus extremos redondeados. *(Actualizado el 2026-12-18, PRD 0017: en la Práctica, «Marcar bucle» crea directamente una sección «Bucle N»; el bucle temporal de Mayús+arrastrar sigue sin guardarse; sin cuadrícula la sección va en segundos.)*

## Testing Decisions

- Un buen test comprueba comportamiento visible: qué compases resultan de un bucle, qué rechaza el solape, qué queda tras cambiar la
  cuadrícula, qué se guarda y se recupera. No comprueba cómo está dibujada la franja píxel a píxel.
- **Dominio (puro, el seam más alto):** redondeo de bucles a compases (extremos exactos, a mitad de compás, de un compás, fuera de
  rango); solapes; sección de un compás y de un instante; anterior y siguiente (desde dentro y desde fuera de una sección); recorte y
  borrado al reducirse los compases; colores por nombre.
- **Persistencia:** ida y vuelta con secciones; fichero antiguo sin secciones; reanalizar las conserva.
- **Ventana (sin pantalla, como `test_modes_chords.py` y `test_practice_ui.py`):** guardar el bucle como sección, rechazo por solape y
  por falta de cuadrícula, clic y doble clic, atajos, renombrar/ajustar/borrar y deshacer, rótulo con y sin nombre de sección.
- **Práctica:** elegir una sección fija el bucle y reinicia la subida; pasar a la siguiente.
- **Exportar:** la opción «Una sección» da el tramo correcto, el nombre propuesto y queda desactivada sin secciones; una exportación
  real de una sección con ffmpeg comprueba la duración.
- Antecedentes: `tests/test_modes_chords.py`, `tests/test_practice_ui.py`, `tests/test_export_practice.py`, `tests/test_practice_domain.py`.

## Out of Scope

- **Detección automática de secciones** (verso, estribillo) a partir del audio.
- **Patrones de rasgueo por sección** y editar un patrón una vez para todas las apariciones de «Estribillo».
- **Encadenar secciones en un plan de práctica** («verso y luego estribillo, subiendo cada uno») y exportar varias seguidas en un vídeo.
- **Colores elegibles** y secciones anidadas o solapadas.
- Registro de práctica por sección (mejora nº 9).

## Further Notes

- El prototipo de interfaz aprobado (franja, panel, guardar desde el bucle, rótulo) fue desechable y no se conserva; este documento recoge sus decisiones.
- «Parte», «bloque» y «tramo» se evitan en la interfaz: **Sección** es el término del glosario, y «tramo de acorde» sigue siendo otra cosa.
