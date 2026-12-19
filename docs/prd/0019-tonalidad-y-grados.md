# PRD: Tonalidad y grados: ver qué grado de la tonalidad es cada acorde, y escribir el cuadro de acordes con una plantilla

Estado: implementado y fusionado en `main` (2026-12-19; rama `tonalidad-y-grados`): las seis fases están hechas y probadas, pero lo que se ve está **sin validar a ojo** (solo se ha mirado en capturas sin pantalla); sin publicar en ninguna versión. Diseño cerrado en una sesión de preguntas con la persona que usa la app, y ampliado después con la plantilla del texto del cuadro de acordes, que sustituye al selector «Nombre / Nombre y grado / Solo el grado» que se había decidido antes. Sin ADR: no cambia el análisis ni ningún archivo existente (la tonalidad es un campo opcional más del `.strum.json`) y se puede quitar sin dejar rastro.
Vocabulario: `CONTEXT.md` (Tonalidad, Grado, Plantilla del cuadro, Tramo de acorde, Superposición, Ajustes).

## Problem Statement

Cuando aprendo una canción, los nombres de los acordes (Am, G7, C…) me dicen qué dedos poner pero no qué papel hace cada acorde: no veo que Am es el «vi» de Do mayor, que F es el «VII» de Sol mixolidio ni que dos canciones en tonalidades distintas siguen la misma progresión. La app no sabe en qué tonalidad está la canción (el PRD 0010 y el 0011 lo dejaron fuera por eso: «exige conocer la tonalidad, que la app no guarda»), así que no puede decírmelo, y calcularlo yo de cabeza mientras toco y miro el vídeo me distrae.

Además, lo que escribe el cuadro de acordes de la superposición está fijado: el nombre del acorde y, con una casilla, una línea con el siguiente. No puedo componerlo a mi gusto (el acorde, una flecha, el siguiente, el grado…) ni poner texto mío en medio.

## Solution

Cada canción tiene una **tonalidad**: una tónica y uno de los siete modos (mayor, dórico, frigio, lidio, mixolidio, menor, locrio). La app **propone** una a partir de los acordes que ya he nombrado (no del audio) y yo la corrijo cuando no acierta; lo que corrijo queda fijado y se guarda con la canción. En «Ajustes» hay una página «Tonalidad» donde la veo, la cambio, vuelvo a la propuesta y compruebo de un vistazo, en una lista de los acordes de la canción con su grado, si cuadra.

Con una tonalidad, cada acorde tiene un **grado**: números romanos respecto a la escala de la propia tonalidad (mayúscula si el acorde es mayor, minúscula si es menor; La menor: i, ii°, III, iv, v, VI, VII7).

El texto del cuadro de acordes se define con una **plantilla**: un texto con etiquetas entre llaves y texto mío en medio. `{current}` es el acorde, `{grade}` su grado, `{next}` el siguiente, `{next_grade}` su grado y `{in}` cuándo llega: `{current}->{next} // {grade}` se escribe «Am->F // vi». Cada línea de la plantilla es una línea del cuadro (la primera grande, las demás pequeñas), y lo que va entre `[corchetes]` es una **parte opcional** que solo se escribe si todas sus etiquetas tienen valor: `{current}[->{next}][ // {grade}]` se escribe «Am // vi» en el último acorde, sin la flecha colgando. Se escribe en la página «Acordes» de los ajustes de la superposición, con ejemplos de un clic (Nombre, Nombre y grado, Solo el grado, Con el siguiente). Por defecto es `{current}`: solo el nombre, como hasta ahora. Vale para la pantalla y para el vídeo exportado.

## User Stories

### La plantilla

1. Como guitarrista, quiero definir con una plantilla el texto del cuadro de acordes de la superposición, con etiquetas entre llaves y texto mío en medio (por ejemplo `{current}->{next} // {grade}`), para ver justo la información que me hace falta mientras toco.
2. Como guitarrista, quiero etiquetas para el acorde actual, su grado, el acorde siguiente, el grado del siguiente y cuándo llega, para combinarlas a mi gusto.
3. Como guitarrista, quiero que cada línea de la plantilla sea una línea del cuadro, la primera grande y las demás pequeñas, para poner el nombre grande y el grado pequeño debajo.
4. Como guitarrista, quiero que una línea cuyas etiquetas no tienen ningún valor no se escriba (el «→ siguiente» en el último acorde, el grado sin tonalidad), para que el cuadro no muestre restos ni huecos.
5. Como guitarrista, quiero que, si no queda nada que escribir (por ejemplo `{grade}` en un acorde sin grado), se escriba el nombre del acorde, para que el cuadro nunca quede vacío ni engañe.
6. Como guitarrista, quiero que las etiquetas valgan con mayúsculas o minúsculas (`{Current}` y `{current}`), para no tropezar con detalles.
7. Como guitarrista, quiero que la plantilla inicial sea `{current}` y el cuadro se dibuje exactamente como hasta ahora, para que al actualizar mis vídeos se vean igual hasta que la cambie.
8. Como guitarrista, quiero escribirla en la página «Acordes» de los ajustes de la superposición, con las etiquetas listadas y ejemplos de un clic (Nombre, Nombre y grado, Solo el grado, Con el siguiente), para no tener que recordarlas.
9. Como guitarrista, quiero ver el resultado en el vídeo mientras escribo, y que el ejemplo tenue que sale al colocar el cuadro use mi plantilla, para ajustarla a ojo.
10. Como guitarrista, quiero que se me avise de una etiqueta que no existe y que se escriba tal cual, para encontrar la errata.
11. Como guitarrista, quiero que «Acorde siguiente y pulsos que faltan» y «Todos los acordes del compás» sigan como hasta ahora (la línea del siguiente va debajo de las de la plantilla; la fila sustituye a la primera línea), para no perder lo que ya uso.
12. Como guitarrista, quiero que en la fila con todos los acordes del compás cada acorde se escriba con la primera línea de la plantilla (con su propio acorde y su grado), para ver también ahí los grados.
13. Como guitarrista, quiero que la plantilla sea un ajuste de la superposición (de la app, como el tamaño o el color) y no de la canción, y que «Restablecer» la devuelva a `{current}`, para elegirla una vez.
14. Como guitarrista, quiero que el vídeo exportado con la superposición use la misma plantilla y dibuje lo mismo que la pantalla, para compartir o estudiar el vídeo con la misma información.

### El grado y la tonalidad

15. Como guitarrista, quiero ver en el cuadro de acordes el grado de cada acorde respecto a la tonalidad (con `{grade}` en la plantilla), para entender qué papel hace sin calcularlo de cabeza.
16. Como guitarrista, quiero los grados en números romanos con mayúscula para los acordes mayores y minúscula para los menores, para leerlos como en teoría (I, ii, iii, IV, V, vi, vii°).
17. Como guitarrista, quiero que el resto del nombre del acorde se conserve (Am7 → vi7, G7 → V7, Cmaj7 → Imaj7, Dsus4 → IIsus4, Bdim → vii°, Caug → I+), para no perder información al pasar a grados.
18. Como guitarrista, quiero que un acorde con bajo (G/B) se vea como el grado de su raíz y el del bajo en cifras (V/7), para ver también la inversión.
19. Como guitarrista, quiero que un acorde cuya raíz no es de la escala lleve un ♭ o un ♯ (B♭ en Do mayor es ♭VII; C♯ en La menor es ♯III), para ver de un vistazo qué acordes no son de la tonalidad.
20. Como guitarrista, quiero que el grado se cuente respecto a la escala del propio modo (en La menor, C es III y G es VII; en Sol mixolidio, F es VII), para que cada tonalidad tenga sus siete grados sin alteraciones.
21. Como guitarrista, quiero que la tonalidad sea una tónica y uno de los siete modos (mayor, dórico, frigio, lidio, mixolidio, menor, locrio), para poder describir también las canciones modales.
22. Como guitarrista, quiero elegir la tónica con ♯ y ♭ y con letras (C, C♯, D♭…), como se escriben los acordes en la app, para no traducir entre nombres.
23. Como guitarrista, quiero que los tramos sin nombre («Acorde 3»), `N.C.` y los nombres que la app no entiende no tengan grado y no den ningún error, para poder usar nombres libres.
24. Como guitarrista, quiero una página «Tonalidad» en «Ajustes» y una entrada de menú «Ajustes de la tonalidad…» que la abra, como las del clic y la superposición, para encontrarla donde busco lo demás de la canción.
25. Como guitarrista, quiero corregir la tonalidad eligiendo otra tónica u otro modo, y que lo que elija quede fijado, para confiar en mi corrección.
26. Como guitarrista, quiero poder deshacer y rehacer un cambio de tonalidad con ⌘Z, como el resto de ediciones de la canción, para probar sin miedo.
27. Como guitarrista, quiero que la tonalidad que fijo se guarde con la canción y sobreviva a reanalizar el vídeo, a las versiones anteriores y a copiar el proyecto, para no perder mi corrección.
28. Como guitarrista, quiero que los proyectos que ya tengo abran igual que antes, sin tonalidad fijada, para que la actualización no rompa nada.
29. Como guitarrista, quiero que al nombrar, renombrar o mover acordes los grados del cuadro se actualicen al instante, para no tener que reabrir nada.

### La propuesta

30. Como guitarrista, quiero que la app proponga la tonalidad a partir de los acordes que ya he nombrado, para no tener que decidirla yo en cada canción.
31. Como guitarrista, quiero que la propuesta aparezca en cuanto hay al menos dos acordes distintos con nombre y que se recalcule sola mientras yo no la haya fijado, para que siga la canción según la voy nombrando.
32. Como guitarrista, quiero que la app no use el audio para proponerla, para que sea rápida, predecible y se base en lo que yo mismo he puesto.
33. Como guitarrista, quiero ver «La app propone G mayor» y, cuando dos tonalidades casi empatan (mismas notas, otra tónica), «También encajan: C mayor…», para saber cuándo es dudosa y poder elegir con un clic.
34. Como guitarrista, quiero que la tonalidad que elijo (a mano, entre las que «también encajan» o dando por buena la propuesta con «Fijar G mayor») quede fijada y la app no vuelva a cambiarla, para confiar en mi corrección y para que no se me mueva si luego cambio acordes.
35. Como guitarrista, quiero «Volver a la propuesta» (solo cuando hay una fijada) para quitar mi corrección y dejar que la app proponga otra vez; y, si no hay nada que proponer, «Quitar la tonalidad».
36. Como guitarrista, quiero que la propuesta no se guarde (se calcula al abrir), para que el archivo solo lleve lo que he decidido yo.
37. Como guitarrista, quiero que una canción sin acordes con nombre no tenga propuesta ni grados y que la página lo explique, para saber qué hacer.

### Comprobar y explicar

38. Como guitarrista, quiero en la página una lista de los acordes de la canción con su grado en la tonalidad vigente, para ver de un vistazo si cuadra (un ♭ o una mayúscula inesperada delatan una tonalidad mal puesta).
39. Como guitarrista, quiero que el diagnóstico de la app incluya la tonalidad vigente y si es propuesta o fijada, para poder explicar un fallo.

### Partes opcionales de la plantilla

40. Como guitarrista, quiero marcar entre corchetes una parte de la plantilla (`{current}[->{next}]`) para que solo se escriba cuando tiene algo que decir y no queden restos, como un «->» colgando en el último acorde o un « // » sin grado.
41. Como guitarrista, quiero que una parte se escriba solo si todas las etiquetas que lleva dentro tienen valor, para que nunca salgan huecos a medias como «F ()».
42. Como guitarrista, quiero poder poner varias partes seguidas y unas dentro de otras, para escribir «→ F (IV)» cuando hay grado y «→ F» cuando no.
43. Como guitarrista, quiero poder escribir un corchete de verdad (`\[` y `\]`), para mostrar «[Am]» si me apetece.
44. Como guitarrista, quiero que se me avise de un corchete al que le falta su pareja y que se escriba tal cual, para encontrar la errata.
45. Como guitarrista, quiero que el ejemplo «Con el siguiente», la ayuda y el texto de ayuda de la caja usen las partes opcionales, para ver cómo se escriben sin leer nada más.
46. Como guitarrista, quiero que la fila con los acordes del compás y el vídeo exportado respeten las partes igual que la pantalla, para que cada acorde salga limpio en todas partes.

## Implementation Decisions

- **Términos** (`CONTEXT.md`): **Tonalidad** (tónica + modo; se guarda con la canción; la app la propone y la persona la corrige), **Grado** (lugar del acorde en la escala de la tonalidad; se calcula, no se guarda) y **Plantilla del cuadro** (el texto con etiquetas que dice qué se escribe en el cuadro de acordes). «Escala» y «clave» se evitan para la tonalidad.
- **Dominio puro, tres módulos.**
  - *Tonalidad y grados:* la tonalidad (tónica escrita como en los acordes, con ♯/♭ o `#`/`b`, y el modo), las escalas de los siete modos, la lectura de un nombre de acorde y el cálculo del grado. Sin dependencias de Qt ni del modelo.
  - *Plantilla:* leer y escribir el texto con etiquetas a partir de los valores de cada etiqueta. Sin dependencias de Qt ni de la tonalidad.
  - *Propuesta:* a partir de los acordes con nombre y su duración, la tonalidad más probable y las que casi empatan. Depende del modelo de acordes, no al revés.
- **Plantilla del cuadro.** Etiquetas: `{current}` (nombre del acorde actual), `{grade}` (su grado), `{next}` (nombre del siguiente), `{next_grade}` (su grado) y `{in}` (cuándo llega: «2 pulsos», «1,3 s»). Una etiqueta es `{` + letras, cifras o `_` + `}`, sin distinguir mayúsculas; lo que parece una etiqueta pero no existe, y las llaves sueltas o vacías, se escriben tal cual. Cada línea de la plantilla es una línea del cuadro; las líneas en blanco no cuentan y se quitan los espacios de los extremos (los de dentro se respetan). Una etiqueta sin valor se escribe vacía, y una línea con etiquetas de las que ninguna tiene valor no se escribe; una línea sin etiquetas se escribe siempre. Si no queda ninguna línea, se escribe el nombre del acorde. **Partes opcionales:** lo que va entre corchetes solo se escribe si todas las etiquetas que tiene directamente dentro tienen valor (una parte sin etiquetas se escribe siempre, sin los corchetes); puede haber varias seguidas y unas dentro de otras, y cada una mira solo las suyas (si la de fuera no se escribe, la de dentro ni se mira). Para la regla de la línea cuentan todas sus etiquetas, estén o no dentro de una parte. Una barra delante de un corchete (`\[`, `\]`) o de otra barra (`\\`) los escribe tal cual; un corchete sin pareja también se escribe tal cual (y la página avisa), y las partes no cruzan líneas. Un valor con corchetes (un acorde llamado `A[b]`) se escribe sin leerse otra vez. Sin corchetes la plantilla se comporta exactamente como antes: con `{current}->{next} // {grade}` en el último acorde sale «Am-> // vi»; con `{current}[->{next}][ // {grade}]`, «Am // vi». Cada línea se lee una vez (con caché), no en cada fotograma.
- **Dibujo del cuadro.** La primera línea va grande (como el nombre hasta ahora) y las demás, pequeñas debajo; la caja es tan ancha como la más ancha. La línea del acorde siguiente («→ F · en 2 pulsos», la casilla de siempre) va después de las de la plantilla. En la fila con todos los acordes del compás (la casilla de siempre), cada acorde se escribe con la primera línea de la plantilla con su propio acorde y su grado (las etiquetas del siguiente quedan vacías) y las demás líneas van debajo de la fila. El destello, el fondo, la posición y el aspecto no cambian. Con la plantilla inicial el dibujo es idéntico, píxel a píxel, al de antes.
- **Ajuste.** La plantilla es un campo más de la configuración de la superposición (global, como `chord_next`): se guarda con los demás, «Restablecer» la devuelve a `{current}` y una plantilla vacía se escribe como el nombre. En el vídeo exportado se usa la del ajuste (el diálogo de exportar no la tiene). El ejemplo tenue del cuadro (el que sale al colocarlo) se dibuja con una muestra que incluye grado y siguiente, para que refleje la plantilla.
- **Página de la plantilla.** En la pestaña «Acordes» del diálogo y de «Ajustes», bajo «Qué se ve»: una caja de texto de varias líneas (se ve el resultado al escribir), la lista de etiquetas, un aviso naranja con las etiquetas que no existen y los ejemplos como enlaces de un clic: **Nombre** `{current}`, **Nombre y grado** `{current}⏎{grade}`, **Solo el grado** `{grade}` y **Con el siguiente** `{current}->{next} // {grade}`.
- **Lectura de un nombre de acorde.** Raíz A–G con ♯/♭ opcional (`#`, `b`, `♯`, `♭`); después la calidad: `m`, `min` o `-` = menor; `dim` o `°` = disminuido; `aug` o `+` = aumentado; `maj` o `M` = mayor (con su séptima); `ø` = semidisminuido (se escribe en minúscula); si no, mayor. El resto del sufijo se conserva si solo contiene `maj`, `M`, `sus`, `add`, `min`, `dim`, `aug`, cifras, `b`, `#`, `♭`, `♯`, `+`, `°`, `ø`, `-` y paréntesis equilibrados (`7`, `maj7`, `sus4`, `add9`, `6`, `9`, `7b5`, `m7b5`…). Un bajo opcional `/X` con X una nota. Cualquier otra cosa («Acorde 3», `N.C.`, «antes del inicio», nombres en solfeo) no es un acorde: no tiene grado.
- **Cálculo del grado.** Con la raíz a *o* semitonos de la tónica: si *o* está en la escala del modo, es su grado (I–VII); si no, se usa la numeración habitual del modo mayor para ese semitono (♭II, ♭III, ♯IV, ♭VI, ♭VII…) y la alteración se cuenta respecto al grado de la propia escala, de modo que nunca pasa de un ♭ o un ♯ (La menor: C♯ → ♯III, F♯m → ♯vi; Do mayor: B♭ → ♭VII, E♭ → ♭III; Fa lidio: B♭ → ♭IV). Mayúscula si el acorde es mayor, sus o aumentado; minúscula si es menor o disminuido; `°` para disminuido, `+` para aumentado; el resto del sufijo se copia con `b`/`#` escritos ♭/♯. Con bajo: «/» y el grado del bajo en cifras, con ♭/♯ si no es de la escala (G/B en Do mayor → V/7).
- **Propuesta.** Para cada una de las 84 combinaciones (12 tónicas × 7 modos) se puntúa: cuánto de las notas de cada acorde (ponderado por su duración) cae en la escala; más el tiempo sobre el acorde de tónica de ese modo (mayor, menor o disminuido); más un extra si el primero y/o el último acorde son esa tónica; más una pequeña preferencia por mayor y menor, de modo que otro modo solo gana con evidencia. Hace falta al menos dos acordes distintos con nombre. «También encajan» son las de puntuación a menos de 0,05 de la mejor (como mucho tres). La grafía de la tónica es la de su propio acorde en la canción (`F#m` → F♯) o, si no, una por defecto según el modo. Es una heurística: con tonalidades que comparten notas puede fallar, y para eso está la corrección.
- **Modelo y archivo.** `Analysis.key` opcional (`None` = no fijada), `{"tonic": "F♯", "mode": "aeolian"}` en el `.strum.json`; los archivos sin el campo abren igual. Solo se guarda lo fijado; la propuesta se calcula al abrir y al cambiar los acordes (con caché por la lista de acordes con nombre). La **tonalidad vigente** es la fijada o, si no hay, la propuesta. Una tonalidad guardada con una tónica o un modo desconocidos se ignora.
- **Reanalizar, historial, versiones.** Reanalizar el vídeo conserva la fijada (como los acordes, el inicio, el clic, las secciones y la letra), con o sin conservar los rasgueos corregidos; deshacer/rehacer y las versiones anteriores la incluyen.
- **Información del cuadro de acordes.** `ChordInfo` gana el grado del acorde actual, el del siguiente y los de la fila del compás (lista paralela a la fila, para no tocar sus tuplas) y sabe dar el valor de cada etiqueta; se calcula con la tonalidad vigente, que se obtiene una vez por estado (no por fotograma). Sin tonalidad vigente o sin grado, esos campos van vacíos. La pantalla y la exportación usan el mismo estado, así que dibujan lo mismo.
- **Ventana.** Página «Tonalidad» en «Ajustes» y entrada «Ajustes de la tonalidad…» en el menú Visualización: lista de tónicas (C, C♯, D♭, D, D♯, E♭, E, F, F♯, G♭, G, G♯, A♭, A, A♯, B♭, B) y de modos (mayor, dórico, frigio, lidio, mixolidio, menor, locrio); el estado («La app propone G mayor…», «Fijada por ti: …» o la explicación de que aún no hay propuesta) con las que «también encajan» como enlaces de un clic debajo; un único enlace de acción que cambia según el caso («Fijar G mayor» con una propuesta sin fijar, «Volver a la propuesta» con una fijada y una propuesta, «Quitar la tonalidad» con una fijada y nada que proponer); y la lista de acordes con grado. Con la propuesta a la vista, la tónica y el modo enseñan lo que propone la app y tocarlos la fija con ese cambio. Cambiar la tonalidad es una edición deshacible que guarda la canción y repinta el cuadro.
- **Diagnóstico.** El informe de la ventana incluye la tonalidad vigente y si es propuesta o fijada.

## Testing Decisions

- Un buen test comprueba lo que se ve y se obtiene (qué grado sale para cada acorde y tonalidad, qué texto escribe la plantilla, qué dibuja el cuadro, qué hay en el archivo, qué hace cada control), no cómo se calcula por dentro.
- **Dominio (tablas de casos):** lectura de nombres (los de `COMMON` más extensiones, bajos y basura que no es acorde); el grado de una lista de acordes en cada uno de los siete modos (todas las notas de la escala, alteraciones, calidades, sufijos, bajos); que la alteración nunca pasa de uno; la plantilla (etiquetas con cualquier capitalización, líneas, líneas sin valor, vacía, etiquetas que no existen, llaves sueltas, valores que parecen etiquetas; las partes opcionales con y sin valor, con varias etiquetas, seguidas, dentro de otras, con barra, sin pareja, sin cruzar líneas y con valores que llevan corchetes); la propuesta con progresiones típicas (I–IV–V, i–VII–VI–V, vamp mixolidio, vamp dórico, empates entre relativas), con duraciones, con menos de dos acordes distintos, con nombres ilegibles y con la grafía de la tónica.
- **Modelo y archivo:** guardar y abrir con y sin tonalidad; archivos viejos; valores desconocidos ignorados; reanalizar conserva la fijada; deshacer/rehacer y versiones anteriores la restauran.
- **Cuadro de acordes (sin pantalla, con `QImage`):** con la plantilla inicial el dibujo es el de siempre aunque se conozcan grados y siguiente; una plantilla de una línea se dibuja igual que un acorde que se llamase así; cada línea más añade su altura y se dibuja en letra pequeña (se miden las franjas de tinta); la fila del compás usa la primera línea con el grado de cada acorde y las demás líneas van debajo; el exportado dibuja lo mismo que la pantalla (los mismos bytes).
- **Página (sin pantalla):** la caja guarda y repinta al escribir y no pierde el cursor al recargar; los ejemplos la rellenan; avisa de las etiquetas que no existen; «Restablecer» la devuelve; recargar la página tras un cambio de fuera no pisa los demás ajustes; la página de la tonalidad y su menú (fases siguientes) con `make_window`.
- Antecedentes: `tests/test_grid.py` y `tests/test_chords*.py` (tablas de dominio), `tests/test_modes_chords.py` (el dibujo con `QImage`), `tests/test_export*.py` (la exportación), `tests/test_click_ui.py` (una página de «Ajustes»), `tests/test_history.py` (el historial), `tests/test_sections_domain.py` (el archivo).
- Además, el dibujo con la plantilla inicial se comprobó contra una referencia (hashes de 176 combinaciones de ajustes y datos, hechos con el código anterior) que no va al repositorio.
- El aspecto (cómo cuadra el texto, la página) se comprueba en capturas sin pantalla, pero **no se verá en la app real** hasta que la persona lo mire.

## Out of Scope

- Condicionales más allá de la parte opcional (si… entonces…, comparar valores) y formato propio por etiqueta (negrita, color, otro tamaño): la plantilla escribe texto; el aspecto es el del cuadro.
- Varias plantillas guardadas con nombre, o una por canción.
- Etiquetas para otros datos (compás, pulso, sección, velocidad): tienen su propio elemento de la superposición.
- Grados en la línea de tiempo, en la tabla de acordes, en la Letra o en el texto de ChordPro, y el `{key}` de ChordPro (importar o escribir la tonalidad).
- Transponer los nombres de los acordes, cejilla o cambiar de tonalidad para tocar en otra (PRD 0002).
- Otras escalas: menor armónica y melódica, pentatónicas, blues.
- Cambios de tonalidad dentro de una canción (una tonalidad por canción; las secciones no la tienen).
- Proponer la tonalidad desde el audio (PRD 0010) o desde el nombre de las secciones.
- Análisis de dominantes secundarios (V/V), funciones armónicas (tónica, dominante) y cifrado de inversiones al estilo del bajo cifrado (V6).
- La notación con números de Nashville (1, 2m, 4…) y elegir entre las dos.
- Una opción en el diálogo de exportar: la exportación usa el ajuste de la superposición (se cambia en «Ajustes de la superposición…»).

## Further Notes

- Origen (2026-12-19): «poder definir la escala o la tonalidad en la que está la canción y que la superposición de los acordes me indique el grado del acorde respecto a la tonalidad que está». Las preguntas cerraron: la notación (números romanos), los modos («los modos me interesan»), que se pueda corregir («se tiene que poder corregir si la tonalidad no es la correcta», de ahí que la app proponga y la persona corrija) y que los grados se cuenten respecto a la escala de la propia tonalidad.
- Ampliación (2026-12-19), con la implementación ya empezada: «poder definir la estructura del texto que aparece sobreimpreso referente a los acordes. Algo basado en plantillas con {} para indicar los tags y poder intercalar texto, por ejemplo `{Current}->{Next} // {grade}`». Sustituye al ajuste de tres valores («Nombre», «Nombre y grado», «Solo el grado») decidido antes: sus tres valores quedan como ejemplos de un clic, y la plantilla sirve también sin tonalidad (`{current}->{next}`), por eso es una fase propia.
- Probado antes de diseñar la propuesta con los acordes de los diez proyectos de prueba (guion desechable, no va al repositorio): ocho tienen acordes con nombre; en seis la propuesta da una tonalidad clara (Do mayor, Sol mayor, La menor) y en dos queda casi empatada («Que li darem»: Sol o Do mayor; «Ets Nadal»: Sol mayor o Do lidio), que es exactamente el caso de la corrección y de «También encajan».
- Los valores de partida que no se discutieron (umbral de «casi empate» de 0,05, mínimo de dos acordes distintos, orden de las tónicas, el bajo en cifras, la lista de acordes en la página, los nombres de las etiquetas, que la primera línea vaya grande y las demás pequeñas, que la fila del compás use la primera línea) se pueden ajustar sin tocar el diseño.
