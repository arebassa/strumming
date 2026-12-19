# Fases (tracer bullets) del PRD 0019 — Tonalidad y grados, y la plantilla del cuadro de acordes

Estado a 2026-12-19: implementado en la rama `tonalidad-y-grados` (las cinco fases hechas y probadas; lo visual, **sin validar a ojo**), sin fusionar ni publicar.
Padre: `docs/prd/0019-tonalidad-y-grados.md`. Vocabulario: `CONTEXT.md` (Tonalidad, Grado, Plantilla del cuadro, Tramo de acorde, Superposición, Ajustes). Archivo local (`README.md`).
HITL = necesita que una persona lo juzgue; se deja implementado pero **sin validar a ojo** hasta que lo vea.
Las fases eran cuatro; al pedir la plantilla del texto del cuadro (que sirve también sin tonalidad) pasó a ser la fase 2 y las demás se corrieron.

| # | Fase | Tipo | Bloqueada por | Historias | Estado |
|---|------|------|---------------|-----------|--------|
| 1 | El grado de un acorde (dominio puro: nombres de acorde, siete modos, grados) | AFK | — | 16–21, 23 | Hecha y probada |
| 2 | La plantilla del texto del cuadro de acordes | HITL | — | 1–14 | Hecha y probada. **Sin validar a ojo** |
| 3 | Fijar la tonalidad y ver el grado en el cuadro de acordes | HITL | 1, 2 | 15, 22, 24–29 | Hecha y probada. **Sin validar a ojo** |
| 4 | La app propone la tonalidad | HITL | 1, 3 | 30–37 | Hecha y probada. **Sin validar a ojo** |
| 5 | La lista de acordes con su grado, diagnóstico y documentación | AFK | 1–4 | 38, 39 | Hecha y probada (la lista es visual: **sin validar a ojo**) |

---

## 1. El grado de un acorde (dominio puro: nombres de acorde, siete modos, grados)

### Parent
`docs/prd/0019-tonalidad-y-grados.md`

### What to build
El núcleo, sin pantalla: la tonalidad (una tónica escrita como en los acordes y uno de los siete modos), las escalas de los modos, la lectura de un nombre de acorde (raíz con ♯/♭, calidad, resto del sufijo, bajo) y el cálculo del grado respecto a la escala del propio modo, con las reglas del PRD (mayúscula/minúscula, `°`, `+`, sufijo conservado, bajo en cifras, alteración de una sola unidad para las raíces fuera de la escala). Nada se ve todavía.

### Acceptance criteria
- [x] Un nombre de acorde se lee en raíz, calidad, sufijo y bajo: los de la lista de sugerencias de la app (`C`, `Am`, `G7`, `Cmaj7`, `Csus2`, `Cadd9`, `G/B`, `D/F#`, `F#m`, `Bb`…), con `#`/`b` y con `♯`/`♭`, y extensiones habituales (`m7b5`, `dim7`, `Caug`, `C+`, `C6`, `C9`, `Cm9`, `C7sus4`, `C7(b9)`).
- [x] Lo que no es un acorde (`N.C.`, «Acorde 3», «antes del inicio», una cadena vacía, `Sol`, `H`, `C/`, `C/9`) no se lee y no da error.
- [x] El grado de cada acorde diatónico sale sin alteración en los siete modos (La menor: i, ii°, III, iv, v, VI, VII; Re dórico: i, ii, III, IV, v, vi°, VII; Sol mixolidio: I, ii, iii°, IV, v, vi, VII; Do mayor: I, ii, iii, IV, V, vi, vii°; los otros tres modos igual), con la mayúscula o minúscula del acorde que se escribe (E mayor en La menor es `V`, Re mayor en Do mayor es `II`).
- [x] Las raíces fuera de la escala llevan una sola alteración y la regla del PRD da `♭VII`, `♭III`, `♭VI`, `♭II` y `♯IV` en mayor, `♯III`, `♯vi`, `♯vii°`, `♭II` en La menor, `♭IV` en Fa lidio, `♯II` en Mi frigio y `♯V` en Si locrio; ninguna combinación de tónica, modo y raíz da más de una.
- [x] El sufijo se conserva con `b`/`#` escritos `♭`/`♯` (`Am7 → vi7`, `G7 → V7`, `Cmaj7 → Imaj7`, `Bdim → vii°`, `Bdim7 → vii°7`, `Dsus4 → IIsus4`, `Caug → I+`, `Bm7b5 → vii7♭5`); con bajo, el grado del bajo en cifras (`G/B` en Do mayor → `V/7`, `D/F#` en Re dórico → `I/♯3`).
- [x] La tónica se escribe con las 17 grafías de la lista y también con `#`/`b`, `F♯` y `Gb` son la misma nota, y una tónica o un modo desconocidos no crean una tonalidad (leer del archivo la ignora).
- [x] Son pruebas puras, sin Qt, con tablas de casos; la arquitectura (`tests/test_architecture.py`) sigue en verde.

### Blocked by
None - can start immediately.

---

## 2. La plantilla del texto del cuadro de acordes

### Parent
`docs/prd/0019-tonalidad-y-grados.md`

### What to build
Que la persona escriba lo que dice el cuadro de acordes de la superposición con una plantilla de texto con etiquetas entre llaves (`{current}`, `{grade}`, `{next}`, `{next_grade}`, `{in}`) y texto suyo en medio, por ejemplo `{current}->{next} // {grade}`. Sirve sin tonalidad (el grado queda vacío hasta la fase 3): el motor de la plantilla (dominio puro), el ajuste global de la superposición con su valor inicial `{current}`, el dibujo con una línea grande y las demás pequeñas (también en la fila de los acordes del compás y en el vídeo exportado) y la caja de texto con las etiquetas listadas, el aviso de errata y los ejemplos de un clic en la página «Acordes» de los ajustes de la superposición.

### Acceptance criteria
- [x] Las etiquetas (`current`, `grade`, `next`, `next_grade`, `in`, con cualquier capitalización) se sustituyen y el texto de en medio se conserva; `{current}->{next} // {grade}` se escribe «Am->F // vi».
- [x] Cada línea de la plantilla es una línea del cuadro; las líneas en blanco no cuentan y se quitan los espacios de los extremos.
- [x] Una línea con etiquetas de las que ninguna tiene valor no se escribe; una línea sin etiquetas se escribe siempre; con varias etiquetas basta una con valor.
- [x] Si no queda nada que escribir (plantilla vacía, `{grade}` sin grado), se escribe el nombre del acorde.
- [x] Las etiquetas que no existen, las llaves sueltas, vacías o con espacios y los valores que parecen etiquetas se escriben tal cual; la página avisa de las que no existen.
- [x] Con la plantilla inicial `{current}` el cuadro se dibuja idéntico, píxel a píxel, al de antes en las combinaciones de ajustes y datos de referencia (comprobado contra el código anterior; la comprobación no va al repositorio).
- [x] La primera línea va grande y las demás pequeñas debajo (se mide en las franjas de tinta); la caja es tan alta como las líneas que lleva y tan ancha como la más ancha; la línea del acorde siguiente (la casilla de siempre) va después de las de la plantilla.
- [x] En la fila de todos los acordes del compás cada acorde usa la primera línea con su propio acorde y grado (sin las etiquetas del siguiente); las demás líneas van debajo de la fila; con un solo acorde en el compás se dibuja como siempre.
- [x] El vídeo exportado con la superposición dibuja la plantilla con los mismos bytes que la pantalla.
- [x] La plantilla se guarda con los demás ajustes de la superposición, «Restablecer» la devuelve a `{current}`, se ve el resultado al escribir y el ejemplo tenue del cuadro la usa.
- [x] La página «Acordes» tiene la caja de varias líneas (que no pierde el cursor al recargar y no pisa los demás ajustes), la lista de etiquetas, el aviso y los ejemplos **Nombre**, **Nombre y grado**, **Solo el grado** y **Con el siguiente** como enlaces de un clic.
- [x] Pruebas de dominio con tablas de casos; las del dibujo, la exportación y la página, sin pantalla; mutaciones sobre el motor y el dibujo: lo que sobrevive se explica (son equivalentes).

### Blocked by
None - can start immediately.

---

## 3. Fijar la tonalidad y ver el grado en el cuadro de acordes

### Parent
`docs/prd/0019-tonalidad-y-grados.md`

### What to build
El camino completo de punta a punta, con la tonalidad puesta a mano: el campo opcional de la canción (se guarda, se reabre, sobrevive a reanalizar, se deshace y vuelve con las versiones anteriores), la página «Tonalidad» de «Ajustes» con la tónica y el modo y un enlace «Quitar la tonalidad» (que la fase 4 convierte en «Volver a la propuesta»), la entrada de menú «Ajustes de la tonalidad…», y el cuadro de acordes con el grado del acorde actual, del siguiente y de la fila del compás (las etiquetas `{grade}` y `{next_grade}` de la plantilla), en pantalla y en el vídeo exportado.

### Acceptance criteria
- [x] `Analysis.key` se guarda en el `.strum.json` y se vuelve a leer igual; un archivo sin el campo abre sin tonalidad; una tónica o un modo desconocidos se ignoran; el campo viaja con las versiones anteriores, y reanalizar el vídeo (con o sin conservar lo manual) lo conserva.
- [x] Deshacer y rehacer (⌘Z) restauran la tonalidad; cambiarla guarda la canción.
- [x] La información del cuadro de acordes lleva el grado del acorde actual, del siguiente y de los de la fila del compás con la tonalidad fijada, y va vacía sin tonalidad o sin grado; la plantilla los escribe con `{grade}` y `{next_grade}`.
- [x] Un acorde sin grado (sin nombre, `N.C.`, nombre que no se lee) no da error: su línea con solo `{grade}` no se escribe y se escribe el nombre.
- [x] La exportación con la superposición dibuja el mismo grado que la pantalla (el estado por fotograma lo calcula la misma función).
- [x] La página «Tonalidad» de «Ajustes» muestra la tónica y el modo vigentes, elegir otra los fija y repinta el cuadro al instante, y «Quitar la tonalidad» (o la raya de la lista de tónicas) la quita; la entrada «Ajustes de la tonalidad…» del menú Visualización abre la ventana en esa página; los menús siguen con atajos únicos y la ayuda no se rompe.
- [x] Al nombrar, renombrar o mover acordes, el grado del cuadro se actualiza al instante.
- [x] Con la ventana sin análisis la página no da errores (campos desactivados y una explicación).

### Blocked by
- Fases 1 y 2.

---

## 4. La app propone la tonalidad

### Parent
`docs/prd/0019-tonalidad-y-grados.md`

### What to build
La propuesta: a partir de los acordes con nombre y su duración, la tonalidad más probable y las que casi empatan, calculada al abrir y al cambiar los acordes (con caché), y que es la tonalidad vigente mientras la persona no haya fijado ninguna. La página «Tonalidad» enseña lo que propone la app (la tónica y el modo de las listas son los de la propuesta mientras no haya una fijada), las que «también encajan» como enlaces de un clic, y un enlace de acción según el caso: «Fijar G mayor» (da por buena la propuesta), «Volver a la propuesta» (con una fijada) o «Quitar la tonalidad» (con una fijada y nada que proponer).

### Acceptance criteria
- [x] Con acordes con nombre, la propuesta es la esperada para progresiones típicas: I–IV–V en mayor, i–VII–VI–V en menor, un vamp mixolidio (I–♭VII–IV) y uno dórico (i–IV), y la que tiene la tónica en el primer y el último acorde y en más tiempo gana a su relativa; la grafía de la tónica es la de su acorde en la canción.
- [x] Hace falta al menos dos acordes distintos con nombre: con menos no hay propuesta (y la página lo dice); los tramos sin nombre, `N.C.` y los nombres ilegibles no cuentan; la duración pondera.
- [x] Una canción con dos tonalidades casi empatadas (mismas notas, otra tónica) lista la segunda (y la tercera) en «también encajan»; con una ganadora clara no sale ninguna; como mucho tres.
- [x] Sin tonalidad fijada, los grados del cuadro usan la propuesta y se actualizan al nombrar, renombrar o mover acordes (también con ⌘Z); con una fijada, no cambian aunque cambien los acordes.
- [x] Elegir tónica o modo, pulsar una de las alternativas o «Fijar …» fija la tonalidad; «Volver a la propuesta» (solo con una fijada) la quita y vuelve a proponer; la propuesta no se guarda en el archivo.
- [x] Calcularla no se nota: el estado por fotograma de la exportación no recalcula la propuesta en cada fotograma (la caché se comprueba; medido: unos 0,1 ms por fotograma con 300 acordes y 5 ms el primer cálculo).
- [x] Sin análisis o sin acordes con nombre, la página lo explica y no da errores.

### Blocked by
- Fases 1 y 3.

---

## 5. La lista de acordes con su grado, diagnóstico y documentación

### Parent
`docs/prd/0019-tonalidad-y-grados.md`

### What to build
Lo que falta para poder comprobar y explicar la tonalidad: la lista de los acordes de la canción con su grado en la tonalidad vigente (en orden de aparición, sin repetir, con un guion donde no hay grado), el informe de diagnóstico con la tonalidad vigente y si es propuesta o fijada, y la documentación (README, registro de cambios, estado del PRD y de las fases, y las líneas de «fuera de alcance» de los PRD 0002, 0010 y 0011 que remitían a esto).

### Acceptance criteria
- [x] La página «Tonalidad» lista los acordes distintos de la canción con su grado (en una tabla de cuatro parejas por fila, para que un grado raro salte a la vista), y la lista se actualiza al elegir otra tonalidad y al cambiar los acordes (también al deshacer y rehacer); un acorde sin grado muestra un guion.
- [x] El diagnóstico incluye la tonalidad vigente («G mayor») y su origen («propuesta» o «fijada»), y «ninguna» si no hay; además la fijada, la propuesta, las que también encajan y los grados de cada acorde.
- [x] README: una sección «Tonalidad y grados» (qué es, dónde se elige, cómo se corrige) y otra de la plantilla del cuadro de acordes (etiquetas, líneas, ejemplos); `changes.log`: «Sin publicar → Añadido»; PRD y fases pasan a «implementado en la rama».
- [x] Los PRD 0002, 0010 y 0011 apuntan a este en sus líneas de «fuera de alcance» sobre grados, tonalidad y transposición (ya hecho al abrir la rama).
- [x] La suite completa y las pruebas de mutación sobre el dominio nuevo pasan; lo que sobreviva se explica. Suite: 1438 pruebas pasan y 1 se salta. Mutaciones sobre `tonality`, `chord_template`, `key_proposal`, `song_key`, la página, el cableado de `main` y el diagnóstico: todas muertas salvo 3 equivalentes que no cambian lo que se obtiene: 2 de `chord_template` (fase 2) y 1 de `key_proposal` (si ninguna canción dura nada, todos los acordes pesan lo mismo, y pesar 1 o 2 da igual porque la puntuación se divide por el total).

### Blocked by
- Fases 1–4.
