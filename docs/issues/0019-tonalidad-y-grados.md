# Fases (tracer bullets) del PRD 0019 — Tonalidad y grados

Estado a 2026-12-19: en curso en la rama `tonalidad-y-grados`, sin fusionar ni publicar.
Padre: `docs/prd/0019-tonalidad-y-grados.md`. Vocabulario: `CONTEXT.md` (Tonalidad, Grado, Tramo de acorde, Superposición, Ajustes). Archivo local (`README.md`).
HITL = necesita que una persona lo juzgue; se deja implementado pero **sin validar a ojo** hasta que lo vea.

| # | Fase | Tipo | Bloqueada por | Historias | Estado |
|---|------|------|---------------|-----------|--------|
| 1 | El grado de un acorde (dominio puro: nombres de acorde, siete modos, grados) | AFK | — | 7–13, 28 | Hecha y probada |
| 2 | Fijar la tonalidad y ver el grado en el cuadro de acordes | HITL | 1 | 1–6, 14, 19, 22–24, 27, 29–31 | Pendiente |
| 3 | La app propone la tonalidad | HITL | 1, 2 | 15–20, 25, 26 | Pendiente |
| 4 | La lista de acordes con su grado, diagnóstico y documentación | AFK | 1–3 | 21, 32 | Pendiente |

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

## 2. Fijar la tonalidad y ver el grado en el cuadro de acordes

### Parent
`docs/prd/0019-tonalidad-y-grados.md`

### What to build
El camino completo de punta a punta, con la tonalidad puesta a mano: el campo opcional de la canción (se guarda, se reabre, sobrevive a reanalizar, se deshace y vuelve con las versiones anteriores), la página «Tonalidad» de «Ajustes» con la tónica y el modo (y la entrada de menú «Ajustes de la tonalidad…»), el ajuste «Nombre / Nombre y grado / Solo el grado» en la pestaña «Acordes» de la superposición, y el cuadro de acordes dibujando el grado del acorde actual, del siguiente y de la fila del compás, en pantalla y en el vídeo exportado.

### Acceptance criteria
- [ ] `Analysis.key` se guarda en el `.strum.json` y se vuelve a leer igual; un archivo sin el campo abre sin tonalidad; una tónica o un modo desconocidos se ignoran; el campo viaja con las versiones anteriores y con «Nuevo» sobre el mismo vídeo cuando procede, y reanalizar el vídeo (fusión) lo conserva.
- [ ] Deshacer y rehacer (⌘Z) restauran la tonalidad; cambiarla guarda la canción.
- [ ] La información del cuadro de acordes lleva el grado del acorde actual, del siguiente y de los de la fila del compás con la tonalidad fijada, y va vacía sin tonalidad o sin grado; con el ajuste en «Nombre» el dibujo es exactamente el de antes.
- [ ] Con «Nombre y grado» el cuadro (con `QImage`) es más alto y dibuja el nombre y debajo el grado; con «Solo el grado» no dibuja el nombre y sí el grado; un acorde sin grado dibuja su nombre en los tres casos; en el «→ siguiente» el grado va entre paréntesis (o sustituye al nombre) y en la fila del compás cada acorde lleva el suyo.
- [ ] El ajuste vive en `OverlayConfig` (se guarda con los demás, un valor desconocido vuelve a «Nombre», «Restablecer» lo devuelve a «Nombre»), sale en la pestaña «Acordes» del diálogo y de «Ajustes», y el ejemplo tenue de la superposición refleja lo elegido.
- [ ] La exportación con la superposición dibuja el mismo grado que la pantalla (el estado por fotograma lo calcula la misma función).
- [ ] La página «Tonalidad» de «Ajustes» muestra la tónica y el modo vigentes, elegir otra los fija y repinta el cuadro al instante; la entrada «Ajustes de la tonalidad…» del menú Visualización abre la ventana en esa página; los menús siguen con atajos únicos y la ayuda no se rompe.
- [ ] Con la ventana sin análisis la página no da errores (campos desactivados y una explicación).

### Blocked by
- Fase 1.

---

## 3. La app propone la tonalidad

### Parent
`docs/prd/0019-tonalidad-y-grados.md`

### What to build
La propuesta: a partir de los acordes con nombre y su duración, la tonalidad más probable y las que casi empatan, calculada al abrir y al cambiar los acordes (con caché), y que es la tonalidad vigente mientras la persona no haya fijado ninguna. La página «Tonalidad» enseña «La app propone: …», las que «también encajan» como botones de un clic y «Volver a la propuesta».

### Acceptance criteria
- [ ] Con acordes con nombre, la propuesta es la esperada para progresiones típicas: I–IV–V en mayor, i–VII–VI–V en menor, un vamp mixolidio (I–♭VII–IV) y uno dórico (i–IV), y la que tiene la tónica en el primer y el último acorde y en más tiempo gana a su relativa; la grafía de la tónica es la de su acorde en la canción.
- [ ] Hace falta al menos dos acordes distintos con nombre: con menos no hay propuesta (y la página lo dice); los tramos sin nombre, `N.C.` y los nombres ilegibles no cuentan; la duración pondera.
- [ ] Una canción con dos tonalidades casi empatadas (mismas notas, otra tónica) lista la segunda (y la tercera) en «también encajan»; con una ganadora clara no sale ninguna; como mucho tres.
- [ ] Sin tonalidad fijada, los grados del cuadro usan la propuesta y se actualizan al nombrar, renombrar o mover acordes (también con ⌘Z); con una fijada, no cambian aunque cambien los acordes.
- [ ] Elegir tónica o modo, o pulsar una de las alternativas, fija la tonalidad; «Volver a la propuesta» (solo activo con una fijada) la quita y vuelve a proponer; la propuesta no se guarda en el archivo.
- [ ] Calcularla no se nota: el estado por fotograma de la exportación no recalcula la propuesta en cada fotograma (la caché se comprueba).
- [ ] Sin análisis o sin acordes con nombre, la página lo explica y no da errores.

### Blocked by
- Fases 1 y 2.

---

## 4. La lista de acordes con su grado, diagnóstico y documentación

### Parent
`docs/prd/0019-tonalidad-y-grados.md`

### What to build
Lo que falta para poder comprobar y explicar la tonalidad: la lista de los acordes de la canción con su grado en la tonalidad vigente (en orden de aparición, sin repetir, con un guion donde no hay grado), el informe de diagnóstico con la tonalidad vigente y si es propuesta o fijada, y la documentación (README, registro de cambios, estado del PRD y de las fases, y las líneas de «fuera de alcance» de los PRD 0002, 0010 y 0011 que remitían a esto).

### Acceptance criteria
- [ ] La página «Tonalidad» lista los acordes distintos de la canción con su grado, y la lista se actualiza al elegir otra tonalidad y al cambiar los acordes; un acorde sin grado muestra un guion.
- [ ] El diagnóstico incluye la tonalidad vigente («G mayor») y su origen («propuesta» o «fijada»), y «ninguna» si no hay.
- [ ] README: una sección «Tonalidad y grados» (qué es, dónde se elige, el ajuste del cuadro, cómo se corrige); `changes.log`: «Sin publicar → Añadido»; PRD y fases pasan a «implementado en la rama».
- [ ] Los PRD 0002, 0010 y 0011 apuntan a este en sus líneas de «fuera de alcance» sobre grados, tonalidad y transposición.
- [ ] La suite completa y las pruebas de mutación sobre el dominio nuevo pasan; lo que sobreviva se explica.

### Blocked by
- Fases 1–3.
