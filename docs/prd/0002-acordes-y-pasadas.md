# PRD: Acordes y pasadas — marcar cambios de acorde, nombrarlos y trabajar por modos

Estado: listo para implementar (`ready-for-agent`). Archivo local, igual que el PRD 0001. Decisión de almacenamiento registrada en `docs/adr/0002-cambios-de-acorde-por-instante-del-video.md`. Vocabulario: `CONTEXT.md` (Cambio de acorde, Tramo de acorde, Pasada, Cuadrícula).

## Problem Statement

Para aprender una canción no basta con el patrón de rasgueo: necesito saber qué acorde suena en cada momento y en qué punto del compás cambia. Hoy el programa no tiene ningún concepto de acorde. Además, la pantalla ya está llena de controles de rasgueo, y cuando solo quiero ver el vídeo, o marcar cosas deprisa, me estorba lo demás. Trabajo en vueltas sucesivas sobre el mismo vídeo (verlo, verlo despacio, marcar cambios, nombrar acordes), cada una con un solo objetivo, y la herramienta no acompaña ese modo de trabajar.

## Solution

Dos cosas que se apoyan entre sí:

1. **Acordes en dos pasadas.** En una pasada marco los **cambios de acorde** con un clic rápido (o una tecla) mientras el vídeo suena, a la velocidad que quiera. Cada marca salta sola a la posición de la cuadrícula más cercana, así queda ligada al compás y al pulso. En otra pasada **nombro** cada **tramo de acorde** (lo que hay entre dos cambios) escribiendo con sugerencias; Enter confirma y pasa al tramo siguiente. Sobre el vídeo, la capa transparente del metrónomo visual muestra un destello en cada cambio, el acorde actual y, opcionalmente, el siguiente con los pulsos que faltan.
2. **Barra de modos.** Un botón por tipo de pasada (Ver, Ralentizar, Rasgueos, Marcar acordes, Nombrar acordes). Solo uno está activo y la interfaz muestra únicamente lo de ese modo. El programa arranca en Rasgueos (lo que uso hoy) y recuerda el último modo.

## User Stories

1. Como guitarrista, quiero marcar un cambio de acorde con un clic sobre el vídeo mientras suena, para hacerlo tan rápido como el propio cambio.
2. Como guitarrista, quiero marcar un cambio con una tecla (`C`) además del clic, para hacerlo sin soltar el teclado.
3. Como guitarrista, quiero un botón grande «Cambio de acorde» en el modo Marcar acordes, para marcar sin apuntar.
4. Como guitarrista, quiero que cada marca salte a la posición de la cuadrícula más cercana, para que el cambio quede ligado al compás y al pulso aunque reaccione tarde.
5. Como guitarrista, quiero poder desactivar ese ajuste a la cuadrícula, para marcar cambios que caen fuera de ella.
6. Como guitarrista, quiero volver a ajustar a la cuadrícula una marca que moví, con un botón, para recuperar la limpieza.
7. Como guitarrista, quiero marcar a velocidad lenta, para que mi retraso al reaccionar sea menor en tiempo del vídeo.
8. Como guitarrista, quiero ver los cambios de acorde en una fila propia de la línea de tiempo, para relacionarlos con los compases y los rasgueos.
9. Como guitarrista, quiero arrastrar una marca para moverla, para corregir un cambio mal puesto.
10. Como guitarrista, quiero borrar una marca, para quitar un clic accidental.
11. Como guitarrista, quiero deshacer la última marca con Cmd+Z, para corregir un clic accidental sin buscarla.
12. Como guitarrista, quiero que un clic sobre el vídeo marque un cambio solo en el modo Marcar acordes, para no añadir marcas por error en otros modos.
13. Como guitarrista, quiero ver un destello sobre el vídeo en cada cambio de acorde, para saber que la marca está donde la oigo.
14. Como guitarrista, quiero ver sobre el vídeo el acorde actual (o `Acorde 3` si aún no tiene nombre), para saber en qué tramo estoy.
15. Como guitarrista, quiero ver opcionalmente el acorde siguiente y en cuántos pulsos llega (`→ G en 2 pulsos`), para anticipar el cambio al tocar encima.
16. Como guitarrista, quiero configurar posición, tamaño, opacidad y colores de esta información como los del metrónomo visual, para adaptarla a cada vídeo.
17. Como guitarrista, quiero mostrar u ocultar los acordes sobre el vídeo con un interruptor, para quitarlos cuando estorben.
18. Como guitarrista, quiero ver la lista de tramos de acorde con su nombre, su compás y su pulso de inicio, para localizarlos rápido.
19. Como guitarrista, quiero hacer clic en un tramo de la lista para ir a él, para estudiarlo (el bucle se crea con Mayús+arrastrar; ver nota al final del PRD 0002).
20. Como guitarrista, quiero escribir el nombre de un acorde en un cuadro con sugerencias, para no escribirlo entero cada vez.
21. Como guitarrista, quiero que las sugerencias empiecen por los acordes que ya usé en esta canción y sigan con una lista de acordes comunes, para que repetir un acorde sea una o dos teclas.
22. Como guitarrista, quiero escribir nombres libres (`Am7`, `Fmaj7`, `G/B`, `Csus2`), para no estar limitado a una lista.
23. Como guitarrista, quiero que Enter confirme el nombre y me lleve al tramo siguiente, para nombrar toda la canción sin tocar el ratón.
24. Como guitarrista, quiero que al pasar a un tramo el vídeo salte a su inicio, para escucharlo mientras lo nombro (revisado: ya no lo repite en bucle automáticamente).
25. Como guitarrista, quiero un atajo para repetir el acorde de hace N tramos, para las secuencias que se repiten (`Am G C F`).
26. Como guitarrista, quiero poder nombrar un tramo como `N.C.` (sin acorde), para silencios y pausas.
27. Como guitarrista, quiero que lo anterior a la primera marca cuente como sin acorde, para no tener que marcar el principio del vídeo.
28. Como guitarrista, quiero que el último tramo llegue hasta el final del vídeo, para no tener que marcarlo.
29. Como guitarrista, quiero corregir el nombre de un tramo ya nombrado, para arreglar un error.
30. Como guitarrista, quiero que los tramos sin nombre se vean distintos de los nombrados, para saber qué me falta.
31. Como guitarrista, quiero un salto rápido al siguiente tramo sin nombre, para terminar de nombrar sin buscarlo.
32. Como guitarrista, quiero que los cambios y nombres se guarden solos en el `.strum.json`, para no perderlos al cerrar.
33. Como guitarrista, quiero que reanalizar los rasgueos no toque mis acordes, para no rehacerlos.
34. Como guitarrista, quiero que corregir el inicio del compás o el tempo no mueva mis marcas, para que sigan donde sonó el cambio.
35. Como guitarrista, quiero que los ficheros `.strum.json` antiguos, sin acordes, sigan abriéndose, para no perder análisis previos.
36. Como guitarrista, quiero que las marcas sean consistentes a cualquier velocidad y en cualquiera de los dos modos de reproducción, para marcar a una velocidad y revisar a otra.
37. Como guitarrista, quiero una barra con un botón por modo (Ver, Ralentizar, Rasgueos, Marcar acordes, Nombrar acordes), para cambiar de tarea de un clic.
38. Como guitarrista, quiero que cada modo muestre solo sus controles, para ver menos y trabajar más rápido.
39. Como guitarrista, quiero que el modo Ver muestre solo el vídeo grande, la reproducción y el volumen, para ver sin distracciones.
40. Como guitarrista, quiero que Ralentizar muestre velocidad, modo Calidad/Rápido, bucles y lista de compases, para estudiar despacio.
41. Como guitarrista, quiero que Rasgueos conserve lo que uso hoy (analizar, marcar mano, cuadrícula, ajustes en bloque, patrón), para no perder nada.
42. Como guitarrista, quiero la velocidad accesible en Marcar y Nombrar acordes, para marcar y nombrar despacio sin cambiar de modo.
43. Como guitarrista, quiero que la línea de tiempo, el metrónomo visual y «Abrir vídeo» estén en todos los modos, para no perderlos al cambiar.
44. Como guitarrista, quiero que el programa arranque en Rasgueos y recuerde el último modo usado, para seguir donde lo dejé.
45. Como guitarrista, quiero que el doble clic sobre el vídeo siga fijando «el compás 1 empieza aquí» solo en el modo Rasgueos, para que cada gesto tenga un sentido según el modo.
46. Como guitarrista, quiero ver siempre qué modo está activo, para saber qué hace un clic.

## Implementation Decisions

- **Modelo de datos.** El análisis gana una lista de **cambios de acorde**: cada uno con su instante (segundos del vídeo original) y un nombre opcional (el del tramo que empieza en él). El primer tramo es todo lo anterior a la primera marca y cuenta como sin acorde; el último llega al final del vídeo. Se guardan en el mismo fichero lateral; si el fichero no tiene la sección, se carga como lista vacía (compatibilidad con ficheros anteriores). Instantes por tiempo del vídeo original, no por posición de cuadrícula: ver ADR 0002.
- **Tramos derivados.** Los tramos no se guardan: se derivan de las marcas ordenadas (inicio = marca, fin = siguiente marca o final del vídeo). Mover o borrar una marca redefine los tramos vecinos; el nombre pertenece a la marca que inicia el tramo.
- **Ajuste a la cuadrícula.** Al crear una marca (clic, tecla o fila de la línea de tiempo) se coloca en el instante de la posición más cercana de la cuadrícula vigente, usando la misma línea de tiempo de posiciones que ya siguen la deriva del tempo. Interruptor global para desactivarlo. Botón para reajustar una marca movida. Si no hay cuadrícula, la marca queda en el instante exacto.
- **Posición en pantalla.** Compás y pulso de cada marca y del instante actual se calculan con la función de posición que ya usa el metrónomo visual y se numeran igual que la lista de compases (incluido el inicio fijado por el usuario).
- **Capa sobre el vídeo.** Se amplía la capa transparente existente (misma vista de vídeo, mismos ajustes persistentes): destello en el cambio, cuadro con el acorde actual y, opcional, el siguiente con los pulsos que faltan. Interruptor propio y mismos ajustes de posición, tamaño, opacidad y colores que el metrónomo visual; la botonera sobre el vídeo gana el acceso a estos ajustes.
- **Marcar.** Clic simple sobre el vídeo y tecla `C` (solo en el modo Marcar acordes), más un botón grande en la barra del modo. Una fila «Acordes» en la línea de tiempo permite además clic para añadir, arrastrar para mover, menú para borrar. Deshacer con Cmd+Z para marcas.
- **Nombrar.** Lista de tramos (nombre, compás, pulso de inicio, distinguiendo los sin nombre) y un cuadro de texto con sugerencias: primero los acordes ya usados en esta canción (más recientes antes), luego una lista de acordes comunes; admite texto libre. Enter confirma y selecciona el tramo siguiente, con salto del vídeo a su inicio y bucle sobre el tramo. Atajo para repetir el acorde de N tramos atrás. `N.C.` es un nombre más. Atajo al siguiente tramo sin nombre.
- **Barra de modos.** Cinco botones exclusivos (Ver, Ralentizar, Rasgueos, Marcar acordes, Nombrar acordes) que muestran u ocultan grupos de controles; el modo activo es siempre visible. Arranca en Rasgueos; el último modo se recuerda entre sesiones. Siempre visibles: línea de tiempo con su barra, metrónomo visual y sus ajustes, abrir vídeo, y la velocidad en Ralentizar, Marcar y Nombrar. Los gestos sobre el vídeo dependen del modo: doble clic = «compás 1 empieza aquí» solo en Rasgueos; clic = cambio de acorde solo en Marcar acordes; sin acción en los demás.
- **Velocidad.** Sin cambios en el mecanismo: toda posición del reproductor se convierte a tiempo del vídeo original con el factor de velocidad del modo Calidad. Hay que medir al implementar que el sonido y la imagen del archivo lento quedan alineados con el original (hoy solo se ha comprobado la duración).
- **Reanálisis.** Reanalizar rasgueos no toca los acordes.
- **Glosario.** `CONTEXT.md` ya incluye Cambio de acorde, Tramo de acorde (con `N.C.`) y Pasada.

## Testing Decisions

- **Qué hace buena una prueba:** comprueba comportamiento externo (qué entra, qué sale, qué queda guardado), no detalles internos. Mismo criterio que el PRD 0001.
- **Puntos de prueba, de más alto a más bajo, reutilizando los existentes:**
  1. **Interfaz sin pantalla (prior art: `tests/test_ui.py`, humo de la ventana):** abrir un vídeo, activar Marcar acordes, hacer clic sobre el vídeo y pulsar `C`, comprobar que se crean marcas ajustadas a la cuadrícula y que se guardan; arrastrar, borrar y deshacer; pasar a Nombrar, escribir con sugerencias, Enter pasa al tramo siguiente; cambiar de modo muestra y esconde los controles previstos y se recuerda al reabrir; el gesto del vídeo depende del modo; la capa sobre el vídeo muestra el acorde actual y el siguiente.
  2. **Lógica pura de acordes (prior art: `tests/test_grid.py`):** de marcas ordenadas a tramos (incluidos antes de la primera marca y último tramo), ajuste al instante de cuadrícula más cercano con y sin ajuste, tramo y pulsos restantes en un instante dado, sugerencias ordenadas (usados en la canción primero, luego comunes), repetir acorde de hace N tramos.
  3. **Almacén `.strum.json` (prior art: pruebas de guardar/cargar):** guardar y cargar acordes sin pérdida; cargar un fichero antiguo sin acordes; reanalizar conserva los acordes; corregir la cuadrícula no mueve las marcas.
  4. **Consistencia con la velocidad:** a velocidad distinta de 100 % (modo Calidad) una marca hecha en una posición del reproductor se guarda en el tiempo original correcto; medir el desfase entre el archivo lento y el original.
- **Validación a mano pendiente:** el uso real con ratón y teclado sobre un vídeo en reproducción, la sensación del clic rápido, la legibilidad de la capa sobre el vídeo y la reacción de la barra de modos.

## Out of Scope

- Detectar los acordes automáticamente desde el audio.
- Diagramas de acorde, tablaturas o digitaciones.
- Transposición, cejilla o cambio de tonalidad de los nombres. (Definir la tonalidad y ver los grados llegó con el PRD 0019; transponer sigue fuera.)
- Exportar a otros formatos (PDF, ChordPro, MIDI).
- Pasadas guiadas que recorran los tramos sin nombre automáticamente (existe solo el salto manual al siguiente sin nombre).
- Distinguir tipos de marca (inicio, fin, cambio): solo hay cambios; el fin se expresa con un tramo `N.C.`.
- Reordenar o reorganizar los modos, o crear modos personalizados.

## Further Notes

- El flujo previsto es: pasada de ver, pasada lenta, pasada de marcar cambios, pasada de nombrar. Los modos no obligan a ningún orden ni número de pasadas.
- La capa sobre el vídeo ya se dibuja con una vista que admite superposiciones, por lo que acordes y metrónomo comparten el mismo mecanismo y los mismos ajustes persistentes.
- Hoy los gestos sobre el vídeo no dependen de nada; este PRD introduce que dependan del modo, y el modo debe ser siempre visible para evitar ambigüedad.
- Revisión posterior: elegir un compás de la lista o un tramo de acorde ya no crea un bucle automático (ni en Ralentizar ni en Nombrar); el bucle se crea solo con Mayús+arrastrar en la línea de tiempo. Se retiró la casilla «Bucle en el compás elegido».
