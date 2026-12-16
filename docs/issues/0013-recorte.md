# Fases (tracer bullets) del PRD 0013 — Recortar el vídeo

Estado a 2026-12-16: implementadas en la rama `recorte` y probadas sin pantalla; el modo «Recortar» no se ha visto en la app real.
Padre: `docs/prd/0013-recorte.md`. Vocabulario: `CONTEXT.md` (Recorte). Archivo local (`README.md`).
HITL = necesita que una persona lo juzgue; se deja implementado pero **sin validar a ojo** hasta que lo vea.

| # | Fase | Tipo | Bloqueada por | Historias | Estado |
|---|------|------|---------------|-----------|--------|
| 1 | Modo «Recortar»: dividir, eliminar, restaurar y unir segmentos | HITL | — | 1–11, 25 (parcial) | Hecha y probada. **Sin validar a ojo** |
| 2 | Bloquear el resto de la app con recortes sin aplicar y avisar al salir | AFK | 1 | 12–15 | Hecha y probada |
| 3 | Aplicar recortes: generar el vídeo recortado | AFK | 1 | 16–25 | Hecha y probada |

---

## 1. Modo «Recortar»: dividir, eliminar, restaurar y unir

### Parent
`docs/prd/0013-recorte.md`

### What to build
Un modo «Recortar» (antes de «Ralentizar», atajo Ctrl+8) con su panel. «Dividir» (botón y Ctrl+B) parte el vídeo en el cursor y los segmentos se ven en una
franja de la línea de tiempo; un clic elige un segmento o una división. «Eliminar» (botón y Supr) marca el segmento como eliminado (gris y tachado) y
«Restaurar» lo recupera; Supr sobre una división la quita (unir) si los dos segmentos están en el mismo estado. Dividir en una división existente o a menos de
0,5 s de otra o de un borde no hace nada y lo dice. Ctrl+Z / Ctrl+Mayús+Z deshacen y rehacen los cortes. Un resumen muestra lo que quedará. Sin análisis, la
línea de tiempo usa la duración del vídeo.

### Acceptance criteria
- [ ] Dividir, eliminar, restaurar y unir funcionan con botones y atajos y se reflejan en la franja y en el resumen.
- [ ] Dividir repetido o demasiado cerca no hace nada (con mensaje); unir con estados distintos está desactivado y explica por qué.
- [ ] Deshacer/rehacer los cortes funciona dentro del modo. Pruebas de dominio y de ventana sin pantalla; el aspecto se valida a ojo.

### Blocked by
None - can start immediately

---

## 2. Bloquear el resto de la app y avisar al salir

### Parent
`docs/prd/0013-recorte.md`

### What to build
Mientras haya segmentos eliminados sin aplicar, los demás modos y «Exportar vídeo…» están desactivados con una explicación. «Volver al vídeo entero» vuelve al vídeo
entero. Abrir otro vídeo o salir de la app con segmentos eliminados pregunta antes («Hay recortes sin aplicar»).

### Acceptance criteria
- [ ] Con recortes pendientes no se puede cambiar de modo ni exportar el vídeo; al descartarlos o aplicarlos se desbloquea.
- [ ] Salir o abrir otro vídeo con recortes pendientes pregunta, y «No» cancela la acción. Sin segmentos eliminados no se pregunta nada.

### Blocked by
- 1

---

## 3. Aplicar recortes: generar el vídeo recortado

### Parent
`docs/prd/0013-recorte.md`

### What to build
«Crear vídeo recortado» genera, con ffmpeg y en segundo plano, un vídeo nuevo con lo que se conserva: corte exacto, H.264 de calidad alta, audio AAC sincronizado, junto
al original y con el nombre «<vídeo> recortado» (numerado si existe). Con barra de progreso y cancelación, sin dejar ficheros a medias. Al terminar la app abre
el vídeo nuevo (sin análisis) por el flujo normal de abrir. El original no se toca.

### Acceptance criteria
- [ ] La duración y la sincronía del resultado coinciden con lo conservado (prueba con ffmpeg real); el original no cambia.
- [ ] Cancelar o un fallo no dejan ficheros `.part`; el nombre se numera si ya existe.
- [ ] El vídeo nuevo se abre solo (en un proyecto, sin diálogo; fuera, con «Crear proyecto»). Desactivado si no hay nada eliminado o no queda nada.

### Blocked by
- 1
