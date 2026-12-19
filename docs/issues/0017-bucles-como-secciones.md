# Fases (tracer bullets) del PRD 0017 — Bucles como secciones

Estado a 2026-12-18: implementadas en la rama `bucles-como-secciones`, sin fusionar. El dominio, el controlador, la franja y los botones están probados sin pantalla (y vistos en capturas sin pantalla). Nada se ha visto en la app real.
Padre: `docs/prd/0017-bucles-como-secciones.md`. Vocabulario: `CONTEXT.md` (Sección, Repetición, Cuadrícula, Práctica). Archivo local (`README.md`).
HITL = necesita que una persona lo juzgue; se deja implementado pero **sin validar a ojo** hasta que lo vea.

| # | Fase | Tipo | Bloqueada por | Historias | Estado |
|---|------|------|---------------|-----------|--------|
| 1 | Marcar un bucle con dos clics: botón «Marcar bucle» y tecla B | HITL | — | 1–6, 8–10, 14–16, 20, 29 | Hecha y probada. **Sin validar a ojo** |
| 2 | La franja de los bucles, como la de Recortar | HITL | — | 21–26, 28, 32 | Hecha y probada. **Sin validar a ojo** |
| 3 | Papelera, clic derecho y coherencia del bucle | AFK | 1, 2 | 7, 12, 13, 17–19, 27, 30, 31, 33 | Hecha y probada |
| 4 | Sin cuadrícula el bucle se guarda en segundos | HITL | 1, 2, 3 | 11, 34–40 | Hecha y probada. **Sin validar a ojo** |
| 5 | El modo de los bucles: Libre, Pulsos o Compases | HITL | 1, 2, 3, 4 | 41–53 | Hecha y probada. **Sin validar a ojo** |

Desde la fase 5, lo que las fases 1 a 4 dicen de redondear «al compás más cercano» (o de guardar en segundos solo sin cuadrícula) vale según el **modo de los bucles**: Compases redondea a compases y guarda compases; Libre y Pulsos guardan segundos (Libre, donde se marca; Pulsos, en el pulso más cercano); sin cuadrícula siempre se aplica Libre.

---

## 1. Marcar un bucle con dos clics: botón «Marcar bucle» y tecla B

### Parent
`docs/prd/0017-bucles-como-secciones.md`

### What to build
En la Práctica, un botón «Marcar bucle» en la fila del zoom, bajo la línea de tiempo (donde Recortar pone sus herramientas, y solo visible en la Práctica con la línea de tiempo visible), y la entrada «Marcar el inicio o el final del bucle» en Reproducción con la tecla B (activa solo en la Práctica; sale en la ayuda de atajos). El primer clic marca el inicio en el compás más cercano al cursor, suelta el bucle que se repetía y quita la elección; el icono pasa a ser el del final, en ámbar, y el tooltip lo dice. El segundo clic marca el final y crea al instante la sección «Bucle N» (el primer número libre), con los compases que quedan entre las dos marcas en cualquier orden (mínimo un compás; dos marcas en el mismo compás dan ese compás); queda elegida y se repite desde su inicio (en la Práctica, la subida de velocidad vuelve a su primer escalón), se guarda en el archivo del análisis como cualquier sección, se deshace con ⌘Z y sale en la lista «Secciones». Si el bucle se cruza con una sección existente no se crea y la barra de estado dice con cuál. Sin cuadrícula (o sin análisis) el mismo botón hace el bucle entre las dos marcas, sin redondear (fase 4). Sin vídeo el botón queda apagado («Abre un vídeo primero.»).

### Acceptance criteria
- [ ] Dos marcas crean «Bucle 1» (compases redondeados al compás más cercano), elegida, repitiéndose desde su inicio, guardada en el JSON y deshacible; el segundo bucle es «Bucle 2» y, si se borra uno, su número vuelve a usarse.
- [ ] Marcas en orden inverso salen ordenadas; dos marcas en el mismo compás dan ese compás.
- [ ] El primer clic suelta el bucle que se repetía y quita la elección sin borrar la sección; un bucle que se cruza con otra sección no se crea, se descarta el inicio y el estado nombra la sección con la que choca.
- [ ] Sin cuadrícula, y también en un vídeo sin análisis, dos marcas hacen el bucle en segundos exactos, como se detalla en la fase 4.
- [ ] Sin vídeo no se puede marcar (botón apagado y la tecla B lo dice en la barra de estado: «Abre un vídeo primero.»).
- [ ] El botón y la entrada de menú solo valen en la Práctica; el botón cambia de icono y de tooltip tras el primer clic; en la Práctica, crear un bucle reinicia la subida de velocidad.
- [ ] La tecla B y la entrada salen en la ayuda de atajos; los iconos nuevos se dibujan en todos los estados.
- [ ] Pruebas de dominio, de controlador y de ventana sin pantalla; la prueba de arquitectura sigue en verde. El aspecto de los iconos se valida a ojo.

### Blocked by
None - can start immediately

---

## 2. La franja de los bucles, como la de Recortar

### Parent
`docs/prd/0017-bucles-como-secciones.md`

### What to build
La franja de las secciones de la línea de tiempo toma el aspecto de la de Recortar: bloques redondeados con el nombre dentro, el elegido con borde amarillo y el que suena con su borde de color. En la Práctica está siempre, aunque no haya bucles (vacía, con una pista tenue que dice para qué sirve); en los demás modos solo con secciones. Mientras hay un inicio marcado se ve un bloque punteado ámbar «Marcando…» que crece hasta el cursor y una banda ámbar sobre la línea de tiempo. Un clic en un bloque lo elige (en la Práctica, además, lo repite desde su inicio; en los demás modos va a su inicio); un clic en un hueco quita la elección y lleva el cursor allí; el doble clic repite el bloque y nunca añade un rasgueo; el tooltip del bloque dice su nombre y los gestos. Mayús+arrastrar sigue haciendo el bucle temporal.

### Acceptance criteria
- [ ] Con secciones la franja se ve en cualquier modo y en la Práctica también vacía, con la pista; sin secciones y fuera de la Práctica no ocupa sitio; es tan alta como la del recorte y queda justo debajo de ella si las dos están.
- [ ] Un clic en un bloque lo elige (borde amarillo) sin mover el cursor por sí mismo; un clic en un hueco emite «buscar» y quita la elección; en la Práctica, elegir un bloque lo repite.
- [ ] El doble clic en la franja repite el bloque y no añade ningún rasgueo; fuera de la franja el doble clic sigue añadiendo rasgueos.
- [ ] Mayús+arrastrar sobre la franja o fuera de ella sigue creando el bucle temporal.
- [ ] El tooltip de un bloque lleva su nombre y los gestos; un hueco no dice nada.
- [ ] El inicio marcado se dibuja como bloque punteado «Marcando…» y como banda, también con el cursor antes del inicio, y el bloque elegido se dibuja sin errores.
- [ ] Pruebas con una línea de tiempo suelta, sin pantalla. El aspecto se valida a ojo.

### Blocked by
None - can start immediately

---

## 3. Papelera, clic derecho y coherencia del bucle

### Parent
`docs/prd/0017-bucles-como-secciones.md`

### What to build
Junto al botón «Marcar bucle», la papelera de Recortar: borra la sección elegida (⌘Z la recupera) o, si hay un inicio marcado a medias, lo descarta («Inicio del bucle descartado.»); apagada si no hay nada elegido ni marcado, y su tooltip dice qué borraría. El clic derecho sobre un bloque de la franja elige el bloque sin mover la reproducción y ofrece «Renombrar…», «Ajustar compases…» y «Borrar» (los mismos que la lista «Secciones»). Borrar la sección que se repite detiene el bucle; ajustar sus compases mueve el bucle con ella; ajustar o borrar otra no lo toca. El inicio marcado a medias se descarta al quitar el bucle (L), al hacer otro con Mayús+arrastrar, al elegir otra sección o un bloque (también con `[` y `]`), al salir de la Práctica y al abrir otro vídeo. «Guardar el bucle como sección…» y el bucle temporal siguen como estaban.

### Acceptance criteria
- [ ] La papelera borra la elegida, detiene su bucle y se deshace con ⌘Z; tras deshacer no queda nada elegido y la papelera no hace nada; con un inicio marcado solo lo descarta y no borra ninguna sección.
- [ ] La papelera se activa al elegir un bloque (con «Borrar «X»…» en el tooltip) y se apaga al quitar la elección.
- [ ] El clic derecho elige el bloque sin moverse del sitio y ofrece las tres acciones, que funcionan (renombrar, ajustar compases, borrar); un índice que no existe no abre menú.
- [ ] Ajustar la sección que se repite mueve el bucle a los compases nuevos; ajustar otra no lo toca; borrar una sección que no se repite deja el bucle como estaba.
- [ ] Las formas de cambiar el bucle (L, Mayús+arrastrar, elegir una sección o un bloque, salir de la Práctica y abrir otro vídeo) descartan el inicio marcado, y el clic siguiente empieza otro en lugar de terminar el descartado.
- [ ] «Guardar el bucle como sección…» y Mayús+arrastrar siguen funcionando como antes (las pruebas de secciones y de repetición siguen en verde).
- [ ] Con un bucle temporal (Mayús+arrastrar) la papelera se activa («Quitar el bucle (L)»), lo quita sin borrar ninguna sección y se apaga; un clic en la franja vacía de la Práctica también lo quita.
- [ ] Mayús+arrastrar deja sin elegir la sección que hubiera; quitar el bucle (L, el botón de repetición) deja sin elegir la sección que se repetía, y una sección solo elegida (sin repetirse) sigue elegida.
- [ ] Fuera de la Práctica un clic en un hueco de la franja solo quita la elección y el bucle sigue.
- [ ] Pruebas de ventana sin pantalla.

### Blocked by
- 1
- 2

---

## 4. Sin cuadrícula el bucle se guarda en segundos

### Parent
`docs/prd/0017-bucles-como-secciones.md`

### What to build
Sin cuadrícula (un vídeo sin analizar, por ejemplo), «Marcar bucle» guarda el bucle igual que con compases, pero **en segundos**: entre los dos instantes marcados, sin redondear (el inicio queda donde se marcó: «Bucle: empieza en 0:02.2. Marca el final.»), con el nombre «Bucle N», elegido, repitiéndose, deshacible y como un bloque más de la franja (el aspecto de Recortar). La sección guarda su inicio y su final en el archivo (`start` y `end`, con `first` y `last` a 0 para que una
versión anterior de la app siga abriendo el archivo). Un vídeo sin analizar crea su archivo con el primer bucle (sin rasgueos ni cuadrícula inventados); abrirlo después no estima la cuadrícula, y analizarlo conserva los bucles. Las secciones en segundos se mezclan por instante con las de compases en la franja y en la lista (columna «Tramo»), no se cruzan con ninguna, no salen en la Letra (va por compases), sí en «Una sección» al exportar, y su menú no ofrece «Ajustar compases…». «Guardar el bucle como sección…» también vale sin cuadrícula.

### Acceptance criteria
- [ ] Dos marcas sin cuadrícula crean «Bucle 1» entre esos instantes (cualquier orden, sin redondear), elegida, repitiéndose desde su inicio, con su bloque en la franja, guardada en el JSON con `start` y `end` y deshacible; marcas a menos de 0,15 s, el vídeo sin cargar o un choque con otra sección no crean nada.
- [ ] En un vídeo sin analizar, marcar solo el inicio no crea archivo; el primer bucle crea el JSON junto al vídeo con solo ese bucle (sin rasgueos ni cuadrícula); se puede deshacer y rehacer; al abrir otro vídeo y volver, el bucle sigue ahí, no se le inventa una cuadrícula y la barra de estado vuelve a decir que falta analizarlo.
- [ ] Analizar después un vídeo con solo bucles conserva los bucles; con la cuadrícula nueva, un bucle de compases que choque con uno en segundos no se crea, y el resto se ordena por instante.
- [ ] Las dos clases comparten franja y lista con los mismos índices: elegir un bloque, «siguiente» y la sección en la que estoy valen para ambas; una sección de compases sin dónde ponerse (sin cuadrícula) no se dibuja pero no desajusta los índices.
- [ ] El menú de la franja de una en segundos ofrece «Renombrar…» y «Borrar»; «Ajustar compases…» desde la lista lo explica y no hace nada; renombrar, borrar y deshacer funcionan y se guardan.
- [ ] «Guardar el bucle como sección…» sin cuadrícula (también sin análisis) guarda el bucle de Mayús+arrastrar entre sus dos instantes, avisa de los cruces y no crea el archivo si se cancela el nombre.
- [ ] La Letra no ofrece las secciones en segundos; «Una sección» al exportar sí, con el nombre del archivo con segundos si el nombre se repite; un vídeo con solo bucles recorre todos los modos sin fallos.
- [ ] Pruebas de dominio, servicio de canciones, historial, controlador y ventana sin pantalla; la prueba de arquitectura sigue en verde. El aspecto del bloque se valida a ojo (captura sin pantalla hecha).

### Blocked by
- 1
- 2
- 3

---

## 5. El modo de los bucles: Libre, Pulsos o Compases

### Parent
`docs/prd/0017-bucles-como-secciones.md`

### What to build
Un selector de tres iconos (Libre, Pulsos, Compases), sin etiqueta y tras una raya vertical que lo junta con «Marcar bucle» y la papelera, en la fila del zoom, justo tras «Ajustar la vista al bucle» y siempre a la vista (Mayús+arrastrar vale en todos los modos de la app), y el submenú Reproducción ▸ «Modo de los bucles» con lo mismo. El modo decide dónde caen los extremos de un bucle **nuevo** y lo obedecen los tres gestos que lo crean: «Marcar bucle» (B), Mayús+arrastrar (que se ve pegado mientras se arrastra) y «Guardar el bucle como sección…».
**Libre** (el de entrada) deja las marcas donde están; **Pulsos** las pega al pulso más cercano (mínimo un pulso); **Compases** a la raya de compás más cercana (mínimo un compás). Libre y Pulsos guardan una sección en segundos; Compases, una de compases. La elección se recuerda para todos los vídeos y sesiones. Sin cuadrícula, Pulsos y Compases se ven apagados (con un tooltip que lo explica) y se aplica Libre; la elección vuelve con la cuadrícula.
Lo ya guardado no cambia al cambiar de modo; con un inicio marcado a medias, el inicio se queda y se vuelve a dibujar según el modo. El bucle de Mayús+arrastrar pasa a llamarse «bucle temporal» en todos los textos.

### Acceptance criteria
- [ ] Una ventana nueva arranca en Libre; lo que se elija se recuerda al abrir otra ventana, y un valor guardado que no sea un modo no rompe nada.
- [ ] El selector (tres iconos sin texto, con su tooltip, tras una raya vertical) está en la fila del zoom justo tras «Ajustar la vista al bucle» y se ve en todos los modos de la app (se oculta con la línea de tiempo); los botones y las entradas del submenú de Reproducción cambian el modo y se siguen.
- [ ] Sin cuadrícula (también con un vídeo sin analizar) Pulsos y Compases están apagados con su tooltip, se ve elegido Libre y es lo que se aplica; la elección guardada no se pierde y vuelve al haber cuadrícula.
- [ ] «Marcar bucle»: en Libre, las marcas en el instante exacto (sección en segundos, con su JSON); en Pulsos, en el pulso más cercano (segundos; dos marcas en el mismo pulso dan ese pulso; marcas en cualquier orden); en Compases, como siempre (compases). El inicio marcado y el tooltip lo dicen según el modo.
- [ ] Cambiar de modo con el inicio marcado lo vuelve a dibujar según el modo nuevo sin perderlo, y el final lo recoge el modo vigente.
- [ ] Mayús+arrastrar: el bucle se ve pegado a pulsos o compases mientras se arrastra y al soltar; un clic o un arrastre diminuto (menos de 0,15 s) no crea bucle en ningún modo.
- [ ] «Guardar el bucle como sección…» guarda según el modo vigente y su texto lo dice («en segundos», «pegado a los pulsos, en segundos», «compases 3–4», «sin compases: en segundos»).
- [ ] Cambiar de modo no toca ninguna sección guardada; las de los tres modos comparten franja y lista por instante y no se cruzan.
- [ ] Pruebas de dominio y de ventana sin pantalla (selector, menú, marcas, Mayús+arrastrar con el ratón simulado); las de secciones parten del modo Compases; la prueba de arquitectura sigue en verde. El aspecto del selector se valida a ojo (captura sin pantalla hecha).

### Blocked by
- 1
- 2
- 3
- 4
