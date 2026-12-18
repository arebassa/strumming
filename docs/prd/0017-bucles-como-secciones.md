# PRD: Bucles más fáciles en la Práctica: «Marcar bucle» y bucles que se guardan como secciones

Estado: implementado en la rama `bucles-como-secciones` (2026-12-18), probado sin pantalla; la persona lo probó en la app y pidió dos ajustes que ya están hechos (sin cuadrícula el bucle es libre; la papelera quita también los bucles libres). Archivo local, igual que los PRD anteriores. Vocabulario: `CONTEXT.md` (**Sección**, **Repetición**,
Cuadrícula, Práctica). Diseño cerrado en una sesión de preguntas, y simplificado dos veces a petición de la persona (primero «un único botón»; luego «los bucles son secciones»). Sin ADR: se puede revertir sin coste
(no cambia el formato del archivo de análisis: un bucle guardado es una sección de las de siempre).

## Problem Statement

En la Práctica repito tramos de la canción una y otra vez, y hacer un bucle me cuesta: el único gesto es arrastrar con el ratón y la tecla Mayús pulsada sobre la línea de tiempo, que pide puntería, no se puede hacer
con el teclado y desaparece en cuanto pongo otro o lo quito. Si quiero conservarlo tengo que guardarlo como sección con un diálogo que pide nombre, así que casi nunca lo conservo, y cada vez que vuelvo a una canción
tengo que marcar de nuevo los mismos tramos.

## Solution

Un botón **«Marcar bucle»** en la Práctica (y la tecla **B**) que se usa con dos clics: el primero marca el inicio y el segundo marca el final, y el bucle queda hecho al instante: se guarda como una **sección** con el
nombre «Bucle 1», «Bucle 2»…, queda elegido y se repite. Las marcas se redondean al compás más cercano, así que no hace falta puntería. Los bucles se ven en una **franja** sobre la línea de tiempo con el aspecto de la de
«Recortar» (bloques redondeados, el elegido con borde amarillo), que en la Práctica está siempre. Un clic en un bloque lo elige y lo repite; el clic derecho permite ponerle nombre («Estribillo»), ajustar sus compases o
borrarlo; una **papelera** junto al botón borra el bucle elegido (o descarta un inicio marcado a medias). Como un bucle guardado es una sección, se guarda en el archivo del análisis y está donde ya están las secciones.
Mayús+arrastrar sigue haciendo un bucle libre, sin guardar. Y si el vídeo no tiene cuadrícula (por ejemplo, no está analizado), el mismo botón hace un **bucle libre**: entre los dos instantes marcados, sin redondear y sin guardarlo, que se quita con la papelera.

## User Stories

1. Como guitarrista, quiero marcar un bucle con dos clics en un solo botón (el primero marca el inicio y el segundo el final), para no tener que arrastrar el ratón con Mayús pulsada.
2. Como guitarrista, quiero que las marcas se redondeen al compás más cercano, para no tener que acertar con el cursor.
3. Como guitarrista, quiero que, si marco el final antes que el inicio, la app los ponga en orden, y que dos marcas en el mismo compás den un bucle de ese compás, para no fallar por el orden ni por ir con prisa.
4. Como guitarrista, quiero que el segundo clic cree el bucle al instante, sin diálogos, con el nombre «Bucle 1», «Bucle 2»… (el primer número libre), para no cortar el ritmo de la práctica.
5. Como guitarrista, quiero que el bucle recién creado quede elegido y se repita desde su inicio (y que, en la Práctica, la subida de velocidad vuelva a su primer escalón), para ponerme a tocarlo ya.
6. Como guitarrista, quiero que los bucles se guarden en el archivo del análisis como cualquier sección, para encontrarlos al volver a abrir el proyecto.
7. Como guitarrista, quiero poder ponerles nombre después con el clic derecho («Renombrar…»), y desde el mismo menú ajustar sus compases o borrarlos, para llamarlos «Estribillo» o «Puente» cuando me interese.
8. Como guitarrista, quiero que ⌘Z quite el bucle que acabo de crear (y restaure el que borré), como con cualquier otro cambio.
9. Como guitarrista, quiero que, al marcar un inicio, se suelte el bucle que se estaba repitiendo y se quite la elección (sin borrar nada), para marcar otro sin que el anterior me estorbe.
10. Como guitarrista, quiero que un bucle que se cruce con una sección existente no se cree y que la barra de estado diga con cuál se cruza, para mantener la regla de que las secciones no se cruzan.
11. Como guitarrista, quiero que, si el vídeo no tiene cuadrícula (no está analizado, por ejemplo), el mismo botón haga un bucle libre entre los dos instantes marcados (sin redondear y sin guardarlo como sección), para practicar un tramo sin tener que analizar antes el vídeo.
12. Como guitarrista, quiero que cambiar el bucle por otro camino (la tecla L, Mayús+arrastrar, elegir otra sección o un bloque, salir de la Práctica o abrir otro vídeo) descarte el inicio marcado a medias, para no terminar un bucle que ya no recuerdo.
13. Como guitarrista, quiero que Mayús+arrastrar siga haciendo un bucle libre sin guardar y que «Guardar el bucle como sección…» siga como hasta ahora, para no perder lo que ya sabía hacer.
14. Como guitarrista, quiero un botón «Marcar bucle» en la fila del zoom, bajo la línea de tiempo, junto a las demás herramientas de la línea y solo en la Práctica, para encontrarlo donde ya busco los botones de un modo.
15. Como guitarrista, quiero que el botón cambie de icono (y se vea en ámbar) y de tooltip tras el primer clic, para saber si el siguiente clic marca el inicio o el final.
16. Como guitarrista, quiero la tecla B y la entrada «Marcar el inicio o el final del bucle» en el menú Reproducción, activas solo en la Práctica, para marcar sin soltar la guitarra.
17. Como guitarrista, quiero una papelera junto al botón que borre el bucle elegido y que solo esté activa con uno elegido, para quitar uno sin abrir menús.
18. Como guitarrista, quiero que, con un inicio marcado a medias, la papelera lo descarte («Inicio del bucle descartado.») en lugar de borrar nada, para rectificar sin perder bucles.
19. Como guitarrista, quiero que borrar el bucle que se está repitiendo lo detenga y que ajustar sus compases haga que el bucle los siga, para que lo que suena sea siempre lo que veo.
20. Como guitarrista, quiero que la ayuda de atajos enseñe la tecla B y el clic en la franja, para no tener que recordarlos.
21. Como guitarrista, quiero que la franja de las secciones se parezca a la de «Recortar» (bloques redondeados, el elegido con borde amarillo, el nombre dentro), para reconocerla a la primera.
22. Como guitarrista, quiero que en la Práctica la franja esté siempre, aunque no haya bucles, y diga para qué sirve; y que en los demás modos solo salga si hay secciones, para no ocupar sitio sin motivo.
23. Como guitarrista, quiero que, con el inicio marcado, se vea un bloque punteado «Marcando…» que crece hasta el cursor y una banda sobre la línea de tiempo, para ver lo que llevo marcado.
24. Como guitarrista, quiero que un clic en un bloque lo elija y, en la Práctica, lo repita desde su inicio (en los demás modos solo lo elige y va a su inicio), para pasar de un bucle a otro con un clic.
25. Como guitarrista, quiero que un clic en un hueco de la franja quite la elección y lleve el cursor allí, como un clic en la línea de tiempo.
26. Como guitarrista, quiero que el doble clic en un bloque lo repita sin añadir un rasgueo, para que la franja nunca ensucie el análisis.
27. Como guitarrista, quiero que el clic derecho sobre un bloque ofrezca «Renombrar…», «Ajustar compases…» y «Borrar», y que no mueva la reproducción, para editar sin perder el sitio.
28. Como guitarrista, quiero un tooltip sobre cada bloque que diga cómo se usa, para no tener que adivinarlo.
29. Como guitarrista, quiero que los bucles guardados salgan donde ya salen las secciones (la lista «Secciones», la etiqueta del vídeo, la Letra, «Una sección» al exportar), porque son secciones.
30. Como guitarrista, quiero que la papelera también quite un bucle libre (el de Mayús+arrastrar o el marcado sin cuadrícula), para no tener que saber que existe la tecla L.
31. Como guitarrista, quiero que, en la Práctica, un clic en la franja vacía quite lo elegido y el bucle que se repite, para deseleccionar con un clic.
32. Como guitarrista, quiero que la franja vacía diga lo que vale para este vídeo (con cuadrícula, que los bucles se guardan; sin ella, que son libres; sin vídeo, que hay que abrir uno), para no esperar algo que no va a pasar.
33. Como guitarrista, quiero que lo elegido sea siempre el bucle que se repite: Mayús+arrastrar, la tecla L y el botón de repetición dejan sin elegir la sección que ya no se repite, para que no quede un borde amarillo sin bucle.

## Implementation Decisions

- **Modelo:** un bucle guardado **es** una sección (`analysis.sections`): sin campos nuevos ni cambio de formato; se guarda, se conserva al reanalizar y se deshace con el historial de siempre. Las secciones **no se cruzan** (regla del PRD 0009), así que
  un bucle que choque con otra no se crea. Permitir cruces (franja con varias filas; la etiqueta del vídeo diría la más corta) queda como opción futura. Mayús+arrastrar sigue creando un bucle libre que no se guarda.
- **Dominio (puro):** el nombre automático es el primer «Bucle N» libre (el número de uno borrado vuelve a usarse) y los compases de un bucle salen de dos marcas en cualquier orden: cada una se redondea al compás más cercano, con un mínimo de un compás
  (dos marcas en el mismo compás dan ese compás). Es el mismo redondeo que ya usa «Guardar el bucle como sección…».
- **Marcar bucle (controlador de las secciones):** el primer clic guarda el instante del cursor de reproducción (en tiempo del vídeo original, también con el vídeo ralentizado), suelta el bucle que se repitiera, quita la elección y enseña el inicio («Bucle: empieza en el compás N. Marca el final.»); el
  segundo calcula los compases, comprueba los cruces, añade la sección «Bucle N» al historial («crear la sección «Bucle N»»), la elige y la repite desde su inicio (en la Práctica, además, reinicia la subida de velocidad). Con un vídeo abierto se puede marcar siempre; lo que
  cambia es el resultado: **con cuadrícula** (al menos un compás completo, y un análisis donde guardar) es una sección; **sin cuadrícula** (menos de dos bordes de compás, o sin análisis) es un **bucle libre**: el inicio queda donde se marcó («Bucle libre: empieza en 0:02.2. Marca el final.»), el segundo clic
  lo crea entre las dos marcas (en cualquier orden; si están a menos de 0,15 s —como un Mayús+arrastrar demasiado corto— no se crea), se repite y no se guarda («Sin cuadrícula (compases) no se guarda como sección»). Sin vídeo el botón queda apagado y dice «Abre un vídeo primero.». El inicio marcado a medias se descarta al quitar el bucle (L), al hacer otro con Mayús+arrastrar, al elegir otra sección o un bloque (también con `[` y `]`),
  al salir de la Práctica y al abrir otro vídeo. Si el bucle se cruza con una sección no se crea, se descarta el inicio y la barra de estado nombra la sección con la que choca.
- **Papelera:** con un inicio marcado lo descarta («Inicio del bucle descartado.»); si no, borra la sección elegida (⌘Z la recupera); si no hay ninguna elegida pero se repite un bucle libre, lo quita («Quitar el bucle (L)», «Bucle quitado.»); apagada si no hay nada que quitar. Borrar la sección que se está repitiendo detiene el bucle; ajustar sus compases mueve el bucle con ella.
  Lo elegido es siempre el bucle que se repite: Mayús+arrastrar deja sin elegir la sección que hubiera, y quitar el bucle (L, el botón de repetición, la papelera) deja sin elegir la sección que se repetía (una sección elegida que no se repite sigue elegida).
- **Interfaz:** un panel de dos iconos en la fila del zoom (tras «Ajustar la vista al bucle», donde Recortar pone los suyos), visible solo en la Práctica y con la línea de tiempo visible: **«Marcar bucle»** (icono nuevo: corchete de apertura con una flecha; tras el primer clic, flecha hacia un corchete de cierre y en ámbar) y la **papelera**
  (la misma de Recortar). Entrada «Marcar el inicio o el final del bucle» en Reproducción, con la tecla **B** (libre hasta ahora; Ctrl+B es «Dividir» de Recortar), activa solo en la Práctica. Sin textos explicativos: los nombres salen al pasar el ratón («Marcar el inicio del bucle, en el compás más cercano (B)» / «Marcar el final del bucle y guardarlo como sección (B)» /
  «Borrar «X» (⌘Z la recupera)» / «Descartar el inicio marcado»).
- **Franja de la línea de tiempo:** la de las secciones toma el aspecto de la de Recortar (24 px, bloques redondeados, el elegido con borde amarillo de 2,2 px, el que suena con su borde de color). En la Práctica está siempre (vacía, con una pista tenue que depende del vídeo: «Aquí aparecerán tus bucles…» con cuadrícula, «Sin cuadrícula (compases) el bucle es libre y no se guarda…» sin ella, «Abre un vídeo para marcar bucles» sin vídeo); en los demás modos, solo con secciones. Clic en un bloque: elegirlo (en la Práctica, además, repetirlo desde su inicio);
  clic en un hueco: quitar la elección y llevar el cursor allí (en la Práctica, además, quita el bucle que se repite, sea sección o libre); doble clic: repetirlo (y nunca añade un rasgueo en la franja); clic derecho: menú «Renombrar…», «Ajustar compases…», «Borrar» (elige el bloque sin mover la reproducción); Mayús+arrastrar sigue siendo el bucle libre. El inicio marcado se dibuja como un bloque punteado
  ámbar «Marcando…» que crece hasta el cursor y como una banda ámbar sobre la línea de tiempo. El tooltip del bloque dice su nombre y los gestos.
- **Lo que no cambia:** la lista «Secciones» y su menú, «Guardar el bucle como sección…», el modelo de repetición (sin repetir / repetir todo / bucle), el motor de la Práctica y el formato del archivo.
- **Arquitectura:** las reglas (nombre, compases entre dos marcas) en `domain`; el flujo de las dos marcas y los descartes en el controlador de las secciones de la ventana; el panel de iconos y la franja solo dibujan y emiten señales. La prueba de arquitectura sigue en verde.

## Testing Decisions

- Un buen test comprueba el comportamiento visible: qué sección resulta de las marcas, qué queda guardado y elegido, qué hace cada botón y tecla, qué se descarta y cuándo; no cómo se calcula por dentro.
- **Dominio:** los compases que salen de dos marcas en cualquier orden (y en el mismo compás), el primer nombre libre tras borrar, con huecos y con nombres ajenos.
- **Línea de tiempo (sin pantalla, `Timeline` suelta):** la franja con secciones, la que siempre está en la Práctica y su pista; clic en un bloque y en un hueco; clic derecho; doble clic sin rasgueo; Mayús+arrastrar sigue creando el bucle libre; con la franja del recorte arriba; tooltips; dibujo del bloque elegido y del inicio marcado.
- **Controlador y ventana (sin pantalla):** dos marcas crean «Bucle 1» elegido, repitiéndose, guardado en el JSON y deshacible; numeración; marcas invertidas y en un mismo compás; cruce con una sección existente; el primer clic suelta el bucle que se repetía; los distintos descartes; sin cuadrícula y sin análisis (bucle libre en segundos, en cualquier orden, no se crea con marcas a menos de 0,15 s, no se guarda) y sin vídeo (no se puede); la papelera (borrar, parar el bucle, deshacer, solo descartar con un inicio marcado, quitar un bucle libre); lo elegido tras Mayús+arrastrar, L y un clic en la franja vacía; la franja conectada
  (elegir, hueco, doble clic, menú); ajustar la sección que se repite; en la Práctica, la subida se reinicia; los botones (visibles solo en la Práctica y con la línea de tiempo, estados, tooltips), la tecla B y su entrada de menú (solo en la Práctica, en la ayuda de atajos), los iconos nuevos.
- Antecedentes: `tests/test_sections_ui.py`, `tests/test_sections_domain.py`, `tests/test_recorte_ui.py` (los iconos de la fila del zoom), `tests/test_repeat_mode.py`, `tests/test_architecture.py`.
- El aspecto (los iconos, la franja, el bloque «Marcando…») se ha revisado en capturas sin pantalla, pero **no se ha visto en la app real**.

## Out of Scope

- Mover o alargar un bucle con botones o con el teclado, y gestos de ratón nuevos (arrastrar en la franja para crear, arrastrar los bordes de un bloque): quedan para cuando se pruebe esta versión.
- Bucles que se cruzan (varias filas en la franja): los bloques no se solapan. Guardar un bucle libre como sección sin cuadrícula: las secciones van en compases.
- Marcar bucles fuera de la Práctica (el botón, la tecla y la papelera solo están ahí; la franja y su clic sí funcionan en todos los modos).
- Guardar automáticamente el bucle libre de Mayús+arrastrar (sigue necesitando «Guardar el bucle como sección…»).
- Cambiar cómo se exporta una sección o la etiqueta del vídeo: un bucle guardado sale ahí como cualquier otra sección.

## Further Notes

- Origen (2026-12-18): «en la parte de Práctica me gustaría poder hacer los bucles de manera más fácil… con el teclado o botones o gestos con el ratón». Las preguntas cerraron que las acciones nuevas redondean al compás; después la persona pidió «un único botón: el primer clic inicia el bucle, el segundo lo termina, y si se selecciona un bucle un botón de borrar»,
  luego que se viera la franja de segmentos de Recortar y que «los bucles se guardaran en el JSON y se pudieran nombrar: al final los bucles los veo como secciones».
- Efecto aceptado: como un bucle guardado es una sección, sale en la etiqueta del vídeo (superposición), en el desplegable de la Letra y en «Una sección» al exportar; si molesta, se borra o se renombra.
- El nombre «Bucle N» es provisional por diseño: se pone sin preguntar para no cortar la práctica y se cambia cuando interesa (clic derecho sobre el bloque).
- En el reproductor normal (fuera de la Práctica), un bucle que acaba justo al final del vídeo no vuelve a empezar: ya pasaba con cualquier bucle y no se ha tocado. El motor de la Práctica sí repite hasta el final.
- Actualizado el 2026-12-18 tras probarlo: la primera versión no dejaba marcar sin análisis (el botón decía «Abre un vídeo y analízalo primero.») y la papelera solo borraba secciones, así que un bucle libre de Mayús+arrastrar no se podía quitar con los botones. Se había hablado de que sin análisis el bucle fuera libre y se perdió al unir bucles y secciones; ahora es como se acordó.
- Los iconos nuevos (`[→` y `→]`) están en el estilo de trazo de los demás y no se han visto en la app real; si se parecen demasiado al de exportar, se cambian.
