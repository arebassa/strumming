# PRD: Saltos de reproducción, ayuda de atajos y atajos en los tooltips

Estado: implementado (fases en `docs/issues/0004-saltos-y-ayuda-de-atajos.md`; falta la validación a mano). **Rediseñado después**: los seis botones de texto se sustituyeron por «ir al principio» y dos botones con el salto elegible (ver «Rediseño del transporte» al final). Archivo local, igual que los PRD anteriores. Vocabulario del glosario (`CONTEXT.md`): **Superposición**, **Clic**, **Cuadrícula**, **Rasgueo**, **Inicio de la canción**.

## Problem Statement

Para practicar un pasaje necesito moverme por el vídeo con rapidez, y hoy solo puedo ir al rasgueo anterior o siguiente (←/→), arrastrar la barra de posición o hacer clic en la línea de tiempo. No hay una forma de «volver 5 segundos» o «adelantar un segundo» con un clic o una tecla. Además, la ayuda de atajos es un cuadro de texto escrito a mano, apelmazado e ilegible, que se desfasa en cuanto cambia un atajo; y los tooltips de los botones escriben el atajo a mano, así que a veces falta o es erróneo.

## Solution

Seis botones de salto junto al play, `−5 −1 −0,5 [▶] +0,5 +1 +5`, con atajos de teclado sobre las mismas flechas (⌥ para 1 s, ⇧ para 5 s, ⌥⇧ para 0,5 s) y como acciones del menú Reproducción. Una ayuda de atajos con formato profesional (una tarjeta por menú, teclas dibujadas y búsqueda) que se genera a partir de las acciones del menú, y tooltips que añaden automáticamente el atajo real de la acción a la que corresponde cada botón. Una sola fuente de verdad: las acciones.

## User Stories

1. Como guitarrista, quiero botones de retroceso de 0,5, 1 y 5 segundos, para volver a escuchar el pasaje que acabo de tocar sin perder el sitio.
2. Como guitarrista, quiero botones de avance de 0,5, 1 y 5 segundos, para saltar un tramo que ya domino e ir más rápido.
3. Como guitarrista, quiero los botones a ambos lados del play, ordenados de mayor a menor salto hacia el centro, para encontrarlos sin pensar.
4. Como guitarrista, quiero que los botones de salto sean pequeños y se lean (`−5`, `+0,5`), para que la franja de transporte no se llene.
5. Como guitarrista, quiero que un salto no baje de 0 ni pase del final del vídeo, para no quedarme en un instante inexistente.
6. Como guitarrista, quiero que el salto se mida en segundos del vídeo original, aunque lo vea ralentizado, para que «1 s» signifique lo mismo en cualquier velocidad.
7. Como guitarrista, quiero que los saltos funcionen en pausa y reproduciendo, para ajustar el punto de la misma manera en los dos casos.
8. Como guitarrista, quiero atajos de teclado para los saltos sobre las flechas con modificadores (⌥ = 1 s, ⇧ = 5 s, ⌥⇧ = 0,5 s), para saltar sin soltar el teclado.
9. Como guitarrista, quiero que ← y → sigan siendo rasgueo anterior y siguiente, para no perder lo que ya uso.
10. Como guitarrista, quiero que los atajos de salto no actúen mientras escribo en un cuadro de texto (como el nombre de un acorde), para no mover el vídeo al editar el texto.
11. Como guitarrista, quiero los saltos también como acciones del menú Reproducción, para encontrarlos y ver su atajo allí.
12. Como guitarrista, quiero que los saltos no hagan nada si no hay vídeo abierto, para que no fallen ni den avisos.
13. Como guitarrista, quiero abrir una ayuda de atajos desde Ayuda → «Atajos de teclado…», para consultar qué tecla hace qué.
14. Como guitarrista, quiero abrir esa ayuda con ⌘/, para llegar a ella sin usar el ratón.
15. Como guitarrista, quiero que la ayuda se agrupe en una tarjeta por menú (Archivo, Edición, Modo, Visualización, Reproducción, Ventana), para encontrar lo que busco por tema.
16. Como guitarrista, quiero ver cada atajo dibujado como teclas con borde (⌘ Z, ⇧ ⌘ Z), para leerlo de un vistazo y reconocerlo como en el menú de macOS.
17. Como guitarrista, quiero una caja de búsqueda que filtre por acción o por tecla, para localizar un atajo escribiendo «bucle» o «⌥».
18. Como guitarrista, quiero que la búsqueda avise si nada coincide, para saber que no hay resultado y no que falla.
19. Como guitarrista, quiero una sección «Ratón y línea de tiempo» con los gestos (clic, arrastrar, rueda, doble clic), para conocer lo que no tiene tecla.
20. Como guitarrista, quiero que la ayuda se pueda dejar abierta mientras practico, para consultarla sin cerrarla cada vez.
21. Como guitarrista, quiero cerrar la ayuda con Esc, para no usar el ratón.
22. Como guitarrista, quiero que la ayuda siga el estilo oscuro del resto de la aplicación, para que no desentone.
23. Como guitarrista, quiero que la ayuda se genere desde las acciones del menú, para que nunca muestre un atajo distinto del real ni olvide uno nuevo.
24. Como guitarrista, quiero que las acciones sin atajo no aparezcan en la ayuda, para que sea una lista de teclas y no una copia del menú.
25. Como guitarrista, quiero que el tooltip de cada botón muestre su atajo (por ejemplo «Retroceder 5 s (⇧←)»), para aprender las teclas usando la interfaz.
26. Como guitarrista, quiero que el tooltip de deshacer y rehacer conserve su atajo aunque cambie el texto («Deshacer: borrar cambio de acorde (⌘Z)»), para que no desaparezca al editar.
27. Como guitarrista, quiero que el tooltip cambie solo si cambia el atajo de la acción, para no tener que mantener dos sitios.
28. Como guitarrista, quiero que el botón «Siguiente sin asignar» no lleve el atajo en su texto sino en el tooltip, para que el rótulo sea corto y el atajo salga igual que en el resto de botones.
29. Como guitarrista, quiero que los botones sin acción equivalente (por ejemplo, ajustes de la superposición) conserven su tooltip tal cual, para no inventar atajos que no existen.
30. Como guitarrista, quiero que la ayuda y los tooltips usen los mismos símbolos (⌃ ⌥ ⇧ ⌘ y flechas), para reconocerlos igual en todas partes.
31. Como guitarrista, quiero que no haya dos acciones con el mismo atajo, para que ninguna tecla haga dos cosas.
32. Como guitarrista, quiero que el README explique los saltos y la ayuda, para recordarlos al volver al proyecto.

## Implementation Decisions

- **Saltos.** Una acción de salto que recibe segundos con signo: lee la posición actual en segundos del vídeo original, suma el desplazamiento, la limita a [0, duración] y busca ahí con la misma función de búsqueda que usan el resto de navegaciones. Sin vídeo abierto no hace nada. No altera el bucle ni la reproducción en curso.
- **Botones.** Seis botones de texto (`−5`, `−1`, `−0,5`, `+0,5`, `+1`, `+5`) en la franja de transporte, a cada lado del play, con el salto mayor más lejos del play. Sin icono, con un estilo propio acorde al tema oscuro, sin foco de teclado.
- **Atajos.** ⌥ ← / → para 1 s, ⇧ ← / → para 5 s y ⌥⇧ ← / → para 0,5 s, como acciones del menú Reproducción (nombre «Retroceder N s» y «Avanzar N s»). ← y → sin modificador no cambian. Como el resto de atajos con flechas, los campos de texto los consumen mientras se escribe.
- **Fuente única de atajos.** Cada atajo vive en una acción de menú. La ayuda y los tooltips se derivan de ellas: la ayuda lee todos los menús y lista las acciones con atajo; cada botón ligado a una acción añade su atajo actual al final de su tooltip y se refresca cuando la acción cambia. Los tooltips con texto dinámico (deshacer y rehacer) guardan su texto base aparte, para que el atajo sobreviva a los cambios.
- **Símbolos.** Los atajos se muestran con símbolos de macOS en este orden: ⌃ ⌥ ⇧ ⌘ y la tecla (que se muestra como flecha, ⌫, «Espacio», etc.). Qt «Ctrl» se muestra como ⌘ y «Meta» como ⌃.
- **Diálogo de ayuda.** Diálogo propio no modal, abierto con Ayuda → «Atajos de teclado…» o ⌘/ y cerrado con Esc. Tarjetas por menú en dos columnas, con la caja de búsqueda arriba (filtra por acción, grupo o tecla) y una última tarjeta «Ratón y línea de tiempo» con los gestos, que es el único contenido escrito a mano. Ese formato salió de un prototipo comparado con una lista lateral y una hoja resumen compacta; se eligió el de tarjetas con búsqueda.
- **Botones ligados a acciones.** Abrir, exportar, deshacer, rehacer, reproducir, quitar bucle, panel de opciones, los cinco modos, marcar cambio de acorde, la canción empieza aquí, siguiente sin asignar y los seis saltos. Los demás conservan su tooltip.
- **Documentación.** El README describe los saltos, la ayuda y el origen de los atajos. No hay términos nuevos para el glosario.

## Testing Decisions

- **Qué hace buena una prueba:** comprueba comportamiento externo (a dónde salta el reproductor, qué enseña la ayuda, qué dice el tooltip), no detalles internos. Mismo criterio que los PRD anteriores.
- **Puntos de prueba, de más alto a más bajo, reutilizando los existentes:**
  1. **Interfaz sin pantalla (prior art: `tests/test_menus_layout.py`):** los seis botones existen, ordenados a cada lado del play y con el texto esperado; pulsarlos o disparar sus acciones llama a la búsqueda con la posición correcta; los límites 0 y duración; los atajos son únicos y ← / → no cambian.
  2. **Ayuda generada:** todas las acciones con atajo aparecen en la ayuda con sus teclas reales; las acciones sin atajo no; la búsqueda filtra por acción y por tecla y avisa si no hay resultado; cambiar el atajo de una acción se refleja en el tooltip y, al reabrir, en la ayuda.
  3. **Tooltips:** cada botón ligado termina en el atajo de su acción; deshacer y rehacer lo conservan cuando cambia su texto; el texto del botón «Siguiente sin asignar» no lleva atajo.
- **Validación a mano pendiente:** el aspecto de los botones de salto en la franja con tu pantalla real, la comodidad de los atajos con modificadores en el teclado, y que los atajos no choquen con los de macOS o del sistema.

## Out of Scope

- Atajos personalizables por la persona usuaria (rebinding).
- Saltos configurables (otros valores distintos de 0,5, 1 y 5 s) o un selector de salto.
- Saltar por compases o por tramos de acorde (ya se puede ir a un compás o a un tramo desde sus listas).
- Reproducción a pasos, cámara lenta fotograma a fotograma o saltos que se repitan al mantener la tecla.
- Imprimir o exportar la ayuda de atajos.
- Traducir los símbolos de las teclas a otras plataformas (la aplicación es solo para macOS).

## Further Notes

- «Rehacer» muestra el atajo que da el sistema (⇧⌘Z en macOS); en las capturas sin pantalla puede salir distinto porque la plataforma de pruebas no es macOS.
- Los atajos de salto reutilizan las flechas con modificadores para no ocupar teclas nuevas y conservar ← / → para los rasgueos, que son lo que más se usa al navegar.
- La ayuda no es modal a propósito: se abre y se deja a un lado mientras se practica.

## Rediseño del transporte (posterior)

Los seis botones de texto se veían recargados y no había forma de ir al principio. Ahora la franja es `⏮  [⏪ 1 s ▾]  (▶)  [⏩ 1 s ▾]`:

- **Ir al principio:** botón `⏮` (y acción «Ir al principio» del menú Reproducción, atajo `Inicio`). Va al inicio del bucle si hay uno marcado y, si no, al principio del vídeo. En un campo de texto, `Inicio` mueve el cursor y no el vídeo.
- **Saltos:** retroceder y avanzar son botones con icono y el tamaño del salto escrito; la flechita abre un menú con 0,25 · 0,5 · 1 · 2 · 5 · 10 s. **Cada botón tiene su propio valor** (por ejemplo, −5 s y +0,5 s) y se recuerda entre sesiones; por defecto 1 s. El tooltip dice solo «Retroceder 5 s».
- **Atajos:** no cambian (⌥ = 1 s, ⇧ = 5 s, ⌥⇧ = 0,5 s); son independientes del tamaño elegido en los botones. Siguen limitados a [0, duración] y a segundos del vídeo original.
- Las historias 1 a 4 (botones de 0,5, 1 y 5 s, ordenados, con rótulo `−5`) quedan sustituidas por esto; el resto (límites, segundos del original, pausa y reproduciendo, sin vídeo, teclado, menú) sigue vigente.
