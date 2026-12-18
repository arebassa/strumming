# PRD: Caché de ralentización

Estado: listo para implementar (`ready-for-agent`); implementado en la rama `cache-ralentizacion`, pendiente de que lo revise una persona. Archivo local, igual que los PRD anteriores. Vocabulario: `CONTEXT.md` (**Vídeo ralentizado**, **Obsoleto**, **Velocidad en caché**, **Proyecto**). Diseño cerrado en una sesión de preguntas (2026-12-17) y comparado con un prototipo de tres variantes (ver «Further Notes»). Sin ADR: se puede revertir sin coste (una ventana y un fichero de registro junto a la caché) y no cambia ni los nombres ni las claves de lo que ya hay en la caché.

## Problem Statement

Ralentizar deja en la caché del sistema (`~/Library/Caches/strumming`) un vídeo ralentizado por cada velocidad y calidad que pido, de 60 a 150 MB cada uno. Hoy no sé cuáles hay ni cuánto ocupan: lo único que ofrece la app es «Vaciar la caché de ralentización», que los borra todos, también los del vídeo con el que estoy trabajando, y para ver o borrar uno solo tengo que abrir la carpeta en el Finder y reconocerlo por el nombre (el vídeo y la velocidad; la calidad ni aparece). Con unas pocas pruebas ya son 22 vídeos y 2,3 GB. Además, como la caché identifica cada vídeo por su ruta, al mover o renombrar un proyecto sus vídeos ralentizados dejan de servir y se quedan ocupando espacio sin que nada lo diga.

## Solution

Una entrada en Archivo, **«Caché de ralentización…»**, que abre una ventana con todos los vídeos ralentizados de la caché, uno por fila: proyecto, vídeo, velocidad, calidad, tamaño, fecha y estado (**Vigente**, **Obsoleto** con su motivo, o **Sin datos**), y debajo el total y lo que ocupan. Los del vídeo abierto salen arriba y marcados, y el que suena lo dice. Al elegir uno, la ventana enseña la ruta de su carpeta (la del proyecto). Se puede borrar el elegido (o varios), todos o solo los obsoletos, siempre con una confirmación que dice cuántos son y cuánto liberan, y mostrarlos en el Finder; también con clic derecho. Para saber de dónde salió cada uno, Ralentizar anota ahora el origen de cada vídeo ralentizado que renderiza; los que ya había quedan «Sin datos» (salvo los del vídeo abierto, que se reconocen igual que hace el desplegable de velocidades).

## User Stories

1. Como guitarrista, quiero una entrada «Caché de ralentización…» en Archivo, junto a «Vaciar la caché de ralentización», para encontrar lo que ocupa la caché sin salir de la app.
2. Como guitarrista, quiero que esté siempre activa, también sin vídeo abierto, para poder limpiar antes de empezar a trabajar.
3. Como guitarrista, quiero una lista con todos los vídeos ralentizados de la caché, uno por fila, para saber qué tengo.
4. Como guitarrista, quiero ver de cada uno el proyecto, el vídeo, la velocidad, la calidad de procesado, el tamaño, la fecha en que se hizo y su estado, para reconocerlos sin abrir el Finder.
5. Como guitarrista, quiero ver el total de vídeos ralentizados y el espacio que ocupan, para saber cuánto puedo liberar.
6. Como guitarrista, quiero ver cuántos son obsoletos y cuánto ocupan, para decidir si compensa limpiarlos.
7. Como guitarrista, quiero que los vídeos ralentizados del vídeo que tengo abierto salgan arriba y marcados, para encontrar enseguida los míos entre los de otros proyectos.
8. Como guitarrista, quiero que el que suena ahora lo diga («suena ahora»), para no borrarlo sin querer.
9. Como guitarrista, quiero ver la ruta de la carpeta del proyecto del vídeo elegido, para saber de qué proyecto viene aunque lo haya movido.
10. Como guitarrista, quiero que la ruta diga cuándo esa carpeta ya no existe («el vídeo se movió o se borró»), para entender por qué es obsoleto.
11. Como guitarrista, quiero que si he elegido varios de proyectos distintos la ventana lo diga en vez de enseñar una ruta cualquiera, para no confundirme.
12. Como guitarrista, quiero que la ventana se abra con el primer vídeo ya elegido, para ver desde el principio que se puede borrar y de dónde viene.
13. Como guitarrista, quiero poder elegir varios con ⌘ o ⇧, para borrar de una vez los que sobran.
14. Como guitarrista, quiero que sin vídeos ralentizados la ventana lo diga y no deje borrar nada, para no dudar si algo falla.
15. Como guitarrista, quiero que un vídeo ralentizado diga **Vigente** cuando su vídeo sigue siendo el mismo (en el mismo sitio, con el mismo tamaño y fecha), para saber que se reutilizará.
16. Como guitarrista, quiero que diga **Obsoleto · su vídeo ha cambiado** cuando el vídeo cambió de tamaño o de fecha, para saber que ya no se reutilizará.
17. Como guitarrista, quiero que diga **Obsoleto · su vídeo ya no está** cuando el vídeo se movió, se renombró o se borró, para saber que solo ocupa espacio.
18. Como guitarrista, quiero que los vídeos ralentizados hechos antes de que la app anotase su origen digan **Sin datos**, sin inventar un estado ni tratarlos como obsoletos, para no borrar por error algo que quizá sí sirve.
19. Como guitarrista, quiero que los del vídeo abierto se reconozcan aunque sean antiguos (y digan su calidad), porque el desplegable de velocidades ya los ofrece, para que la ventana y el desplegable cuenten lo mismo.
20. Como guitarrista, quiero borrar el vídeo ralentizado elegido (o los elegidos), para quitar solo lo que sobra.
21. Como guitarrista, quiero «Borrar todos», para empezar de cero sin ir fila a fila.
22. Como guitarrista, quiero «Borrar obsoletos», para limpiar de una vez lo que ya no sirve sin tocar lo que sí.
23. Como guitarrista, quiero que «Borrar obsoletos» esté desactivado si no hay ninguno, para no pulsarlo en vano.
24. Como guitarrista, quiero que antes de borrar la app pregunte diciendo cuántos son y cuánto liberan, y recordando que se pueden volver a ralentizar, para decidir con calma.
25. Como guitarrista, quiero que después de borrar la lista y los totales se actualicen y un aviso diga cuántos se borraron y cuánto espacio se liberó, para ver el resultado.
26. Como guitarrista, quiero poder borrar el que está sonando sin que la app se rompa (sigue sonando y la próxima vez que cambie de velocidad se renderiza otra vez), para no tener que parar nada.
27. Como guitarrista, quiero que el desplegable de la pastilla de velocidad deje de ofrecer una velocidad en cuanto se borra, para que no ofrezca lo que ya no está.
28. Como guitarrista, quiero «Mostrar en Finder» (con uno o varios elegidos), para ver el archivo donde está.
29. Como guitarrista, quiero un menú con clic derecho sobre la fila con «Borrar» y «Mostrar en Finder», por si no veo los botones de abajo.
30. Como guitarrista, quiero que «Vaciar la caché de ralentización» siga funcionando como hasta ahora, para no cambiar lo que ya uso.
31. Como guitarrista, quiero que cada vídeo ralentizado nuevo recuerde de qué vídeo salió (su ruta, tamaño y fecha) y con qué calidad, para que la ventana pueda decirme su proyecto y su estado.
32. Como guitarrista, quiero que anotar el origen nunca estropee ni retrase un renderizado (si no se puede escribir, el vídeo ralentizado vale igual y queda «Sin datos»), para no perder trabajo.
33. Como guitarrista, quiero que al mover un proyecto sus vídeos ralentizados pasen a «Obsoleto · su vídeo ya no está», para poder liberar ese espacio.
34. Como guitarrista, quiero que la ventana nunca borre nada fuera de la caché de ralentización (ni mi vídeo, ni mi análisis, ni la caché de la Práctica), para fiarme de ella.
35. Como guitarrista, quiero que todo lo que ya hay en la caché siga valiendo tal cual (mismos nombres, mismas claves), para no tener que volver a renderizar nada al actualizar.
36. Como guitarrista, quiero que borrar quede en el informe de depuración con cuántos y cuánto espacio, como otras acciones sobre mis datos, para poder explicar qué pasó si algo falla.

## Implementation Decisions

- **Concepto.** La ventana lista los **vídeos ralentizados** de la caché de ralentización y dice de cada uno si es **obsoleto** o «sin datos». No es una nueva caché: lee la que ya existe. «Velocidad en caché» (desplegable de la pastilla) y esta ventana cuentan lo mismo del vídeo abierto.
- **Entrada.** «Caché de ralentización…» en Archivo, justo antes de «Vaciar la caché de ralentización» (que se queda como está). Siempre activa. Sin atajo.
- **Ventana.** Un diálogo modal como «Versiones anteriores…»: tabla plana de siete columnas (Proyecto, Vídeo, Velocidad, Calidad, Tamaño, Fecha, Estado), selección de varias filas, total y obsoletos debajo, la ruta de lo elegido, un aviso de lo último que se hizo y los botones **Borrar**, **Borrar todos**, **Borrar obsoletos**, **Mostrar en Finder** y **Cerrar**. Se abre con la primera fila elegida. Es la variante A del prototipo.
- **Orden.** Primero los del vídeo abierto; luego por proyecto (los que no están en ninguno, al final), por vídeo y por velocidad de la más rápida a la más lenta (como el desplegable), y por calidad.
- **Qué dice cada columna.** *Proyecto*: el nombre de la carpeta del proyecto del vídeo (la hija directa de la carpeta de proyectos que lo contiene, la regla que ya existe) o «—» si el vídeo no está en un proyecto o no se sabe. *Vídeo*: el nombre del vídeo según el nombre del archivo, con un punto delante si es el abierto. *Velocidad*: en %. *Calidad*: la etiqueta de la calidad de procesado, o «—» si no se sabe. *Tamaño* y *Fecha*: los del archivo. *Estado*: ver abajo.
- **Estado (reglas puras, sin tocar el disco).** Sin origen: «Sin datos». Con origen: si el vídeo ya no está, «Obsoleto · su vídeo ya no está»; si está pero su tamaño o su fecha (en segundos) no son los de cuando se renderizó, «Obsoleto · su vídeo ha cambiado»; si no, «Vigente». El que suena ahora añade «· suena ahora». Obsoleto = «ha cambiado» o «ya no está»; «Sin datos» nunca cuenta como obsoleto.
- **Ruta.** Bajo la lista, la ruta de la carpeta del vídeo elegido, que es la del proyecto si está en uno («Proyecto: …»; si no, «Carpeta del vídeo: …»). En ámbar y con el motivo si ya no existe o ha cambiado; «desconocida» para «Sin datos»; «La selección abarca N rutas distintas» si hay varias; una ayuda si no hay nada elegido. El tooltip de cada fila da la ruta completa del vídeo (o dice que no se sabe). No hay columna de ruta (ver «Further Notes»).
- **Origen de cada vídeo ralentizado (registro).** Al terminar de renderizar un vídeo ralentizado nuevo, Ralentizar anota de qué vídeo salió: su ruta absoluta (la misma que entra en la clave de la caché), su tamaño, su fecha en segundos y la calidad. El registro es un único fichero junto a los vídeos ralentizados, con una entrada por nombre de archivo; se escribe sin dejarlo a medias y poda las entradas de archivos que ya no están. Anotar es un esfuerzo opcional: un fallo no impide devolver el vídeo ralentizado, que queda «Sin datos». Un registro que falta o no se puede leer equivale a «todo sin datos». Los nombres de archivo y las claves de la caché no cambian, así que lo ya hecho sigue valiendo y no hay migración.
- **Vídeo abierto.** Sus vídeos ralentizados se reconocen sin registro, con la misma clave que usa Ralentizar para cada velocidad y calidad: así los hechos antes del registro salen como «Vigente», con su calidad y su proyecto, y coinciden con lo que ofrece el desplegable de velocidades. Si el registro dice que un vídeo ralentizado salió del mismo vídeo (misma ruta) pero ese vídeo cambió, también cuenta como del vídeo abierto (y es obsoleto).
- **Borrar.** Borra el archivo del vídeo ralentizado y su entrada del registro. Solo borra archivos `.mp4` que estén directamente en la carpeta de la caché de ralentización; nunca nada fuera ni las subcarpetas (la caché de stems de la Práctica no se toca). Uno que ya no está o que no se puede borrar se salta sin error y el aviso lo dice. Después se vuelve a leer la lista del disco. Se puede borrar el que suena: el reproductor ya lo tiene abierto y no se entera; el desplegable lo deja de ofrecer al abrirse.
- **Confirmación.** Pregunta con el número y el tamaño («¿Borrar 5 vídeos ralentizados (413 MB)? Se pueden volver a ralentizar.») y no hace nada si se dice que no. No dice «no se puede deshacer»: se regeneran.
- **Después de borrar.** Un aviso bajo la lista («Borrados 5 vídeos ralentizados · 413 MB liberados»); el aviso desaparece al cambiar los datos por otra acción.
- **Mostrar en Finder.** Revela en el Finder los archivos elegidos con el mismo ayudante que ya usan las demás ventanas; sin nada elegido está desactivado.
- **Clic derecho.** «Borrar» (con el número si son varios) y «Mostrar en Finder».
- **Depuración.** Borrar se anota en el informe de depuración (cuántos y cuánto espacio), como las acciones sobre proyectos.
- **Arquitectura (ADR 0003).** Dominio puro: estados, qué es obsoleto y la lectura del nombre de un vídeo ralentizado (vídeo y velocidad). Aplicación: un caso de uso nuevo que lista y borra (con carpeta de proyectos y vídeo abierto como datos de entrada, y la carpeta de la caché como parámetro, igual que ya hace el caso de uso de ralentizar) y un puerto del registro; el caso de uso de ralentizar anota el origen. Adaptador: el registro en JSON, el único código nuevo que usa `json`. Interfaz: la ventana y la entrada de menú, sin procesos externos salvo el Finder que ya existe. La raíz de composición conecta el puerto con su adaptador. Sin cambios en la CLI.

## Testing Decisions

- **Qué hace buena una prueba:** comprueba comportamiento externo (qué archivos quedan en la caché, qué dice la ventana y qué hace al pulsar), no cómo se calcula por dentro. Mismo criterio que los PRD 0012 y 0015.
- **Puntos de prueba, del más alto al más bajo, reutilizando los existentes:**
  1. **Ventana sin pantalla** (antecedentes: las pruebas del desplegable de velocidades, con una caché de prueba en carpeta temporal, y las de «Versiones anteriores…»): la entrada existe y está activa sin vídeo; la lista enseña lo que hay en la caché con sus datos; se abre con una fila elegida; borrar uno, varios, todos u obsoletos pide confirmación y deja en disco solo lo esperado (la confirmación se simula, sin diálogos reales); no borrar si se dice que no; los botones se activan y desactivan según la selección y los obsoletos; la ruta; el vídeo abierto arriba y marcado; el que suena lo dice; el clic derecho; «Mostrar en Finder» (con el lanzador de procesos simulado).
  2. **Caso de uso con ficheros reales en carpeta temporal** (antecedente: las pruebas de la caché de velocidades): listar con y sin registro; los tres estados y «sin datos»; el vídeo abierto reconocido sin registro y con su calidad; que ralentizar de verdad (con herramientas falsas) deja el origen anotado y reutilizar no lo toca; que un registro corrupto no rompe nada; que borrar no sale de la carpeta de la caché.
  3. **Reglas puras** (antecedente: las de proyectos y calidades): estado según origen y vídeo actual; lectura del nombre del archivo.
  4. **Arquitectura** (antecedente: la prueba de arquitectura existente): el código nuevo de dominio y aplicación no importa interfaz ni `json`.
- **Validación a mano pendiente:** el aspecto de la ventana con datos reales; «Mostrar en Finder» con varios elegidos; borrar el que suena en la app real y comprobar que sigue sonando; mover un proyecto y ver «ya no está»; la lista tras renderizar una velocidad nueva.

## Out of Scope

- La caché de stems de la Práctica (subcarpeta `stems/`): ni se lista ni la borra la ventana ni «Vaciar la caché de ralentización».
- Dar origen a los vídeos ralentizados que ya existían («adoptarlos»), salvo los del vídeo abierto, que se reconocen por su clave.
- Cambiar la clave de la caché (por ejemplo, quitarle la ruta para que mover un proyecto no deje vídeos ralentizados huérfanos): aparcado, porque cambia el nombre de todos los archivos e invalida la caché hecha.
- Detectar que un vídeo copiado a un proyecto deja sin uso los vídeos ralentizados de su original: el original sigue estando y esos vídeos siguen «valiendo».
- Abrir el vídeo o el proyecto desde la ventana, renderizar o cambiar de velocidad desde ella.
- Una columna «Ruta», columnas ordenables o filtros.
- Límite de tamaño, borrado automático o caducidad de la caché.
- Mandar a la papelera: son archivos regenerables, se borran.
- Listar o vaciar la caché desde la línea de comandos.
- Quitar «Vaciar la caché de ralentización» del menú o del panel Ralentizar, aunque ahora se solape con «Borrar todos».

## Further Notes

- Origen: la pregunta «¿cómo veo qué vídeos ralentizados hay en caché?» (2026-12-17), a continuación del desplegable de velocidades en caché (PRD 0005).
- **Prototipo y veredicto.** `prototipos/cache_ralentizacion.py` (desechable, sin commitear, no toca el disco salvo leer la caché con `--reales`) comparaba con los mismos datos tres variantes: **A** tabla plana (como «Versiones anteriores…»), **B** agrupada por vídeo y **C** «limpieza primero» (espacio ocupado y «Borrar obsoletos» arriba, lista por estado). Veredicto: **A**, elegida por Claude mientras la persona dormía («implementa la versión que te apetezca más»): ya es el formato de una ventana que conoce, con 20–30 filas no hacen falta grupos ni secciones, y «Borrar obsoletos» cabe igual entre los botones. Pendiente de que la persona lo confirme; al hacerlo se borra la carpeta `prototipos/`.
- **Ruta.** La variante A del prototipo tenía además una columna «Ruta»; se descartó porque repite el mismo prefijo en todas las filas y, cortada por el medio, no deja ver lo útil. La ruta sale bajo la lista al elegir una fila (y en el tooltip). Añadirla como columna es un cambio pequeño si se prefiere.
- **Con la caché real (2026-12-17):** 22 vídeos ralentizados, 2,3 GB; todos «Sin datos» salvo los del vídeo abierto. Más de la mitad del espacio (9 vídeos, 1,3 GB) eran de «Quan Somrius» (con la S mayúscula), un archivo distinto del abierto, «Quan somrius».
- **Mover un proyecto** es la causa principal de obsoletos: la clave de la caché incluye la ruta del vídeo, así que al moverlo (o renombrarlo) sus vídeos ralentizados dejan de servir. Mover un proyecto fuera de la carpeta de proyectos también hace que su columna «Proyecto» diga «—» hasta que se cambie la carpeta de proyectos en Preferencias.
- Un vídeo copiado a un proyecto vuelve a renderizar sus velocidades (la clave lleva la ruta); en la lista se nota porque salen dos vídeos ralentizados con el mismo nombre y el mismo tamaño.
- Idea aparcada para decidir aparte: una clave de caché sin la ruta (tamaño, fecha y una muestra del contenido) haría que mover o copiar un proyecto reutilice sus vídeos ralentizados.
