# PRD: Línea de tiempo — zoom, detalle según el espacio, altura y ocultarla

Estado: implementado (PRD escrito sobre lo ya hecho y probado; archivo local, como los anteriores). Vocabulario del glosario (`CONTEXT.md`): **Compás**, **Tramo**, **Superposición**, bucle.

## Problem Statement

La línea de tiempo (donde se ven «Compás 1, 2…», los rasgueos y los acordes) tenía zoom, pero no lo conocía: solo se anunciaba en una línea de ayuda y no había botones, atajos ni menú. Para ajustar un bucle con precisión necesitaba acercar. Al alejar para ver muchos compases, todo se pintaba con tamaño fijo y se amontonaba: etiquetas «Compás N» solapadas, flechas pegadas, números de pulso ilegibles. Además la altura era fija y no podía ocultarla para dejar sitio al vídeo.

## Solution

Controles de zoom visibles (fila con deslizador, «Ajustar» y «Al bucle», más atajos y menú). La línea de tiempo adapta lo que dibuja al espacio: a menos ancho por compás se quitan subdivisiones, números de pulso y rasgueos, y los números de compás se espacian. La altura se cambia arrastrando el borde superior con el cursor de doble flecha, y un botón junto al volumen oculta toda la zona.

## User Stories

1. Como guitarrista, quiero acercar y alejar la línea de tiempo con botones, para no depender de descubrir la rueda.
2. Como guitarrista, quiero un deslizador de zoom, para elegir el nivel con un gesto.
3. Como guitarrista, quiero un botón «Ajustar» que muestre todo el vídeo, para volver a la vista general.
4. Como guitarrista, quiero un botón «Al bucle» que ajuste la vista al bucle con un margen, para afinarlo con precisión.
5. Como guitarrista, quiero que «Al bucle» esté desactivado sin bucle, para no pulsar algo que no hace nada.
6. Como guitarrista, quiero acercar con ⌘+ (o ⌘=), alejar con ⌘− y ajustar con ⌘0, para hacerlo con el teclado.
7. Como guitarrista, quiero esas acciones en el menú Visualización y en la ayuda de atajos, con su atajo en los tooltips, para encontrarlas.
8. Como guitarrista, quiero que los botones y atajos mantengan fijo el cursor de reproducción al acercar, para no perder dónde estoy.
9. Como guitarrista, quiero que Mayús + rueda haga zoom bajo el puntero y que use el mismo comportamiento que los botones, para que todo sea coherente (la rueda sola desplaza la línea de tiempo; antes era al revés).
10. Como guitarrista, quiero un límite de acercamiento y de alejamiento, para no perderme.
11. Como guitarrista, quiero que la línea de ayuda mencione el zoom con el teclado, para recordarlo.
12. Como guitarrista, quiero que con compases anchos se vea todo (nombre del compás, números de pulso, subdivisiones, flechas), para trabajar con detalle.
13. Como guitarrista, quiero que con compases medios solo se vea el número del compás, sin números de pulso ni subdivisiones, para que no haya ruido.
14. Como guitarrista, quiero que con compases estrechos solo se vean las líneas de compás y los números espaciados (de 1 en 1, de 2 en 2, de 4 en 4…), para que nunca se solapen.
15. Como guitarrista, quiero que los rasgueos pasen a trazos cortos cuando están muy juntos y desaparezcan cuando no caben, para no ver una mancha.
16. Como guitarrista, quiero que lo anterior dependa de la separación real entre rasgueos y no solo del ancho del compás, para que funcione con cualquier subdivisión.
17. Como guitarrista, quiero que un tramo de acorde demasiado estrecho no pinte texto cortado, para ver solo la barra.
18. Como guitarrista, quiero que sin cuadrícula las marcas de segundos se espacien para no solaparse.
19. Como guitarrista, quiero cambiar la altura de la línea de tiempo arrastrando su borde superior, para adaptarla a mi pantalla.
20. Como guitarrista, quiero un asa discreta que no se dibuja hasta pasar el ratón, para que no estorbe.
21. Como guitarrista, quiero que el cursor sea el mismo de doble flecha que el del divisor del panel de opciones, para reconocerlo.
22. Como guitarrista, quiero un doble clic en el asa que vuelva a la altura por defecto, para deshacer un ajuste.
23. Como guitarrista, quiero límites de altura (mínimo y la mitad de la ventana), para no romper el diseño.
24. Como guitarrista, quiero que se recuerde la altura al reabrir, para no ajustarla cada vez.
25. Como guitarrista, quiero que las flechas crezcan con la altura sin tapar la fila de acordes, para aprovechar el espacio.
26. Como guitarrista, quiero que con poca altura se oculten la línea de ayuda y los números de pulso, para que no se amontone.
27. Como guitarrista, quiero un botón para ocultar toda la zona de la línea de tiempo, para dejar todo el sitio al vídeo.
28. Como guitarrista, quiero ese botón junto al volumen en la franja de reproducción, para que siga a la vista cuando la zona está oculta.
29. Como guitarrista, quiero que se oculten juntos la línea de tiempo, su barra, el asa y la fila de zoom, para no dejar piezas sueltas.
30. Como guitarrista, quiero ⌥⌘T y una acción de menú para ocultarla, para hacerlo con el teclado.
31. Como guitarrista, quiero que se recuerde si la dejé oculta, para empezar como terminé.
32. Como guitarrista, quiero que el README y el glosario expliquen todo esto, para recordarlo.

## Implementation Decisions

- **Zoom.** La línea de tiempo expone acercar/alejar con un factor y un instante fijo (por defecto el cursor si está a la vista, si no el centro), ajustar a todo el vídeo y ajustar al bucle (con un 12 % de margen por lado). Mayús + rueda reutiliza lo mismo; la rueda sola (o el gesto horizontal del trackpad) desplaza. Ventana mínima de 1,5 s y máxima la duración (o 3 s).
- **Controles.** Una fila bajo la línea de tiempo con el deslizador (derecha = más zoom) sin etiqueta de texto, con «−» (alejar) y «+» (acercar) a los extremos, «Ajustar» y «Al bucle» a la izquierda de la barra de desplazamiento. De las tres posiciones prototipadas se eligió la fila frente a botones flotantes sobre la línea. «Al bucle» se activa solo con bucle.
- **Acciones.** En Visualización: acercar, alejar, ver todo el vídeo y ajustar al bucle (con su atajo, salvo la última). Los tooltips y la ayuda de atajos los generan sus acciones.
- **Detalle por niveles.** Por ancho de compás en pantalla: ≥ 140 px todo; ≥ 60 px solo número de compás, sin números de pulso ni subdivisiones; ≥ 20 px líneas de compás y números espaciados; menos, igual. Los números de compás se espacian (1, 2, 4, 8…) hasta tener al menos 28 px. Los rasgueos se deciden por la separación entre huecos de la cuadrícula: ≥ 24 px flechas, ≥ 4 px trazos cortos, menos nada. Estos umbrales son orientativos y se ajustaron con un vídeo de prueba; se reajustan en un solo sitio.
- **Altura.** Asa de 6 px sobre la línea de tiempo, sin dibujo salvo una línea azul al pasar el ratón y el cursor de divisor vertical. Arrastrar cambia la altura (mínimo 120 px, máximo la mitad de la ventana); doble clic = 196 px; se guarda al soltar. Se eligió el aspecto «zona invisible» frente a una línea fina, una banda con puntos y una pastilla. Si la ventana se hace más baja, se recorta el máximo. Las flechas escalan con la altura y no tapan la fila de acordes; con menos de 160 px se oculta la línea de ayuda y con menos de 130 px los números de pulso.
- **Ocultar.** Un botón con icono de panel inferior en la franja de reproducción, junto al volumen (se descartaron la barra superior, el asa y la fila de zoom como sitio). Oculta línea de tiempo, barra de desplazamiento, asa y fila de zoom; la franja se queda. Acción de menú y ⌥⌘T; se recuerda.

## Testing Decisions

- Pruebas de comportamiento externo sin pantalla: métodos de zoom (ancla, límites, al bucle), acciones, atajos y tooltips, deslizador, niveles de detalle y modo de rasgueos según ancho, botón de ocultar y persistencia, y arrastre del asa con límites, doble clic y guardado.
- Prior art: pruebas de menús y de la franja de transporte, y de arrastre de la superposición.
- Pendiente de validación a mano: los umbrales de detalle con tu vídeo real y con compases muy estrechos, el aspecto del cursor de doble flecha en macOS y el icono de ocultar junto al volumen.

## Out of Scope

- Pellizco en el trackpad (propuesto, no implementado).
- Ajustar el zoom automáticamente al crear un bucle.
- Un zoom máximo menor de 1,5 s.
- Editar rasgueos o acordes con la línea de tiempo oculta.
- Personalizar los umbrales de detalle desde la interfaz.

## Further Notes

- La altura y el ancho del compás son entradas independientes de la misma lógica de detalle: el ancho decide qué se muestra y la altura decide el tamaño.
