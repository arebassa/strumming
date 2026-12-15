# Fases (tracer bullets) del PRD 0002 — Acordes y pasadas

Estado a 2026-12-14: las 8 fases están implementadas y verificadas sin pantalla (ver la tabla); lo marcado como «sin validar» necesita que una persona lo pruebe con ratón, teclado y un vídeo real. Archivo local, igual que las fases del PRD 0001 (`README.md`).
Padre: `docs/prd/0002-acordes-y-pasadas.md`. Decisión de almacenamiento: `docs/adr/0002-cambios-de-acorde-por-instante-del-video.md`.
Vocabulario: `CONTEXT.md` (Cambio de acorde, Tramo de acorde, Pasada, Cuadrícula).

| # | Fase | Tipo | Bloqueada por | Historias | Estado |
|---|------|------|---------------|-----------|--------|
| 1 | Barra de modos (Ver, Ralentizar, Rasgueos) | HITL | — | 37–41, 43–46 | Hecha y probada (`tests/test_modes_chords.py`). **Distribución de pantalla sin validar a ojo** |
| 2 | Marcar un cambio de acorde | AFK | 1 | 1–5, 7, 8, 12, 32–35 | Hecha y probada (clic, tecla `C`, botón, ajuste a la cuadrícula, guardado, ficheros antiguos, reanálisis) |
| 3 | Editar marcas | AFK | 2 | 6, 9–11 | Hecha y probada (arrastrar, borrar, deshacer encadenado, reajustar, clic en la fila) |
| 4 | Capa sobre el vídeo: destello y acorde actual | HITL | 2 | 13, 14, 16, 17 | Hecha y probada. **Legibilidad y destello sobre un vídeo real sin validar** |
| 5 | Nombrar acordes, básico | AFK | 2 | 18, 19, 22–24, 26–29, 42 | Hecha y probada (Enter avanza con bucle, `N.C.`, corregir, guardado) |
| 6 | Sugerencias y atajos al nombrar | AFK | 5 | 21, 25, 30, 31 | Hecha y probada (sugerencias, repetir hace N, siguiente sin nombre, tramos sin nombre en gris) |
| 7 | Siguiente acorde en la capa sobre el vídeo | HITL | 4, 5 | 15 | Hecha y probada (opción desactivada por defecto). **Utilidad real al tocar sin validar** |
| 8 | Consistencia con la velocidad | AFK | 2 | 36 | Hecha y probada. Medido: a 0,5× y 0,75× imagen y sonido del archivo lento caen a ≤5 ms del original (`tests/test_slowdown_alignment.py`) |

Las fases HITL se dejan implementadas pero sin validar a ojo (legibilidad y distribución de pantalla); anótese en «Pendiente de validar» al terminarlas.

---

## 1. Barra de modos (Ver, Ralentizar, Rasgueos)

### Parent
`docs/prd/0002-acordes-y-pasadas.md`

### What to build
Una barra con un botón por modo de trabajo, de los que solo uno está activo y siempre visible. En esta fase existen tres modos: **Ver** (vídeo grande, reproducción, volumen), **Ralentizar** (velocidad, modo Calidad/Rápido, bucles, lista de compases) y **Rasgueos** (lo que hay hoy: analizar, marcar mano, cuadrícula, ajustes en bloque, patrón). Cada modo muestra solo sus controles. Siempre visibles: la línea de tiempo con su barra de desplazamiento, el metrónomo visual y sus ajustes, y abrir vídeo. El programa arranca en Rasgueos y recuerda el último modo entre sesiones. Los gestos sobre el vídeo dependen del modo: el doble clic de «el compás 1 empieza aquí» solo funciona en Rasgueos; en Ver y Ralentizar no hace nada.

### Acceptance criteria
- [ ] Hay una barra con botones exclusivos Ver, Ralentizar y Rasgueos; el activo se distingue siempre.
- [ ] Cada modo muestra solo sus controles y esconde el resto; la línea de tiempo, el metrónomo visual y «Abrir vídeo» están en todos.
- [ ] El programa arranca en Rasgueos con la pantalla como hoy, y reabre en el último modo usado.
- [ ] El doble clic del vídeo fija el inicio de compás solo en Rasgueos.
- [ ] Prueba sin pantalla: cambiar de modo muestra/esconde los controles previstos, se recuerda al reabrir y el gesto depende del modo.

### Blocked by
None - can start immediately

---

## 2. Marcar un cambio de acorde

### Parent
`docs/prd/0002-acordes-y-pasadas.md`

### What to build
El modo **Marcar acordes** de extremo a extremo: un clic sobre el vídeo, la tecla `C` o un botón grande «Cambio de acorde» (solo en este modo) crea un **cambio de acorde** en el instante actual. La marca salta al instante de la posición de la cuadrícula más cercana (siguiendo la deriva del tempo), con un interruptor para desactivar el ajuste; sin cuadrícula queda en el instante exacto. Los cambios aparecen en una fila «Acordes» de la línea de tiempo con su compás y pulso, y se guardan en el `.strum.json` por instante del vídeo original (ADR 0002). Un fichero anterior, sin acordes, se abre sin problemas; reanalizar rasgueos y corregir la cuadrícula no mueven ni borran las marcas. La velocidad es accesible en este modo.

### Acceptance criteria
- [ ] En Marcar acordes, el clic sobre el vídeo y `C` crean una marca; en los demás modos, no.
- [ ] Con el ajuste activo, la marca cae en la posición de cuadrícula más cercana; con él desactivado, en el instante exacto.
- [ ] Las marcas se ven en la fila «Acordes» y se guardan y recargan sin pérdida.
- [ ] Un `.strum.json` antiguo sin acordes abre correctamente.
- [ ] Reanalizar y corregir la cuadrícula no tocan las marcas.
- [ ] La velocidad se puede cambiar sin salir del modo.
- [ ] Pruebas: lógica pura (marcas → tramos, ajuste a la cuadrícula con y sin ajuste), almacén (guardar/cargar, fichero antiguo, reanálisis) y prueba sin pantalla del flujo de marcar y guardar.

### Blocked by
- 1. Barra de modos

---

## 3. Editar marcas

### Parent
`docs/prd/0002-acordes-y-pasadas.md`

### What to build
Corregir los cambios de acorde sin rehacerlos: arrastrar una marca en la fila «Acordes» para moverla, borrarla (menú), deshacer la última con Cmd+Z, reajustar una marca movida a la cuadrícula con un botón, y hacer clic en la fila para añadir una marca en ese punto. Mover o borrar una marca redefine los tramos vecinos; el nombre pertenece a la marca que inicia el tramo.

### Acceptance criteria
- [ ] Arrastrar mueve la marca libremente y se guarda.
- [ ] Borrar y Cmd+Z funcionan, incluso encadenados varias veces.
- [ ] El botón de reajuste lleva la marca a la posición de la cuadrícula más cercana.
- [ ] Clic en la fila añade una marca (con el mismo ajuste que el resto).
- [ ] Prueba sin pantalla de mover, borrar, deshacer y reajustar.

### Blocked by
- 2. Marcar un cambio de acorde

---

## 4. Capa sobre el vídeo: destello y acorde actual

### Parent
`docs/prd/0002-acordes-y-pasadas.md`

### What to build
Ampliar la capa transparente del metrónomo visual: un destello en cada cambio de acorde y un cuadro con el acorde actual (`Acorde 3` si aún no tiene nombre; sin acorde antes de la primera marca). Interruptor propio para mostrarla u ocultarla y los mismos ajustes persistentes que el metrónomo visual (posición, tamaño, opacidad, colores); la botonera sobre el vídeo da acceso a ellos.

### Acceptance criteria
- [ ] Cada cambio produce un destello visible en la capa.
- [ ] El cuadro muestra el nombre del tramo actual o `Acorde N`, y respeta posición, tamaño, opacidad y colores configurados.
- [ ] Un interruptor lo muestra u oculta; los ajustes se recuerdan entre sesiones.
- [ ] Prueba sin pantalla: la capa dibuja el acorde actual en cada instante y deja de dibujarlo al ocultarla.
- [ ] Pendiente de validar a ojo: legibilidad sobre un vídeo real.

### Blocked by
- 2. Marcar un cambio de acorde

---

## 5. Nombrar acordes, básico

### Parent
`docs/prd/0002-acordes-y-pasadas.md`

### What to build
El modo **Nombrar acordes**: una lista de tramos (nombre, compás y pulso de inicio) y un cuadro de texto libre para el nombre del tramo seleccionado. Enter confirma y pasa al tramo siguiente, con salto del vídeo a su inicio y bucle automático sobre él. `N.C.` es un nombre más; lo anterior a la primera marca cuenta como sin acorde y el último tramo llega al final del vídeo. Se puede corregir el nombre de un tramo ya nombrado. La velocidad es accesible en este modo.

### Acceptance criteria
- [ ] La lista muestra todos los tramos con su compás y pulso de inicio, incluyendo el último hasta el final del vídeo.
- [ ] Escribir un nombre y pulsar Enter lo guarda y selecciona el tramo siguiente, con el vídeo saltando a su inicio (revisado: sin bucle automático; el bucle se crea con Mayús+arrastrar).
- [ ] `N.C.` se acepta como nombre; el principio del vídeo cuenta como sin acorde.
- [ ] Un nombre se puede corregir después.
- [ ] Los nombres se guardan y recargan sin pérdida.
- [ ] Pruebas sin pantalla del flujo nombrar → Enter → siguiente, y de lógica pura de tramos.

### Blocked by
- 2. Marcar un cambio de acorde

---

## 6. Sugerencias y atajos al nombrar

### Parent
`docs/prd/0002-acordes-y-pasadas.md`

### What to build
Acelerar el nombrado: el cuadro sugiere mientras se teclea, primero los acordes ya usados en esta canción (los más recientes antes) y luego una lista de acordes comunes, sin impedir texto libre (`Am7`, `Fmaj7`, `G/B`, `Csus2`). Un atajo repite el acorde de hace N tramos para las secuencias que se repiten, otro salta al siguiente tramo sin nombre, y los tramos sin nombre se ven distintos de los nombrados en la lista.

### Acceptance criteria
- [ ] Las sugerencias ponen primero los acordes ya usados en la canción y luego los comunes.
- [ ] El texto libre sigue siendo válido.
- [ ] El atajo de repetir hace N tramos copia el acorde correcto (N configurable o por atajo).
- [ ] El atajo de siguiente tramo sin nombre salta al tramo correcto, o avisa si no queda ninguno.
- [ ] Los tramos sin nombre se distinguen visualmente en la lista.
- [ ] Pruebas de lógica pura de sugerencias y de repetir hace N tramos.

### Blocked by
- 5. Nombrar acordes, básico

---

## 7. Siguiente acorde en la capa sobre el vídeo

### Parent
`docs/prd/0002-acordes-y-pasadas.md`

### What to build
Opción en los ajustes de la capa transparente: junto al acorde actual, mostrar el siguiente con los pulsos que faltan (`→ G en 2 pulsos`), para anticipar el cambio al tocar encima. Se calcula con la misma posición de cuadrícula que usa el metrónomo visual. Si no hay siguiente tramo, no se muestra.

### Acceptance criteria
- [ ] Un ajuste activa o desactiva el siguiente acorde; está desactivado por defecto y se recuerda.
- [ ] Muestra el nombre del siguiente tramo y los pulsos que faltan, con el mismo cálculo de compás y pulso que la lista.
- [ ] No aparece en el último tramo ni si el siguiente no tiene nombre (muestra `Acorde N`).
- [ ] Prueba sin pantalla de los pulsos restantes en varios instantes.
- [ ] Pendiente de validar a ojo: que sirve para anticipar el cambio.

### Blocked by
- 4. Capa sobre el vídeo: destello y acorde actual
- 5. Nombrar acordes, básico

---

## 8. Consistencia con la velocidad

### Parent
`docs/prd/0002-acordes-y-pasadas.md`

### What to build
Garantizar que marcar a cualquier velocidad es consistente. Una marca hecha a una velocidad distinta de 100 % en modo Calidad (archivo ralentizado) se guarda en el tiempo del vídeo **original** correcto, y lo mismo en modo Rápido. Además, medir si el sonido y la imagen del archivo ralentizado quedan alineados con el original al milisegundo (hoy solo se comprobó la duración): si hay desfase apreciable, corregirlo o documentarlo.

### Acceptance criteria
- [ ] Prueba: a velocidad distinta de 100 %, una marca en una posición del reproductor se guarda en el tiempo original esperado.
- [ ] Prueba: cambiar de modo y de velocidad no desplaza las marcas ya hechas.
- [ ] Se mide el desfase entre el archivo ralentizado y el original (por ejemplo con un clip de referencia) y el resultado se anota; si supera lo tolerable para marcar acordes, se corrige o se documenta.

### Blocked by
- 2. Marcar un cambio de acorde


---

## Pendiente de validar por una persona
- Que el clic rápido sobre el vídeo y la tecla `C` se sienten bien con un vídeo en reproducción real, a distintas velocidades.
- Que Enter en el cuadro de nombre avanza **una sola vez** con el desplegable de sugerencias abierto: el desplegable también emite «activated» y se protege con una guarda de 150 ms, comprobada sin pantalla pero no con el teclado real.
- Que el atajo `C` no interfiere al escribir un nombre (comprobado que se ignora si el cuadro de texto tiene el foco).
- Legibilidad del cuadro de acorde, del destello y del siguiente acorde sobre un vídeo real; y que no se solapa con el metrónomo visual en las posiciones elegidas.
- Que los atajos Cmd+1…5, Cmd+Z, Cmd+R y Cmd+U se reciben con la ventana activa en macOS (las pruebas sin pantalla llaman directamente a las acciones).

## Notas de implementación
- Los acordes se guardan en `Analysis.chords` y en el `.strum.json` (sección `chords`); un fichero anterior sin ella se abre con la lista vacía.
- Reanalizar (con o sin «conservar correcciones») nunca toca los acordes.
- Cmd+Z deshace marcas, movimientos, borrados y nombres (hasta 100 pasos, se vacía al abrir otro vídeo).
- Marcar sin análisis previo crea un análisis vacío del vídeo para poder guardar los acordes.

## Cambio posterior: inicio único de la canción (2026-12-14)
Surgió al usar el modo Nombrar con un vídeo real: el inicio del compás 1 y el primer cambio de acorde eran dos «inicios» distintos, y el vídeo mostraba `N.C.` con la canción ya sonando. Se sustituye por **una sola marca** (ver «Inicio de la canción» en `CONTEXT.md`):
- `Analysis.start` guarda el inicio fijado (None = automático; 0 s es válido). Los ficheros anteriores con la cuadrícula fijada lo heredan de su primer pulso.
- Fija a la vez el compás 1, el metrónomo y, en los modos Marcar/Nombrar (o si ya hay acordes), el primer acorde: reutiliza una marca a menos de 0,3 s después o crea una.
- Antes del inicio no se dibuja nada (ni `N.C.`); las marcas de acorde previas se atenúan y no son tramos. Reanalizar conserva el inicio.
- Atajos para vídeos sin pausa previa: «Al principio del vídeo (0 s)» y «En el primer rasgueo». Bandera «Inicio» arrastrable (discontinua si es automático).
- ◀ ▶ «Inicio compás» mueven también el inicio y su primer acorde. Un solo Cmd+Z deshace todo el cambio de inicio.
- Pendiente de validar a mano: arrastrar la bandera con el ratón real y la sensación del flujo con un vídeo real. Limitación: no se modelan compases incompletos ni anacrusas.
