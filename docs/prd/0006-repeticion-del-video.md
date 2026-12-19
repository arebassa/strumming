# PRD: Repetición del vídeo — modo de repetición y bucle solo a mano

Estado: implementado (PRD escrito sobre lo ya hecho y probado; archivo local, como los anteriores). Vocabulario del glosario (`CONTEXT.md`): **Repetición**, bucle, **Tramo**, **Compás**.

## Problem Statement

Quiero practicar repitiendo todo el vídeo, y hoy no puedo: al llegar al final se para. Lo único parecido es seleccionar todos los compases para crear un bucle, que es incómodo. Además, elegir un tramo de acorde en Nombrar acordes creaba siempre un bucle sin forma de evitarlo, y elegir un compás en Ralentizar dependía de una casilla escondida en otro panel. El bucle nacía de formas distintas y a veces sin que yo lo pidiera.

## Solution

Un botón de modo de repetición con tres estados, cada uno con su icono y su color: sin repetir, repetir todo el vídeo y bucle. Sin bucle, un clic alterna entre sin repetir y repetir todo. Al crear un bucle con Mayús+arrastrar el botón pasa solo a «bucle», y un clic en «bucle» lo quita y vuelve al modo de antes. Elegir un compás o un tramo de acorde solo salta al inicio y ya no crea bucles: el bucle nace únicamente con Mayús+arrastrar.

## User Stories

1. Como guitarrista, quiero repetir todo el vídeo en bucle continuo, para practicar sin volver a darle a play.
2. Como guitarrista, quiero un botón único de modo de repetición, para controlarlo desde un solo sitio.
3. Como guitarrista, quiero que el botón tenga un icono distinto por modo, para ver el modo de un vistazo.
4. Como guitarrista, quiero que el icono de «sin repetir» sea gris y tachado, para que parezca apagado.
5. Como guitarrista, quiero que «repetir todo» sea azul y «bucle» ámbar, para distinguirlos.
6. Como guitarrista, quiero tres puntos junto al botón con el activo iluminado, para saber en qué modo estoy y cuál sigue.
7. Como guitarrista, quiero que un clic sin bucle alterne «sin repetir» y «repetir todo», para cambiar rápido.
8. Como guitarrista, quiero que al llegar al final con «repetir todo» el vídeo vuelva al principio y siga sonando, para que sea continuo.
9. Como guitarrista, quiero que el botón pase solo a «bucle» al crear uno con Mayús+arrastrar, para no tener que pedirlo.
10. Como guitarrista, quiero que un clic en «bucle» lo quite y vuelva al modo de antes, para seguir repitiendo todo si ya lo hacía.
11. Como guitarrista, quiero que la tecla L siga quitando el bucle y vuelva al modo anterior, para no aprender nada nuevo.
12. Como guitarrista, quiero que el bucle mande sobre «repetir todo» mientras exista, para practicar un tramo.
13. Como guitarrista, quiero un tooltip que diga qué hace el siguiente clic y, en bucle, a qué modo vuelve, para no tener dudas.
14. Como guitarrista, quiero que el botón esté siempre activo y no solo con bucle, para que sirva de selector de modo.
15. Como guitarrista, quiero que elegir un compás de la lista solo salte a su inicio, para que no me meta en un bucle sin querer.
16. Como guitarrista, quiero que elegir un tramo de acorde (clic, Enter al nombrar, ⌘U) solo salte a su inicio, para que el vídeo siga mientras lo nombro.
17. Como guitarrista, quiero que el único gesto que crea un bucle sea Mayús+arrastrar, para tener una regla simple. *(Actualizado el 2026-12-18, PRD 0017: en la Práctica, el botón «Marcar bucle» / la tecla B crean además un bucle que se guarda como sección.)*
18. Como guitarrista, quiero que desaparezca la casilla «Bucle en el compás elegido», para no tener un ajuste escondido.
19. Como guitarrista, quiero que Marcar acordes no cree bucles al elegir un tramo, para moverme libremente.
20. Como guitarrista, quiero que el glosario defina «Repetición» y diga cómo nace el bucle, para entender el vocabulario.
21. Como guitarrista, quiero que la ayuda de atajos y el README expliquen el botón, para recordarlo.

## Implementation Decisions

- **Modo de repetición.** Tres estados: sin repetir, repetir todo y bucle. Los dos primeros los elige el usuario con un clic. El tercero lo fija la existencia de un bucle de tramo, que tiene prioridad. El modo «repetir todo» se mantiene al entrar y salir de un bucle.
- **Final del vídeo.** Con «repetir todo» y sin bucle, al terminar el medio el reproductor vuelve a la posición 0 y reproduce. Con bucle o sin repetir, se comporta como antes.
- **Botón.** Sustituye al antiguo «Quitar bucle» y queda siempre activo. Tres iconos de las dos flechas que se persiguen: tachado (sin repetir), liso (repetir todo) y con corchetes (bucle). Colores gris, azul y ámbar, más tres puntos que marcan el modo. Se eligió la variante «icono + puntos» frente a solo icono y a icono con texto, por claridad sin ocupar ancho.
- **Bucle solo a mano.** Se elimina la creación automática de bucle al elegir un compás (Ralentizar) o un tramo de acorde (Nombrar). Se retiró también la casilla y un ajuste único que se prototipó y se descartó. La opción «Ver el tramo desde +» se mantiene.
- **Sin persistencia.** «Repetir todo» no se recuerda entre sesiones.
- **Documentación.** Entrada «Repetición» en el glosario, README, y notas de revisión en el PRD 0002 y sus incidencias.

## Testing Decisions

- Pruebas de comportamiento externo sin pantalla, como las del resto de la interfaz: alternar modos, paso automático a «bucle» y regreso al modo anterior, la tecla L, el final del vídeo con y sin repetir, los puntos y colores, y que elegir compás o tramo ya no cree bucle.
- Prior art: pruebas de la franja de transporte y de los modos de trabajo.
- Pendiente de validación a mano: el aspecto del icono y los puntos en la franja, y el comportamiento al final del vídeo con medios reales.

## Out of Scope

- Recordar el modo de repetición entre sesiones.
- Repetir el tramo elegido desde el botón de repetición (se anotó como posible idea).
- Un número de repeticiones o una pausa entre vueltas.
- Cambiar la forma de crear un bucle (Mayús+arrastrar).

## Further Notes

- Durante el diseño se descartó un ajuste «Repetir el tramo al elegirlo» tras comprobar que el bucle manual era suficiente. Queda registrado en el PRD 0002.
