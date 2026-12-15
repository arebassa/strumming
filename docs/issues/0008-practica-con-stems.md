# Fases (tracer bullets) del PRD 0008 — Práctica con stems

Estado a 2026-12-15: las 9 fases están implementadas en la rama `practica` y verificadas sin pantalla y con el vídeo real; lo marcado como «sin validar» necesita que una persona lo pruebe tocando. Archivo local, igual que las fases de los PRD anteriores (`README.md`).
Padre: `docs/prd/0008-practica-con-stems.md`. Decisión: `docs/adr/0004-practica-con-stems-y-audio-propio.md`.
Vocabulario: `CONTEXT.md` (Stem, Práctica, Escalón, Cuadrícula, Superposición).

| # | Fase | Tipo | Bloqueada por | Historias | Estado |
|---|------|------|---------------|-----------|--------|
| 1 | Separar la canción en stems (instalación bajo demanda y caché) | AFK | — | 2–4, 29–32 | Hecha y probada (caché, presencia, fallo, instalación bajo demanda; separación real de «Quan Somrius»: 84 s en 9 s) |
| 2 | Motor de audio: un stem ralentizado en vivo | HITL | — | 8–12, 14, 15, 38 | Hecha y probada con Rubber Band real (tono, velocidad en vivo, bucle, clic). **Calidad a oído sin validar** |
| 3 | Modo Práctica en la ventana (vídeo mudo siguiendo al audio) | HITL | 1, 2 | 1, 13, 14, 28, 31 | Hecha y probada (ventana con motor falso y e2e con el vídeo real: vídeo y audio a ≤ 30 ms). **Sensación al tocar sin validar** |
| 4 | Mezclador: interruptor y volumen por stem | AFK | 3 | 5–7 | Hecha y probada |
| 5 | Clic del metrónomo en el mezclador y cuenta atrás | AFK | 4 | 16–18 | Hecha y probada |
| 6 | Interruptor «Ver vídeo» (solo la superposición) | HITL | 3 | 25–27 | Hecha y probada. **Legibilidad sin validar** |
| 7 | Subida progresiva con escalera | HITL | 3 | 19–24 | Hecha y probada (e2e: 60→70→80 %). **Si ayuda al practicar, sin validar** |
| 8 | Exportar con los stems elegidos (velocidad fija) | AFK | 1, 4 | 33, 34, 36 | Hecha y probada con ffmpeg real |
| 9 | Exportar la subida completa | AFK | 7, 8 | 35, 37 | Hecha y probada con ffmpeg real (duración y alineación) |

---

## 1. Separar la canción en stems

### Parent
`docs/prd/0008-practica-con-stems.md`

### What to build
De extremo a extremo, separar el audio de una canción en stems y guardarlos junto a ella. Si PyTorch y el modelo no están instalados, la app pregunta antes de descargarlos (~700 MB) a la carpeta propia de la app, con progreso y cancelación; si la persona no acepta, todo lo demás funciona igual. La separación se hace en un intérprete aparte, muestra progreso, y marca como presentes solo los stems que suenan de verdad (por energía). La caché se invalida si cambia el vídeo o el modelo. Si falla, se explica y se puede seguir con la mezcla completa.

### Acceptance criteria
- [ ] Sin las dependencias, se pregunta antes de instalar y, si se rechaza, no cambia nada.
- [ ] La instalación y la separación muestran progreso y se pueden cancelar.
- [ ] Los stems quedan en caché junto a la canción y la siguiente vez no se vuelve a separar.
- [ ] Los stems casi silenciosos (p. ej. por debajo de -60 dB) se marcan como ausentes.
- [ ] Cambiar el vídeo o el modelo invalida la caché.
- [ ] Un fallo da un mensaje comprensible y deja usar la mezcla completa.
- [ ] Pruebas con separador falso (caché, presencia de stems, fallo) y una prueba real marcada aparte que solo corre si hay PyTorch.

### Blocked by
None - can start immediately

---

## 2. Motor de audio: un stem ralentizado en vivo

### Parent
`docs/prd/0008-practica-con-stems.md`

### What to build
Un motor de audio propio que reproduce un archivo de audio ralentizado en vivo con rubberband (motor fino), con velocidad cambiable mientras suena, pausa, salto, bucle y posición, y que expone su latencia. Sin interfaz todavía: se prueba desde una ventana mínima o por código con un archivo real.

### Acceptance criteria
- [ ] Reproduce a cualquier velocidad entre 25 y 150 % sin cambiar el tono y sin cortes, incluso cambiando la velocidad mientras suena.
- [ ] El cálculo por bloque queda muy por debajo del plazo (peor caso < 50 % del plazo de 11,6 ms con 512 muestras).
- [ ] Posición, pausa, salto y bucle funcionan sin ruidos ni saltos audibles.
- [ ] Expone la latencia (~46 ms con el motor fino) y la posición compensada.
- [ ] Pruebas con una salida de audio falsa: posición tras cambios de velocidad, bucle, pausa y latencia.
- [ ] Pendiente de validar a oído: calidad frente a `ref_fine`.

### Blocked by
None - can start immediately

---

## 3. Modo Práctica en la ventana

### Parent
`docs/prd/0008-practica-con-stems.md`

### What to build
Un modo **Práctica** más en la barra de modos. Al entrar, se reproduce con el motor de audio propio (stems elegidos, de la fase 1) y el vídeo, mudo, sigue al audio con la latencia compensada. Pausa, saltos por la línea de tiempo y cambios de bucle mueven el audio al instante y el vídeo lo sigue. La línea de tiempo, los acordes y el bucle siguen disponibles. Los demás modos funcionan igual que hoy, con o sin las dependencias.

### Acceptance criteria
- [ ] Entrar en Práctica separa (si hace falta) y empieza con la guitarra sola.
- [ ] El audio manda: el vídeo se corrige hacia el audio, nunca al revés.
- [ ] Imagen y sonido quedan a ≤ 20 ms (como la medida de `tests/test_slowdown_alignment.py`).
- [ ] Pausa, salto, bucle y velocidad mueven audio y vídeo de forma coherente.
- [ ] Salir de la Práctica devuelve el reproductor actual en la misma posición.
- [ ] Prueba sin pantalla con motor falso: entrar, saltar, bucle, salir.
- [ ] Pendiente de validar a mano: la sensación al tocar encima.

### Blocked by
- 1. Separar la canción en stems
- 2. Motor de audio

---

## 4. Mezclador: interruptor y volumen por stem

### Parent
`docs/prd/0008-practica-con-stems.md`

### What to build
En la Práctica, una fila por stem presente con interruptor, nombre, deslizador de volumen y porcentaje. El doble clic en una fila deja ese stem en solitario (y otro doble clic lo restaura). Los cambios se oyen al instante y se recuerdan por canción.

### Acceptance criteria
- [ ] Solo aparecen los stems presentes.
- [ ] Apagar un stem lo silencia; el deslizador se desactiva.
- [ ] El volumen cambia el nivel del stem sin cortes.
- [ ] Doble clic = solo ese stem; otro doble clic restaura el estado anterior.
- [ ] La elección y los volúmenes se guardan y recuperan por canción.
- [ ] Pruebas de la mezcla (volumen, interruptor, solo) en el dominio y de las filas sin pantalla.

### Blocked by
- 3. Modo Práctica en la ventana

---

## 5. Clic del metrónomo en el mezclador y cuenta atrás

### Parent
`docs/prd/0008-practica-con-stems.md`

### What to build
Una fila más en el mezclador para el clic del metrónomo (interruptor y volumen), sincronizada con la cuadrícula y la velocidad actual. Una opción de cuenta atrás de un compás con ese clic antes de empezar el bucle.

### Acceptance criteria
- [ ] El clic suena sobre la cuadrícula a la velocidad actual y sigue los cambios de velocidad.
- [ ] Tiene su interruptor y su volumen, como un stem.
- [ ] La cuenta atrás de un compás suena antes del bucle y se puede activar o desactivar.
- [ ] Pruebas de los instantes del clic a varias velocidades y de la cuenta atrás.

### Blocked by
- 4. Mezclador

---

## 6. Interruptor «Ver vídeo»

### Parent
`docs/prd/0008-practica-con-stems.md`

### What to build
Un interruptor en la Práctica para ver o no el vídeo. Apagado, no se decodifica ni se dibuja y el área muestra la superposición (metrónomo visual, acorde actual y siguiente, velocidad y escalón) sobre fondo oscuro. Se recuerda entre sesiones.

### Acceptance criteria
- [ ] Apagado, el vídeo no se decodifica ni se dibuja y el audio sigue igual.
- [ ] La superposición se ve sobre fondo oscuro, con los mismos ajustes que sobre el vídeo.
- [ ] Se recuerda entre sesiones.
- [ ] Prueba sin pantalla: con el interruptor apagado no se actualiza el vídeo y la superposición se dibuja.
- [ ] Pendiente de validar a ojo: legibilidad de los acordes.

### Blocked by
- 3. Modo Práctica en la ventana

---

## 7. Subida progresiva con escalera

### Parent
`docs/prd/0008-practica-con-stems.md`

### What to build
En la Práctica, un plan de escalones configurable (velocidad inicial, final, incremento y vueltas por escalón), con una escalera que muestra el escalón actual y el texto «escalón 2 de 5 · vuelta 3 de 4 · después 80 %». Una vuelta es una pasada por el bucle marcado o, sin bucle, por la canción entera. Botones para practicar, saltar escalón, reiniciar y parar en la velocidad actual. Cambia la velocidad del motor de audio sin cortes en cada escalón.

### Acceptance criteria
- [ ] El plan produce los escalones esperados y las vueltas de cada uno (con y sin bucle).
- [ ] Al acabar las vueltas de un escalón, pasa al siguiente sin cortes de audio.
- [ ] Se puede saltar un escalón, reiniciar y parar en el escalón actual.
- [ ] La escalera y el texto se actualizan en cada vuelta.
- [ ] El plan se recuerda por canción.
- [ ] Pruebas de lógica pura del plan y prueba sin pantalla del avance por escalones con motor falso.
- [ ] Pendiente de validar a mano: que la progresión ayuda a practicar.

### Blocked by
- 3. Modo Práctica en la ventana

---

## 8. Exportar con los stems elegidos

### Parent
`docs/prd/0008-practica-con-stems.md`

### What to build
La exportación actual lleva, en lugar de la mezcla completa, la mezcla de stems elegida con sus volúmenes (y, si está activado, el clic), estirada por archivo con rubberband fino a la velocidad actual, unida al vídeo ralentizado con la superposición.

### Acceptance criteria
- [ ] El audio exportado contiene solo los stems elegidos, a los volúmenes elegidos.
- [ ] Sale a la velocidad elegida con el tono original.
- [ ] Imagen y sonido exportados quedan alineados (misma medida que la fase 3).
- [ ] Sin stems separados, se exporta como hoy.
- [ ] Pruebas con separador y estirador falsos y una medida real marcada aparte.

### Blocked by
- 1. Separar la canción en stems
- 4. Mezclador

---

## 9. Exportar la subida completa

### Parent
`docs/prd/0008-practica-con-stems.md`

### What to build
Exportar un único vídeo con la progresión ya hecha: cada escalón repetido sus vueltas (bucle o canción entera), a su velocidad, con los stems elegidos y la superposición mostrando el escalón actual.

### Acceptance criteria
- [ ] El vídeo contiene cada escalón repetido el número de vueltas configurado, a su velocidad.
- [ ] Las uniones entre escalones no tienen cortes ni chasquidos de audio.
- [ ] La superposición muestra el escalón (y la velocidad) en cada tramo.
- [ ] La duración total coincide con el plan.
- [ ] Pruebas con piezas falsas: duración total, orden y velocidad de cada tramo.

### Blocked by
- 7. Subida progresiva con escalera
- 8. Exportar con los stems elegidos


---

## Pendiente de validar por una persona
- Cómo suena la guitarra sola a 60–80 % (calidad del estirado y de la separación) y que no quedan restos de voz.
- Que el vídeo mudo y el sonido van juntos al tocar (medido ≤ 30 ms en pruebas, pero no a ojo), y que al cambiar de bucle o saltar no se nota el vídeo.
- Que la subida por escalones se siente bien y la escalera se entiende; que la cuenta atrás entra a tiempo.
- La instalación bajo demanda de PyTorch desde la propia app (se probó el adaptador con un entorno ya creado, no el diálogo de confirmación con la descarga).
- Legibilidad de la superposición con el vídeo apagado, y de la etiqueta «60 % · escalón 2/5» en el vídeo exportado.

## Notas de implementación
- Motor: `application/live_player.py` (lógica pura, probada con un estirador falso) + `adapters/rubberband_live.py` (ctypes sobre
  `librubberband`, motor fino) + `adapters/gui/audio_sink.py` (`QAudioSink` en modo «pull»).
- La separación se ejecuta con el intérprete del entorno propio (`STRUMMING_STEMS_PYTHON` lo sustituye, p. ej. para pruebas).
- Para exportar la subida, el audio de cada escalón se recorta a la duración exacta de su imagen y se une aparte, de forma continua,
  para que no se acumule desfase ni haya chasquidos entre escalones.
