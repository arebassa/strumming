# Fases (tracer bullets) del PRD 0014 — Progreso de las tareas largas

Estado a 2026-12-16: implementadas en la rama `progreso` y probadas sin pantalla; el overlay no se ha visto en la app real.
Padre: `docs/prd/0014-progreso-de-tareas-largas.md`. Vocabulario: `CONTEXT.md` (Tarea larga). Archivo local (`README.md`).
HITL = necesita que una persona lo juzgue; se deja implementado pero **sin validar a ojo** hasta que lo vea.

| # | Fase | Tipo | Bloqueada por | Historias | Estado |
|---|------|------|---------------|-----------|--------|
| 1 | El fotograma no desaparece al cambiar de vídeo ni al acabar la reproducción | AFK | — | 17, 19 | Hecha y probada (reproductor real) |
| 2 | Overlay sobre el vídeo con el recorte como primera tarea | HITL | — | 1–8, 11, 12, 14 (parcial), 15, 16, 18 | Hecha y probada. **Sin validar a ojo** |
| 3 | Render lento: porcentaje real, cancelar y overlay | AFK | 2 | 3, 6, 7, 13, 14 | Hecha y probada (ffmpeg real) |
| 4 | Análisis (con cancelar de verdad) y exportar el vídeo en el mismo overlay | HITL | 2 | 5, 6, 9, 10, 14 | Hecha y probada. **Sin validar a ojo** |
| 5 | Stems y paquetes en el mismo overlay | AFK | 4 | 9, 10, 14 | Hecha y probada |

---

## 1. El fotograma no desaparece al cambiar de vídeo ni al acabar la reproducción

### Parent
`docs/prd/0014-progreso-de-tareas-largas.md`

### What to build
Una única forma de cambiar el vídeo del reproductor (fuente y posición) que lo deja en pausa mostrando el fotograma de esa posición. La usan: terminar el render lento, volver al 100 %, entrar y salir de
Práctica y abrir un vídeo (incluido el recortado).

### Acceptance criteria
- [ ] Prueba con un reproductor real: tras cambiar de vídeo llega un fotograma al receptor de vídeo sin pulsar play, en cada uno de esos casos.
- [ ] Al terminar la reproducción el vídeo vuelve al primer fotograma, en pausa (salvo con «repetir todo», que vuelve a empezar, o en Práctica).
- [ ] La posición se conserva (con el factor de velocidad en el render lento) y el estado queda en pausa, no reproduciendo.

### Blocked by
None - can start immediately

---

## 2. Overlay sobre el vídeo con el recorte como primera tarea

### Parent
`docs/prd/0014-progreso-de-tareas-largas.md`

### What to build
El componente de overlay sobre el área del vídeo y el punto único de la ventana donde empieza y acaba una tarea larga, con el retraso de ~0,4 s. Pausa el vídeo, capa oscura, anillo con
el porcentaje real (o girando sin número hasta el primer dato), título, fase y «Cancelar». «Crear el vídeo recortado» pasa a usarlo, y su progreso deja de depender de la barra del panel. Si la tarea falla
o se cancela, el overlay desaparece y salen los avisos de siempre. El informe de depuración dice la tarea en curso y su fracción.

### Acceptance criteria
- [ ] Una tarea que dura menos del retraso no muestra nada; una que dura más muestra el overlay con su %.
- [ ] El overlay bloquea los clics sobre el vídeo y pausa la reproducción; «Cancelar» cancela de verdad el recorte.
- [ ] Al terminar, fallar o cancelar desaparece, y quedan los mensajes del pie y los avisos de hoy.
- [ ] Pruebas de la vista y de la ventana sin pantalla; el aspecto se valida a ojo.

### Blocked by
None - can start immediately

---

## 3. Render lento: porcentaje real, cancelar y overlay

### Parent
`docs/prd/0014-progreso-de-tareas-largas.md`

### What to build
El render a otra velocidad informa de un porcentaje real (progreso de ffmpeg repartido entre vídeo y audio), se puede cancelar sin dejar ficheros a medias ni caché a medias, y usa el overlay. Se
quita la barra indeterminada del panel Ralentizar.

### Acceptance criteria
- [ ] El progreso crece de 0 a ~1 con un vídeo sintético y ffmpeg real.
- [ ] Cancelar para el proceso y no deja `.part` ni entrada de caché.
- [ ] El render lento muestra el overlay con su %, y la barra antigua desaparece.

### Blocked by
- 2

---

## 4. Análisis (con cancelar de verdad) y exportar el vídeo en el mismo overlay

### Parent
`docs/prd/0014-progreso-de-tareas-largas.md`

### What to build
El análisis y la exportación del vídeo con la superposición usan el mismo overlay. El análisis
pasa a poder cancelarse de verdad (comprueba la cancelación entre fotogramas).

### Acceptance criteria
- [ ] Durante el análisis y la exportación se ve el mismo overlay con su %.
- [ ] Cancelar el análisis para el cálculo y no cambia el análisis que había.
- [ ] Sale cubriendo el área del vídeo aunque el vídeo esté oculto.

### Blocked by
- 2

---

## 5. Stems y paquetes en el mismo overlay

### Parent
`docs/prd/0014-progreso-de-tareas-largas.md`

### What to build
Preparar los stems de Práctica y exportar o importar un paquete usan el mismo overlay, y se quitan las barras propias (la del panel de Práctica incluida). El pie queda solo para mensajes. Los paquetes, que se hacían en el hilo principal y sin avance, pasan a un trabajo en segundo plano con progreso por bytes y cancelación.

### Acceptance criteria
- [ ] Los stems y los paquetes muestran el overlay con su % (o girando si no hay dato) y «Cancelar» funciona.
- [ ] No queda ninguna barra de progreso antigua en los paneles.

### Blocked by
- 4
