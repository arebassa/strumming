# PRD: Ver el progreso de las tareas largas sobre el vídeo

Estado: implementado y fusionado en `main` (2026-12-16), sin publicar y sin validar a ojo. Archivo local, igual que los PRD anteriores. Vocabulario: `CONTEXT.md` (**Tarea larga**). Diseño cerrado en una
sesión de preguntas. Sin ADR: es una capa de interfaz que se puede quitar sin coste.

## Problem Statement

Cuando la app hace algo que tarda (analizar, renderizar a otra velocidad, crear el vídeo recortado, exportar…), el único aviso es una barra pequeña en el panel
Ralentizar y un mensaje en el pie. En Recortar, que ya no tiene panel, ni siquiera se ve. No queda claro que la app esté trabajando, cuánto va ni si puedo
seguir usando el vídeo. Además, el render lento no da ningún porcentaje, el análisis y el render no se pueden cancelar de verdad, y después de algunas operaciones el
fotograma del vídeo desaparece y se queda en negro hasta que le doy al play.

## Solution

Las **tareas largas** se ven sobre el vídeo con un anillo de progreso que gira, el porcentaje real en el centro, el nombre de la tarea, la fase en pequeño y un botón
«Cancelar». Es **igual para todas** (tras probarlo, la píldora discreta que se diseñó para las que no cambian el vídeo se descartó: dos formas distintas no eran
coherentes): el vídeo se pausa, se oscurece y no se puede usar hasta que acaba. En la interfaz no se nombran las herramientas internas (Rubber Band, ffmpeg…).

Solo aparece si la tarea tarda más de unos 0,4 s. Cancelar para de verdad y no deja ficheros a medias. Y tras cambiar de vídeo el reproductor se queda en pausa mostrando el
fotograma.

## User Stories

1. Como guitarrista, quiero ver sobre el vídeo que la app está trabajando, para no pensar que se ha colgado.
2. Como guitarrista, quiero un anillo que gire con el porcentaje en el centro, para saber cuánto falta.
3. Como guitarrista, quiero que el porcentaje sea real y no una estimación, para fiarme de él.
4. Como guitarrista, quiero ver el nombre de la tarea y la fase en que está («Ralentizando vídeo y estirando el audio…»).
5. Como guitarrista, quiero un botón «Cancelar» en el propio overlay.
6. Como guitarrista, quiero que cancelar pare la tarea de verdad (el análisis y el render lento incluidos) y no deje ficheros a medias.
7. Como guitarrista, quiero que todas las tareas largas se vean con el mismo overlay, que oscurece y bloquea el vídeo, para que la app sea coherente.
8. Como guitarrista, quiero que al empezar una tarea el vídeo se pause.
9. Como guitarrista, quiero que no aparezca en la interfaz ningún nombre de herramienta interna (Rubber Band, ffmpeg, Demucs…), para que la app se vea profesional.
10. Como guitarrista, quiero que el overlay salga también cuando el vídeo está oculto (Práctica sin vídeo), cubriendo el área del vídeo.
11. Como guitarrista, quiero que las tareas rápidas (menos de ~0,4 s) no muestren nada, para que no parpadee.
12. Como guitarrista, quiero que el anillo gire sin número hasta que llegue el primer dato de progreso.
13. Como guitarrista, quiero que el render lento muestre un porcentaje real, leído de ffmpeg y repartido entre vídeo y audio.
14. Como guitarrista, quiero que desaparezca la barra de progreso antigua del panel Ralentizar y que el pie quede solo para mensajes.
15. Como guitarrista, quiero que si una tarea falla el overlay desaparezca y salga el aviso de error de siempre.
16. Como guitarrista, quiero que al terminar se vea el resultado de la tarea (el vídeo nuevo, el mensaje del pie) sin pasos intermedios.
17. Como guitarrista, quiero que tras cambiar de vídeo (render lento, volver al 100 %, salir de Práctica, abrir el vídeo recortado) el reproductor muestre el fotograma de la posición en que estaba, en pausa, sin tener que darle al play.
18. Como guitarrista, quiero que el informe de depuración diga qué tarea larga había en marcha y en qué porcentaje.
19. Como guitarrista, quiero que cuando termina la reproducción del vídeo se vea su primer fotograma y no la pantalla en negro.

## Implementation Decisions

- **Interfaz:** un componente de vista (`ProgressOverlay`) que cuelga del área del vídeo y se dibuja encima (capa oscura, anillo grande, título, fase, «Cancelar»; come los
  clics del vídeo). Una sola forma para todas las tareas. Solo conoce lo que le dan: título, fase, fracción (o ninguna) y modo; emite «cancelar». Es una vista pura (sin
  importar `bootstrap` ni aplicación).
- **Controlador:** la ventana tiene un único sitio donde empieza y acaba una tarea larga (hoy `_busy`/`_idle` repartidos); él arranca el temporizador de ~0,4 s, enseña el overlay, le pasa el progreso, lo quita al terminar, falla o cancelar, y pausa el vídeo. Los trabajos existentes (hilos) siguen emitiendo `progress(texto, fracción)`.
- **Textos:** las fases de las tareas y las etiquetas de los motores de audio y de tempo no nombran herramientas («Alta calidad», «Simple», «Por el audio»); los mensajes de error empiezan por «No se pudo…».
- **Render lento:** pasa a leer el progreso de ffmpeg (`-progress pipe:1`, como el recorte) y reparte el tiempo entre vídeo y audio; cancelación con el mismo mecanismo que el recorte. Hace falta una
  señal de progreso numérico en el caso de uso (hoy solo informa de la fase) y un evento de cancelación.
- **Análisis:** debe poder cancelarse de verdad (hoy solo descarta el resultado): el trabajo comprueba la cancelación entre fotogramas y para.
- **Barra y pie:** se elimina la barra de progreso del panel Ralentizar y la del panel de Práctica para los stems; el pie queda para mensajes.
- **Reproductor:** una única función cambia el vídeo (fuente + posición) y deja el reproductor en pausa mostrando el fotograma; la usan el render lento, el 100 %, la Práctica y abrir un vídeo.
- **Diagnóstico:** el informe de depuración incluye la tarea larga en curso y su fracción.

## Testing Decisions

- Un buen test comprueba lo visible (hay overlay, en qué modo, qué porcentaje, qué hace «Cancelar», qué queda en disco), no cómo se pinta.
- **Vista (sin pantalla):** aparece solo tras el retraso; porcentaje y anillo sin número al principio; «Cancelar» emite la señal; la capa come los clics.
- **Ventana:** todas las tareas muestran el mismo overlay y pausan el vídeo; una prueba comprueba que ninguna fase ni etiqueta nombra herramientas; tareas rápidas no muestran nada; un fallo
  lo quita y avisa.
- **Render lento y análisis (ffmpeg y datos reales pequeños):** el progreso crece hasta ~1, cancelar para y no deja `.part` ni caché a medias.
- **Reproductor real:** tras cambiar de vídeo llega al menos un fotograma al receptor de vídeo sin pulsar play (el fallo del fotograma negro).
- Antecedentes: `tests/test_recorte_ui.py`, `tests/test_trim.py`, `tests/test_video_loading.py`, `tests/test_slowdown.py`, `tests/test_export.py`.

## Out of Scope

- Estimar el tiempo que queda.
- Tareas en cola o varias a la vez (la ventana ya admite una).
- Cambiar qué hace cada tarea más allá de su progreso y su cancelación.
- Los mensajes de «falta un componente» del arranque, que sí dicen qué instalar.
- Notificaciones del sistema al terminar.

## Further Notes

- **Cambios de interfaz que acompañaron a esta rama** (salieron al probarla; cada uno tiene su prueba y su línea en `changes.log`): el panel lateral tiene ancho fijo (el de la sección más ancha de cualquier modo con las fuentes de la pantalla) y el patrón dominante de Rasgueos se parte en bloques para no ensancharlo; sin vídeo la app arranca en «Ver» y al abrir el primero vuelve al último modo usado; los rasgueos solo se editan en el modo Rasgueos y hace falta arrastrar más de 4 px (antes un clic con temblor los movía y los marcaba como manuales); la botonera sobre el vídeo pasa a iconos e interruptores (metrónomo, acordes, velocidad, sección, «la canción empieza aquí» solo en Rasgueos, ajustes); el pie ya no conserva «Abre un vídeo para empezar» al abrir un vídeo con análisis guardado. Los cambios del transporte, el zoom y la rueda están en los PRD 0003, 0004 y 0007.

- Lo mismo pasa al terminar la reproducción (el reproductor pasa a «detenido» y Qt vacía la imagen): se vuelve al principio en pausa.
- El fotograma negro tiene la misma causa en varios sitios: se cambia la fuente del reproductor y se deja detenido, y Qt no dibuja hasta el primer play.
