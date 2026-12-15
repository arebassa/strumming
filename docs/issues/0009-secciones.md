# Fases (tracer bullets) del PRD 0009 — Secciones de la canción

Estado a 2026-12-15: las 8 fases están implementadas en la rama `secciones` y probadas sin pantalla; lo marcado como «sin validar» necesita que una persona lo vea. Archivo local, igual que las fases de los PRD anteriores (`README.md`).
Padre: `docs/prd/0009-secciones.md`. Vocabulario: `CONTEXT.md` (Sección, Cuadrícula, Bucle, Superposición, Práctica).
HITL = necesita que una persona lo juzgue; se deja implementado pero **sin validar a ojo** hasta que lo vea.

| # | Fase | Tipo | Bloqueada por | Historias | Estado |
|---|------|------|---------------|-----------|--------|
| 1 | Guardar el bucle como sección y verla en un panel (con persistencia) | AFK | — | 1–9, 26–28, 40 | Hecha y probada (dominio, persistencia, ventana) |
| 2 | Franja de secciones en la línea de tiempo | HITL | 1 | 10, 11, 13 | Hecha y probada; captura con datos reales revisada. **Dibujo sin validar a ojo en pantalla real** |
| 3 | Navegar: ir, bucle, anterior y siguiente (atajos y menú) | AFK | 1 | 14–18 | Hecha y probada |
| 4 | Editar: renombrar, ajustar compases y borrar, con deshacer | AFK | 1 | 19–22 | Hecha y probada (con deshacer y rehacer) |
| 5 | Nombre de la sección en el rótulo (también al exportar) | HITL | 1 | 23–25 | Hecha y probada (texto y dibujo exportado). **Legibilidad sin validar** |
| 6 | Seguir a la cuadrícula: recorte y avisos | AFK | 1 | 29–31 | Hecha y probada |
| 7 | Secciones en la Práctica | AFK | 1, 3 | 32–34, 39 | Hecha y probada |
| 8 | Exportar una sección | AFK | 1 | 35–38 | Hecha y probada (diálogo y exportación real con ffmpeg) |

---

## 1. Guardar el bucle como sección y verla en un panel

### Parent
`docs/prd/0009-secciones.md`

### What to build
De extremo a extremo, marcar un bucle, pulsar «Guardar el bucle como sección…», ver en el panel «Secciones» la lista con nombre y compases, cerrar la app, volver a abrirla y encontrarlas. Los extremos del bucle se redondean al compás más cercano y el panel avisa antes de guardar de qué compases serían. El diálogo de nombre sugiere los ya usados y los típicos. No se puede guardar sin bucle ni sin cuadrícula (botón desactivado con el motivo), ni si se cruza con otra sección (aviso con cuál). Los nombres se pueden repetir y puede haber huecos. Un fichero antiguo sin secciones se abre igual, y reanalizar conserva las secciones. El panel aparece en Ver, Ralentizar, Rasgueos y Práctica, encima de «Compases».

### Acceptance criteria
- [ ] Un bucle se convierte en sección con extremos en el compás más cercano; una sección ocupa al menos un compás.
- [ ] El panel muestra la vista previa de compases del bucle actual y desactiva el botón sin bucle o sin cuadrícula, explicando por qué.
- [ ] Una sección que se cruza con otra se rechaza y se dice con cuál.
- [ ] Se pueden repetir nombres y dejar compases sin sección.
- [ ] Las secciones se guardan y recuperan con la canción; un fichero sin el campo se abre vacío; reanalizar las conserva.
- [ ] El bucle libre sigue funcionando igual.
- [ ] Pruebas de dominio (redondeo, solape), de persistencia (ida y vuelta, fichero antiguo, reanálisis) y de ventana sin pantalla.

### Blocked by
None - can start immediately

---

## 2. Franja de secciones en la línea de tiempo

### Parent
`docs/prd/0009-secciones.md`

### What to build
Una franja fina con el nombre de cada sección sobre la regla de compases de la línea de tiempo, con colores suaves (mismo nombre o misma primera palabra = mismo color) y la sección actual resaltada mientras se reproduce y también resaltada en la lista del panel. Convive con acordes, bucle y rasgueos y sigue el zoom y el desplazamiento.

### Acceptance criteria
- [ ] Cada sección se ve con su nombre, recortado con puntos suspensivos si no cabe.
- [ ] «Estribillo» y «Estribillo final» comparten color; «Verso» tiene otro.
- [ ] La sección en curso se resalta en la franja y en la lista.
- [ ] Con zoom y desplazamiento la franja sigue a los compases.
- [ ] Sin secciones, la línea de tiempo queda exactamente como antes.
- [ ] Prueba de la asignación de color en el dominio; el dibujo se valida a ojo.

### Blocked by
- Blocked by 1

---

## 3. Navegar entre secciones

### Parent
`docs/prd/0009-secciones.md`

### What to build
Clic en una sección del panel salta a su inicio; doble clic la convierte en bucle y salta a su inicio. Botones y atajos `[` (anterior) y `]` (siguiente), con entradas en el menú Reproducción y en la ayuda de atajos. «Anterior» desde dentro de una sección va primero al inicio de esa sección; desde su inicio, a la sección anterior.

### Acceptance criteria
- [ ] Clic salta al inicio (pulso 1 del primer compás) y doble clic fija el bucle con los extremos de la sección.
- [ ] `]` va a la siguiente sección y se detiene en la última; `[` se comporta como se describe arriba.
- [ ] Los atajos aparecen en el menú y en la ayuda de atajos.
- [ ] Sin secciones, los atajos y botones no hacen nada.
- [ ] Pruebas de dominio (vecinas desde dentro y desde fuera de una sección) y de ventana.

### Blocked by
- Blocked by 1

---

## 4. Editar secciones

### Parent
`docs/prd/0009-secciones.md`

### What to build
Menú contextual de cada fila del panel: renombrar, ajustar compases (primero y último) y borrar. Todas las ediciones, incluida la creación de la fase 1, entran en el historial de deshacer y rehacer. Ajustar rechaza un solape igual que guardar.

### Acceptance criteria
- [ ] Renombrar, ajustar y borrar funcionan desde el menú contextual.
- [ ] Ajustar a un rango que se cruza con otra sección se rechaza con aviso.
- [ ] Crear, renombrar, ajustar y borrar se pueden deshacer y rehacer, y la lista y la franja se actualizan.
- [ ] Pruebas de ventana con deshacer y rehacer.

### Blocked by
- Blocked by 1

---

## 5. Nombre de la sección en el rótulo

### Parent
`docs/prd/0009-secciones.md`

### What to build
El rótulo del compás de la superposición muestra delante el nombre de la sección en curso («Estribillo · Compás 15 · Pulso 2»). Es un ajuste de la superposición, activado por defecto, y se dibuja igual en el vídeo exportado. Fuera de toda sección no añade nada.

### Acceptance criteria
- [ ] Con el ajuste activo y dentro de una sección, el rótulo lleva el nombre; fuera de ella, queda como siempre.
- [ ] Apagarlo en los ajustes de la superposición devuelve el rótulo de antes.
- [ ] El vídeo exportado dibuja el mismo rótulo (mismo código de dibujo).
- [ ] Pruebas del texto del rótulo y de la imagen exportada; la legibilidad se valida a ojo.

### Blocked by
- Blocked by 1

---

## 6. Seguir a la cuadrícula

### Parent
`docs/prd/0009-secciones.md`

### What to build
Al cambiar tempo, inicio de la canción o anclaje, las secciones conservan sus números de compás y se mueven con la cuadrícula. Si la canción queda con menos compases, la sección que se sale se recorta al último compás que exista y la que queda entera fuera se borra, avisando en la barra de estado («Se quitó la sección Final: ya no hay compases 37–44»). Si cambian los pulsos por compás, las secciones no se tocan.

### Acceptance criteria
- [ ] Tras cambiar el tempo o el inicio, las secciones tienen los mismos números de compás y nuevos instantes.
- [ ] Con menos compases, se recorta lo que se sale y se borra lo que queda fuera, con el aviso.
- [ ] Cambiar los pulsos por compás no modifica las secciones.
- [ ] Las reglas de recorte, borrado y aviso se prueban en el dominio; el cambio de cuadrícula se prueba en la ventana.

### Blocked by
- Blocked by 1

---

## 7. Secciones en la Práctica

### Parent
`docs/prd/0009-secciones.md`

### What to build
El panel de la Práctica incluye el selector de secciones. Elegir una la convierte en el bucle de la subida progresiva y reinicia la subida en el primer escalón. Un botón pasa a la sección siguiente. Todo lo que la Práctica ya hace con un bucle (vueltas, cuenta atrás, exportar) funciona igual; el motor no cambia. El panel de secciones no aparece en Marcar acordes ni en Nombrar acordes.

### Acceptance criteria
- [ ] Elegir una sección en la Práctica fija el bucle y reinicia la subida en su primer escalón.
- [ ] El botón de siguiente pasa a la sección siguiente con la misma lógica, y se detiene tras la última.
- [ ] El panel de secciones no se ve en los modos de acordes.
- [ ] Pruebas de ventana con el motor y el sonido falsos de `test_practice_ui.py`.

### Blocked by
- Blocked by 1
- Blocked by 3

---

## 8. Exportar una sección

### Parent
`docs/prd/0009-secciones.md`

### What to build
En el diálogo de exportar, una quinta opción de tramo, «Una sección», con un desplegable «Estribillo · compases 13–20». Equivale a un tramo (inicio y fin en segundos) y el resto del diálogo (velocidad, stems, subida completa, superposición) funciona igual. El nombre propuesto incluye la sección. Sin secciones, la opción está desactivada.

### Acceptance criteria
- [ ] «Una sección» da el tramo correcto, también con la sección que está en curso preseleccionada.
- [ ] El nombre propuesto incluye la sección («Quan Somrius - Estribillo - práctica 70%.mp4»).
- [ ] Sin secciones, la opción está desactivada.
- [ ] Prueba del tramo en el diálogo y una exportación real con ffmpeg que comprueba la duración.

### Blocked by
- Blocked by 1


---

## Pendiente de validar por una persona
- Que la franja de secciones, sobre los compases, se lee bien con zoom y con la altura habitual de la línea de tiempo.
- Que el flujo «marcar bucle → guardar como sección» se siente natural con un vídeo real, y que el redondeo a compases acierta.
- Que el nombre de la sección en el rótulo del vídeo no estorba.
- Que en la Práctica el clic en una sección (que la hace bucle) y «Anterior/Siguiente» se entienden.

## Notas de implementación
- Reglas en `domain/sections.py`; `GridTime.bar_edges()` da el instante de cada compás (numerado como la lista).
- La franja ocupa 18 px arriba de la línea de tiempo solo si hay secciones; sin ellas, la línea de tiempo queda como antes.
- Al cambiar el tempo o el inicio se ajustan las secciones; al cambiar solo los rasgueos no (los compases dependen de la cuadrícula).
