# PRD: Clic — configurar el metrónomo sonoro y exportarlo en el vídeo

Estado: implementado (fases en `docs/issues/0003-clic-del-metronomo.md`; falta la validación a oído). Archivo local, igual que los PRD 0001 y 0002. Vocabulario del glosario (`CONTEXT.md`): **Clic**, **Hueco del compás**, **Cuadrícula**, **Subdivisión**, **Superposición**, **Inicio de la canción**.

## Problem Statement

Para practicar con el vídeo ralentizado necesito oír el pulso, pero el metrónomo sonoro de hoy es un único sonido fijo (un seno corto de 1500 Hz) que suena igual en todos los pulsos y cuyo volumen depende del volumen general del vídeo. No puedo cambiar el timbre, no distingo dónde empieza el compás, no puedo hacer que suenen las subdivisiones (las «y») y, si bajo el vídeo para oír mi guitarra, también baja el clic. Además, cuando exporto el vídeo con la superposición, el clic no sale: tengo que volver a ponerlo a mano al reproducir.

## Solution

Un diálogo propio, «Ajustes del clic», donde configuro el **clic** de cada canción hueco a hueco: cada **hueco del compás** (pulsos por compás × subdivisiones por pulso) tiene su propio sonido (Clic, Madera, Cencerro, Pitido o Silencio) y su propio volumen. Un acento deja de ser una regla especial: es un hueco con otro sonido. Los ajustes se guardan con la canción; si no tiene, se usa una preferencia global que fijo con «Usar como predeterminado». El volumen del clic es independiente del volumen general. Y al exportar el vídeo puedo marcar «Incluir el clic»: se mezcla en el audio siguiendo la imagen, a la velocidad del vídeo exportado.

## User Stories

1. Como guitarrista, quiero abrir un diálogo «Ajustes del clic» desde el menú Reproducción, para configurar el metrónomo sonoro sin buscar entre los ajustes de la superposición.
2. Como guitarrista, quiero abrir ese mismo diálogo desde el engranaje «Ajustes» de la barra superior (pestaña «Clic» de una ventana única con la superposición; el botón del clic ya no tiene clic derecho), para llegar a él donde activo y desactivo el clic.
3. Como guitarrista, quiero que el clic siga teniendo su botón de activar/desactivar en la barra superior (ya no en la franja de reproducción), para encenderlo y apagarlo al instante sin abrir el diálogo.
4. Como guitarrista, quiero ver los huecos de un compás como una rejilla de casillas con las subdivisiones agrupadas bajo cada pulso, para leer el patrón del clic de un vistazo.
5. Como guitarrista, quiero que cada casilla muestre su sonido y su volumen, para distinguir un hueco fuerte de uno suave sin abrirlo.
6. Como guitarrista, quiero que las casillas en silencio se vean apagadas, para saber cuáles no suenan.
7. Como guitarrista, quiero elegir una casilla y editar debajo su sonido, para dar a cada hueco el timbre que quiera.
8. Como guitarrista, quiero elegir entre Clic, Madera, Cencerro, Pitido y Silencio, para tener timbres distintos sin cargar archivos.
9. Como guitarrista, quiero editar el volumen de la casilla elegida en una casilla numérica en %, para ajustarlo con precisión y sin deslizador.
10. Como guitarrista, quiero un botón «Probar» que suene la casilla elegida, para oír el timbre y el volumen sin reproducir el vídeo.
11. Como guitarrista, quiero poder acentuar cualquier pulso (por ejemplo el 1 y el 3), para marcar la métrica real de la canción y no solo el comienzo del compás.
12. Como guitarrista, quiero que un acento pueda ser un sonido distinto y no solo un volumen mayor, para oírlo con claridad por encima de la guitarra.
13. Como guitarrista, quiero que cada subdivisión tenga su propio volumen, para que la «y» suene más suave que el pulso.
14. Como guitarrista, quiero que cada subdivisión tenga su propio sonido, para distinguir pulsos de subdivisiones por timbre.
15. Como guitarrista, quiero configurar cada hueco del compás por separado, para hacer patrones que no se repitan igual en cada pulso (por ejemplo, la «y» del 2 sí y la del 3 no).
16. Como guitarrista, quiero atajos «Aplicar a todos los pulsos» y «Aplicar a todas las subdivisiones», para no editar dieciséis casillas una por una.
17. Como guitarrista, quiero un botón «Restablecer» que vuelva a la preferencia global, para deshacer mis cambios en una canción.
18. Como guitarrista, quiero un botón «Usar como predeterminado» que copie lo que veo a la preferencia global, para que las canciones nuevas suenen como me gusta.
19. Como guitarrista, quiero que una canción sin ajustes propios use la preferencia global, para no tener que configurarla canción a canción.
20. Como guitarrista, quiero que los ajustes del clic se guarden con la canción, para que cada tema suene como lo dejé al volver a abrirlo.
21. Como guitarrista, quiero que una canción que ya tenía analizada suene igual que antes (un clic en cada pulso, sin subdivisiones ni acento) hasta que cambie algo, para no encontrar sorpresas.
22. Como guitarrista, quiero que al cambiar los pulsos por compás o las subdivisiones la rejilla se ajuste conservando las casillas que siguen existiendo, para no perder lo que ya configuré.
23. Como guitarrista, quiero que las casillas nuevas tomen el valor por defecto (pulso con Clic al 80 %, subdivisión en silencio al 45 %), para que el resultado sea predecible.
24. Como guitarrista, quiero que el volumen del clic no dependa del volumen general, para bajar el vídeo y oír mi guitarra sin que se vaya el clic.
25. Como guitarrista, quiero que el silencio del vídeo no silencie el clic, para apagar uno y mantener el otro.
26. Como guitarrista, quiero que no suene clic antes del inicio de la canción, para que el clic empiece con el pulso 1 del compás 1, igual que el metrónomo visual.
27. Como guitarrista, quiero que el clic siga la cuadrícula mientras reproduzco ralentizado, para oírlo en cada hueco a la velocidad que veo.
28. Como guitarrista, quiero una casilla «Incluir el clic» en el diálogo de exportar, para decidir si el vídeo exportado lo lleva.
29. Como guitarrista, quiero que el clic exportado acompañe a la imagen, a la velocidad del vídeo exportado, para que coincida con el metrónomo visual del vídeo.
30. Como guitarrista, quiero que el volumen del clic exportado sea el de mis ajustes y no el volumen general de la barra, para que el vídeo suene igual en cualquier reproductor.
31. Como guitarrista, quiero exportar un vídeo sin audio original con el clic dentro, para tener una versión con solo el metrónomo.
32. Como guitarrista, quiero que exportar solo un tramo (bucle) incluya el clic de ese tramo bien alineado, para no tener un desfase al recortar.
33. Como guitarrista, quiero que «Incluir el clic» esté desactivado si la canción no tiene cuadrícula, con un aviso, para no esperar un clic que no puede existir.
34. Como guitarrista, quiero que las acciones del diálogo (cambiar sonido, volumen, restablecer) se puedan deshacer con ⌘Z, igual que el resto de ediciones de la canción.
35. Como guitarrista, quiero que usar «Usar como predeterminado» no se pueda deshacer con ⌘Z pero no afecte a ninguna canción ya configurada, para que lo global no cambie lo que ya tengo.
36. Como guitarrista, quiero que la rejilla y el diálogo sigan el estilo oscuro del resto de la aplicación y no ocupen una ventana enorme, para configurarlo cómodo con un compás de hasta 16 huecos.
37. Como guitarrista, quiero que el diálogo avise cuando no hay cuadrícula, para saber que debo analizar o definir el tempo antes de configurar el clic.

## Implementation Decisions

- **Ajustes del clic por canción.** Es un conjunto de huecos, cada uno con sonido y volumen, más el número de pulsos por compás y de subdivisiones de la cuadrícula a los que corresponde. Se guarda en el mismo fichero de análisis que el resto de la canción, como un bloque opcional. Un fichero antiguo sin ese bloque sigue abriéndose y suena como hoy.
- **Hueco del compás.** Un hueco es una posición de la cuadrícula dentro de un compás (pulsos por compás × subdivisiones por pulso). La configuración se repite en todos los compases de la canción. Cada hueco tiene un sonido de un conjunto cerrado (Clic, Madera, Cencerro, Pitido, Silencio) y un volumen en % de 0 a 100.
- **Acento.** No existe como concepto propio: es un hueco con otro sonido y/o volumen. No hay regla fija de «octava aguda» ni de «pulso 1 acentuado».
- **Valores por defecto.** Pulsos: Clic al 80 %. Subdivisiones: Silencio, con 45 % de volumen para cuando se activen. Con eso, una canción sin ajustes suena como el metrónomo actual.
- **Sonidos de serie.** Se sintetizan en código, sin archivos ni licencias. No se permite cargar archivos propios (se puede añadir después sin romper el formato, porque el sonido se guarda por nombre).
- **Preferencia global.** Se guarda en las preferencias de la aplicación con la misma estructura que los ajustes de una canción. Una canción sin ajustes propios la usa. El botón «Usar como predeterminado» copia a ella lo que muestra el diálogo, y «Restablecer» copia la preferencia global a la canción. Si la preferencia global no encaja con la cuadrícula de la canción (distintos pulsos o subdivisiones), se ajusta con la misma regla que al cambiar la cuadrícula.
- **Cambio de cuadrícula.** Al cambiar pulsos por compás o subdivisiones, la rejilla se redimensiona conservando las casillas que siguen existiendo en su posición; las nuevas toman los valores por defecto.
- **Reproducción.** El clic suena en cada hueco con sonido distinto de Silencio mientras se reproduce, tras el inicio de la canción, igual que hoy el pulso. Su volumen es independiente del volumen general y del botón de silencio del vídeo. El botón del clic de la barra lo activa y desactiva por completo.
- **Exportación.** El diálogo de exportar gana una casilla «Incluir el clic», desactivada si no hay cuadrícula. El audio del clic se genera a partir de la cuadrícula y de los ajustes, y se coloca en el tiempo del vídeo exportado: sigue a la imagen, de modo que a velocidad distinta de 100 % los clics caen en cada hueco del vídeo ya ralentizado. Se mezcla con el audio del vídeo (o es el único audio si el vídeo no tiene) en la misma pasada de ffmpeg de la exportación. Respeta el tramo exportado (inicio y fin). Sus volúmenes son los de la configuración, no el volumen general de la barra.
- **Interfaz.** Nuevo diálogo «Ajustes del clic», accesible desde Reproducción → «Ajustes del clic…» y desde el botón del clic de la barra. Contiene la rejilla de casillas (subdivisiones agrupadas bajo cada pulso), el editor de la casilla elegida (sonido, volumen en casilla numérica, «Probar»), los atajos «Aplicar a todos los pulsos» y «Aplicar a todas las subdivisiones», y los botones «Restablecer» y «Usar como predeterminado». Volúmenes en casillas numéricas, sin deslizadores.
- **Historial.** Los cambios de los ajustes del clic de una canción entran en el historial de deshacer/rehacer. «Usar como predeterminado» no, porque no cambia ninguna canción.
- **Glosario.** Ya añadidos los términos **Clic** y **Hueco del compás** en `CONTEXT.md`.

## Testing Decisions

- **Qué hace buena una prueba:** comprueba comportamiento externo (qué suena y cuándo, qué queda guardado, qué sale en el vídeo exportado), no detalles internos. Mismo criterio que los PRD anteriores.
- **Puntos de prueba, de más alto a más bajo, reutilizando los existentes:**
  1. **Interfaz sin pantalla (prior art: `tests/test_ui.py` y `tests/test_menus_layout.py`):** abrir el diálogo desde el menú y desde el botón de la barra; elegir una casilla, cambiar su sonido y volumen y comprobar que se guardan en la canción; atajos de aplicar a pulsos/subdivisiones; «Restablecer» y «Usar como predeterminado»; deshacer y rehacer; casilla «Incluir el clic» del diálogo de exportar (desactivada sin cuadrícula).
  2. **Lógica pura del clic (prior art: `tests/test_grid.py` y `tests/test_chords.py`):** de cuadrícula y ajustes a la lista de disparos (instante, sonido, volumen) para un tramo; huecos en silencio no disparan; no hay disparos antes del inicio de la canción; ajuste de la rejilla al cambiar pulsos o subdivisiones conservando lo existente; preferencia global como respaldo.
  3. **Almacén (prior art: pruebas de guardar/cargar):** guardar y cargar los ajustes del clic sin pérdida; cargar un fichero antiguo sin ellos; reanalizar o corregir la cuadrícula los conserva y ajusta.
  4. **Exportación (prior art: `tests/test_export.py`, con el vídeo de tono):** exportar con el clic a velocidad 100 % y a otra velocidad, y comprobar que el audio resultante tiene picos de energía en los instantes esperados del vídeo exportado (a la velocidad de la imagen); con y sin audio original; con tramo (inicio y fin); sin la casilla, el audio no cambia.
- **Validación a mano pendiente:** cómo suenan realmente los cuatro timbres frente a la guitarra, la comodidad de la rejilla con compases de 16 huecos, y la sincronía audible del clic con el metrónomo visual en un vídeo real ralentizado.

## Out of Scope

- Cargar archivos de sonido propios.
- Patrones distintos por compás (el clic se repite igual en todos los compases de la canción).
- Cuenta atrás o compases de entrada antes del inicio de la canción.
- Detectar o corregir el tempo (ya lo hace la cuadrícula).
- Efectos de sonido sobre el clic (reverb, ecualización, paneo).
- Elegir el dispositivo de salida de audio del clic.
- Exportar el clic como un archivo de audio aparte.

## Further Notes

- El clic acompaña siempre a la imagen: al exportar a menos de 100 % el clic es más lento junto con el vídeo, y no se mantiene al tempo original. Es una decisión consciente para que coincida con el metrónomo visual.
- La rejilla de 16 casillas por compás es el caso extremo; un compás de 4/4 con corcheas son 8, y es lo más habitual.
- El clic de hoy (seno de 1500 Hz y 30 ms) se conserva como el sonido «Clic» para que lo que ya suena no cambie.
