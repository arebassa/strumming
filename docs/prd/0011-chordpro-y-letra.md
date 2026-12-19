# PRD: Letra de la canción y exportación en ChordPro

Estado: listo para implementar (`ready-for-agent`). Archivo local, igual que los PRD anteriores. Sustituye al PRD 0010 (cifrado). Vocabulario: `CONTEXT.md` (**Letra**, Sección, Cuadrícula, Tramo de acorde). Diseño cerrado en una
sesión de preguntas y con prototipos del panel que se aprobaron paso a paso. Sin ADR: fácil de revertir y poco sorprendente.

## Problem Statement

La app tiene los acordes y los compases de una canción, pero lo que quiero para tocar una canción es lo de siempre en un cancionero:
la letra con los acordes encima de las sílabas donde cambian, en un formato que entiendan otros programas (ChordPro). La app conoce los
acordes y los compases, pero no tiene sitio donde guardar la letra ni sabe escribirla con los acordes dentro.

## Solution

Un panel **Letra** en la ventana principal con un único área de texto libre para toda la canción, que se guarda con ella. Un botón
«Pegar acordes» inserta, debajo del cursor y sin borrar nada, los acordes de la sección que elija (en línea, `[C]  [G]`, para escribir la
letra encima, o como rejilla `| C | G |`), envueltos en su directiva ChordPro (`{start_of_verse: Verso}` … `{end_of_verse}`). La cabecera
(`{title}`, `{time}`, `{tempo}`) es texto normal del propio área. La ventana «Exportar letra…» exporta
exactamente ese texto, con vista previa, «Copiar» y «Guardar como .cho».

## User Stories

1. Como guitarrista, quiero un sitio dentro de la app para escribir la letra de la canción, para tenerla junto a los acordes.
2. Como guitarrista, quiero que la letra se guarde con la canción y vuelva al abrirla, para no perderla.
3. Como guitarrista, quiero escribir y pegar texto libremente en un único área, para no depender de una estructura rígida.
4. Como guitarrista, quiero que al abrir el área por primera vez ya traiga la cabecera (`{title}`, `{time}`, `{tempo}`) como texto normal, para
   que sea ChordPro desde el principio.
5. Como guitarrista, quiero poder editar o borrar la cabecera, para que sea mía.
6. Como guitarrista, quiero que la app no corrija sola la cabecera si luego cambio el tempo, para que no cambie nada de lo que escribí.
7. Como guitarrista, quiero elegir una sección y pulsar «Pegar acordes», para añadir sus acordes sin escribirlos.
8. Como guitarrista, quiero que «Pegar acordes» no borre ni sustituya nada de lo escrito, ni siquiera con texto seleccionado.
9. Como guitarrista, quiero que el esqueleto se inserte en líneas propias debajo de la línea del cursor, sin partir una línea.
10. Como guitarrista, quiero elegir cuántos compases lleva cada línea al pegar (2 por defecto), para adaptarlo a las frases.
11. Como guitarrista, quiero pegar los acordes «en línea» (`[C]  [G]`), para escribir la letra entre ellos.
12. Como guitarrista, quiero pegarlos como «rejilla» (`| C | G |`), para las partes instrumentales.
13. Como guitarrista, quiero que el bloque pegado vaya envuelto en su directiva (`start_of_verse`, `start_of_chorus`, `start_of_bridge`,
    `start_of_grid`), con el nombre de la sección, para que sea ChordPro válido.
14. Como guitarrista, quiero que «Estribillo» use `chorus` y «Puente» use `bridge`, y el resto `verse`, para que los programas lo traten bien.
15. Como guitarrista, quiero que no se repita un acorde seguido dentro de una línea si no cambia, para que el esqueleto marque solo cambios.
16. Como guitarrista, quiero que un compás con dos acordes deje los dos en orden, para ver el cambio.
17. Como guitarrista, quiero que el desplegable de sección no cambie el texto, para que no parezca que se borra.
18. Como guitarrista, quiero que con la letra vacía el panel lo diga y el archivo salga con la cabecera, para saber qué obtendré.
19. Como guitarrista, quiero que «Pegar acordes» esté desactivado, con el motivo, si no hay cuadrícula, acordes con nombre o secciones.
20. Como guitarrista, quiero ver un resumen (compases de la sección, líneas escritas), para orientarme.
21. Como guitarrista, quiero que «Exportar letra…» exporte en ChordPro, sin otros formatos que sobren.
22. Como guitarrista, quiero que «ChordPro» exporte exactamente el texto del área, para no encontrar sorpresas.
23. Como guitarrista, quiero «Copiar» y «Guardar como .cho» con un nombre propuesto («<vídeo> - acordes.cho»), para sacarlo rápido.
24. Como guitarrista, quiero poder exportar la letra aunque no haya cuadrícula ni acordes con nombre, mientras haya una canción abierta.
25. Como guitarrista, quiero que reanalizar el vídeo conserve la letra, igual que conserva acordes y secciones.
26. Como guitarrista, quiero que el compás por línea y la forma de pegar se recuerden, para no repetirlos.
27. Como guitarrista, quiero que un fichero antiguo sin letra se abra igual.

## Implementation Decisions

- **Modelo:** `Analysis` gana un campo de texto de letra (vacío por defecto), guardado en el fichero de la canción; sin el campo, texto vacío.
  Reanalizar lo conserva. No entra en el historial de deshacer de la app: el propio área de texto deshace lo que se escribe.
- **Dominio (puro):** reglas para la cabecera (título, compás `N/4`, tempo redondeado), para el tipo de directiva según el nombre de la
  sección (estribillo/coro → chorus; puente → bridge; resto → verse) y para el bloque de una sección en línea o como rejilla. Reutiliza el
  cálculo de acordes por pulso (`chord_bars`), con su redondeo y su tolerancia; en línea, un acorde igual al anterior de la misma línea no se repite.
- **Aplicación:** un caso de uso de la letra escribe la cabecera y el bloque de una sección; el guardado del `.cho` pasa por el mismo puerto de
  archivos de texto. La ventana no calcula acordes ni compases.
- **Modo «Letra»:** un modo de trabajo nuevo entre «Nombrar acordes» y «Práctica» (atajo Ctrl+7; Práctica conserva Ctrl+6). Su inspector es solo
  el panel «Letra», que ocupa todo el alto.
- **Panel «Letra»** (vista, sin conocer el análisis): selector de sección, selector «En línea / Rejilla», compases por línea, «Pegar acordes»,
  área de texto y resumen. Un controlador lo une a la canción: carga el
  texto al abrirla, copia cada edición al análisis y guarda con un pequeño retardo.
- **Cabecera:** al abrir una canción sin letra, el área muestra la cabecera como texto normal; no se guarda hasta que se edita. A partir de
  ahí es del usuario y la app nunca la reescribe.
- **Pegar acordes:** nunca sustituye la selección ni parte una línea; se inserta debajo de la línea del cursor (o desde el principio si el área
  está vacía) con una línea en blanco de separación. Desactivado, con el motivo, sin cuadrícula o sin acordes con nombre. Sin secciones se ofrece «Toda la canción» (bloque «Canción»).
- **Exportar:** la ventana «Exportar letra…» solo exporta ChordPro (el cifrado `| G | C |` del PRD 0010 se retiró). La vista
  previa es el texto de la letra (o la cabecera si está vacía) y se guarda como `.cho`. El formato elegido se recuerda.
- **Ajustes:** compases por línea y forma de pegar se recuerdan, globales (no por sección).
- **Fuera del modelo:** la app no interpreta el texto; no valida ChordPro ni lo vuelve a leer para ajustar nada.

## Testing Decisions

- Un buen test comprueba el texto resultante o el comportamiento visible, no cómo se calcula por dentro.
- **Dominio:** cabecera (compás, tempo redondeado); tipo de directiva por nombre; bloque en línea (con y sin repetidos, compás con dos
  acordes, líneas de 1, 2, 4 compases, última línea corta) y como rejilla; bloques con `N.C.` y `?`.
- **Persistencia:** ida y vuelta con letra, fichero antiguo sin letra, reanalizar la conserva.
- **Ventana (sin pantalla):** pegar con el cursor al final, a mitad de línea, con todo seleccionado y con el área vacía no borra nada; escribir
  actualiza el análisis; cambiar de sección no toca el texto; botón desactivado con motivo; cabecera inicial; exportar en ChordPro da el texto
  tal cual y guarda `.cho`; el selector de formato se recuerda.
- Antecedentes: `tests/test_chord_bars.py`, `tests/test_lyrics_export_ui.py`, `tests/test_sections_ui.py`.

## Out of Scope

- Colocar los acordes sobre las sílabas automáticamente (reparto por tiempo): se descartó por poco fiable; el usuario escribe la letra entre los acordes.
- Letra sincronizada con el vídeo, karaoke, o letra por sección guardada aparte.
- Validar o interpretar el ChordPro, importarlo, o rellenar las secciones sin letra con su rejilla automáticamente.
- Grados (Nashville), tonalidad (`{key}`) y detección de acordes: funcionalidades posteriores. (El PRD 0019 añade los grados con números romanos y la tonalidad de la canción; el `{key}` de ChordPro y la detección de acordes siguen fuera.)
- Una letra en la capa del vídeo exportado.

## Further Notes

- Los prototipos del panel fueron desechables y no se conservan; este documento recoge sus decisiones.
- El valor de «compases por línea» se simplificó a un único ajuste recordado en lugar de uno por sección.
