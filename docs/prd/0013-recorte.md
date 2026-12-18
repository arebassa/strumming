# PRD: Recortar el vídeo antes de trabajar con él

Estado: implementado en la rama `recorte` (2026-12-16), sin validar a ojo. Seguimiento del 2026-12-18 (guardar un segmento como vídeo aparte): rama `recorte-guardar-segmento`, probado sin pantalla y sin ver en la app real. Archivo local, igual que los PRD anteriores. Vocabulario: `CONTEXT.md` (**Recorte**,
Proyecto). Diseño cerrado en una sesión de preguntas; la interfaz se simplificó después de probarla (ver «Interfaz»). Sin ADR: se puede revertir sin coste (es un modo aparte que genera un vídeo nuevo).

## Problem Statement

Los vídeos que grabo suelen traer cosas que no me interesan: segundos de preparación al principio, un final largo o un fallo en medio. Para quitarlos
tengo que salir de la app y usar iMovie u otra herramienta, y volver a importar el resultado.

## Solution

Un modo de trabajo **«Recortar»** (antes de «Ralentizar»). Divido el vídeo en el cursor de reproducción (icono ✂ o Ctrl+B) y elimino los segmentos
que sobran (icono 🗑 o Supr). Un segmento eliminado se ve en gris y tachado y se puede restaurar; una división se puede quitar para volver a unir dos
segmentos. Mientras haya segmentos eliminados sin aplicar, la app no trabaja con ese vídeo (solo se puede recortar). el icono de exportar genera un vídeo
nuevo, recodificado con corte exacto y calidad alta, con el nombre y en la carpeta que se elijan (por defecto, «<vídeo> recortado» junto al original), y la app pasa a trabajar con él, que
empieza de cero. El original nunca se toca ni se borra.

Además, el segmento elegido se puede **guardar como vídeo aparte** (icono junto a la papelera, clic derecho o menú Edición) sin aplicar el recorte: la app
se queda en el mismo vídeo, en Recortar y con los mismos cortes, para guardar otro segmento a continuación.

## User Stories

1. Como guitarrista, quiero un modo «Recortar» antes de «Ralentizar», para preparar el vídeo antes de analizarlo.
2. Como guitarrista, quiero dividir el vídeo donde está el cursor con un botón o con Ctrl+B, para separar lo que quiero quitar.
3. Como guitarrista, quiero ver los segmentos en la línea de tiempo y elegir uno con un clic, para saber qué voy a quitar.
4. Como guitarrista, quiero eliminar el segmento elegido con el icono de la papelera o con Supr, para quitar el principio, el final o un trozo del medio.
5. Como guitarrista, quiero que un segmento eliminado se vea en gris y tachado y poder restaurarlo, para no perder nada por error.
6. Como guitarrista, quiero quitar una división (unir dos segmentos contiguos) con Supr sobre la división elegida o con el clic derecho (también «Unir con el anterior/siguiente» sobre un segmento), sin botones propios, aunque haya hecho más cosas después.
7. Como guitarrista, quiero que unir solo funcione entre dos segmentos en el mismo estado, para no recuperar o perder un trozo sin querer.
8. Como guitarrista, quiero que dividir donde ya hay una división no haga nada y la app lo diga, para que pulsarlo dos veces sin querer no ensucie nada.
9. Como guitarrista, quiero que no se creen segmentos de menos de medio segundo, para no tener trozos imposibles de ver o seleccionar.
10. Como guitarrista, quiero deshacer y rehacer los cortes con Ctrl+Z y Ctrl+Mayús+Z dentro del modo «Recortar».
11. Como guitarrista, quiero ver en el pie cuánto durará el resultado («Quedan 2:31 de 3:20»), para saber cuánto durará el resultado.
12. Como guitarrista, quiero que mientras haya recortes sin aplicar los demás modos queden bloqueados con una explicación, para no analizar un vídeo que voy a cambiar.
13. Como guitarrista, quiero que también quede bloqueada la exportación del vídeo con la superposición hasta aplicar o descartar.
14. Como guitarrista, quiero «Quitar todos los cortes» (menú Edición) para volver al vídeo entero; para deshacer cortes sueltos están Ctrl+Z y Ctrl+Mayús+Z.
15. Como guitarrista, quiero que la app me avise («Hay recortes sin aplicar») si intento salir o abrir otro vídeo con segmentos eliminados.
16. Como guitarrista, quiero el icono de exportar para generar el vídeo nuevo con lo que queda, tras elegir cómo se llama y dónde se guarda en el panel «Guardar como…», con barra de progreso y botón de cancelar.
17. Como guitarrista, quiero que el corte sea exacto al fotograma y que el audio quede sincronizado, aunque la unión sea en medio del vídeo.
18. Como guitarrista, quiero calidad alta (sin pérdida apreciable), y conservar el audio con calidad alta.
19. Como guitarrista, quiero que el panel de guardar proponga «<vídeo> recortado» (con «recortado 2»… si ya existe) junto al original, y poder escribir otro nombre y elegir otra carpeta.
20. Como guitarrista, quiero que el original no se toque ni se borre.
21. Como guitarrista, quiero que el vídeo recortado se abra solo al terminar, como un vídeo nuevo, sin análisis.
22. Como guitarrista, quiero que, si el recortado queda dentro de un proyecto (por defecto, el del original), se abra sin más; y si queda fuera, que se abra por el diálogo «Crear proyecto».
23. Como guitarrista, quiero poder recortar también un vídeo que ya tiene análisis, con un aviso, al terminar, de que el recortado empieza de cero y el análisis del original no se toca.
24. Como guitarrista, quiero que cancelar la generación no deje ficheros a medias.
25. Como guitarrista, quiero que el icono de exportar solo aparezca cuando hay algo eliminado y quede algo que conservar.
26. Como guitarrista, quiero que la interfaz sea como la de los editores de vídeo (iMovie…): pocos iconos, sin párrafos de explicación (los nombres salen al pasar el ratón), y el segmento elegido con un borde amarillo bien visible.

27. Como guitarrista, quiero que al guardar no se pueda elegir el propio vídeo original, para no perderlo.
28. Como guitarrista, quiero que no se pueda guardar con el nombre de un vídeo que ya tiene análisis, para que el recortado, que empieza de cero, no herede un análisis que no es suyo.

29. Como guitarrista, quiero guardar el segmento elegido como un vídeo aparte, para sacar una toma o un pasaje sin dividir dos veces y eliminar lo de antes y lo de después.
30. Como guitarrista, quiero el icono de guardar junto a la papelera (activo solo con un segmento elegido) y la misma orden en el clic derecho sobre el segmento y en el menú Edición, para encontrarla donde ya gestiono los segmentos.
31. Como guitarrista, quiero que guardar un segmento no cambie los cortes ni el vídeo abierto (sigo en Recortar, con los mismos segmentos y el mismo bloqueo), para guardar otro segmento a continuación sin rehacer nada.
32. Como guitarrista, quiero poder guardar también un segmento eliminado, para que guardar no dependa de lo que quito del vídeo final.
33. Como guitarrista, quiero que el panel «Guardar como…» proponga un nombre con el inicio y el fin del segmento, como ⌘E («Quan - 0.18_8-1.05_3.mp4»), junto al original, y poder escribir otro y elegir otra carpeta, para reconocer de qué parte salió.
34. Como guitarrista, quiero que el segmento guardado salga igual que el recortado (corte exacto, calidad alta, audio sincronizado, mismo tamaño y fotogramas, sin superposición ni cambio de velocidad), para usarlo como un vídeo normal.
35. Como guitarrista, quiero que no se pueda guardar un segmento encima del original ni con el nombre de un vídeo que ya tiene análisis, para no perder el original ni heredar un análisis ajeno.
36. Como guitarrista, quiero ver el progreso, poder cancelar sin que queden ficheros a medias y que el pie diga «Guardado: <nombre>» al terminar.

## Implementation Decisions

- **Dominio (puro):** una lista de segmentos del vídeo (inicio, fin, eliminado) con dividir, eliminar/restaurar, unir y los rangos que se conservan (las
  partes eliminadas adyacentes se fusionan); mínimo de 0,5 s por segmento; historial propio de deshacer/rehacer de los cortes (no es el del análisis); nombre
  que se propone para el vídeo recortado («… recortado», «… recortado 2»…), el contenedor del nombre elegido (el del original, o mp4, si no acaba en mov, mp4 o m4v) y qué
  nombres no valen (el del original, ni uno que ya tiene análisis).
- **Aplicación:** un caso de uso que genera el vídeo recortado a partir de los rangos conservados, con progreso y cancelación, escribiendo en un fichero
  temporal que solo se renombra si todo va bien. Puerto nuevo para el recodificador.
- **Adaptador ffmpeg:** recorta cada rango (imagen y audio) y los concatena en una sola pasada de codificación: H.264 (calidad alta, preajuste según la
  calidad elegida), AAC 256 k, mismo contenedor si es `.mov`/`.mp4`/`.m4v` (si no, `.mp4`), etiquetas de color conservadas y `faststart`. El progreso sale de
  la salida de progreso de ffmpeg.
- **Interfaz:** modo «Recortar» (atajo Ctrl+8; el resto de atajos no cambian) **sin panel lateral ni barra propia**: las herramientas van en la fila del zoom, bajo la línea de tiempo (que se aprovecha mejor):
  junto al zoom tres iconos (✂ dividir, 🗑 eliminar o restaurar según el segmento elegido y exportar, este último solo visible cuando hay algo eliminado;
  mientras genera se cambia por «Cancelar»; el 2026-12-18 se sumó un cuarto, ⤓ guardar el segmento elegido, junto a la papelera); cuánto durará el resultado («Quedan 1:50 de 3:20») va en el pie, a la derecha, junto a un aviso permanente mientras la app está bloqueada («Para continuar, exporta el vídeo recortado o restaura los segmentos eliminados (menú Edición)»). Nada de textos explicativos: solo tooltips. Unir segmentos y «Quitar todos
  los cortes» no tienen botón: están en el clic derecho de la franja, en Supr sobre una división y en el menú Edición. Antes de generar, el panel «Guardar como…» de macOS deja
  elegir el nombre y la carpeta (empieza en la del original con «<vídeo> recortado»); si lo elegido no vale lo dice y vuelve a preguntar. Al terminar, el mensaje de estado dice que empieza sin análisis, si el original lo tenía. Al elegirse, el segmento lleva un borde amarillo. La franja de segmentos se dibuja en la línea de tiempo: segmentos con clic para elegir, divisiones elegibles, los eliminados en gris y tachados.
  Atajos Ctrl+B, Supr, Ctrl+Z / Ctrl+Mayús+Z (dentro del modo). Un trabajo en segundo plano genera el vídeo.
- **Bloqueo:** con segmentos eliminados, el resto de modos y «Exportar vídeo…» se desactivan; abrir otro vídeo o salir pregunta antes. Los cortes no se guardan.
- **Resultado:** el vídeo nuevo se abre como un vídeo elegido por la persona (si se guardó dentro de un proyecto, por defecto el del original, se abre sin más; si no,
  sale el diálogo «Crear proyecto»). No hereda el análisis.
- **Sin análisis, la línea de tiempo usa la duración del vídeo** (hoy solo la conoce cuando hay análisis).
- **Guardar un segmento (2026-12-18):** el generador del recortado ya acepta cualquier lista de rangos, así que un segmento es un solo rango y sale igual (corte exacto, H.264 de calidad alta, AAC 256 k,
  mismo tamaño y fotogramas; sin superposición ni cambio de velocidad). Dominio: nombre propuesto «<vídeo> - <inicio>-<fin>.<ext>», con los tiempos como los escribe ⌘E (`0.18_8-1.05_3`) y un número si ya existe,
  y las mismas reglas de nombre que el recortado (ni el original ni un nombre con análisis; el aviso habla del «vídeo nuevo»). Interfaz: un icono nuevo (flecha hacia una bandeja) junto a la papelera, activo con un
  segmento elegido (también eliminado); «Guardar segmento como…» en el clic derecho sobre el segmento y «Guardar el segmento como vídeo…» en Edición (solo en Recortar, sin atajo). Abre el panel «Guardar como…»
  (el del recortado, con otro título y otro nombre propuesto) y lanza una tarea larga («Guardando el segmento…», con progreso y «Cancelar»). Al terminar **no abre nada**: la app sigue en el mismo vídeo, en Recortar,
  con los mismos segmentos y el mismo bloqueo, y el pie dice «Guardado: <nombre>». No se puede lanzar mientras haya otra tarea en curso.

## Testing Decisions

- Un buen test comprueba los rangos resultantes, el vídeo generado y el comportamiento visible, no cómo se calcula por dentro.
- **Dominio:** dividir (en medio, repetido en el mismo sitio, cerca del borde o de otra división), eliminar/restaurar, unir (mismo estado y estados distintos),
  rangos conservados con fusión de contiguos, deshacer/rehacer, nombres numerados.
- **Adaptador/aplicación (ffmpeg real con un vídeo sintético):** la duración resultante coincide con lo conservado, audio e imagen sincronizados, fallo y cancelación
  no dejan ficheros; el original no cambia.
- **Ventana (sin pantalla):** dividir/eliminar/restaurar con los iconos y atajos, unir con el menú del clic derecho, resumen, bloqueo de modos y de exportar, avisos al salir y al abrir otro vídeo,
  aplicar abre el vídeo nuevo, panel sin análisis usa la duración del vídeo.
- **Guardar un segmento:** dominio (el nombre propuesto, numerado y con el contenedor del original), aplicación con ffmpeg real (un rango: duración, audio sincronizado, mismo tamaño y fotogramas; el original intacto; mismas reglas de nombre)
  y ventana sin pantalla (icono activo solo con un segmento, menús, nombre propuesto en el panel, que se pregunte de nuevo con un nombre que no vale, que cancelar el panel no haga nada, varios segmentos seguidos con los mismos cortes,
  uno eliminado, cancelar y fallo mientras guarda, otra tarea en curso, y que no se abra nada).
- Antecedentes: `tests/test_export.py`, `tests/test_sections_ui.py`, `tests/test_projects_ui.py`, `tests/test_architecture.py`.

## Out of Scope

- Reordenar, duplicar o combinar varios vídeos; transiciones, fundidos o efectos; cambiar la velocidad o el volumen.
- Guardar los cortes con el vídeo, o trasladar el análisis del original al recortado.
- Recortar con tiempos escritos a mano; ajustar el corte por fotogramas.
- Codificador por hardware (se usa el mismo H.264 por software que la exportación).
- Guardar todos los segmentos como vídeos sueltos de una vez, y guardar el bucle o un rango escrito a mano desde Recortar (⌘E ya exporta un tramo —el bucle, una sección, compases o dos marcas de tiempo— con su velocidad y su superposición).

## Further Notes

- Actualizado el 2026-12-17: el nombre y la carpeta pasan a elegirse al exportar (antes eran fijos, «<vídeo> recortado» junto al original), con el panel «Guardar como…». El recortado se sigue abriendo al terminar. El análisis de un vídeo cuelga de su nombre, por eso no se deja guardar con un nombre que ya tiene análisis ni encima del original.
- Ctrl+B es el atajo de «Dividir» de iMovie. Ctrl+8 evita mover los números de los modos ya existentes.
- Actualizado el 2026-12-18: guardar un segmento como vídeo aparte. Se pensó para sacar varios trozos del mismo vídeo sin rehacer los cortes, y por eso la app **no abre** el vídeo guardado al terminar (el recortado sí se abre: es el resultado de preparar el vídeo para trabajar con él).
  Se eligió el segmento de la franja y no el bucle porque es lo que ya se maneja en Recortar; el bucle ya se puede exportar con ⌘E. Junto al icono de exportar el recortado (flecha hacia arriba) hay ahora el de guardar un segmento (flecha hacia abajo); sus tooltips dicen la diferencia.
