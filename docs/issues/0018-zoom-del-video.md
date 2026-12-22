# Fases (tracer bullets) del PRD 0018 — Zoom del vídeo

Estado a 2026-12-19: implementadas y fusionadas en `main` (rama `zoom-del-video`), sin publicar en ninguna versión. Todo está probado sin pantalla (la vista con un fotograma de cuatro colores y eventos de ratón y teclado reales; la exportación con ffmpeg de verdad, también con un vídeo girado). Nada se ha visto en la app real.
Fase 7 (2026-12-20): mover la zona arrastrando con el ratón; implementada y probada en la rama `zoom-mover-arrastrando`, sin fusionar.
Padre: `docs/prd/0018-zoom-del-video.md`. Vocabulario: `CONTEXT.md` (Zoom del vídeo, Superposición, Recorte). Archivo local (`README.md`).
HITL = necesita que una persona lo juzgue; se deja implementado pero **sin validar a ojo** hasta que lo vea.

| # | Fase | Tipo | Bloqueada por | Historias | Estado |
|---|------|------|---------------|-----------|--------|
| 1 | Elegir una zona con Mayús + arrastrar y verla llenando el vídeo | HITL | — | 1, 2, 4–8, 23–27, 30–33, 43 | Hecha y probada. **Sin validar a ojo** |
| 2 | Acercar, alejar, ver todo y mover: teclas, menú y rueda | HITL | 1 | 9–15, 20, 21, 42 | Hecha y probada. **Sin validar a ojo** (el tacto de la rueda y del trackpad) |
| 3 | Los botones del zoom en la botonera del vídeo, y la lupa | HITL | 1, 2 | 3, 16–19, 28, 29 | Hecha y probada. **Sin validar a ojo** |
| 4 | El vídeo exportado lleva la zona ampliada | AFK | 1 | 34, 37, 39–41 | Hecha y probada |
| 5 | La casilla «Con el zoom del vídeo» al exportar | HITL | 1, 4 | 35, 36, 38 | Hecha y probada. **Sin validar a ojo** |
| 6 | Ayuda de atajos y documentación | AFK | 1–5 | 22 | Hecha |
| 7 | Mover la zona arrastrando el vídeo con el ratón (⌥ en «Marcar acordes») | HITL | 1, 2 | 44–53 | Hecha y probada (rama `zoom-mover-arrastrando`). **Sin validar a ojo** (el tacto del arrastre y el cursor) |

---

## 1. Elegir una zona con Mayús + arrastrar y verla llenando el vídeo

### Parent
`docs/prd/0018-zoom-del-video.md`

### What to build
El núcleo del zoom: la zona del vídeo (dominio puro) y la vista que la enseña. Con el vídeo abierto, Mayús + arrastrar con el botón izquierdo sobre el vídeo dibuja un rectángulo con la forma del vídeo, que sale del punto pulsado, sigue al ratón y no se sale del vídeo; al soltar, esa zona pasa a llenar el rectángulo donde se ve el vídeo y lo de fuera de la zona no se ve. Se puede elegir una zona dentro de otra (se compone con el zoom actual), el máximo es de 8 veces y una elección diminuta no hace nada. La superposición y el arrastre de sus recuadros funcionan sobre la zona ampliada; Mayús gana al recuadro; mientras se elige zona no se emite el clic del vídeo (en «Marcar acordes» el clic normal sigue marcando al pulsar). El zoom se mantiene al cambiar la velocidad del mismo vídeo y se quita al abrir un vídeo; no se guarda en ningún sitio.

### Acceptance criteria
- [ ] El dominio da la zona de un rectángulo dibujado dentro de lo que se ve, en cualquier relación de aspecto: con la forma del vídeo, dentro del vídeo, compuesta con el zoom previo, con el máximo de 8 veces y descartando lo diminuto; son pruebas puras, sin Qt.
- [ ] Con un fotograma de prueba de cuatro colores, elegir una de las cuatro zonas la deja llenando el rectángulo del vídeo (colores de la captura), y lo que queda fuera de ese rectángulo sigue negro; también tras redimensionar la ventana y tras cambiar el tamaño nativo del vídeo.
- [ ] Mayús + arrastrar con eventos de ratón reales, en las cuatro direcciones y saliéndose del vídeo, elige la zona esperada con la forma del vídeo; encima de un recuadro de la superposición también; sin Mayús, ese arrastre sigue moviendo el recuadro.
- [ ] El clic sin Mayús sigue emitiendo `clicked` al pulsar y el doble clic, `doubleClicked`; elegir una zona no emite `clicked`; un Mayús + clic o un arrastre diminuto no cambia el zoom.
- [ ] Un segundo arrastre dentro del vídeo ya ampliado elige una zona de la zona; el aumento nunca pasa de 8 veces.
- [ ] La superposición, la botonera y los recuadros fantasma se colocan sobre el rectángulo del vídeo igual que sin zoom (misma posición relativa), y arrastrar un recuadro con zoom guarda su posición como siempre.
- [ ] En la ventana, el zoom sobrevive a cambiar la velocidad del mismo vídeo y se quita al abrir otro (también el mismo desde «Nuevo»); no entra en el historial, ni en el JSON del análisis, ni en los proyectos.
- [ ] Con zoom la imagen se dibuja suavizada; sin zoom, como antes.
- [ ] Pruebas de dominio y de la vista y la ventana sin pantalla; la prueba de arquitectura sigue en verde. El aspecto del rectángulo se valida a ojo (captura sin pantalla hecha).

### Blocked by
None - can start immediately

---

## 2. Acercar, alejar, ver todo y mover: teclas, menú y rueda

### Parent
`docs/prd/0018-zoom-del-video.md`

### What to build
Las teclas `+` (y `=`), `−` y `0` en «Visualización» («Acercar el vídeo», «Alejar el vídeo», «Ver el vídeo entero»): un paso de ×1,5 alrededor del centro de lo que se ve, topes en el vídeo entero y en 8 veces, entradas desactivadas cuando no valen. Con zoom, la rueda del ratón y los dos dedos del trackpad mueven la zona (sin salir del vídeo); sin zoom no hacen nada. En un campo de texto las teclas se escriben. El zoom de la línea de tiempo (⌘+, ⌘−, ⌘0) no cambia.

### Acceptance criteria
- [ ] `+` y `=` acercan un paso, `−` aleja un paso y `0` vuelve al vídeo entero, con eventos de teclado reales y el foco fuera de un campo de texto; el centro de lo que se ve se mantiene; al alejar cerca de un borde la zona se corre para no salir del vídeo.
- [ ] Acercar se detiene en 8 veces y alejar en el vídeo entero; las entradas del menú «Acercar», «Alejar» y «Ver el vídeo entero» se desactivan en esos extremos (no según haya vídeo: sin vídeo solo cambian un estado que se quita al abrir otro).
- [ ] Con el cursor en la Letra, en un campo de una línea o en un campo numérico, `+`, `=`, `−` y `0` se escriben y no cambian el zoom.
- [ ] La rueda y el desplazamiento de dos dedos (con y sin `pixelDelta`) mueven la zona en el sentido en que se mueve el contenido, a un ritmo proporcional a lo que se ve, nunca más allá de los bordes del vídeo; sin zoom no hacen nada ni cambian la línea de tiempo.
- [ ] Ningún atajo se repite (prueba existente) y ⌘+, ⌘−, ⌘0 siguen haciendo el zoom de la línea de tiempo.
- [ ] Pruebas de la ventana sin pantalla (teclas, menú, foco en texto, rueda). El tacto de la rueda y del trackpad se valida a mano.

### Blocked by
- 1

---

## 3. Los botones del zoom en la botonera del vídeo, y la lupa

### Parent
`docs/prd/0018-zoom-del-video.md`

### What to build
En la botonera flotante del vídeo, tras una raya y después de los ajustes: lupa (dos estados) · − · + · «ver todo» (desactivado sin zoom), con iconos blancos de trazo como los demás y pistas con la tecla («Acercar el vídeo (+)»). La lupa activa la elección de zona sin Mayús: el siguiente arrastre elige la zona y se desactiva sola; volver a pulsarla o Esc la cancela; mientras espera, el cursor cambia y el clic del vídeo no marca nada. Los botones se muestran y ocultan con la botonera según su ajuste, y siguen el estado del zoom. En «Visualización», «Elegir la zona del zoom» hace lo mismo que la lupa.

### Acceptance criteria
- [ ] Los cuatro botones están tras la raya, a la derecha de los ajustes, con iconos que dibujan píxeles (también desactivados) y pistas con la tecla; la botonera sigue siendo tan baja como antes y se coloca igual.
- [ ] La lupa se ve pulsada mientras espera; el siguiente arrastre sin Mayús elige la zona y la lupa se apaga (un clic o un temblor no la gastan); Esc (esté donde esté el foco), la lupa otra vez, la entrada del menú otra vez, o abrir otro vídeo la cancelan sin cambiar el zoom; con la lupa activa el clic no emite `clicked`; sin vídeo en pantalla no se arma y la entrada del menú lo dice.
- [ ] `−`, `+` y «ver todo» hacen lo mismo que las teclas y sus entradas del menú, con los mismos estados (desactivados en los topes); la botonera y el menú nunca discrepan, también si el zoom cambia por teclado, rueda o arrastre.
- [ ] Con la botonera en «al pasar el ratón» o «nunca», los botones siguen la misma regla; el resto de sus botones no cambia.
- [ ] El cursor cambia mientras la lupa espera y vuelve al normal después.
- [ ] Pruebas de la botonera y de la ventana sin pantalla, y una captura sin pantalla de la botonera para valorar el aspecto a ojo.

### Blocked by
- 1
- 2

---

## 4. El vídeo exportado lleva la zona ampliada

### Parent
`docs/prd/0018-zoom-del-video.md`

### What to build
El caso de uso de exportar (un solo tramo y varias partes o la subida progresiva) acepta un zoom: recorta el vídeo a la zona (en píxeles pares, dentro del vídeo, como se ve el vídeo, ya girado) antes de acelerar o ralentizar y de escalar, y calcula el tamaño de salida con la regla de siempre («sin ampliar nunca») sobre el tamaño de la zona. La capa (metrónomo, acordes, velocidad, sección) se dibuja al tamaño de salida sobre la imagen entera, y por tanto sobre la zona. Sin zoom, todo igual que antes, bit a bit en la cadena de ffmpeg.

### Acceptance criteria
- [ ] Dominio: el recorte (pares, dentro del vídeo, vídeos de tamaño impar) y el tamaño de salida (el de la zona en píxeles reales; `alto máximo` solo reduce; nunca amplía; sin zoom, el de siempre).
- [ ] Con el vídeo sintético de cuatro colores, exportar con la zona de un cuarto produce un vídeo del tamaño de ese cuarto, con solo su color, y con la capa de prueba dibujada encima; a velocidad normal y ralentizada, con un tramo y con el audio intacto.
- [ ] Con `alto máximo` menor que la zona, el vídeo sale a ese alto y con la forma de la zona; con un `alto máximo` mayor, no se amplía.
- [ ] Exportar con varias partes (varias secciones o subida progresiva) lleva la misma zona en todas.
- [ ] Un vídeo girado (con metadato de rotación) recorta la zona tal como se ve, no tal como está guardado.
- [ ] Sin zoom, la cadena de filtros de ffmpeg es idéntica a la de antes y las pruebas de exportar existentes siguen en verde.
- [ ] Las exportaciones de las otras funciones («Guardar un segmento», vídeo recortado) no cambian.

### Blocked by
- 1

---

## 5. La casilla «Con el zoom del vídeo» al exportar

### Parent
`docs/prd/0018-zoom-del-video.md`

### What to build
El diálogo de exportar recibe el zoom actual. Si lo hay, enseña la opción «Con el zoom del vídeo» (un interruptor de sí/no como los demás del diálogo, marcado por defecto); sin zoom no existe. Marcada, el vídeo exportado lleva la zona y las opciones de tamaño hablan de la zona («Original (W×H)» = zona en píxeles reales, solo alturas menores); desmarcada, se exporta el vídeo entero con sus tamaños de siempre. El controlador pasa el zoom (o nada) a la exportación de un tramo y a la de varias partes. La altura que el diálogo recuerda es la que la persona eligió, no la que quedó por forzarla una zona pequeña.

### Acceptance criteria
- [ ] Sin zoom, el diálogo no tiene casilla ni cambia nada (pruebas existentes en verde); con zoom, la casilla está visible y marcada.
- [ ] Marcar y desmarcar la casilla actualiza las opciones de tamaño («Original (W×H)» con el tamaño de la zona o del vídeo; 1080p y 720p solo si son menores) sin perder lo elegido; la altura guardada en los ajustes no cambia por marcarla o desmarcarla, solo por elegir otra.
- [ ] Desde la ventana, con zoom, exportar con la casilla marcada produce el vídeo de la zona (tamaño y píxeles) y con la superposición; con la casilla desmarcada, el vídeo entero; una exportación de varias secciones lleva la zona en todas.
- [ ] Cancelar el diálogo o la exportación no cambia el zoom; terminar la exportación tampoco.
- [ ] Pruebas del diálogo y de punta a punta sin pantalla; el aspecto de la casilla se valida a ojo.

### Blocked by
- 1
- 4

---

## 6. Ayuda de atajos y documentación

### Parent
`docs/prd/0018-zoom-del-video.md`

### What to build
La ayuda de atajos (⌘/) gana dos filas en «Ratón y línea de tiempo»: elegir la zona (⇧ + arrastrar sobre el vídeo, o la lupa) y mover el zoom (rueda o dos dedos); las teclas nuevas salen solas por estar en el menú. README (uso y atajos), registro de cambios («Sin publicar» → «Añadido»), estado de este PRD y de estas fases.

### Acceptance criteria
- [ ] La ayuda lista las dos filas nuevas (también al buscar «zoom», «lupa» o «ratón») y las teclas `+`, `−`, `0`.
- [ ] El README explica el zoom del vídeo, su relación con la exportación y que no se guarda; `changes.log` lo recoge en «Sin publicar»; `CONTEXT.md` conserva el término.
- [ ] El estado de las fases y del PRD dice lo que está hecho, lo probado y lo que **no se ha visto en la app real**.

### Blocked by
- 1
- 2
- 3
- 4
- 5

---

## 7. Mover la zona arrastrando el vídeo con el ratón

### Parent
`docs/prd/0018-zoom-del-video.md` (ampliación del 2026-12-20)

### What to build
Con zoom, arrastrar con el botón izquierdo sobre el vídeo mueve la zona (la imagen sigue al ratón, sin salir del vídeo, medido desde donde se pulsó). En «Marcar acordes», donde pulsar marca un acorde al instante, un arrastre a secas no mueve nada y hace falta mantener ⌥; ⌥ + arrastrar mueve la zona en cualquier modo y gana al recuadro de la superposición. Un clic sin mover sigue siendo un clic. Cursor de mano abierta/cerrada. La ayuda de atajos, el README, el registro de cambios y el PRD lo recogen.

### Acceptance criteria
- [x] Con eventos de ratón reales, arrastrar mueve la zona lo contrario que el ratón (cantidad y colores de la captura), sin salir del vídeo y medido desde el punto pulsado (pasarse del borde y volver no deja error); sin zoom no hace nada.
- [x] Un clic con temblor de pocos píxeles sigue siendo un clic (`clicked` al pulsar, doble clic de Rasgueos); ⌥ + clic y ⌥ + doble clic con zoom no emiten ni marcan ni fijan nada; sin zoom ⌥ no cambia nada.
- [x] En «Marcar acordes» pulsar marca al pulsar y un arrastre a secas no mueve la zona; ⌥ + arrastrar la mueve sin marcar; en los demás modos arrastrar a secas la mueve sin marcar; la ventana enciende y apaga el interruptor de la vista con el modo.
- [x] Arrastrar un recuadro de la superposición sigue moviendo el recuadro; ⌥ encima de uno mueve la zona; Mayús + arrastrar y la lupa siguen eligiendo zona.
- [x] El cursor es una mano abierta sobre el vídeo ampliado (cerrada al arrastrar; en «Marcar acordes», solo con ⌥), cruz con la lupa y flecha sin zoom.
- [x] Si se pierde el soltar o cambia el aumento a mitad de arrastre, la zona no se queda pegada al ratón.
- [x] La ayuda de atajos dice cómo se mueve la zona (también al buscar «zoom»); README, `changes.log` y el PRD al día.
- [ ] Se valida a mano, con el ratón real: el tacto del arrastre, el cursor y que ⌥ + arrastrar en «Marcar acordes» sea cómodo.

### Blocked by
- 1
- 2
