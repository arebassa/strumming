# PRD: Tonalidad y grados: ver qué grado de la tonalidad es cada acorde

Estado: en curso en la rama `tonalidad-y-grados` (2026-12-19), sin fusionar ni publicar. Diseño cerrado en una sesión de preguntas con la persona que usa la app. Sin ADR: no cambia el análisis ni ningún archivo existente (la tonalidad es un campo opcional más del `.strum.json`) y se puede quitar sin dejar rastro.
Vocabulario: `CONTEXT.md` (Tonalidad, Grado, Tramo de acorde, Superposición, Ajustes).

## Problem Statement

Cuando aprendo una canción, los nombres de los acordes (Am, G7, C…) me dicen qué dedos poner pero no qué papel hace cada acorde: no veo que Am es el «vi» de Do mayor, que F es el «VII» de Sol mixolidio ni que dos canciones en tonalidades distintas siguen la misma progresión. La app no sabe en qué tonalidad está la canción (el PRD 0010 y el 0011 lo dejaron fuera por eso: «exige conocer la tonalidad, que la app no guarda»), así que no puede decírmelo, y calcularlo yo de cabeza mientras toco y miro el vídeo me distrae.

## Solution

Cada canción tiene una **tonalidad**: una tónica y uno de los siete modos (mayor, dórico, frigio, lidio, mixolidio, menor, locrio). La app **propone** una a partir de los acordes que ya he nombrado (no del audio) y yo la corrijo cuando no acierta; lo que corrijo queda fijado y se guarda con la canción. En «Ajustes» hay una página «Tonalidad» donde la veo, la cambio, vuelvo a la propuesta y compruebo de un vistazo, en una lista de los acordes de la canción con su grado, si cuadra.

Con una tonalidad, el cuadro de acordes de la superposición puede mostrar el **grado** de cada acorde: números romanos respecto a la escala de la propia tonalidad (mayúscula si el acorde es mayor, minúscula si es menor; La menor: i, ii°, III, iv, v, VI, VII7). Un ajuste de la superposición elige qué se ve: solo el nombre (como hasta ahora, valor inicial), el nombre con el grado pequeño debajo, o solo el grado. Vale para el acorde actual, para el siguiente y para la fila con todos los del compás, en pantalla y en el vídeo exportado.

## User Stories

1. Como guitarrista, quiero ver en el cuadro de acordes de la superposición el grado de cada acorde respecto a la tonalidad, para entender qué papel hace sin calcularlo de cabeza.
2. Como guitarrista, quiero elegir qué se ve en el cuadro (solo el nombre, el nombre con el grado, o solo el grado), para usarlo según esté tocando, estudiando o practicando pensando en grados.
3. Como guitarrista, quiero que el valor inicial sea «Nombre», para que al actualizar la app mis vídeos se vean igual hasta que yo lo cambie.
4. Como guitarrista, quiero que lo que elija valga para el acorde actual, para el «→ siguiente» y para la fila de todos los acordes del compás, para que la superposición sea coherente.
5. Como guitarrista, quiero que un acorde sin grado (sin tonalidad, `N.C.`, un tramo sin nombre o un nombre que la app no entiende) se vea con su nombre aunque haya elegido «Solo el grado», para que el cuadro nunca quede vacío ni engañe.
6. Como guitarrista, quiero que el grado salga también en el vídeo exportado con la superposición, para compartir o estudiar el vídeo con la misma información.
7. Como guitarrista, quiero los grados en números romanos con mayúscula para los acordes mayores y minúscula para los menores, para leerlos como en teoría (I, ii, iii, IV, V, vi, vii°).
8. Como guitarrista, quiero que el resto del nombre del acorde se conserve (Am7 → vi7, G7 → V7, Cmaj7 → Imaj7, Dsus4 → IIsus4, Bdim → vii°, Caug → I+), para no perder información al pasar a grados.
9. Como guitarrista, quiero que un acorde con bajo (G/B) se vea como el grado de su raíz y el del bajo en cifras (V/7), para ver también la inversión.
10. Como guitarrista, quiero que un acorde cuya raíz no es de la escala lleve un ♭ o un ♯ (B♭ en Do mayor es ♭VII; C♯ en La menor es ♯III), para ver de un vistazo qué acordes no son de la tonalidad.
11. Como guitarrista, quiero que el grado se cuente respecto a la escala del propio modo (en La menor, C es III y G es VII; en Sol mixolidio, F es VII), para que cada tonalidad tenga sus siete grados sin alteraciones.
12. Como guitarrista, quiero que la tonalidad sea una tónica y uno de los siete modos (mayor, dórico, frigio, lidio, mixolidio, menor, locrio), para poder describir también las canciones modales.
13. Como guitarrista, quiero elegir la tónica con ♯ y ♭ y con letras (C, C♯, D♭…), como se escriben los acordes en la app, para no traducir entre nombres.
14. Como guitarrista, quiero una página «Tonalidad» en «Ajustes» y una entrada de menú «Ajustes de la tonalidad…» que la abra, como las del clic y la superposición, para encontrarla donde busco lo demás de la canción.
15. Como guitarrista, quiero que la app proponga la tonalidad a partir de los acordes que ya he nombrado, para no tener que decidirla yo en cada canción.
16. Como guitarrista, quiero que la propuesta aparezca en cuanto hay al menos dos acordes distintos con nombre y que se recalcule sola mientras yo no la haya fijado, para que siga la canción según la voy nombrando.
17. Como guitarrista, quiero que la app no use el audio para proponerla, para que sea rápida, predecible y se base en lo que yo mismo he puesto.
18. Como guitarrista, quiero ver «La app propone: G mayor» y, cuando dos tonalidades casi empatan (mismas notas, otra tónica), «También encajan: C mayor…», para saber cuándo es dudosa y poder elegir con un clic.
19. Como guitarrista, quiero corregir la tonalidad eligiendo otra tónica u otro modo, o una de las que «también encajan», y que lo que elija quede fijado y no vuelva a cambiarlo la app, para confiar en mi corrección.
20. Como guitarrista, quiero «Volver a la propuesta» para quitar mi corrección y dejar que la app proponga otra vez.
21. Como guitarrista, quiero en la página una lista de los acordes de la canción con su grado en la tonalidad vigente, para ver de un vistazo si cuadra (un ♭ o una mayúscula inesperada delatan una tonalidad mal puesta).
22. Como guitarrista, quiero poder deshacer y rehacer un cambio de tonalidad con ⌘Z, como el resto de ediciones de la canción, para probar sin miedo.
23. Como guitarrista, quiero que la tonalidad que fijo se guarde con la canción y sobreviva a reanalizar el vídeo, a las versiones anteriores y a copiar el proyecto, para no perder mi corrección.
24. Como guitarrista, quiero que los proyectos que ya tengo abran igual que antes, sin tonalidad fijada, para que la actualización no rompa nada.
25. Como guitarrista, quiero que la propuesta no se guarde (se calcula al abrir), para que el archivo solo lleve lo que he decidido yo.
26. Como guitarrista, quiero que una canción sin acordes con nombre no tenga propuesta ni grados y que la página lo explique, para saber qué hacer.
27. Como guitarrista, quiero que al nombrar, renombrar o mover acordes los grados del cuadro y la lista se actualicen al instante, para no tener que reabrir nada.
28. Como guitarrista, quiero que los tramos sin nombre («Acorde 3»), `N.C.` y los nombres que la app no entiende no tengan grado y no den ningún error, para poder usar nombres libres.
29. Como guitarrista, quiero que el ajuste de qué se ve en el cuadro sea de la superposición (de la app, como el tamaño o el color) y no de la canción, para elegirlo una vez.
30. Como guitarrista, quiero que «Restablecer» de la superposición lo devuelva a «Nombre», para volver al aspecto de siempre.
31. Como guitarrista, quiero que el ejemplo tenue del cuadro (el que sale al ajustar la superposición) refleje lo elegido, para ver cómo quedará.
32. Como guitarrista, quiero que el diagnóstico de la app incluya la tonalidad vigente y si es propuesta o fijada, para poder explicar un fallo.

## Implementation Decisions

- **Términos** (`CONTEXT.md`): **Tonalidad** (tónica + modo; se guarda con la canción; la app la propone y la persona la corrige) y **Grado** (lugar del acorde en la escala de la tonalidad; se calcula, no se guarda). «Escala» y «clave» se evitan para la tonalidad.
- **Dominio puro, dos módulos.**
  - *Tonalidad y grados:* la tonalidad (tónica escrita como en los acordes, con ♯/♭ o `#`/`b`, y el modo), las escalas de los siete modos, la lectura de un nombre de acorde y el cálculo del grado. Sin dependencias de Qt ni del modelo.
  - *Propuesta:* a partir de los acordes con nombre y su duración, la tonalidad más probable y las que casi empatan. Depende del modelo de acordes, no al revés.
- **Lectura de un nombre de acorde.** Raíz A–G con ♯/♭ opcional (`#`, `b`, `♯`, `♭`); después la calidad: `m`, `min` o `-` = menor; `dim`, `°` u `o` = disminuido; `aug` o `+` = aumentado; `maj` o `M` = mayor (con su séptima); si no, mayor. El resto del sufijo se conserva si solo contiene `maj`, `M`, `sus`, `add`, cifras, `b`, `#`, `♭`, `♯`, `+`, `°`, `ø`, `-` y paréntesis (`7`, `maj7`, `sus4`, `add9`, `6`, `9`, `7b5`, `m7b5`…). Un bajo opcional `/X` con X una nota. Cualquier otra cosa («Acorde 3», `N.C.`, «antes del inicio», nombres en solfeo) no es un acorde: no tiene grado.
- **Cálculo del grado.** Con la raíz a *o* semitonos de la tónica: si *o* está en la escala del modo, es su grado (I–VII); si no, se usa la numeración habitual del modo mayor para ese semitono (♭II, ♭III, ♯IV, ♭VI, ♭VII…) y la alteración se cuenta respecto al grado de la propia escala, de modo que nunca pasa de un ♭ o un ♯ (La menor: C♯ → ♯III, F♯m → ♯vi; Do mayor: B♭ → ♭VII, E♭ → ♭III; Fa lidio: B♭ → ♭IV). Mayúscula si el acorde es mayor, sus o aumentado; minúscula si es menor o disminuido; `°` para disminuido, `+` para aumentado; el resto del sufijo se copia con `b`/`#` escritos ♭/♯. Con bajo: «/» y el grado del bajo en cifras, con ♭/♯ si no es de la escala (G/B en Do mayor → V/7).
- **Propuesta.** Para cada una de las 84 combinaciones (12 tónicas × 7 modos) se puntúa: cuánto de las notas de cada acorde (ponderado por su duración) cae en la escala; más el tiempo sobre el acorde de tónica de ese modo (mayor, menor o disminuido); más un extra si el primero y/o el último acorde son esa tónica; más una pequeña preferencia por mayor y menor, de modo que otro modo solo gana con evidencia. Hace falta al menos dos acordes distintos con nombre. «También encajan» son las de puntuación a menos de 0,05 de la mejor (como mucho tres). La grafía de la tónica es la de su propio acorde en la canción (`F#m` → F♯) o, si no, una por defecto según el modo. Es una heurística: con tonalidades que comparten notas puede fallar, y para eso está la corrección.
- **Modelo y archivo.** `Analysis.key` opcional (`None` = no fijada), `{"tonic": "F♯", "mode": "aeolian"}` en el `.strum.json`; los archivos sin el campo abren igual. Solo se guarda lo fijado; la propuesta se calcula al abrir y al cambiar los acordes (con caché por la lista de acordes con nombre). La **tonalidad vigente** es la fijada o, si no hay, la propuesta. Una tonalidad guardada con una tónica o un modo desconocidos se ignora.
- **Reanalizar, historial, versiones.** Reanalizar el vídeo conserva la fijada (como los acordes, el inicio, el clic, las secciones y la letra); deshacer/rehacer y las versiones anteriores la incluyen.
- **Información del cuadro de acordes.** `ChordInfo` gana el grado del acorde actual, el del siguiente y los de la fila del compás (lista paralela a la fila, para no tocar sus tuplas); se calcula con la tonalidad vigente, que la ventana pasa al leer los acordes. Sin tonalidad o sin grado, esos campos van vacíos y el dibujo es el de siempre. La pantalla y la exportación usan el mismo estado, así que dibujan lo mismo.
- **Dibujo.** Un ajuste de la superposición (global, junto a «Acorde siguiente» y «Todos los del compás» en la pestaña «Acordes»): **Nombre** (inicial) · **Nombre y grado** · **Solo el grado**. Con «Nombre y grado», el grado va pequeño bajo el nombre; en el «→ siguiente» va entre paréntesis tras el nombre; en la fila del compás, bajo cada nombre. Con «Solo el grado», el grado ocupa el lugar del nombre (grande); un acorde sin grado muestra su nombre. El destello, el fondo, la posición y el aspecto no cambian.
- **Ventana.** Página «Tonalidad» en «Ajustes» y entrada «Ajustes de la tonalidad…» en el menú Visualización: lista de tónicas (C, C♯, D♭, D, D♯, E♭, E, F, F♯, G♭, G, G♯, A♭, A, A♯, B♭, B) y de modos (mayor, dórico, frigio, lidio, mixolidio, menor, locrio); la línea «La app propone: …» con las que «también encajan» como botones de un clic; «Volver a la propuesta» (solo con una tonalidad fijada); y la lista de acordes con grado. Cambiar la tonalidad es una edición deshacible que guarda la canción y repinta el cuadro.
- **Diagnóstico.** El informe de la ventana incluye la tonalidad vigente y si es propuesta o fijada.

## Testing Decisions

- Un buen test comprueba lo que se ve y se obtiene (qué grado sale para cada acorde y tonalidad, qué texto dibuja el cuadro, qué hay en el archivo, qué hace cada control), no cómo se calcula por dentro.
- **Dominio (tablas de casos):** lectura de nombres (los de `COMMON` más extensiones, bajos y basura que no es acorde); el grado de una lista de acordes en cada uno de los siete modos (todas las notas de la escala, alteraciones, calidades, sufijos, bajos); que la alteración nunca pasa de uno; la propuesta con progresiones típicas (I–IV–V, i–VII–VI–V, vamp mixolidio, vamp dórico, empates entre relativas), con duraciones, con menos de dos acordes distintos, con nombres ilegibles y con la grafía de la tónica.
- **Modelo y archivo:** guardar y abrir con y sin tonalidad; archivos viejos; valores desconocidos ignorados; reanalizar conserva la fijada; deshacer/rehacer y versiones anteriores la restauran.
- **Cuadro de acordes (sin pantalla, con `QImage` y los píxeles):** con los tres valores del ajuste, el cuadro es más alto con «Nombre y grado» que con «Nombre»; «Solo el grado» no dibuja el nombre; sin grado se dibuja el nombre; funciona en la fila del compás y con el siguiente; el exportado dibuja lo mismo que la pantalla.
- **Ventana (sin pantalla, con `make_window`):** la página muestra la propuesta y las que «también encajan»; elegir tónica, modo o una alternativa fija la tonalidad; «Volver a la propuesta» la quita; ⌘Z la deshace; nombrar acordes actualiza lista y cuadro; la entrada de menú abre la página; los menús siguen con atajos únicos.
- Antecedentes: `tests/test_grid.py` y `tests/test_chords*.py` (tablas de dominio), `tests/test_overlay*.py` (el dibujo con `QImage`), `tests/test_export*.py` (la exportación), `tests/test_settings_window*.py` (la ventana), `tests/test_edit_history*.py` (el historial), `tests/test_json_store*.py` (el archivo).
- El aspecto (cómo cuadra el grado bajo el nombre, la página) se comprueba en capturas sin pantalla, pero **no se verá en la app real** hasta que la persona lo mire.

## Out of Scope

- Grados en la línea de tiempo, en la tabla de acordes, en la Letra o en el texto de ChordPro, y el `{key}` de ChordPro (importar o escribir la tonalidad).
- Transponer los nombres de los acordes, cejilla o cambiar de tonalidad para tocar en otra (PRD 0002).
- Otras escalas: menor armónica y melódica, pentatónicas, blues.
- Cambios de tonalidad dentro de una canción (una tonalidad por canción; las secciones no la tienen).
- Proponer la tonalidad desde el audio (PRD 0010) o desde el nombre de las secciones.
- Análisis de dominantes secundarios (V/V), funciones armónicas (tónica, dominante) y cifrado de inversiones al estilo del bajo cifrado (V6).
- La notación con números de Nashville (1, 2m, 4…) y elegir entre las dos.
- Mostrar la propia tonalidad en el cuadro de acordes de la superposición.
- Una opción en el diálogo de exportar: la exportación usa el ajuste de la superposición (se cambia en «Ajustes de la superposición…»).

## Further Notes

- Origen (2026-12-19): «poder definir la escala o la tonalidad en la que está la canción y que la superposición de los acordes me indique el grado del acorde respecto a la tonalidad que está». Las preguntas cerraron: la notación (números romanos), los modos («los modos me interesan»), que se pueda corregir («se tiene que poder corregir si la tonalidad no es la correcta», de ahí que la app proponga y la persona corrija), que los grados se cuenten respecto a la escala de la propia tonalidad y qué se ve en el cuadro (un ajuste a elegir).
- Probado antes de diseñarlo con los acordes de los diez proyectos de prueba (guion desechable, no va al repositorio): ocho tienen acordes con nombre; en seis la propuesta da una tonalidad clara (Do mayor, Sol mayor, La menor) y en dos queda casi empatada («Que li darem»: Sol o Do mayor; «Ets Nadal»: Sol mayor o Do lidio), que es exactamente el caso de la corrección y de «También encajan».
- Los valores de partida que no se discutieron (umbral de «casi empate» de 0,05, mínimo de dos acordes distintos, orden de las tónicas, que `Solo el grado` use el nombre cuando no hay grado, el bajo en cifras, la lista de acordes en la página) se pueden ajustar sin tocar el diseño.
