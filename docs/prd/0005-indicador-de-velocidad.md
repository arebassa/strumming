# PRD: Indicador de velocidad — saber a qué velocidad suena el vídeo

Estado: implementado (fases en `docs/issues/0005-indicador-de-velocidad.md`; falta la validación a mano). Ampliado el 2026-12-17: la pastilla pasa de enlace a desplegable de las velocidades en caché (historias 10 y 39 a 48). Archivo local, igual que los PRD anteriores. Vocabulario del glosario (`CONTEXT.md`): **Superposición**, **Clic**, **Cuadrícula**, **Velocidad en caché**.

## Problem Statement

Mientras reproduzco el vídeo no veo en ningún sitio a qué velocidad va. La casilla de «Velocidad» solo se ve en el modo Ralentizar, y además no dice lo que suena: en modo Calidad el vídeo sigue a la velocidad del archivo ya renderizado hasta que pulso «Aplicar velocidad», así que puedo poner 60 % en la casilla y seguir oyendo el 100 % sin darme cuenta. Practico creyendo que voy lento y no es así. Tampoco el vídeo exportado dice a qué velocidad está.

## Solution

Dos indicadores de la velocidad **real** que suena. Una pastilla en la franja de transporte, junto al tiempo, visible en todos los modos: gris a 100 %, en ámbar si es otra, y con un aviso «· 75 % pendiente» cuando la casilla pide una velocidad que aún no se ha aplicado. Y una etiqueta sobre el vídeo (`60 %`, o `60 % → 75 %` con una pendiente), que es un tercer elemento de la superposición con los mismos ajustes que el metrónomo y los acordes, configurable en «Ajustes de la superposición…» y que se puede incluir en el vídeo exportado con su casilla.

## User Stories

1. Como guitarrista, quiero ver durante la reproducción a qué velocidad suena el vídeo, para saber si estoy practicando lento o a tempo.
2. Como guitarrista, quiero que el indicador muestre la velocidad real con la que suena y no la de la casilla, para no fiarme de una velocidad que aún no he aplicado.
3. Como guitarrista, quiero una pastilla junto al tiempo en la franja de transporte, para mirar siempre en el mismo sitio donde ya miro el tiempo.
4. Como guitarrista, quiero que la pastilla sea visible en todos los modos de trabajo, para no tener que ir a Ralentizar a comprobarlo.
5. Como guitarrista, quiero que la pastilla sea gris y discreta a 100 %, para que no distraiga a velocidad normal.
6. Como guitarrista, quiero que la pastilla se pinte de ámbar cuando la velocidad no es 100 %, para notar el cambio de un vistazo.
7. Como guitarrista, quiero que la pastilla avise «· 75 % pendiente» cuando he pedido otra velocidad y no la he aplicado, para saber que debo pulsar «Aplicar velocidad».
8. Como guitarrista, quiero que el aviso de pendiente solo exista en modo Calidad, para no ver un aviso en modo Rápido donde la casilla se aplica al instante.
9. Como guitarrista, quiero que la pastilla refleje al instante los cambios de la casilla, de modo, de «Aplicar velocidad» y al abrir otro vídeo, para que nunca diga algo desfasado.
10. Como guitarrista, quiero que un clic en la pastilla me deje cambiar la velocidad desde donde la veo: elegir una que el vídeo ya tenga renderizada o, para una nueva, ir al modo Ralentizar.
11. Como guitarrista, quiero un tooltip en la pastilla que diga la velocidad con la que suena y la pedida sin aplicar, para entender qué significa cada número.
12. Como guitarrista, quiero una etiqueta con la velocidad sobre el vídeo, para verla mientras miro la mano que rasguea.
13. Como guitarrista, quiero que la etiqueta solo aparezca cuando la velocidad no es 100 %, para que no estorbe a velocidad normal.
14. Como guitarrista, quiero que la etiqueta aparezca también cuando hay una velocidad pendiente aunque suene al 100 %, para enterarme de que he pedido otra.
15. Como guitarrista, quiero que la etiqueta diga `60 % → 75 %` con una velocidad pendiente, para ver de qué a qué va a pasar al aplicarla.
16. Como guitarrista, quiero que la etiqueta use un color de acento (ámbar) cuando no es 100 % y el color normal de texto cuando lo es, para distinguirlo.
17. Como guitarrista, quiero la etiqueta en una pestaña propia «Velocidad» de «Ajustes de la superposición…» junto a Metrónomo y Acordes, para configurarla igual que los otros.
18. Como guitarrista, quiero que el diálogo use pestañas, una por elemento, para que quepan tres elementos sin un diálogo enorme.
19. Como guitarrista, quiero que las pestañas sigan el estilo oscuro de la aplicación, para que no desentonen.
20. Como guitarrista, quiero elegir si la etiqueta se muestra, para quitarla si me molesta.
21. Como guitarrista, quiero elegir la posición de la etiqueta en una cuadrícula de nueve posiciones y que por defecto sea abajo a la derecha, para que no choque con el metrónomo (arriba a la izquierda) ni con los acordes (arriba a la derecha).
22. Como guitarrista, quiero arrastrar la etiqueta sobre el vídeo a donde quiera, como el metrónomo y los acordes, para colocarla a mano.
23. Como guitarrista, quiero que, con el ratón encima del vídeo, se vea tenue la etiqueta aunque ahora no se dibuje (velocidad normal), para poder colocarla.
24. Como guitarrista, quiero ajustar el tamaño, la opacidad y el margen de la etiqueta, el fondo oscuro y el color del texto, para que se lea bien sobre cualquier vídeo.
25. Como guitarrista, quiero que el aspecto de la velocidad sea independiente del de los otros elementos, para ajustar cada uno sin tocar los demás.
26. Como guitarrista, quiero una opción «Mostrar también a velocidad normal (100 %)», desactivada por defecto, para ver siempre la etiqueta si quiero confirmar que funciona.
27. Como guitarrista, quiero una opción «Avisar de la velocidad pendiente de aplicar», activada por defecto, para poder quitar el aviso si no lo quiero.
28. Como guitarrista, quiero elegir el color del acento cuando no es 100 %, para adaptarlo a mi gusto o al vídeo.
29. Como guitarrista, quiero que la etiqueta no tenga ajuste de destello, porque no es un evento, para no tener ajustes sin sentido.
30. Como guitarrista, quiero que mis ajustes de la etiqueta se recuerden entre sesiones, como los del resto de la superposición.
31. Como guitarrista, quiero que «Restablecer» del diálogo devuelva también la etiqueta a sus valores por defecto, para empezar de cero.
32. Como guitarrista, quiero una casilla «Velocidad» en el diálogo de exportar, junto a las del metrónomo y los acordes, para decidir si el vídeo lleva la etiqueta.
33. Como guitarrista, quiero que la casilla de exportar parta de lo que tengo en los ajustes de la superposición, para no repetir la elección cada vez.
34. Como guitarrista, quiero que la etiqueta exportada diga la velocidad con la que se exporta (por ejemplo `50 %`) y que nunca tenga una velocidad pendiente, para que sea siempre verdad.
35. Como guitarrista, quiero que al exportar a 100 % no salga la etiqueta, salvo que haya activado «Mostrar también a velocidad normal», para que el vídeo no lleve un `100 %` inútil.
36. Como guitarrista, quiero que la etiqueta se dibuje con el mismo código en pantalla y en el vídeo exportado, para que se vea igual en los dos.
37. Como guitarrista, quiero que añadir la etiqueta no cambie el metrónomo ni los acordes del vídeo exportado, para no estropear lo que ya funciona.
38. Como guitarrista, quiero que el README y el glosario expliquen el indicador y la etiqueta, para recordar cómo funcionan al volver al proyecto.
39. Como guitarrista, quiero que la pastilla sea un desplegable con el 100 % y las velocidades que este vídeo ya tiene renderizadas, para cambiar de una a otra sin ir a Ralentizar ni acordarme de cuáles tengo.
40. Como guitarrista, quiero que la lista vaya de la velocidad más rápida a la más lenta y que la que suena ahora salga marcada, para ubicarme de un vistazo.
41. Como guitarrista, quiero que la lista solo incluya los renderizados hechos con la calidad de procesado actual, para que lo que elijo sea lo que «Aplicar velocidad» cargaría.
42. Como guitarrista, quiero que la lista se lea de la caché cada vez que abro el desplegable, para que no esté desfasada si he renderizado una velocidad nueva o he vaciado la caché.
43. Como guitarrista, quiero que elegir una velocidad se aplique al momento, sin pulsar «Aplicar velocidad», para cambiar con un clic.
44. Como guitarrista, quiero que el cambio mantenga el mismo punto de la canción, para seguir donde estaba.
45. Como guitarrista, quiero que, si sonaba, siga sonando tras el cambio (con un pequeño corte mientras carga el archivo) y que, si estaba en pausa, siga en pausa, para no tener que volver a pulsar play.
46. Como guitarrista, quiero que la casilla de Ralentizar pase a la velocidad elegida, para que no quede una velocidad «pendiente» que no he pedido.
47. Como guitarrista, quiero una última entrada «Otra velocidad…» que me lleve a Ralentizar, para renderizar una velocidad que aún no tengo.
48. Como guitarrista, quiero que la pastilla solo se despliegue cuando puede cambiar la velocidad (modo Calidad, con vídeo, sin una tarea larga en curso, sin recortes sin aplicar y fuera de la Práctica) y que, si no, siga llevando a Ralentizar, para que no me ofrezca algo que no va a hacer.

## Implementation Decisions

- **Velocidad real y pendiente.** La velocidad real es la del archivo cargado en modo Calidad y la de la casilla en modo Rápido (tiempo real). La pendiente es la de la casilla cuando difiere de la real, solo en modo Calidad, y se vacía al aplicarla o al volver a 100 %. Ese par es la única información que comparten la pastilla y la etiqueta.
- **Pastilla de la franja.** Un botón pequeño junto al tiempo con la velocidad real y, si procede, el aviso de pendiente. Sin foco de teclado. Se pinta en ámbar cuando la velocidad real no es 100 %. Se actualiza en cada cambio de la casilla, del modo, de «Aplicar velocidad», al abrir un vídeo y con cada actualización de la superposición. Un clic abre el desplegable de las velocidades en caché (ver más abajo) o, cuando no puede cambiar la velocidad, cambia al modo Ralentizar. Esta pastilla no es configurable ni se exporta.
- **Pastilla desplegable (2026-12-17).** El desplegable ofrece el 100 % (el original, que no se renderiza), las velocidades que el vídeo ya tiene en la caché con la calidad de procesado actual y la que suena ahora (aunque ya no esté en la caché), de la más rápida a la más lenta y con la actual marcada, y al final «Otra velocidad…», que lleva a Ralentizar. La lista son pasos de 1 % dentro del rango de la casilla y se lee de la caché al abrir el desplegable. Elegir una velocidad carga ese archivo en el mismo punto de la canción, sin «Aplicar velocidad», y deja la casilla de Ralentizar en ese valor; si sonaba sigue sonando y si estaba en pausa sigue en pausa. Si la velocidad elegida ya no está en la caché, o ha empezado una tarea con el desplegable abierto, lo dice en el mensaje del pie y no cambia nada. El desplegable solo existe cuando puede actuar: modo Calidad, con vídeo, sin tarea larga en curso, sin recortes sin aplicar y fuera de la Práctica; en cualquier otro caso la pastilla es el enlace a Ralentizar de antes. Renderizar una velocidad nueva sigue siendo cosa de Ralentizar.
- **Cambiar de archivo conserva el punto (2026-12-17).** Al probar el desplegable con el reproductor real se vio que, al cambiar a otro archivo de vídeo, el reproductor descartaba la posición pedida antes de que el archivo cargase y el vídeo empezaba en el segundo 0 (también al terminar «Aplicar velocidad» en mitad de la canción). Ahora la posición se pide cuando el archivo está cargado; mientras carga, el punto de la canción es el pedido.
- **Tercer elemento de la superposición.** Con los mismos campos que los otros dos: mostrar, esquina (por defecto abajo a la derecha) y posición libre arrastrada, y aspecto propio (tamaño, opacidad, margen, fondo, color del texto). Sin destello; el elemento declarativo del diálogo admite no tener destello. Tres ajustes propios: mostrar también a 100 % (desactivado), avisar de la pendiente (activado) y color si no es 100 % (ámbar).
- **Regla de dibujo.** El texto es la velocidad real en porcentaje, con una flecha y la pendiente cuando hay y el aviso está activo. No se dibuja a 100 % sin pendiente salvo con «mostrar también a velocidad normal». Con un fondo activado, el recuadro lleva un borde del color de acento cuando la velocidad no es normal. El color del texto es el de acento si no es 100 % y el normal si lo es.
- **Arrastre y vista previa.** La etiqueta se arrastra igual que los otros recuadros, y el orden de captura deja el último dibujado encima. Con el ratón sobre el vídeo, si no se dibuja, se muestra tenue una muestra para colocarla.
- **Diálogo de ajustes con pestañas.** «Ajustes de la superposición…» pasa de tarjetas en fila a una pestaña por elemento (Metrónomo, Acordes, Velocidad), con el tema oscuro de la aplicación. Se descartaron la disposición en tres tarjetas en fila (ancha) y la de una banda para la velocidad (distinta de las otras dos) tras compararlas en una maqueta.
- **Exportación.** El diálogo de exportar gana la casilla «Velocidad», que parte de la configuración y decide si el vídeo lleva la etiqueta. La etiqueta exportada usa la velocidad de la exportación, sin pendiente. El mismo dibujo que en pantalla.
- **Documentación.** El glosario describe la superposición con tres elementos y el README explica pastilla, etiqueta, ajustes y exportación.

## Testing Decisions

- **Qué hace buena una prueba:** comprueba comportamiento externo (qué texto muestra, dónde se dibuja, qué sale en el vídeo exportado), no detalles internos. Mismo criterio que los PRD anteriores.
- **Puntos de prueba, de más alto a más bajo, reutilizando los existentes:**
  1. **Interfaz sin pantalla (prior art: `tests/test_menus_layout.py`, `tests/test_overlay_drag.py`):** la pastilla muestra la velocidad real y la pendiente, el estilo ámbar y el modo Rápido; el clic va a Ralentizar; la etiqueta se dibuja solo cuando toca y respeta «mostrar»; el diálogo tiene tres pestañas y los ajustes de la velocidad cambian la configuración sin tocar la de los otros; se arrastra y se guarda; un valor corrupto se descarta.
  2. **Reglas de texto:** velocidad normal sin etiqueta, con pendiente, con el aviso desactivado y con «mostrar siempre».
  3. **Exportación (prior art: `tests/test_export.py`):** el diálogo ofrece la casilla y parte de la configuración; un fotograma con 50 % lleva la etiqueta abajo a la derecha y uno a 100 % no; exportar desde la ventana con la casilla marcada y sin marcar difiere solo en la esquina de la etiqueta.
- **Desplegable (2026-12-17):** reglas puras de la lista (sin pantalla); qué velocidades hay en la caché (con una caché de prueba, incluido un renderizado de verdad con ffmpeg); la pastilla sin pantalla (qué ofrece, qué hace elegir, cuándo no se despliega y el enlace de antes); y con el reproductor real, que elegir una velocidad conserva el punto, sigue sonando si sonaba y queda en pausa si estaba en pausa (prior art: `tests/test_video_frame.py`).
- **Validación a mano pendiente:** el aspecto de la etiqueta sobre un vídeo real y con distintas luces, la legibilidad del ámbar sobre fondos claros, que la pastilla no apriete la barra de posición con avisos largos, y (desplegable) el aspecto de la flecha y el corte al cambiar de velocidad mientras suena.

## Out of Scope

- Cambiar la velocidad desde la etiqueta sobre el vídeo (no es un control). La pastilla sí la cambia, pero solo entre las velocidades ya renderizadas.
- Renderizar una velocidad nueva desde el desplegable (para eso está «Otra velocidad…», que lleva a Ralentizar).
- Atajos de teclado para cambiar de velocidad, y marcar en Ralentizar cuáles velocidades están ya en la caché.
- Mostrar la velocidad pendiente en el vídeo exportado.
- Configurar la pastilla de la franja.
- Medir la velocidad real del reproductor (se usa la del archivo cargado o la de la casilla).
- Un indicador distinto para el modo Calidad frente al modo Rápido.

## Further Notes

- La pastilla y la etiqueta comparten la misma información, pero la etiqueta es parte de la superposición (se arrastra, se configura y se exporta) y la pastilla es un control de la aplicación.
- La etiqueta no sale a velocidad normal por defecto para no ensuciar el vídeo; quien quiera comprobar que funciona tiene «Mostrar también a velocidad normal».
- En la captura de pruebas el visor de vídeo es negro, así que el aspecto real sobre vídeo queda para validar a mano.
- Actualizado el 2026-12-17: la pastilla pasa de enlace a desplegable (historias 10 y 39 a 48; al cambiar de velocidad sonando, sigue sonando desde el mismo punto). Una velocidad que no está renderizada se sigue pidiendo en Ralentizar con «Aplicar velocidad».
