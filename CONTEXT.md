# Strumming

Herramienta para aprender canciones de guitarra: reproduce un vídeo de una guitarra en primer plano a menor velocidad sin alterar el tono, y deduce el patrón de rasgueo cruzando audio y vídeo.

## Language

**Rasgueo**:
Un movimiento completo de la mano de rasgueo sobre las cuerdas, hacia abajo o hacia arriba, suene o no. En el modo **Pulso**, sin vídeo, cuenta como rasgueo cualquier ataque que se oiga en la guitarra (también una nota suelta).
_Avoid_: Strum, golpe, stroke

**Dirección**:
Sentido de un rasgueo: abajo (↓) o arriba (↑). Es **desconocida** (•) cuando no se vio moverse la mano: un ataque que se oye en el audio sin movimiento en el vídeo, o un rasgueo añadido a mano sin elegirle dirección.
_Avoid_: Sentido, orientación

**Rasgueo sonoro**:
Rasgueo en el que la mano toca las cuerdas y se produce sonido, detectable como ataque en el audio.
_Avoid_: Rasgueo tocado, rasgueo activo

**Rasgueo fantasma**:
Rasgueo en el que la mano se mueve pero no toca las cuerdas; hay movimiento en el vídeo y ningún ataque en el audio.
_Avoid_: Rasgueo mudo, rasgueo en falso, fallo

**Cuadrícula**:
División del tiempo del vídeo en pulsos y subdivisiones según el tempo, sobre la que se colocan los rasgueos. El modo **Pulso** tiene la suya, la de su metrónomo, sin vídeo.
_Avoid_: Grid, rejilla, métrica

**Subdivisión**:
Posición de un rasgueo dentro de un pulso de la cuadrícula (por ejemplo "1", "y", "2", "y").
_Avoid_: Tiempo, posición

**Patrón de rasgueo**:
Secuencia ordenada de rasgueos (con su dirección y si son sonoros o fantasma), colocados en subdivisiones de la cuadrícula, que se repite a lo largo de un compás o una sección.
_Avoid_: Ritmo, rasgueado

**Cambio de acorde**:
Instante del vídeo en el que la mano del acorde pasa de un acorde a otro. Se marca sin saber todavía qué acorde es.
_Avoid_: Marca, corte, transición

**Tramo de acorde**:
Espacio entre un cambio de acorde y el siguiente, durante el que suena un mismo acorde. Se le puede asignar un nombre (Am, G, C…) en una pasada posterior a la de marcar los cambios. El nombre `N.C.` significa «sin acorde» (silencio o pausa); lo que hay entre el inicio de la canción y el primer cambio de acorde también cuenta como sin acorde, y el último tramo llega hasta el final del vídeo.
Un tramo que aún no tiene nombre está **sin asignar**; no es lo mismo que `N.C.`, que es un nombre válido y significa «sin acorde».
_Avoid_: Sección, segmento

**Tonalidad**:
La nota base (tónica) y el modo en que está la canción: uno de los siete modos (jónico o mayor, dórico, frigio, lidio, mixolidio, eólico o menor, locrio), p. ej. Sol mayor, La menor, Re dórico. Se guarda con la canción. La app **propone** una a partir de los acordes nombrados (no del audio) y la persona puede corregirla; lo que corrige queda **fijado** y la app ya no la cambia sola.
_Avoid_: Escala (es la lista de notas del modo; la tonalidad dice además cuál es la tónica), Clave, Key

**Grado**:
El lugar que ocupa un acorde en la escala de la tonalidad (la de su propio modo), escrito con números romanos: mayúscula si el acorde es mayor, minúscula si es menor (La menor: i, ii°, III, iv, v, VI, VII7; Sol mixolidio: I, VII, IV). Un ♭ o un ♯ delante marca un acorde cuya raíz no es de la escala. Se calcula con el nombre del acorde y la tonalidad; no se guarda. Un acorde sin nombre, `N.C.` o con un nombre que la app no entiende no tiene grado.
_Avoid_: Nashville o «número de acorde», Función (armónica)

**Plantilla del cuadro**:
El texto, con etiquetas entre llaves (`{current}`, `{grade}`, `{next}`, `{next_grade}`, `{in}`) y texto propio en medio, que dice qué se escribe en el cuadro de acordes de la superposición: `{current}->{next} // {grade}` se escribe «Am->F // vi». Cada línea es una línea del cuadro (la primera grande, las demás pequeñas); una línea cuyas etiquetas no tienen valor no se escribe, y si no queda nada se escribe el nombre del acorde. Es un ajuste de la superposición (no de la canción); por defecto es solo el nombre del acorde.
_Avoid_: Formato, Máscara, Tags

**Parte opcional**:
Lo que va entre `[corchetes]` en una plantilla del cuadro: solo se escribe si todas las etiquetas que lleva dentro tienen valor, así `{current}[->{next}][ // {grade}]` se escribe «Am // vi» en el último acorde (sin siguiente) y no «Am-> // vi». Puede haber varias seguidas y unas dentro de otras; `\[` y `\]` escriben un corchete de verdad.
_Avoid_: Condicional, Bloque opcional

**Sección**:
Tramo de la canción con un nombre que pone la persona (Intro, Verso, Estribillo…). Se crea a mano a partir de un bucle y es **de compases** (un intervalo de compases consecutivos, anclada a ellos: si cambia la cuadrícula, se mueve con ella) o **en segundos** (entre dos instantes, sin depender de ninguna cuadrícula; no tiene compases, así que la Letra no la ofrece). Lo decide el Modo de los bucles con el que se marcó: *Compases* da una sección de compases; *Libre* y *Pulsos*, una en segundos. Un bucle marcado en la Práctica con «Marcar bucle» ya nace como sección, con el nombre provisional «Bucle 1», «Bucle 2»… que la persona cambia cuando quiere. Cada aparición es una sección distinta: el nombre se puede repetir (varios «Estribillo»), no puede cruzarse con otra y puede haber huecos sin sección. Sus extremos se pueden mover arrastrándolos en la franja; al hacerlo **no cambia de tipo**: la de compases sigue saltando de raya en raya, esté el Modo de los bucles que esté, y la de segundos coloca el extremo según el modo en vigor. Se puede ir a su inicio, saltar a la anterior o la siguiente y convertirla en bucle.
_Avoid_: Parte, segmento, bloque, tramo de acorde

**Proyecto**:
Carpeta de una canción que reúne su vídeo y su análisis (el `.strum.json`). Viven todos dentro de la carpeta de proyectos que se elige en los ajustes. Al abrir un vídeo nuevo —fuera de esa carpeta y sin análisis al lado— la app ofrece crear el proyecto, copiando el vídeo (por defecto) o moviéndolo; si el usuario elige «Abrir sin proyecto» el vídeo se abre como siempre, con su análisis al lado. Un vídeo que ya está en un proyecto, o que ya tiene análisis al lado, se abre sin preguntar.
«Nuevo proyecto…» crea un proyecto a propósito a partir de un vídeo cualquiera, también uno que ya tiene proyecto: lleva su propia copia del vídeo y el nombre que se elija (el mismo para la carpeta y el vídeo), que no puede ser el de otro proyecto, y empieza siempre de cero, sin análisis. Así una canción puede tener varios proyectos, independientes entre sí; sirve para volver a analizar sin tocar el trabajo hecho.
_Avoid_: Biblioteca, carpeta de canción, duplicado (el proyecto nuevo no queda ligado al que lo originó), versión (una **Versión anterior** es otra cosa: la copia de seguridad automática dentro de un mismo proyecto)

**Versión anterior**:
Copia de seguridad del análisis de una canción que la app guarda sola mientras se edita (como mucho una cada 2 minutos, y siempre que un cambio haría perder trabajo; se conservan las últimas 60) o justo antes de restaurar otra. Se pueden ver, restaurar (la versión actual se guarda antes, así que restaurar se puede deshacer) y borrar. En un proyecto viven dentro de su carpeta; empiezan de cero al crearlo.
_Avoid_: Backup, copia de seguridad, historial (el historial es deshacer/rehacer)

**Recorte**:
Paso previo al análisis en el que se quita lo que no interesa de un vídeo (el principio, el final o un trozo del medio) para trabajar solo con el resto. Se divide el vídeo en **segmentos** en el cursor de reproducción y se eliminan los que sobran; un segmento eliminado se puede recuperar mientras no se aplique, y dos segmentos contiguos se pueden volver a unir quitando la división que los separa. Al aplicar el recorte se genera un vídeo nuevo, con el nombre y en la carpeta que se elijan (por defecto, el mismo nombre más «recortado» y junto al original); el original no se toca ni se borra, y el vídeo nuevo nunca ocupa el lugar del original ni el de un vídeo que ya tenga análisis. El vídeo recortado se abre al terminar, como cualquier vídeo elegido, y empieza de cero: no hereda el análisis del original. Un segmento también se puede **guardar como vídeo aparte** sin aplicar el recorte: sale igual que el vídeo recortado (con el nombre y en la carpeta que se elijan y con las mismas reglas de nombre), pero la app se queda en el mismo vídeo, con los mismos cortes, para guardar otro segmento a continuación; guardarlo no elimina ni cambia nada. Mientras haya cortes sin aplicar la app no trabaja con ese vídeo (solo se puede recortar), y los cortes no se guardan.
_Avoid_: Edición, cortar, montaje, clip, trozo (un «segmento» no es una Sección ni un Tramo de acorde)

**Letra**:
Texto libre de la canción que se escribe en el panel «Letra» y se guarda con ella. Es una sola área para toda la canción y es ChordPro tal cual: lo que hay escrito es lo que se exporta. Lleva su cabecera (`{title}`, `{time}`, `{tempo}`) como texto normal, creada una vez al abrir el área y que la app nunca reescribe. Los acordes de una sección se añaden con «Pegar acordes» (en línea o como rejilla), que solo inserta y nunca sustituye lo escrito. Esos acordes se calculan por compás: cada cambio se redondea al pulso más cercano (uno que cae en el primer medio pulso del compás cuenta como en el pulso 1), un acorde que dura menos de un pulso no aparece y, si dos cambios caen en el mismo pulso, gana el último; `N.C.` es un compás sin acorde y `?` uno cuyo acorde aún no tiene nombre. Exige cuadrícula.
_Avoid_: Cifrado, karaoke, subtítulos

**Ventana de la letra**:
Ventana aparte que enseña y deja editar la misma Letra que el modo «Letra», para tenerla delante desde cualquier otro modo (p. ej. mientras se practica). Lo escrito en una aparece en la otra al momento. No controla la reproducción.
_Avoid_: Panel flotante, popup, diálogo

**Repetición**:
Qué pasa al llegar al final: *sin repetir* (se para), *repetir todo* (el vídeo vuelve a empezar) o **bucle** (se repite un tramo: uno **temporal**, que se crea con Mayús+arrastrar en la línea de tiempo y no se guarda, o una Sección elegida, que en la Práctica se crea con «Marcar bucle»; elegir un compás o un tramo de acorde solo salta a él, y el bucle manda sobre los otros dos). Quitar el bucle devuelve al modo de antes.
_Avoid_: Loop (salvo «bucle» para el tramo), bucle libre (Libre es un modo de los bucles, no un tipo de bucle)

**Modo de los bucles**:
Cómo se colocan los extremos de un bucle nuevo: *Libre* (donde está la línea de reproducción o donde se suelta el ratón, sin redondear; es el de entrada), *Pulsos* (en el pulso más cercano, un pulso como mínimo) o *Compases* (en la raya de compás más cercana, un compás como mínimo). Lo obedecen los tres gestos que crean un bucle: «Marcar bucle», Mayús+arrastrar en la línea de tiempo y «Guardar el bucle como sección…». *Pulsos* y *Compases* piden cuadrícula: sin ella se aplica *Libre*, y la elección vuelve cuando la hay. Vale para toda la aplicación (no se guarda con la canción) y se recuerda. Solo manda sobre los bucles nuevos: una Sección ya guardada no cambia.
_Avoid_: Imán (pega los cambios de acorde, no los bucles), modo de marcado

**Clic**:
El metrónomo sonoro: un sonido que suena en cada hueco del compás mientras se reproduce el vídeo (y que puede incluirse en el vídeo exportado, a la velocidad de la imagen). No es el metrónomo visual, que se dibuja en la superposición. Cada hueco del compás tiene su propio sonido (Clic, Madera, Cencerro, Pitido o Silencio) y su propio volumen; un «acento» es solo un hueco con otro sonido. Sus ajustes son de cada canción; si no los tiene, se usa la preferencia global. Su volumen no depende del volumen general del vídeo. En el modo **Pulso** suena sin vídeo, con unos ajustes propios del modo (ni de una canción ni la preferencia global).
_Avoid_: Audio del metrónomo, beep, tick

**Hueco del compás**:
Cada posición de la cuadrícula dentro de un compás: pulsos por compás × subdivisiones por pulso (en 4/4 con semicorcheas, 16). Es la unidad a la que se asigna un sonido del clic.
_Avoid_: Slot

**Superposición**:
Lo que se dibuja encima del vídeo: el metrónomo visual (compás y pulso), el cuadro de acordes (con su destello y el acorde siguiente, o todos los acordes del compás con el actual destacado; lo que escribe lo dice su plantilla) y la etiqueta de velocidad (p. ej. «60 %», solo cuando no es la normal). Se ve en pantalla y en el vídeo exportado, con el mismo dibujo. Los tres elementos tienen los mismos ajustes (mostrar, posición, aspecto y detalles; el destello, salvo la velocidad), cada uno los suyos; se arrastran con el ratón sobre el vídeo.
_Avoid_: Capa, overlay, HUD

**Grupo de acordes**:
En la superposición, el acorde actual, el acorde siguiente y los pulsos restantes, colocados juntos alrededor del punto de referencia.
_Avoid_: Cuadro, caja

**Punto de referencia**:
El centro del nombre del acorde actual: lo que la persona coloca sobre el vídeo y no se mueve en toda la canción.
_Avoid_: Ancla, posición del cuadro

**Pulsos restantes**:
Cuántos pulsos faltan para el siguiente cambio de acorde.
_Avoid_: Cuenta atrás

**Secuencia de reproducción**:
Lo que de verdad va a sonar a partir de ahora: la canción de principio a fin; con un bucle activo, el bucle dando vueltas; en un vídeo exportado, los tramos que ese vídeo contiene. De ella salen el acorde siguiente, los pulsos restantes y los compases que vienen.
_Avoid_: Orden de la canción (no es lo mismo cuando hay un bucle)

**Fila del compás**:
Los acordes del compás que suena, una casilla por pulso, con la línea que marca cuánto dura cada uno. Se pueden ver además los compases que vienen (de 1 a 4 en total), uno debajo de otro con los pulsos alineados y el que suena arriba. «Los que vienen» son los de la **secuencia de reproducción**. Puede ir unida al grupo de acordes o suelta.
_Avoid_: Barra, tira de acordes

**Espacio reservado**:
El sitio que ocupa un elemento de la superposición durante toda la canción, el que pide su contenido más grande, se vea o no en ese instante.
_Avoid_: Hueco (es el del compás), margen

**Zoom del vídeo**:
Ampliación de una zona del vídeo para verla mejor (la mano, el mástil): la zona, que siempre tiene la forma del vídeo, llena el área del vídeo y es también la que sale en el vídeo exportado con la superposición. El vídeo original y su análisis no cambian.
_Avoid_: Recorte (quita tramos de tiempo, no una zona de la imagen), Crop, Encuadre

**Ajustes**:
La ventana del engranaje de la barra superior, con una pestaña por cosa configurable de la canción que se está trabajando: la superposición y el clic. Una sola ventana; las entradas de menú «Ajustes de la superposición…» y «Ajustes del clic…» la abren en su pestaña.
_Avoid_: Opciones, configuración, Preferencias (otra cosa)

**Preferencias**:
Lo que vale para toda la aplicación y no para una canción: por ahora, la carpeta donde se guardan los proyectos. Se abren con «Preferencias…» (⌘,), desde el menú de la aplicación; no tienen botón en la barra.
_Avoid_: Ajustes (son los de la canción y la superposición)

**Pasada**:
Una vuelta completa sobre el vídeo con un solo objetivo (verlo, verlo despacio, marcar cambios de acorde, nombrar acordes). Cada pasada produce datos que la siguiente aprovecha; no hay orden ni número fijos.
_Avoid_: Capa, iteración, fase

**Inicio de la canción**:
Instante que el usuario fija como el comienzo real de la canción: pulso 1 del compás 1, arranque del metrónomo y comienzo del primer acorde. Puede ser el segundo 0 del vídeo. Antes de él no se muestra nada; los cambios de acorde anteriores quedan atenuados y no cuentan como tramos. Si no se fija, el inicio es automático (lo primero que ocurre: un rasgueo o un cambio de acorde).
_Avoid_: Compás 1, primer pulso, punto de partida

**Stem**:
Una de las pistas en que se separa el audio de la canción (guitarra, voz, bajo, batería, piano…). Solo se ofrecen los que suenan de verdad en el vídeo. Cada stem se activa o apaga y tiene su propio volumen.
_Avoid_: Pista, canal, instrumento

**Práctica**:
Forma de reproducir pensada para tocar encima: el audio se oye ralentizado en vivo, con solo los stems elegidos, y el vídeo le sigue. No produce datos para otras pasadas; se usa al final, con la canción ya preparada.
_Avoid_: Ensayo, modo lento

**Escalón**:
Velocidad fija dentro de una subida progresiva de la Práctica (p. ej. 70 %), que se repite un número de vueltas antes de pasar al siguiente. Una vuelta es una pasada por el bucle marcado o, si no hay bucle, por la canción entera. En el modo **Pulso** el escalón es un tempo en BPM que dura un número de compases.
_Avoid_: Paso, nivel, etapa

**Vídeo ralentizado**:
El fichero que Ralentizar genera al renderizar un vídeo a otra velocidad, con una calidad de procesado. Vive en la caché del sistema (no en el proyecto ni en el paquete), para no repetir el trabajo, y recuerda de qué vídeo salió.
_Avoid_: Versión (una **Versión anterior** es otra cosa), copia, render, temporal

**Origen (de un vídeo ralentizado)**:
El vídeo del que salió, tal como era al renderizarlo (dónde estaba, su tamaño y su fecha), y la calidad de procesado con la que se hizo. La app lo anota al renderizar; con él se sabe de qué proyecto viene y si el vídeo ralentizado sigue sirviendo. Los vídeos ralentizados hechos antes de anotarlo no lo tienen («sin datos»), salvo los del vídeo abierto, que se reconocen igual que las **Velocidades en caché**.
_Avoid_: Procedencia, metadatos

**Obsoleto**:
Vídeo ralentizado cuyo vídeo original ya no es el mismo (cambió de tamaño o de fecha) o ya no está donde estaba (movido, renombrado o borrado): solo ocupa espacio. Los vídeos ralentizados que se hicieron antes de que la app anotase su origen no se pueden juzgar y se dicen «sin datos»; los demás, mientras su original siga igual, están «vigentes».
_Avoid_: Huérfano, caducado, antiguo (no depende de la edad)

**Velocidad en caché**:
Velocidad a la que el vídeo abierto ya está renderizado, con la calidad de procesado actual: cambiar a ella es inmediato, mientras que cualquier otra obliga a renderizarla antes en Ralentizar (una **Tarea larga**). La pastilla de velocidad las ofrece en un desplegable, junto a 100 % (el original, que no necesita render); al elegir una, el vídeo sigue sonando o en pausa, como estaba, desde el mismo punto de la canción.
_Avoid_: Velocidad cacheada, velocidad guardada, velocidad aplicada (la aplicada es la que suena ahora, esté o no en caché)

**Tarea larga**:
Trabajo que la app hace en segundo plano y tarda lo bastante como para que se note: analizar, renderizar a otra velocidad, crear el vídeo recortado o guardar un segmento, exportar el vídeo con la superposición, preparar los stems, exportar o importar un paquete. Se ve igual todas: una capa oscura sobre el vídeo con un anillo de progreso (el porcentaje real, el nombre de la tarea, la fase y «Cancelar»). Mientras dura, el vídeo se pausa y no se puede usar. Cancelar para de verdad y no deja ficheros a medias. En la interfaz nunca se nombran las herramientas internas (Rubber Band, ffmpeg…).
_Avoid_: Proceso, trabajo, operación

**Pulso**:
Modo de la barra para practicar el sentido del tiempo con la guitarra eléctrica conectada a una **Tarjeta de audio**: la app hace de metrónomo (el **Clic**), oye lo que se toca y enseña dónde cae cada rasgueo respecto al pulso, para tocar sobre él, antes o después. Es el único modo que funciona sin vídeo. Lo que se toca en él se guarda como **Toma**.
_Avoid_: Metrónomo (eso es el sonido, el **Clic**), Ritmo, Práctica (otra cosa: tocar encima de la canción)

**Tarjeta de audio**:
El dispositivo por el que el modo **Pulso** hace sonar el clic y oye la guitarra, conectada directa: entrada y salida son siempre de la misma tarjeta. La app descuenta la latencia de ida y vuelta que la tarjeta declara, y se le puede añadir una corrección en milisegundos.
_Avoid_: Interfaz, micrófono (la primera versión no usa el del Mac)

**Objetivo**:
Dónde debe caer cada rasgueo respecto a su hueco del compás: sobre el pulso (0 ms), antes o después, con un desvío y un margen en milisegundos (de partida 0 ± 15, −30 ± 15 y +30 ± 15). La zona es el desvío del objetivo más o menos el margen; un rasgueo dentro de ella es un acierto. Vale para todos los huecos y para toda la toma.
_Avoid_: Meta, diana

**Desvío**:
Cuánto se adelanta o se retrasa un rasgueo respecto al hueco del compás más cercano, en milisegundos: negativo si cae antes del pulso, positivo si cae después. Es lo que mide el modo **Pulso**.
_Avoid_: Error, offset, desfase (el desfase es el del audio y el vídeo)

**Toma**:
Lo que se toca en el modo **Pulso** desde «empezar» hasta «parar»: el audio de la guitarra y su análisis (cada rasgueo con su hueco y su desvío), con el objetivo, el plan y los ajustes del clic con que se tocó. Se guarda sola al parar, en la **Carpeta de tomas**, y se puede volver a ver y a oír con el clic encima.
_Avoid_: Grabación, sesión, pasada (la pasada es otra cosa: una vuelta sobre el vídeo)

**Carpeta de tomas**:
La carpeta que se elige la primera vez que se toca en el modo **Pulso** y donde viven las **Tomas**. La lista de tomas es lo que hay en ella: lo que se mueva o se borre desde el Finder desaparece de la lista.
_Avoid_: Biblioteca

**Franja de desvío**:
La vista en vivo del modo **Pulso**: un eje de −100 a +100 ms con el pulso en el 0 y la zona del **Objetivo** sombreada, donde cada rasgueo cae como un punto (verde dentro de la zona, naranja fuera) y los antiguos se apagan; con el último desvío en grande.
_Avoid_: Diana, medidor

**Línea de la toma**:
La línea de tiempo del modo **Pulso**: toda la **Toma** de un vistazo, con un punto por rasgueo según su **Desvío**, la mediana cada pocos segundos y una raya con el BPM en cada cambio de **Escalón**. Crece mientras se toca y, al revisar, lleva el cursor y la selección.
_Avoid_: Historial

**Huecos del compás**:
La otra vista del modo **Pulso**: una columna por hueco del compás (1, y, 2, y…) con el **Desvío** de cada compás tocado y la media de cada hueco, para ver si, por ejemplo, las «y» caen más tarde que los pulsos. Tocando enseña los últimos compases; al revisar una **Toma**, el tramo elegido (o toda ella), con un punto por compás y «sin tocar» donde no hubo rasgueo.
_Avoid_: Mapa de calor

**Revisar una toma**:
Abrir una **Toma** de la lista para verla y oírla: su resumen y una tabla por **Escalón**, un cursor que se coloca con un clic en la **Línea de la toma**, un tramo que se elige arrastrando, y la reproducción de la guitarra con el **Clic** regenerado encima. Se puede borrar solo el audio (queda el análisis, que se sigue viendo) o la toma entera.
_Avoid_: Reproducir (oír es solo una parte)
