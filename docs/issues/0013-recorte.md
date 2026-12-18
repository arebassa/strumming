# Fases (tracer bullets) del PRD 0013 — Recortar el vídeo

Estado a 2026-12-16: implementadas en la rama `recorte` y probadas sin pantalla; el modo «Recortar» no se ha visto en la app real. La fase 4 (2026-12-18) está en la rama `recorte-guardar-segmento`, también sin ver en la app real.
Padre: `docs/prd/0013-recorte.md`. Vocabulario: `CONTEXT.md` (Recorte). Archivo local (`README.md`).
HITL = necesita que una persona lo juzgue; se deja implementado pero **sin validar a ojo** hasta que lo vea.

| # | Fase | Tipo | Bloqueada por | Historias | Estado |
|---|------|------|---------------|-----------|--------|
| 1 | Modo «Recortar»: dividir, eliminar, restaurar y unir segmentos | HITL | — | 1–11, 25 (parcial) | Hecha y probada. **Sin validar a ojo** |
| 2 | Bloquear el resto de la app con recortes sin aplicar y avisar al salir | AFK | 1 | 12–15 | Hecha y probada |
| 3 | Crear el vídeo recortado | AFK | 1 | 16–25 | Hecha y probada |
| 4 | Guardar un segmento como vídeo aparte | HITL | 1, 3 | 29–36 | Hecha y probada. **El icono, sin ver en la app real** |

---

## 1. Modo «Recortar»: dividir, eliminar, restaurar y unir

### Parent
`docs/prd/0013-recorte.md`

### What to build
Un modo «Recortar» (antes de «Ralentizar», atajo Ctrl+8) sin panel lateral ni barra propia: en la fila del zoom, bajo la línea de tiempo, los iconos ✂, papelera y exportar junto al zoom y, en el pie, a la derecha, la duración que quedará;
sin textos explicativos. ✂ (y Ctrl+B) parte el vídeo en el cursor y los segmentos se ven en una franja de la línea de tiempo; un clic elige un segmento (borde
amarillo) o una división. La papelera (y Supr) marca el segmento como eliminado (gris y tachado) y, si ya lo está, lo restaura; Supr sobre una división la
quita (unir) si los dos segmentos están en el mismo estado. El clic derecho sobre la franja ofrece eliminar/restaurar y «Unir con el anterior/siguiente» o «Quitar
división». Dividir en una división existente o a menos de
0,5 s de otra o de un borde no hace nada y lo dice. Ctrl+Z / Ctrl+Mayús+Z deshacen y rehacen los cortes. En el pie se ve lo que quedará. Sin análisis, la
línea de tiempo usa la duración del vídeo.

### Acceptance criteria
- [ ] Dividir, eliminar, restaurar y unir funcionan con los iconos, el clic derecho y los atajos y se reflejan en la franja y en la duración que quedará.
- [ ] Solo hay tres iconos (dividir, eliminar/restaurar, exportar) en la fila del zoom (la fase 4 suma el de guardar un segmento); no hay párrafos de ayuda (solo tooltips).
- [ ] Dividir repetido o demasiado cerca no hace nada (con mensaje); unir con estados distintos está desactivado en el menú y explica por qué.
- [ ] Deshacer/rehacer los cortes funciona dentro del modo. Pruebas de dominio y de ventana sin pantalla; el aspecto se valida a ojo.

### Blocked by
None - can start immediately

---

## 2. Bloquear el resto de la app y avisar al salir

### Parent
`docs/prd/0013-recorte.md`

### What to build
Mientras haya segmentos eliminados sin aplicar, los demás modos y «Exportar vídeo…» están desactivados con una explicación (también en el pie, en ámbar, mientras dure el bloqueo). «Quitar todos los cortes» (menú Edición) vuelve al vídeo
entero. Abrir otro vídeo o salir de la app con segmentos eliminados pregunta antes («Hay recortes sin aplicar»).

### Acceptance criteria
- [ ] Con recortes pendientes no se puede cambiar de modo ni exportar el vídeo; al quitarlos todos o crear el vídeo se desbloquea.
- [ ] Salir o abrir otro vídeo con recortes pendientes pregunta, y «No» cancela la acción. Sin segmentos eliminados no se pregunta nada.

### Blocked by
- 1

---

## 3. Crear el vídeo recortado

### Parent
`docs/prd/0013-recorte.md`

### What to build
El icono de exportar (tras elegir el nombre y la carpeta en el panel «Guardar como…»; el aviso de que empieza sin análisis, si el original lo tenía, sale al terminar) genera, con ffmpeg y en segundo plano, un vídeo nuevo con lo que se conserva: corte exacto, H.264 de calidad alta, audio AAC sincronizado, con el nombre y en la carpeta elegidos (se propone «<vídeo> recortado» junto
al original, numerado si existe; nunca encima del original ni con un nombre que ya tiene análisis). Con barra de progreso y cancelación, sin dejar ficheros a medias. Al terminar la app abre
el vídeo nuevo (sin análisis) por el flujo normal de abrir. El original no se toca.

### Acceptance criteria
- [ ] La duración y la sincronía del resultado coinciden con lo conservado (prueba con ffmpeg real); el original no cambia.
- [ ] Cancelar o un fallo no dejan ficheros `.part`; el nombre se numera si ya existe.
- [ ] El vídeo nuevo se abre solo (en un proyecto, sin diálogo; fuera, con «Crear proyecto»). El icono solo aparece si hay algo eliminado y queda algo que conservar.

### Blocked by
- 1

---

## 4. Guardar un segmento como vídeo aparte

### Parent
`docs/prd/0013-recorte.md`

### What to build
Con un segmento elegido en la franja, un icono nuevo junto a la papelera (y «Guardar segmento como…» en el clic derecho sobre el segmento y «Guardar el segmento como vídeo…» en Edición) abre el panel «Guardar como…», que propone «<vídeo> - <inicio>-<fin>»
junto al original, y genera ese segmento como vídeo aparte con el generador del recortado (un solo rango): corte exacto, calidad alta, sin superposición ni cambio de velocidad. Es una tarea larga, con progreso y «Cancelar» sin ficheros a medias.
Al terminar la app **no abre** el vídeo guardado: se queda en el mismo vídeo, en Recortar y con los mismos cortes, y el pie dice «Guardado: <nombre>». Vale cualquier segmento, también uno eliminado; nunca se guarda encima del original ni con el nombre de un vídeo
que ya tiene análisis.

### Acceptance criteria
- [ ] El icono solo está activo con un segmento elegido; el clic derecho sobre un segmento y Edición ofrecen lo mismo; sobre una división, no.
- [ ] El vídeo guardado dura lo que el segmento, con el audio sincronizado, y el original no cambia (prueba con ffmpeg real).
- [ ] Al terminar, los cortes, el bloqueo y el vídeo abierto siguen igual, no se abre nada y se pueden guardar varios segmentos seguidos.
- [ ] Cancelar el panel no hace nada; cancelar o un fallo mientras guarda no dejan ficheros ni tocan los cortes.
- [ ] El aspecto del icono (flecha hacia una bandeja, junto a la papelera) se valida a ojo.

### Blocked by
- 1
- 3
