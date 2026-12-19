# PRD: Zoom del vídeo: ampliar una zona para verla (y exportarla) mejor

Estado: implementado y fusionado en `main` (2026-12-19; rama `zoom-del-video`), sin publicar en ninguna versión; probado sin pantalla (también exportando con ffmpeg de verdad); **no se ha visto en la app real**. Diseño cerrado en una sesión de preguntas con la persona que usa la app. Sin ADR: no cambia el formato de ningún archivo ni el análisis, y se puede quitar sin dejar rastro.
Vocabulario: `CONTEXT.md` (Zoom del vídeo, Superposición, Recorte, Práctica).

## Problem Statement

Cuando miro un vídeo para aprender un rasgueo o una posición, lo que me interesa (la mano derecha, el mástil, los dedos) ocupa un trozo pequeño del cuadro, y el vídeo se ve del tamaño que deja la ventana. No puedo acercarme a esa zona: ni al verlo en la app, ni en el vídeo que exporto con la superposición para practicar lejos del ordenador, donde el detalle sigue igual de pequeño.

## Solution

Un **zoom del vídeo**. Elijo una zona con el ratón (mantengo Mayús y arrastro sobre el vídeo, o pulso la lupa y arrastro) y esa zona pasa a llenar el área del vídeo de la ventana. La zona siempre tiene la forma del vídeo, así que lo que marco es lo que veo y lo que se exportará. Con `+` y `−` (y los botones de la botonera flotante del vídeo) acerco y alejo; con `0` o el botón «ver todo» vuelvo al vídeo entero; con la rueda o los dos dedos del trackpad muevo la zona sin salirme del vídeo. La superposición se dibuja sobre lo que veo. El zoom no cambia el vídeo ni su análisis y no se guarda: al abrir otro vídeo o cerrar la app vuelve a «ver todo». Al exportar, una casilla «Con el zoom del vídeo» (marcada por defecto, solo si hay zoom) decide si el vídeo exportado lleva solo la zona ampliada o el vídeo entero.

## User Stories

1. Como guitarrista, quiero elegir una zona del vídeo con el ratón y que esa zona llene el área del vídeo, para ver de cerca la mano o el mástil.
2. Como guitarrista, quiero elegir la zona manteniendo Mayús y arrastrando sobre el vídeo, para acercarme sin soltar el ratón ni buscar un botón.
3. Como guitarrista, quiero un botón con una lupa que active la elección de zona (arrastro y se desactiva solo), para poder hacerlo también sin teclado.
4. Como guitarrista, quiero que el rectángulo que dibujo mientras arrastro tenga siempre la forma del vídeo, para que lo que marco sea exactamente lo que voy a ver (y a exportar) y no se deforme ni se recorte.
5. Como guitarrista, quiero que el rectángulo salga de donde pulso y siga al ratón sin salirse del vídeo, para controlarlo como cualquier selección.
6. Como guitarrista, quiero que un clic de Mayús sin arrastrar (o un arrastre minúsculo) no haga nada, para no acercarme a un puntito por accidente.
7. Como guitarrista, quiero que el zoom máximo sea de 8 veces, para no acabar mirando píxeles sueltos.
8. Como guitarrista, quiero poder elegir una zona dentro de otra ya ampliada, para acercarme más sin pasar por «ver todo».
9. Como guitarrista, quiero acercar y alejar con las teclas `+` y `−` (también `=`), para ajustar el zoom con el teclado.
10. Como guitarrista, quiero que `+` y `−` acerquen y alejen un paso (×1,5) alrededor del centro de lo que veo, para que el zoom no me mueva de sitio.
11. Como guitarrista, quiero que `0` vuelva a ver el vídeo entero, para salir del zoom de un golpe.
12. Como guitarrista, quiero que el zoom no pueda alejarse más del vídeo entero ni acercarse más de 8 veces, y que los botones y entradas de menú se desactiven en esos extremos, para saber cuándo no hay nada más que hacer.
13. Como guitarrista, quiero mover la zona con la rueda del ratón o con dos dedos en el trackpad, para recorrer el vídeo ampliado sin cambiar el zoom.
14. Como guitarrista, quiero que la zona nunca salga del vídeo al moverla, para no ver bordes negros.
15. Como guitarrista, quiero que al mover la zona con la rueda sin zoom no pase nada, para no estropear nada con un gesto despistado.
16. Como guitarrista, quiero que acercar, alejar y «ver todo» aparezcan en la botonera flotante del vídeo, tras una raya, como lupa · − · + · «ver todo», para tenerlos a mano donde estoy mirando.
17. Como guitarrista, quiero que esos botones se muestren y se oculten con la botonera según mi ajuste (siempre, al pasar el ratón, nunca), para que no tapen el vídeo cuando no los quiero.
18. Como guitarrista, quiero que «ver todo» esté desactivado cuando no hay zoom, y que la lupa se vea pulsada mientras espera mi arrastre, para saber en qué estado estoy.
19. Como guitarrista, quiero que los botones tengan una pista con su tecla («Acercar el vídeo (+)»), para aprender los atajos.
20. Como guitarrista, quiero que el menú «Visualización» tenga «Acercar el vídeo», «Alejar el vídeo», «Ver el vídeo entero» y «Elegir la zona del zoom», para encontrarlos también ahí.
21. Como guitarrista, quiero que el zoom de la línea de tiempo (⌘+, ⌘−, ⌘0, ⇧ + rueda) siga siendo independiente, para no confundir un zoom con el otro.
22. Como guitarrista, quiero que la ayuda de atajos explique el gesto de Mayús + arrastrar y el de la rueda, para no tener que recordarlos.
23. Como guitarrista, quiero que la superposición (metrónomo, acordes, velocidad, sección) se dibuje sobre la zona ampliada, en la misma posición relativa, para seguir viéndola con el zoom.
24. Como guitarrista, quiero poder arrastrar los recuadros de la superposición con el ratón como siempre, aunque haya zoom, para colocarlos donde estorben menos.
25. Como guitarrista, quiero que Mayús + pulsar encima de un recuadro de la superposición elija una zona (en vez de coger el recuadro), para que el gesto de zoom funcione en toda la imagen.
26. Como guitarrista, quiero que en «Marcar acordes» el clic sobre el vídeo siga marcando un acorde al pulsar, y que no marque nada mientras elijo una zona (con Mayús o con la lupa), para no ensuciar el análisis.
27. Como guitarrista, quiero que el doble clic sobre el vídeo (fijar el inicio de la canción en Rasgueos) siga como siempre.
28. Como guitarrista, quiero cancelar la elección de zona con Esc (o pulsando otra vez la lupa), para arrepentirme sin cambiar nada.
29. Como guitarrista, quiero que el cursor cambie mientras la lupa espera mi arrastre, para ver que el vídeo está en ese modo.
30. Como guitarrista, quiero que el zoom se conserve al cambiar la velocidad del mismo vídeo (aunque cambie el archivo ralentizado que suena), para comparar velocidades mirando la misma zona.
31. Como guitarrista, quiero que el zoom vuelva a «ver todo» al abrir otro vídeo, para no encontrarme una zona que no es la de esta canción.
32. Como guitarrista, quiero que el zoom no se guarde en el proyecto ni en el archivo del análisis, para que no cambie nada de lo que ya tengo ni de lo que comparto.
33. Como guitarrista, quiero que el zoom no cambie el vídeo original, su análisis, la línea de tiempo ni lo que ven «Marcar la mano de rasgueo» y el análisis, para no alterar los resultados.
34. Como guitarrista, quiero que el vídeo exportado con la superposición lleve solo la zona ampliada cuando hay zoom, para practicar lejos del ordenador viendo el detalle.
35. Como guitarrista, quiero que en el diálogo de exportar haya una casilla «Con el zoom del vídeo», marcada por defecto y visible solo cuando hay zoom, para decidir en cada exportación.
36. Como guitarrista, quiero que sin la casilla marcada el vídeo exportado sea el entero, para exportar lo de siempre sin tener que quitar el zoom.
37. Como guitarrista, quiero que el tamaño del vídeo exportado con zoom siga la regla de siempre (nunca se amplía): el de la zona en píxeles reales, o el «alto máximo» elegido si es menor, para no inflar un vídeo sin ganar detalle.
38. Como guitarrista, quiero que las opciones de tamaño del diálogo se pongan al día con la zona («Original (W×H)» es el tamaño de la zona) al marcar o desmarcar la casilla, para ver qué voy a obtener.
39. Como guitarrista, quiero que la superposición exportada se dibuje sobre el vídeo ampliado igual que en pantalla, para que lo exportado se parezca a lo que veo.
40. Como guitarrista, quiero que el zoom valga también al exportar varias secciones o la subida progresiva (un solo vídeo con varias partes), para no tener dos comportamientos.
41. Como guitarrista, quiero que «Guardar un segmento» y exportar el vídeo recortado no cambien (son del vídeo, sin superposición), para que el zoom no los afecte.
42. Como guitarrista, quiero que al escribir `+`, `−`, `=` o `0` en un campo de texto (la Letra, el nombre de un acorde, un campo numérico) se escriban y no hagan zoom, para poder teclear con normalidad.
43. Como guitarrista, quiero que el zoom se vea suave (sin píxeles gordos) al ampliar, para que merezca la pena.

## Implementation Decisions

- **La zona (dominio, puro):** una zona del vídeo se guarda como una esquina y un lado en fracciones del vídeo; como tiene la forma del vídeo, mide la **misma fracción en ancho y en alto** (1 = el vídeo entero, 1/8 = el máximo). Sin zoom es la zona de fracción 1. Operaciones puras: elegir una zona a partir de un rectángulo dibujado dentro de lo que se ve (componiendo con el zoom actual, de modo que se puede elegir una zona dentro de otra), acercar y alejar un paso (×1,5) alrededor del centro de la zona, mover la zona (sin salir del vídeo) y quitar el zoom. Una elección mínima (menos de un 2 % de lo que se ve) se descarta; el tope de acercamiento (8 veces) y el de alejamiento (el vídeo entero) se aplican siempre.
- **Zona → recorte y tamaño de salida (dominio):** la zona se pasa a un recorte en píxeles del vídeo tal como se ve (ya girado) con tamaño y esquina **pares** (por el 4:2:0 del H.264), siempre dentro del vídeo. El tamaño del vídeo exportado es el de siempre («sin ampliar nunca»: pares, y `alto máximo` solo reduce) pero aplicado al tamaño de la zona en píxeles reales; sin zoom coincide exactamente con el de antes.
- **Vista (`VideoView`):** el vídeo sigue encajado en el área como antes (`video_rect()` sigue siendo «el rectángulo donde se ve el vídeo») y el zoom se aplica **al elemento de vídeo dentro de ese rectángulo**, que lo recorta: lo que queda fuera de la zona no se ve ni se dibuja. Así la superposición, la botonera, el arrastre de recuadros y los recuadros fantasma (todo lo que usa `video_rect()`) funcionan sin cambios sobre la zona ampliada. Al cambiar el tamaño de la ventana o el tamaño nativo del vídeo la zona se vuelve a aplicar. Con zoom se activa el suavizado de la imagen. La vista expone el zoom actual, un aviso de cambio, el modo «lupa» (esperando un arrastre; se desactiva solo al terminarlo, también con Esc) y operaciones para acercar, alejar, quitar y mover.
- **Gestos:** Mayús + arrastrar con el botón izquierdo, o arrastrar con la lupa activa, dibuja el rectángulo (con la forma del vídeo, saliendo del punto pulsado, limitado al área del vídeo) y al soltar aplica la zona. Mayús **gana** al arrastre de un recuadro de la superposición. Mientras se elige zona no se emite el clic del vídeo (el clic sigue marcando en «Marcar acordes» **al pulsar**, como siempre; el doble clic no cambia). Rueda y trackpad mueven la zona cuando hay zoom (con el trackpad, el desplazamiento en píxeles; con la rueda, un paso por muesca) en el sentido en que se mueve el contenido, y no hacen nada sin zoom. No hay ⌥ + arrastrar ni pellizco (futuro).
- **Botonera (`OverlayBar`):** tras una raya, cuatro botones planos con icono blanco como los demás: lupa (con dos estados), alejar, acercar y ver todo (desactivado sin zoom). Nuevos iconos en el estilo de trazo de los demás (lupa, menos, ver todo; el más ya existe). Se muestran y ocultan con la botonera según su ajuste (siempre / al pasar el ratón / nunca). Las pistas llevan la tecla con la misma ayuda que ya usan los demás botones.
- **Menú y teclas:** en «Visualización», «Elegir la zona del zoom» (arma la lupa; sin atajo; sin vídeo en pantalla solo dice «Abre un vídeo primero.»), «Acercar el vídeo» (`+`, `=` y, para el teclado inglés donde el `+` lleva ⇧, `⇧+`), «Alejar el vídeo» (`−`) y «Ver el vídeo entero» (`0`); acercar se desactiva en el tope de 8 aumentos y alejar y ver entero mientras no hay zoom. ⌘+, ⌘−, ⌘0 siguen siendo del zoom de la línea de tiempo. Al armar la lupa la barra de estado dice cómo se usa («Esc cancela») y lo recupera al terminar; Esc la cancela esté donde esté el foco. Las teclas son sin modificador: en un campo de texto se escriben (los campos aceptan el atajo como texto, igual que `B`, `I`, `C`…). La prueba de que ningún atajo se repite sigue en verde.
- **Ayuda de atajos:** dos filas nuevas en «Ratón y línea de tiempo»: elegir la zona (⇧ + arrastrar sobre el vídeo, o la lupa) y mover el zoom (rueda o dos dedos).
- **Ventana:** el zoom se quita al abrir un vídeo (cualquiera, también el mismo desde «Nuevo»); al cambiar de velocidad el mismo vídeo no se toca (la zona va en fracciones, así que vale para el archivo ralentizado). No se guarda en ningún archivo, no entra en el historial de deshacer y no cambia el análisis, la línea de tiempo, «Marcar la mano de rasgueo» ni «Guardar un segmento».
- **Exportar (diálogo y controlador):** el diálogo recibe el zoom actual; si lo hay, enseña la opción «Con el zoom del vídeo» (la «casilla» de las historias: un interruptor de sí/no como los demás del diálogo, marcado por defecto; sin zoom no existe) y las opciones de tamaño pasan a hablar de la zona al marcarla («Original» = zona en píxeles reales; solo se ofrecen alturas menores). La casilla desmarcada exporta el vídeo entero con el tamaño de siempre. La altura que el diálogo recuerda para la próxima vez es la que la persona eligió, no la que quedó por forzar el tamaño de una zona pequeña. El zoom llega al caso de uso de exportar (una sola parte y varias partes/subida), que lo traduce al recorte y al tamaño de salida; la capa se dibuja a ese tamaño sobre la imagen entera, igual que antes.
- **ffmpeg:** el recorte se añade a la cadena de filtros antes de acelerar o ralentizar y de escalar (la rotación del vídeo ya se aplica antes: el recorte va en píxeles «como se ve»). Sin zoom, la cadena es exactamente la de antes. El trabajo de exportar (`ExportJob`) gana un recorte opcional.
- **Sin cambios:** formato del JSON del análisis y de los proyectos, versiones, historial, línea de tiempo, Práctica, bucles y secciones, recorte de tramos de tiempo (otro concepto: «Recorte» quita tramos de **tiempo**, el zoom no).

## Testing Decisions

- Un buen test comprueba lo que se ve y se obtiene (qué zona resulta de un arrastre, qué colores hay en la pantalla, qué tamaño y qué píxeles tiene el vídeo exportado, qué hace cada tecla y botón), no cómo se calcula por dentro.
- **Dominio:** elegir una zona a partir de un rectángulo (forma del vídeo en cualquier relación de aspecto, dentro del vídeo, composición con un zoom previo, mínimo y máximo), acercar y alejar (centro, topes, volver al vídeo entero), mover (límites), recorte en píxeles (pares, dentro del vídeo, con vídeos de tamaño impar y girados) y tamaño de salida (igual que antes sin zoom; la zona en píxeles reales; `alto máximo` solo reduce; nunca amplía).
- **Vista sin pantalla (`VideoView` suelta, con un fotograma de prueba de colores):** la zona ocupa el rectángulo del vídeo y lo de fuera de la zona no se ve (se comprueba con píxeles de la captura), también tras redimensionar la ventana y tras cambiar el tamaño nativo; Mayús+arrastrar con eventos de ratón reales elige la zona (en cualquier dirección, limitada al vídeo, con la forma del vídeo), componiendo con un zoom previo; la lupa elige y se apaga; Esc cancela; un arrastre minúsculo no hace nada; no se emite `clicked` al elegir zona pero sí al clic normal; Mayús sobre un recuadro elige zona y sin Mayús lo arrastra; rueda y trackpad mueven con límites y sin zoom no hacen nada; la superposición y los recuadros se colocan sobre la zona (misma posición relativa que sin zoom).
- **Ventana (sin pantalla, con `make_window`):** las teclas `+`, `=`, `−` y `0` (con eventos de teclado reales) acercan, alejan y quitan el zoom; en la Letra y en un campo de texto se escriben y no cambian el zoom; las entradas del menú y los botones se activan y desactivan según el estado; ningún atajo se repite; la ayuda de atajos lista los gestos nuevos; abrir otro vídeo quita el zoom y cambiar de velocidad no; «Marcar acordes» sigue marcando al pulsar y no marca al elegir zona.
- **Exportar:** con un vídeo de prueba de cuatro colores, el vídeo exportado con zoom tiene el tamaño de la zona y solo los colores de la zona, con la superposición dibujada sobre él, a velocidad normal y ralentizada, con un tramo y con varias partes; sin zoom o con la casilla desmarcada es idéntico a antes; el diálogo (la casilla solo con zoom y marcada por defecto, las opciones de tamaño al marcarla y desmarcarla, la altura recordada); la exportación de punta a punta desde la ventana.
- Antecedentes: `tests/test_overlay_drag.py` (la vista y los recuadros), `tests/test_export.py` (exportar con un vídeo sintético), `tests/test_menus_layout.py` (menús y atajos únicos), `tests/test_text_keys.py` (teclas y campos de texto), `tests/test_recorte_ui.py` y `tests/test_icons.py` (iconos), `tests/test_architecture.py`.
- El aspecto (los iconos, el rectángulo de la elección, la suavidad de la imagen ampliada) se ha comprobado en capturas sin pantalla, pero **no se ha visto en la app real**.

## Out of Scope

- Guardar el zoom con la canción o el proyecto (cada vez se empieza en «ver todo»).
- Gesto de pellizco en el trackpad, ⌥ + arrastrar para mover (la «mano») y que la zona siga a la mano del rasgueo.
- Que el zoom llene la pantalla entera del Mac: llena el área del vídeo de la ventana (con «Pantalla completa» el área es la pantalla).
- Que el zoom afecte al análisis, a «Marcar la mano de rasgueo» o a «Guardar un segmento» y al vídeo recortado (son del vídeo, sin superposición).
- Zonas que no tengan la forma del vídeo (rectángulos libres con franjas negras).
- Deshacer o rehacer el zoom con ⌘Z (no es un cambio del proyecto).
- Un indicador del aumento («×2,5») sobre el vídeo.

## Further Notes

- Origen (2026-12-19): «quiero implementar la función de zoom en el video. Quiero seleccionar una zona con el ratón y que esa zona seleccionada ocupe la pantalla. Quiero tener + y − también para hacer zoom». Las preguntas cerraron: alcance (la vista y el vídeo exportado con la superposición), forma de la zona (siempre la del vídeo), gesto (Mayús + arrastrar y la lupa), dónde van los botones (la botonera flotante del vídeo), cómo moverse (rueda y trackpad), que no se guarda y la casilla del diálogo de exportar.
- Actualizado el 2026-12-19 al implementarlo: (1) las opciones de sí/no del diálogo de exportar son «chips» (regla del proyecto: nunca casillas mezcladas con botones), así que «Con el zoom del vídeo» es un chip; (2) las entradas de menú se activan según el estado del zoom y no según haya vídeo (sin vídeo, acercar solo cambia un estado que se quita al abrir el primero); (3) se añadieron la pista de la barra de estado al armar la lupa, Esc en toda la ventana y el zoom en el informe de diagnóstico; (4) con zoom la imagen se suaviza al dibujarla; (5) Mayús + clic sin arrastrar ya no cuenta como clic sobre el vídeo (antes, en «Marcar acordes», marcaba un acorde).
- Los valores de partida que no se discutieron (paso ×1,5, tope 8×, `+`/`=`/`−`/`0` sin modificador, Mayús que gana al recuadro, elección mínima del 2 %) se pueden ajustar sin tocar el diseño.
- Lo que se ve fuera de la zona no se enseña (aunque la ventana tenga sitio): así lo que se marca, lo que se ve y lo que se exporta son lo mismo.
