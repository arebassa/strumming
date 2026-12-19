# PRD: Exportar los acordes como cifrado

Estado: **sustituido por el PRD 0011** — la ventana de exportar ya no ofrece el cifrado `| G | C |` como formato; sus reglas de redondeo al pulso se conservan y se usan al pegar acordes en la letra. Estado original: listo para implementar (`ready-for-agent`). Archivo local, igual que los PRD anteriores (el proyecto no tiene gestor de incidencias).
Vocabulario: `CONTEXT.md` (**Cifrado**, Tramo de acorde, Cuadrícula, Sección, Inicio de la canción). Diseño cerrado en una sesión de
preguntas y con un prototipo de la ventana que se aprobó. Sin ADR: la decisión es fácil de revertir y no resulta sorprendente.

## Problem Statement

Marco y nombro los acordes de una canción en la app, pero solo viven dentro de ella: se ven sobre el vídeo y en la lista de tramos. No
puedo sacarlos como texto para tenerlos al lado de la guitarra, pegarlos en notas o mandarlos a alguien. Lo que quiero es la progresión
escrita compás a compás, como se hace en un cifrado: `| G | C | F | G C |`.

## Solution

Una ventana «Exportar acordes…» en el menú Archivo que escribe el **cifrado** de la canción con los nombres de acorde que ya hay, por
compases y por secciones, con vista previa en texto, un botón «Copiar» y otro «Guardar como .txt». Se puede elegir qué secciones
incluir, cuántos compases por línea y, opcionalmente, marcar en qué pulso entra cada acorde de un compás con varios.

## User Stories

1. Como guitarrista, quiero exportar los acordes de la canción como texto, para tenerlos fuera de la app.
2. Como guitarrista, quiero que cada compás salga entre barras (`| G | C |`), para leer la progresión de un vistazo.
3. Como guitarrista, quiero que el nombre se repita en cada compás cuando el acorde no cambia, para que una casilla sea siempre un compás.
4. Como guitarrista, quiero que un compás con dos acordes los liste en orden (`G C`), para ver el cambio dentro del compás.
5. Como guitarrista, quiero poder indicar el pulso en que entra cada acorde (`G . C .`, un hueco por pulso), para saber cuándo cambia.
6. Como guitarrista, quiero que esa indicación esté apagada por defecto, para que el formato por defecto sea el simple.
7. Como guitarrista, quiero que un cambio marcado un poco tarde (0,1 s después del pulso 1) cuente como en el pulso 1, para no ver un
   acorde anterior que casi no suena.
8. Como guitarrista, quiero que un acorde que dura menos de un pulso no aparezca, para que no entren marcas de más.
9. Como guitarrista, quiero que si dos cambios caen en el mismo pulso gane el último, para no ver acordes imposibles.
10. Como guitarrista, quiero que los cambios se redondeen al pulso más cercano, para que encajen en la regla de pulsos.
11. Como guitarrista, quiero que las secciones salgan con su nombre como título, para ver la estructura de la canción.
12. Como guitarrista, quiero que cada aparición de una sección salga por separado (varios «Estribillo»), para reflejar el orden real.
13. Como guitarrista, quiero que los compases que no caen en ninguna sección salgan igualmente, para no perder acordes.
14. Como guitarrista, quiero que una línea no cruce de una sección a otra, para que cada título abra su propia línea.
15. Como guitarrista, quiero elegir 2, 4, 6 u 8 compases por línea (por defecto 4), para adaptarlo a la canción.
16. Como guitarrista, quiero que un compás sin acorde salga como `N.C.`, para ver los silencios.
17. Como guitarrista, quiero que un compás cuyo acorde aún no tiene nombre salga como `?`, para ver qué me falta por nombrar.
18. Como guitarrista, quiero exportar solo las secciones que marque, para llevarme, por ejemplo, el estribillo.
19. Como guitarrista, quiero que por defecto se exporte toda la canción, para el caso común.
20. Como guitarrista, quiero que se cuente desde el compás 1 (inicio de la canción), para no ver compases de antes de que empiece.
21. Como guitarrista, quiero ver el resultado en una vista previa que se actualiza al cambiar las opciones, para saber qué voy a sacar.
22. Como guitarrista, quiero un botón «Copiar» que ponga el texto en el portapapeles, para pegarlo donde quiera.
23. Como guitarrista, quiero un botón «Guardar como .txt» con un nombre propuesto (el del vídeo más «- acordes.txt»), para guardarlo rápido.
24. Como guitarrista, quiero que sin cuadrícula la opción esté desactivada y me diga por qué, para no abrir una ventana vacía.
25. Como guitarrista, quiero que sin ningún acorde con nombre la opción esté desactivada y me diga por qué.
26. Como guitarrista, quiero que sin secciones se exporte igual, sin títulos, para no depender de ellas.
27. Como guitarrista, quiero que desmarcar todas las secciones lo avise y desactive Copiar y Guardar, para no sacar un texto vacío.
28. Como guitarrista, quiero que el texto sea de solo lectura en la ventana, para que lo que veo sea exactamente lo que se copia.
29. Como guitarrista, quiero que las opciones elegidas (compases por línea, pulso) se recuerden, para no repetirlas.

## Implementation Decisions

- **Dominio (puro, sin Qt):** una función que, dada una lista de tramos de acorde con nombre, la cuadrícula en tiempo (inicio de cada
  pulso y de cada compás), las secciones y las opciones, devuelve el cifrado como texto. Reglas: asignar cada acorde a su compás y pulso
  (redondeo al pulso más cercano); un cambio dentro del primer medio pulso del compás cuenta como en el pulso 1; un acorde de menos de un
  pulso se descarta; a igualdad de pulso, el último; un compás sin cambios repite el acorde del anterior; sin acorde = `N.C.`, sin nombre = `?`.
- **Texto:** `| a | b | c |` por línea; varios acordes de un compás separados por un espacio; con «indicar el pulso», un hueco por pulso con
  `.` donde el acorde continúa; título de sección en su propia línea y línea en blanco entre secciones; las líneas no cruzan secciones;
  el último grupo de una sección puede tener menos compases. Nombres de acorde tal cual están escritos en la app.
- **Alcance:** toda la canción o las secciones marcadas, contando desde el compás 1; los acordes anteriores al inicio de la canción se
  ignoran, como en el resto de la app. Sin secciones, sin títulos.
- **Aplicación:** un caso de uso lee la canción y devuelve el texto; el guardado del `.txt` pasa por un puerto de archivos de texto
  (la ventana no escribe en disco directamente), igual que el resto de adaptadores de salida.
- **Interfaz:** entrada «Exportar acordes…» en el menú Archivo, desactivada con motivo en el tooltip sin cuadrícula o sin acordes con
  nombre. Ventana con etiquetas de secciones, desplegable de compases por línea, etiqueta «Indicar el pulso del cambio», vista previa en
  letra monoespaciada de solo lectura, y botones Copiar y Guardar como .txt…. Mismo estilo de etiquetas que el diálogo de exportar vídeo.
- **Ajustes:** compases por línea e indicar el pulso se recuerdan entre sesiones.
- **Fuera del modelo:** no se guarda el cifrado; se calcula cada vez a partir de acordes, cuadrícula y secciones.

## Testing Decisions

- Un buen test comprueba el texto resultante para un caso dado, no cómo se calcula por dentro.
- **Dominio (el seam más alto):** progresión simple; acorde que dura varios compases (se repite); compás con dos acordes con y sin
  pulsos; cambio tardío dentro del medio pulso; acorde de menos de un pulso; dos cambios en el mismo pulso; cambio en un «y» (redondeo);
  `N.C.` y `?`; compases antes del inicio de la canción; líneas de 2, 4, 6, 8; secciones (títulos, repetidas, huecos, sin secciones);
  solo algunas secciones; último grupo corto.
- **Ventana (sin pantalla):** la vista previa cambia con las opciones, Copiar deja el texto en el portapapeles, Guardar escribe el
  archivo con el nombre propuesto, opción desactivada sin cuadrícula o sin acordes con nombre, y todas las secciones desmarcadas.
- Antecedentes: `tests/test_sections_domain.py`, `tests/test_sections_ui.py`, `tests/test_chords.py`.

## Out of Scope

- **Notación Nashville con grados** (`| 1 | 4 | 5 |`): exige conocer la tonalidad, que la app no guarda. (El PRD 0019 añade la tonalidad y los grados con números romanos; la notación Nashville sigue fuera.)
- **Detección automática de la tonalidad y de los acordes** desde el audio: funcionalidades aparte y posteriores. (El PRD 0019 propone la tonalidad a partir de los acordes ya nombrados, no del audio.)
- Marcar subdivisiones dentro del pulso, la duración exacta o los rasgueos en el texto.
- Otros formatos (PDF, ChordPro) y editar el texto en la ventana.
- Incluir el cifrado dentro del vídeo exportado.

## Further Notes

- El prototipo de la ventana fue desechable y no se conserva; este documento recoge sus decisiones.
- No confundir con el cuadro de acordes de la superposición: aquello se dibuja sobre el vídeo, esto es texto.
