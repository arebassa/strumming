# Fases (tracer bullets) del PRD 0017 — Bucles como secciones

Estado a 2026-12-18: implementadas en la rama `bucles-como-secciones`, sin fusionar. El dominio, el controlador, la franja y los botones están probados sin pantalla (y vistos en capturas sin pantalla). Nada se ha visto en la app real.
Padre: `docs/prd/0017-bucles-como-secciones.md`. Vocabulario: `CONTEXT.md` (Sección, Repetición, Cuadrícula, Práctica). Archivo local (`README.md`).
HITL = necesita que una persona lo juzgue; se deja implementado pero **sin validar a ojo** hasta que lo vea.

| # | Fase | Tipo | Bloqueada por | Historias | Estado |
|---|------|------|---------------|-----------|--------|
| 1 | Marcar un bucle con dos clics: botón «Marcar bucle» y tecla B | HITL | — | 1–6, 8–11, 14–16, 20, 29 | Hecha y probada. **Sin validar a ojo** |
| 2 | La franja de los bucles, como la de Recortar | HITL | — | 21–26, 28, 32 | Hecha y probada. **Sin validar a ojo** |
| 3 | Papelera, clic derecho y coherencia del bucle | AFK | 1, 2 | 7, 12, 13, 17–19, 27, 30, 31, 33 | Hecha y probada |

---

## 1. Marcar un bucle con dos clics: botón «Marcar bucle» y tecla B

### Parent
`docs/prd/0017-bucles-como-secciones.md`

### What to build
En la Práctica, un botón «Marcar bucle» en la fila del zoom, bajo la línea de tiempo (donde Recortar pone sus herramientas, y solo visible en la Práctica con la línea de tiempo visible), y la entrada «Marcar el inicio o el final del bucle» en Reproducción con la tecla B (activa solo en la Práctica; sale en la ayuda de atajos). El primer clic marca el inicio en el compás más cercano al cursor, suelta el bucle que se repetía y quita la elección; el icono pasa a ser el del final, en ámbar, y el tooltip lo dice. El segundo clic marca el final y crea al instante la sección «Bucle N» (el primer número libre), con los compases que quedan entre las dos marcas en cualquier orden (mínimo un compás; dos marcas en el mismo compás dan ese compás); queda elegida y se repite desde su inicio (en la Práctica, la subida de velocidad vuelve a su primer escalón), se guarda en el archivo del análisis como cualquier sección, se deshace con ⌘Z y sale en la lista «Secciones». Si el bucle se cruza con una sección existente no se crea y la barra de estado dice con cuál. Sin cuadrícula (o sin análisis) el mismo botón hace un **bucle libre**: el inicio queda donde se marcó, el segundo clic lo crea entre las dos marcas (en cualquier orden; a menos de 0,15 s no se crea), se repite y no se guarda; el tooltip lo dice. Sin vídeo el botón queda apagado («Abre un vídeo primero.»).

### Acceptance criteria
- [ ] Dos marcas crean «Bucle 1» (compases redondeados al compás más cercano), elegida, repitiéndose desde su inicio, guardada en el JSON y deshacible; el segundo bucle es «Bucle 2» y, si se borra uno, su número vuelve a usarse.
- [ ] Marcas en orden inverso salen ordenadas; dos marcas en el mismo compás dan ese compás.
- [ ] El primer clic suelta el bucle que se repetía y quita la elección sin borrar la sección; un bucle que se cruza con otra sección no se crea, se descarta el inicio y el estado nombra la sección con la que choca.
- [ ] Sin cuadrícula, y también en un vídeo sin análisis, dos marcas hacen un bucle libre en segundos exactos (en cualquier orden), que se repite desde su inicio y no se guarda; el inicio marcado se ve donde se marcó, también tras ponerse al día la franja; marcas a menos de 0,15 s no crean nada.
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
La franja de las secciones de la línea de tiempo toma el aspecto de la de Recortar: bloques redondeados con el nombre dentro, el elegido con borde amarillo y el que suena con su borde de color. En la Práctica está siempre, aunque no haya bucles (vacía, con una pista tenue que dice para qué sirve); en los demás modos solo con secciones. Mientras hay un inicio marcado se ve un bloque punteado ámbar «Marcando…» que crece hasta el cursor y una banda ámbar sobre la línea de tiempo. Un clic en un bloque lo elige (en la Práctica, además, lo repite desde su inicio; en los demás modos va a su inicio); un clic en un hueco quita la elección y lleva el cursor allí; el doble clic repite el bloque y nunca añade un rasgueo; el tooltip del bloque dice su nombre y los gestos. Mayús+arrastrar sigue haciendo el bucle libre.

### Acceptance criteria
- [ ] Con secciones la franja se ve en cualquier modo y en la Práctica también vacía, con la pista; sin secciones y fuera de la Práctica no ocupa sitio; es tan alta como la del recorte y queda justo debajo de ella si las dos están.
- [ ] Un clic en un bloque lo elige (borde amarillo) sin mover el cursor por sí mismo; un clic en un hueco emite «buscar» y quita la elección; en la Práctica, elegir un bloque lo repite.
- [ ] El doble clic en la franja repite el bloque y no añade ningún rasgueo; fuera de la franja el doble clic sigue añadiendo rasgueos.
- [ ] Mayús+arrastrar sobre la franja o fuera de ella sigue creando el bucle libre.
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
Junto al botón «Marcar bucle», la papelera de Recortar: borra la sección elegida (⌘Z la recupera) o, si hay un inicio marcado a medias, lo descarta («Inicio del bucle descartado.»); apagada si no hay nada elegido ni marcado, y su tooltip dice qué borraría. El clic derecho sobre un bloque de la franja elige el bloque sin mover la reproducción y ofrece «Renombrar…», «Ajustar compases…» y «Borrar» (los mismos que la lista «Secciones»). Borrar la sección que se repite detiene el bucle; ajustar sus compases mueve el bucle con ella; ajustar o borrar otra no lo toca. El inicio marcado a medias se descarta al quitar el bucle (L), al hacer otro con Mayús+arrastrar, al elegir otra sección o un bloque (también con `[` y `]`), al salir de la Práctica y al abrir otro vídeo. «Guardar el bucle como sección…» y el bucle libre siguen como estaban.

### Acceptance criteria
- [ ] La papelera borra la elegida, detiene su bucle y se deshace con ⌘Z; tras deshacer no queda nada elegido y la papelera no hace nada; con un inicio marcado solo lo descarta y no borra ninguna sección.
- [ ] La papelera se activa al elegir un bloque (con «Borrar «X»…» en el tooltip) y se apaga al quitar la elección.
- [ ] El clic derecho elige el bloque sin moverse del sitio y ofrece las tres acciones, que funcionan (renombrar, ajustar compases, borrar); un índice que no existe no abre menú.
- [ ] Ajustar la sección que se repite mueve el bucle a los compases nuevos; ajustar otra no lo toca; borrar una sección que no se repite deja el bucle como estaba.
- [ ] Las formas de cambiar el bucle (L, Mayús+arrastrar, elegir una sección o un bloque, salir de la Práctica y abrir otro vídeo) descartan el inicio marcado, y el clic siguiente empieza otro en lugar de terminar el descartado.
- [ ] «Guardar el bucle como sección…» y Mayús+arrastrar siguen funcionando como antes (las pruebas de secciones y de repetición siguen en verde).
- [ ] Con un bucle libre (Mayús+arrastrar, o marcado sin cuadrícula) la papelera se activa («Quitar el bucle (L)»), lo quita sin borrar ninguna sección y se apaga; un clic en la franja vacía de la Práctica también lo quita.
- [ ] Mayús+arrastrar deja sin elegir la sección que hubiera; quitar el bucle (L, el botón de repetición) deja sin elegir la sección que se repetía, y una sección solo elegida (sin repetirse) sigue elegida.
- [ ] Fuera de la Práctica un clic en un hueco de la franja solo quita la elección y el bucle sigue.
- [ ] Pruebas de ventana sin pantalla.

### Blocked by
- 1
- 2
