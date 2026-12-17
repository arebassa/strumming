# PRD: Nuevo proyecto

Estado: listo para implementar (`ready-for-agent`). Archivo local, igual que los PRD anteriores. Vocabulario: `CONTEXT.md` (**Proyecto**, **Versión anterior**). Diseño cerrado en una sesión de preguntas (2026-12-17); se simplificó varias veces en el curso de ella (ver «Further Notes»). Sin ADR: se puede revertir sin coste y sigue el reparto que ya existe (una carpeta con su vídeo y su análisis con el mismo nombre base).

## Problem Statement

Quiero elegir un vídeo y volver a analizarlo desde cero, también si ya lo había analizado. Hoy no puedo: si al abrirlo el vídeo ya tiene su análisis al lado (o está dentro de un proyecto), la app lo abre directamente con ese análisis y no hay forma de empezar otro. «Analizar» y «Reanalizar» conservan siempre los acordes, el inicio, las secciones, la letra y el clic, así que tampoco sirven. La única salida es copiar el vídeo a mano en Finder, y con vídeos que se llaman igual, «Abrir reciente» y la barra de título no distinguen un proyecto de otro.

## Solution

Una entrada en Archivo, **«Nuevo proyecto…»** (⌘N), como la de cualquier aplicación. Se elige un vídeo con un selector de archivos y sale el mismo diálogo «Crear proyecto» que ya aparece al abrir un vídeo nuevo, en un modo «Nuevo»: un **nombre** editable (que arranca con el del vídeo), la carpeta de proyectos, y Copiar o Mover. Si el nombre ya lo usa otro proyecto, el diálogo lo dice y no deja crear. Si el vídeo elegido ya tiene análisis, el diálogo avisa de que el proyecto nuevo empezará de cero, solo permite copiar el vídeo y exige un nombre que no exista. Crear hace la carpeta con la copia del vídeo, sin análisis, y la app la abre. «Abrir vídeo…» no cambia.

## User Stories

1. Como guitarrista, quiero una entrada «Nuevo proyecto…» en Archivo (⌘N), para empezar un proyecto a propósito, como en cualquier aplicación.
2. Como guitarrista, quiero que esté siempre activa, también sin vídeo abierto, para poder empezar por ahí.
3. Como guitarrista, quiero elegir el vídeo con un selector de archivos que arranque en el vídeo que tengo abierto, para volver a analizarlo con un par de clics.
4. Como guitarrista, quiero que el selector solo ofrezca vídeos de los formatos que admite la app, para no elegir otra cosa.
5. Como guitarrista, quiero que, tras elegir, salga el mismo diálogo «Crear proyecto» que ya conozco, para no aprender otro.
6. Como guitarrista, quiero que el título del diálogo diga que es un proyecto nuevo y nombre el vídeo elegido, para saber qué estoy haciendo.
7. Como guitarrista, quiero un campo «Nombre» que arranque con el nombre del vídeo y pueda editar, para llamar a cada proyecto como yo decida («Gloria – sin ajustar»).
8. Como guitarrista, quiero que el nombre propuesto no se numere por su cuenta, para ver claramente cuándo ya existe.
9. Como guitarrista, quiero que, si ya existe un proyecto con ese nombre, el diálogo diga «Ya existe un proyecto con ese nombre» y no me deje crear, para no pisar nunca un proyecto.
10. Como guitarrista, quiero que un nombre vacío o con caracteres que no valen en una carpeta (`/`, `:`) no me deje crear y diga por qué.
11. Como guitarrista, quiero ver la carpeta donde se creará y poder cambiarla con «Cambiar carpeta…» (se recuerda como la carpeta de proyectos).
12. Como guitarrista, quiero elegir entre Copiar (por defecto, con el tamaño a la vista) y Mover cuando el vídeo es nuevo, igual que al abrir un vídeo nuevo.
13. Como guitarrista, quiero que «Nuevo proyecto…» no tenga «Abrir sin proyecto» (el botón pasa a ser «Cancelar»), porque siempre crea un proyecto.
14. Como guitarrista, quiero que crear deje una carpeta con el nombre elegido y dentro el vídeo con ese mismo nombre, sin ningún análisis, para empezar de cero.
15. Como guitarrista, quiero que el proyecto nuevo se abra solo, con el aviso de pulsar «Analizar», para empezar a trabajar sin buscarlo.
16. Como guitarrista, quiero que el pie diga dónde se creó, para saber dónde está.
17. Como guitarrista, quiero que, si el vídeo elegido ya tiene análisis (al lado o porque está en un proyecto), el diálogo avise de que ya lo tiene y de que el proyecto nuevo empezará de cero, para no llevarme sorpresas.
18. Como guitarrista, quiero que en ese caso el nombre propuesto (el del vídeo) me obligue a escribir otro si ya existe un proyecto con él, para no confundir los dos.
19. Como guitarrista, quiero que en ese caso solo se pueda copiar el vídeo y no mover, para no dejar roto el proyecto de origen ni abandonado su análisis.
20. Como guitarrista, quiero que el proyecto o el análisis de partida no se toquen y poder volver a ellos desde «Abrir reciente», donde se distinguen por el nombre.
21. Como guitarrista, quiero que los dos proyectos sean independientes y no guarden vínculo entre sí, para poder probar sin miedo.
22. Como guitarrista, quiero un aviso, y «Crear» desactivado, si no hay espacio para copiar el vídeo, para no llenar el disco.
23. Como guitarrista, quiero que un fallo a mitad no deje carpetas ni ficheros a medias y que me lo diga, y que siga abierto el proyecto en el que estaba, sin cambios.
24. Como guitarrista, quiero que antes de crear nada la app compruebe que puede cambiar de vídeo (sin recortes pendientes de aplicar ni tarea larga que no se pueda abandonar), para no dejar un proyecto huérfano.
25. Como guitarrista, quiero poder cancelar el selector o el diálogo sin que se cree nada.
26. Como guitarrista, quiero que un vídeo solo en iCloud (sin bajar) no se copie y la app me diga que lo descargue antes.
27. Como guitarrista, quiero que copiar un vídeo grande no deje la ventana pareciendo colgada (cursor de espera y «Creando el proyecto…»).
28. Como guitarrista, quiero que «Abrir vídeo…», «Abrir reciente», arrastrar un vídeo y el diálogo automático de un vídeo nuevo sigan exactamente como hasta ahora (incluida la numeración del nombre), para no perder cómo trabajo con mis vídeos.
29. Como persona que depura, quiero que el informe de depuración recoja la creación del proyecto (vídeo, nombre, si se copió o movió y dónde quedó).

## Implementation Decisions

- **Concepto.** Un proyecto creado con «Nuevo proyecto…» es un proyecto normal: carpeta hija de la carpeta de proyectos con su vídeo; su análisis, cuando exista, tendrá el mismo nombre base. No guarda de qué vídeo ni de qué proyecto salió y no cambia el formato de ningún fichero. Siempre empieza sin análisis, aunque el vídeo elegido ya lo tuviera.
- **Entrada.** «Nuevo proyecto…» en Archivo, antes de «Abrir vídeo…», con el atajo estándar de «Nuevo» (⌘N, hoy sin uso). Siempre activa.
- **Selector.** Selector de archivos de vídeo (mismos formatos que «Abrir vídeo…») que arranca en el vídeo abierto si lo hay. Cancelarlo no hace nada.
- **Diálogo.** Es el diálogo «Crear proyecto» existente con un modo «Nuevo», no un diálogo aparte. El modo automático (al abrir un vídeo nuevo) se queda exactamente como está. En el modo «Nuevo»: título y texto propios; un campo «Nombre» editable por encima de la carpeta de destino; la carpeta y «Cambiar carpeta…» como ahora; Copiar y Mover como ahora, con Mover deshabilitado cuando el vídeo ya tiene análisis o ya está dentro de un proyecto; un aviso cuando el vídeo ya tiene análisis; y los botones «Cancelar» y «Crear proyecto» (sin «Abrir sin proyecto»). «Crear proyecto» solo se activa con nombre válido y no usado y espacio suficiente.
- **Vídeo con análisis.** Se considera que lo tiene si hay un análisis al lado o si el vídeo está dentro de un proyecto con análisis (la misma comprobación que ya existe). El proyecto nuevo nunca lo copia ni lo mueve.
- **Nombre.** Reglas puras en el dominio de proyectos: el nombre propuesto es el del vídeo, sin numerar; el nombre escrito se limpia solo de espacios al borde; se rechaza si queda vacío, si lleva caracteres no válidos en una carpeta o si ya existe una carpeta de proyecto con ese nombre (la comprobación la hace el sistema de ficheros, así que respeta que macOS no distingue mayúsculas). El vídeo del proyecto toma el nombre elegido más su extensión original.
- **Caso de uso.** La capa de aplicación de proyectos gana una operación que, dado el vídeo, la carpeta de proyectos, el nombre y copiar/mover, calcula el plan (carpeta, vídeo destino, tamaño, espacio libre) y crea la carpeta con el vídeo. Se niega con un error de proyecto si la carpeta ya existe, si se pide mover un vídeo con análisis o dentro de un proyecto, o si el nombre no vale (el diálogo lo evita, pero la regla vive también aquí). La creación de un proyecto a partir de un vídeo nuevo al abrirlo (con su numeración y su copia del análisis al mover) no cambia.
- **Todo o nada.** Igual que al crear un proyecto de un vídeo nuevo: si falla la copia o el traslado se deshace todo, incluida la carpeta, y el proyecto abierto no se toca. Sin espacio para copiar, no se crea nada.
- **Orden.** (1) Elegir vídeo; (2) comprobar que se puede cambiar de vídeo; (3) diálogo; (4) crear; (5) abrir el vídeo nuevo por el flujo normal de abrir. Al estar en un proyecto y sin análisis, se abre sin diálogo y con el mensaje de analizar. Si (2) falla no se crea nada; si (4) falla el proyecto actual sigue abierto.
- **Vídeo en iCloud sin bajar.** No se copia: el diálogo no deja crear y dice que hay que descargarlo antes.
- **Recientes y título.** No cambian de mecanismo (muestran el nombre del archivo del vídeo); basta con que el vídeo del proyecto lleve el nombre elegido.
- **Depuración.** La acción se registra en el informe de depuración como las demás acciones de proyectos.
- **Arquitectura (ADR 0003).** Reglas (nombre, ¿existe?, ¿se puede mover?) en dominio o aplicación sin E/S; copiar, mover y medir en los adaptadores de ficheros que ya existen; el diálogo y la entrada de menú en la capa de interfaz, sin procesos externos. Sin puertos nuevos si los actuales bastan.

## Testing Decisions

- **Qué hace buena una prueba:** comprueba comportamiento externo (qué ficheros quedan en disco, qué muestra y qué hace la ventana), no cómo se calcula por dentro. Mismo criterio que el PRD 0012.
- **Puntos de prueba, del más alto al más bajo, reutilizando los existentes:**
  1. **Ventana sin pantalla** (antecedente: las pruebas de proyectos de la ventana y las de apertura de vídeo): la entrada existe, con su atajo, y está activa sin vídeo; elegir un vídeo nuevo abre el diálogo en modo «Nuevo» con el nombre del vídeo y los botones «Cancelar» y «Crear proyecto»; un nombre que ya existe, uno vacío o con caracteres no válidos desactiva «Crear» y lo dice; con un vídeo que ya tiene análisis el diálogo lo avisa, no ofrece Mover y exige otro nombre; crear deja una carpeta con solo el vídeo copiado con el nombre elegido y sin análisis (también si el original lo tenía) y la app abre ese vídeo; el proyecto de origen no cambia y recientes y título distinguen los dos; sin espacio no deja crear; un fallo no deja nada y mantiene abierto el proyecto actual; con recortes pendientes no se crea nada; cancelar el selector o el diálogo no crea nada; el diálogo automático de un vídeo nuevo sigue igual.
  2. **Caso de uso con ficheros reales en carpeta temporal** (antecedente: las pruebas de crear proyecto, falta de espacio y fallo a mitad): crear copiando y moviendo un vídeo nuevo con el nombre elegido; con un original que tiene análisis al lado o está en otro proyecto no se lleva ninguno y no se puede mover; carpeta ya existente se niega; falta de espacio simulada; fallo a mitad que no deja carpeta ni ficheros; el original intacto.
  3. **Reglas puras** (antecedente: reglas de proyecto y nombre numerado): validación del nombre, nombre propuesto, cuándo se puede mover.
  4. **Arquitectura** (antecedente: la prueba de arquitectura existente): el código nuevo de dominio y aplicación no importa interfaz ni archivos comprimidos.
- **Validación a mano pendiente:** el aspecto del diálogo en modo «Nuevo» y la copia de un vídeo grande.

## Out of Scope

- Llevar al proyecto nuevo cualquier análisis (copia del actual, solo la región de la mano o los ajustes del clic): empieza siempre de cero.
- «Abrir sin proyecto» dentro de «Nuevo», y numerar solos los nombres en «Nuevo».
- Compartir un único vídeo entre proyectos (enlaces o clones): cada proyecto tiene su copia.
- Detectar que ya existe un proyecto de ese vídeo (por tamaño, fecha o nombre) y ofrecer abrirlo; solo se impide repetir el **nombre** de un proyecto.
- Una entrada «Abrir proyecto…»: abrir sigue siendo «Abrir vídeo…».
- Guardar de qué proyecto salió el nuevo, o compararlos dentro de la app.
- Un «Empezar de cero» dentro del mismo proyecto (se estudió; se prefirió «Nuevo»).
- Copiar las versiones anteriores o los stems ya separados (la caché va por la ruta del vídeo, así que la Práctica los volverá a separar en el proyecto nuevo).
- Añadir el campo «Nombre» al diálogo automático de un vídeo nuevo.
- Borrar o renombrar proyectos desde la app; migrar en bloque vídeos sueltos a proyectos.
- Una orden en la línea de comandos.

## Further Notes

- Origen: el caso «Gloria in excelsis Deo». Las marcas de acorde de ese proyecto se desplazaron a mano un pulso para cuadrar con los compases; se quiere una pasada limpia (analizar y marcar de nuevo sin ajustes) para estudiar la relación entre acordes y compases antes de decidir cómo ayudar a marcarlos mejor.
- Historia del diseño: se pasó por una entrada «Nuevo proyecto con este vídeo…» con la opción de copiar el análisis, por una detección de «ya existe» por tamaño y fecha, y por la idea de unificar proyecto y vídeo (todo es un proyecto, un vídeo por proyecto). Se descartaron o aparcaron para volver al objetivo: poder elegir un vídeo y analizarlo otra vez desde cero. El modelo final es el de cualquier aplicación (Nuevo con nombre, Abrir) reutilizando el diálogo que ya existe.
- Observaciones aparcadas (no son parte de este PRD): un proyecto puede acabar con varios vídeos (Recortar deja el recortado junto al original, como en «Santa nit»), todos comparten la carpeta «Versiones anteriores», que se lista sin filtrar por vídeo (restaurar una copia de otro vídeo pisaría el análisis equivocado); y un proyecto se define por estar en la carpeta de proyectos, así que cambiar esa carpeta en Preferencias convierte los proyectos en vídeos sueltos y sus versiones dejan de encontrarse.
- Reanalizar dentro del mismo proyecto nunca toca los acordes, el inicio, las secciones, la letra ni el clic; este proyecto nuevo sirve para **aislar** una pasada, no para proteger el trabajo hecho.
- Esta función precede a «Afinar con el audio» (mover cada marca de acorde al ataque donde cambia la armonía), que se probará sobre la pasada limpia.
- Cada proyecto lleva su copia del vídeo, así que el espacio crece con cada proyecto de la misma canción; con los vídeos actuales (decenas de MB) es asumible y el diálogo enseña el tamaño y avisa si no cabe.
