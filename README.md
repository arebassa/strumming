# Strumming

Aprende canciones de guitarra: reproduce tu vídeo a menor velocidad **sin cambiar el tono** y deduce el
patrón de rasgueo cruzando audio y vídeo. Glosario en `CONTEXT.md`, decisiones en `docs/adr/`,
requisitos en `docs/prd/`, estado en `docs/issues/README.md`.

## Instalación (macOS)
```bash
brew install ffmpeg rubberband python@3.12
/opt/homebrew/bin/python3.12 -m venv venv     # sin punto: macOS oculta los archivos de «.venv» y Qt no los ve
venv/bin/pip install PySide6 opencv-python numpy scipy librosa soundfile pytest
```

## Uso
```bash
./strumming gui "mi video.MOV"            # reproductor
./strumming analyze "mi video.MOV"        # crea «mi video.strum.json» e imprime el patrón
./strumming slow "mi video.MOV" 0.6       # vídeo al 60 % con el tono conservado (modo calidad)
./strumming export "mi video.MOV" -o practica.mp4 --speed 0.6   # el vídeo con la superposición (más abajo)
./strumming clear-cache
venv/bin/pytest
```

En el reproductor: espacio = reproducir, ←/→ = rasgueo anterior/siguiente, Mayús+arrastrar = bucle temporal (sin guardar; en la Práctica, `B` o «Marcar bucle» hacen uno que se guarda),
`L` = quitar bucle, botón de repetición (junto al bucle, con tres puntos que marcan el modo) = sin repetir ↔ repetir todo el vídeo (pasa solo a «bucle» al elegir un tramo; un clic en «bucle» lo quita y vuelve al modo anterior), doble clic = añadir rasgueo, arrastrar una flecha = moverla, clic derecho = editar.
⌥←/⌥→ saltan 1 s, ⇧←/⇧→ 5 s y ⌥⇧←/⌥⇧→ 0,5 s (los mismos saltos están como botones junto al play); con el cursor en un campo de texto (la letra, el nombre de un acorde…) esas flechas son del texto —⇧←/⇧→ seleccionan— y no mueven el vídeo.
**⌘/** abre la lista completa de atajos. Para ver de cerca la mano o el mástil, está el **zoom del vídeo** (`+`, `−`, `0`; más abajo).

Línea de tiempo: la rueda del ratón (o dos dedos en el trackpad) o la barra de abajo la desplazan; Mayús+rueda hace zoom bajo el puntero.
Debajo hay una fila con un deslizador de zoom, **Ajustar** (todo el vídeo) y **Al bucle** (ajusta la vista al bucle, con un margen); los
mismos zooms están en Visualización (⌘+ acercar, ⌘− alejar, ⌘0 todo el vídeo). Cuanto menos sitio hay para un compás, menos se dibuja: se
quitan las subdivisiones y los números de pulso, luego los rasgueos pasan a trazos cortos y después desaparecen, y los números de compás se
espacian para no solaparse. Arrastrar el borde superior de la línea de tiempo (el cursor cambia a doble flecha) cambia su altura (doble clic:
la de por defecto; se recuerda), y el botón junto al volumen (⌥⌘T) la oculta del todo para dar el sitio al vídeo.
Los rasgueos que no se entienden solos dicen qué son al dejar el cursor encima: el punto (•, dirección desconocida: se oyó en el audio pero no
se vio moverse la mano en el vídeo), el fantasma (entre paréntesis y en gris) y los corregidos a mano (✎).

### Modos de trabajo (pasadas)
Una barra arriba (⌘1…⌘5) elige qué ves; cada modo muestra solo sus controles. Arranca en **Rasgueos** y recuerda el último.

| Modo | Para qué |
|---|---|
| **Ver** | Solo vídeo, reproducción, volumen y línea de tiempo |
| **Ralentizar** | Velocidad (calidad/rápido), bucles, lista de compases |
| **Rasgueos** | Analizar, marcar mano, cuadrícula, ajustes en bloque, patrón. Doble clic sobre el vídeo = «el compás 1 empieza aquí» |
| **Marcar acordes** | Clic sobre el vídeo, tecla `C` o el botón grande = cambio de acorde (se pega al **pulso** más cercano mientras el imán ▦ esté activo). El imán también mantiene en su pulso los cambios que se desvían unos milisegundos (menos de 45 ms) cuando la cuadrícula se mueve, al abrir el análisis o al activarlo; los cambios libres más lejanos no se tocan. En la fila «Acordes»: clic = añadir, arrastrar = mover, clic dcho. = borrar, ⌘Z = deshacer. Para afinar uno, los `‹ ›` de la tabla |
| **Nombrar acordes** | Elige un tramo, escribe el acorde (con sugerencias) y Enter: lo guarda y pasa al siguiente (el vídeo salta al inicio del tramo; para repetirlo, Mayús+arrastrar). `N.C.` = sin acorde; ⌘U salta al siguiente sin asignar |

Sobre el vídeo se dibuja el metrónomo visual (compás y pulso) y los acordes (ver «Los acordes sobre el vídeo»). Un tercer elemento, la **etiqueta de velocidad** (abajo a la derecha por defecto), muestra la velocidad *real* con la que suena el vídeo (`60 %`)
cuando no es la normal, y `60 % → 75 %` si la casilla de «Velocidad» pide otra que aún no has aplicado; en la franja de transporte, junto al
tiempo, una pastilla dice siempre la velocidad real (clic: se abre una lista con el 100 % y las velocidades que este vídeo ya tiene renderizadas; elegir una la aplica al momento, en el mismo punto y sonando si sonaba, y «Otra velocidad…» va a Ralentizar para renderizar una nueva). Los tres elementos se configuran en pestañas de «Ajustes…» con los
mismos ajustes (la velocidad sin destello, con «mostrar también a velocidad normal», «avisar de la pendiente» y su color), y la botonera
que aparece al mover el ratón sobre el vídeo. Al exportar, la casilla «Velocidad» dibuja la etiqueta con la velocidad del vídeo exportado.

### Inicio de la canción
Una sola marca, **«🏁 La canción empieza aquí»** (tecla `I`, doble clic sobre el vídeo en Rasgueos, o la bandera «Inicio» de la línea de tiempo, que se arrastra), fija a la vez el pulso 1 del compás 1, el arranque del metrónomo y el comienzo del primer acorde (este último solo si trabajas con acordes). Para vídeos sin pausa previa: **«Al principio del vídeo (0 s)»** o **«En el primer rasgueo»**. En Marcar y Nombrar las tres opciones están en un solo botón con bandera **«Inicio ▾»**. Antes del inicio la superposición no dibuja nada; los cambios de acorde anteriores quedan atenuados («antes del inicio») y no cuentan como tramos. Sin fijarlo, el inicio es automático (bandera discontinua). «Inicio automático» lo quita.

## Calidad de procesado

Ralentizar, Exportar y Analizar son las operaciones lentas. **Archivo → Calidad de procesado** (y el desplegable «Calidad» del
diálogo de exportar, que es la misma opción) elige entre tres niveles; se recuerda entre sesiones y por defecto es **Máxima calidad**.
En la línea de comandos: `strumming slow|analyze … --quality max|balanced|fast`.

| Nivel | Ralentizar (CRF 18) | Exportar (CRF 18) | Analizar |
|---|---|---|---|
| **Máxima calidad** (por defecto) | preset `fast`, fps constante (fotogramas repetidos) | `medium` | OpenCV: el resultado de referencia, idéntico al de siempre |
| **Equilibrado** | `faster`, sin repetir fotogramas | `faster` | seguimiento de la mano con ffmpeg + VideoToolbox |
| **Rápido** | `veryfast`, sin repetir fotogramas | `veryfast` | también la región de la mano con ffmpeg |

Medido con un vídeo HEVC 10 bits 1080p de 84 s: Ralentizar al 50 % 56 → 27 s, Exportar 20 s de vídeo 10,2 → 7,2 s y Analizar
31 → 11 s (Equilibrado); Analizar en Rápido tarda 5 s pero puede elegir otra región de la mano. El CRF no cambia: lo que se
cambia por tiempo es la eficiencia del codificador (archivos algo mayores o diferencias de ~1 dB de PSNR). Cada nivel de Ralentizar
tiene su propio archivo en la caché. En todos los niveles el audio se estira en paralelo a la codificación del vídeo.

## La caché de ralentización

Cada velocidad y calidad que renderizas con Ralentizar queda en `~/Library/Caches/strumming` como un **vídeo ralentizado**, para no repetir el
trabajo. **Archivo → Caché de ralentización…** los lista todos (proyecto, vídeo, velocidad, calidad, tamaño, fecha y estado) con el espacio que
ocupan. El estado es **Vigente** (su vídeo sigue igual), **Obsoleto** (su vídeo ha cambiado o ya no está donde estaba, por ejemplo tras mover el
proyecto: solo ocupa espacio) o **Sin datos** (se hizo antes de que la app anotase de qué vídeo salía; nunca se trata como obsoleto). Los del
vídeo abierto salen arriba, marcados con un punto, y el que suena lo dice; al elegir uno, bajo la lista sale la ruta de su proyecto. Puedes borrar
los elegidos (⌘ o ⇧ para varios), todos o solo los **obsoletos**, y mostrarlos en el Finder (también con clic derecho). Borrar pide confirmación
y no toca tu vídeo ni tu análisis: un vídeo ralentizado se puede volver a renderizar. **Archivo → Vaciar la caché de ralentización** sigue
borrándolos todos sin preguntar.

## Mover un cambio de acorde por pulsos

En la lista de **Tramos de acorde** (modos Marcar y Nombrar), la columna **Mover** tiene dos botones, `‹` y `›`, en cada fila:
llevan ese cambio de acorde al pulso anterior o siguiente de la cuadrícula (si estaba entre dos pulsos, al más próximo en esa
dirección). Sirve para afinar con precisión de pulso un cambio marcado un poco pronto o tarde. Casilla **«Arrastrar los
siguientes»**: al mover un cambio mueve igual todos los posteriores (conservan su posición relativa), para corregir de golpe un
desfase que se arrastra. No se puede pasar por encima de otro cambio ni salirse del vídeo (avisa en la barra de estado). El cambio
del inicio de la canción no se mueve. Cada pulsación es un paso de ⌘Z, y el vídeo salta al nuevo instante para que lo compruebes.
Las columnas de la lista se pueden ensanchar arrastrando el borde de su cabecera.

## Recortar el vídeo

El modo **Recortar** (⌘8) quita lo que no interesa de un vídeo (el principio, el final o un trozo del medio) antes de trabajar con él. No tiene panel lateral: sus herramientas son los iconos de la fila del zoom, bajo la línea de tiempo.

- **✂ Dividir** (Ctrl+B) parte el vídeo en el cursor en **segmentos**, que se ven en una franja sobre la línea de tiempo; un clic elige uno (borde amarillo) o una división. No se crean segmentos de menos de 0,5 s.
- **🗑 Eliminar o restaurar** (Supr) marca el segmento elegido como eliminado (gris y tachado). Para unir dos segmentos, Supr sobre la división o clic derecho → «Unir con el anterior / el siguiente»;
  Edición → «Quitar todos los cortes», y ⌘Z / ⇧⌘Z deshacen y rehacen los cortes. Al reproducir, lo eliminado se salta, para ver cómo quedará.
- **⤓ Guardar el segmento** (el icono junto a la papelera, clic derecho → «Guardar segmento como…» o Edición → «Guardar el segmento como vídeo…») guarda el segmento elegido, eliminado o no, como un vídeo aparte.
  El panel «Guardar como…» propone «<vídeo> - 0.18_8-1.05_3.mp4» (el inicio y el fin del segmento) junto al original. **La app se queda en el mismo vídeo, en Recortar y con los mismos cortes**,
  así que puedes guardar otro segmento a continuación.
- **⇪ Exportar el vídeo recortado** (el icono aparece cuando hay algo eliminado) genera un vídeo con todo lo que queda, con el nombre y en la carpeta que elijas (propone «<vídeo> recortado»), y lo abre como un vídeo nuevo, sin análisis.
- Los dos salen con el corte exacto al fotograma, calidad alta y el audio sincronizado, con el tamaño y los fotogramas del original; sin superposición ni cambio de velocidad (eso es de «Exportar vídeo con la superposición…»).
  Nunca se guarda encima del original ni con el nombre de un vídeo que ya tiene análisis. Se ve el progreso y se puede cancelar sin dejar ficheros a medias.
- Mientras haya segmentos eliminados sin aplicar, el resto de modos y la exportación con superposición están bloqueados (el pie dice cómo continuar). Los cortes no se guardan: la app avisa si intentas salir o abrir otro vídeo con ellos.

## Exportar el vídeo con la superposición

**Archivo → Exportar vídeo con la superposición…** (⌘E) o el botón **Exportar…** de la barra superior genera un `.mp4`
(H.264 + AAC) con el metrónomo visual y el acorde dibujados dentro de la imagen, para practicar en el móvil o el iPad
sin el ordenador.

- **Velocidad**: 25–150 %. El audio se estira con Rubber Band conservando el tono; vídeo y superposición quedan alineados.
- **Tramo**: todo el vídeo, el bucle actual, **una serie de compases** («del 12 al 15»; el diálogo parte del bucle o del
  compás actual y no deja el rango al revés) o **de una marca de tiempo a otra** (`18,8`, `0:18,8`, `1:05`; si el fin
  pasa del vídeo se recorta, y si no es válido el botón Exportar se desactiva). El nombre propuesto del archivo incluye el
  tramo, p. ej. `… - compases 12-15 - práctica 50%.mp4`.
- **Tamaño**: original, 1080p o 720p (nunca se amplía).
- **Zoom del vídeo**: si estás viendo una zona ampliada, el diálogo ofrece **«Con el zoom del vídeo»** (marcado por defecto): el `.mp4` lleva solo
  esa zona, con la superposición dibujada encima, y las opciones de tamaño pasan a hablar de la zona («Original» = sus píxeles reales; nunca se
  amplía). Sin marcar se exporta el vídeo entero. Vale también para varias secciones y para la subida progresiva.
- **Superposición**: se puede elegir metrónomo, acordes o ambos. Se dibuja con el mismo código que la pantalla, con la posición,
  el tamaño y los colores de «Ajustes…». Antes del inicio de la canción no se dibuja nada.
- **Clic**: la casilla «Incluir el clic» mezcla el metrónomo sonoro en el audio del vídeo, **siguiendo a la imagen** (a la velocidad del
  vídeo exportado), con los sonidos y volúmenes de «Ajustes del clic» y no con el volumen general. Sin cuadrícula no está disponible.
- Se exporta en segundo plano, con progreso y botón **Cancelar exportación**; si se cancela o falla no queda ningún archivo.
- En vídeos HDR (HLG/PQ) la superposición se atenúa un poco para que el blanco no deslumbre.

## Ajustes del clic

El **clic** es el metrónomo sonoro. En **Reproducción → Ajustes del clic…** (o el botón ⚙ junto al clic de la barra) se ve una rejilla
con **un hueco por cada posición del compás** (pulsos × subdivisiones: en 4/4 con corcheas, 8). Cada hueco tiene su **sonido**
(Clic, Madera, Cencerro, Pitido o Silencio) y su **volumen** (0–100 %, casilla numérica); **Probar** lo reproduce. Un acento es
simplemente un hueco con otro sonido o más volumen; las subdivisiones están en silencio hasta que les das un sonido.

- **Aplicar a todos los pulsos / a todas las subdivisiones** copia el hueco elegido a todos los de ese tipo.
- Los ajustes **se guardan con la canción** (en su `.strum.json`; deshacer/rehacer los incluye). Una canción sin ajustes propios
  usa la **preferencia global**: **Usar como predeterminado** guarda lo que ves como preferencia, y **Restablecer** vuelve a ella.
- Al cambiar los pulsos por compás o las subdivisiones, la rejilla se adapta conservando lo que sigue existiendo (la «y» sigue
  siendo la «y» si pasas de corcheas a semicorcheas); lo nuevo toma los valores por defecto.
- El volumen del clic **no depende del volumen general ni del silencio** del vídeo, y no suena antes del inicio de la canción.
- El clic también se puede incluir en el vídeo exportado (ver más arriba).

## Exportar desde la línea de comandos

`./strumming export` genera el mismo vídeo que «Exportar» en la app, sin abrir ventanas ni preguntar nada: con tus ajustes y los de la canción, sin modificarlos. Usa el análisis guardado (no analiza).

```bash
./strumming export "cancion.MOV" -o practica-60.mp4 --speed 0.60                      # entera, al 60 %
./strumming export "cancion.MOV" -o fragmento.mp4 --speed 0.60 --start 15 --end 22    # un fragmento
./strumming export "cancion.MOV" -o prueba.mp4 --config prueba.json --metadata        # otra configuración, con metadatos
```

| Opción | Qué hace |
|---|---|
| `--output`, `-o` | el `.mp4` que se escribe (obligatorio) |
| `--speed` | 0.1 a 4; el audio conserva el tono. Por defecto 1 |
| `--start`, `--end` | tramo, en segundos del vídeo **original** |
| `--analysis` | otro fichero de análisis (por defecto `<vídeo>.strum.json`) |
| `--max-height`, `--quality max\|balanced\|fast` | por defecto, los que recuerda la app |
| `--no-metronome`, `--no-chords`, `--no-next`, `--no-speed-label`, `--no-section` | apaga ese elemento solo en esta exportación |
| `--click` | mezcla el clic del metrónomo |
| `--config` | JSON con campos de la superposición que cambiar solo en esta exportación, p. ej. `{"chord_size": 130, "chord_bar": true}`. Vale un `.export.json` anterior |
| `--metadata` | escribe `<salida>.export.json`: versión, commit y si había cambios sin commitear (`git_dirty`; `null` si no se puede saber), entradas, parámetros, configuración efectiva, fotogramas, duración, avisos y resultado; además, lo que se usó de verdad: huella SHA-256 del análisis, imán, marcas de acordes tras ajustarlas y la cuadrícula con el instante de cada subdivisión (**incluye las rutas completas**) |
| `--force` | sobrescribe la salida si existe |

El progreso y los avisos van a la salida de error; al terminar bien, la ruta del vídeo sale por la salida estándar. **Códigos de salida:** 0 bien; 1 fallo (sin análisis, tramo vacío, configuración no válida, la salida ya existe…, con el motivo); 2 opciones mal escritas; 130 interrumpida. Un fallo no deja ningún vídeo a medias.

Todavía no hace stems, subida progresiva, varias secciones en un vídeo ni zoom.

## Colocar el metrónomo y los acordes

El metrónomo visual y el cuadro de acordes se **arrastran con el ratón sobre el vídeo** y se quedan donde los sueltes
(posición libre, no solo las 9 esquinas/bordes). Al pasar por encima el cursor cambia a una mano; la zona de agarre es algo
mayor que el recuadro. Un clic sobre el recuadro, sin arrastrar, no hace nada: no marca acordes ni fija el inicio; en
cualquier otro punto del vídeo los clics y dobles clics funcionan como siempre.

- Si algo no se está dibujando en ese momento (por ejemplo, antes del inicio de la canción), con el ratón encima se ve un
  recuadro tenue de muestra para poder colocarlo.
- La posición se guarda como fracción del vídeo, así que es la misma en pantalla y en el vídeo exportado, a cualquier tamaño.
- En **Ajustes…**, elegir una de las 9 posiciones (o la esquina con ⌖) descarta la posición libre; el selector de los acordes
  muestra «Libre (arrastrada)» mientras la tienen.

## Los acordes sobre el vídeo

El **grupo** es el acorde actual, el siguiente y los pulsos que faltan; debajo (o donde la pongas) puede ir la **fila del compás**. Nada se mueve
mientras suena la canción: el centro del nombre del acorde actual es el **punto de referencia** y cada elemento tiene reservado, para toda la canción,
el sitio de su texto más ancho. Apagar un elemento deja su hueco y no desplaza a los demás. Se configura en **Ajustes → Acordes**:

- **Qué se ve:** acorde actual, siguiente, pulsos, flecha, fila del compás y su subrayado del pulso actual. El botón «Acorde siguiente» de la botonera y del diálogo de exportar enciende o apaga a la vez el siguiente y los pulsos.
- **Cómo se reparte:** el siguiente a la derecha, izquierda, arriba o abajo del actual, y los pulsos con el siguiente o con el actual. Nunca quedan entre los dos acordes.
- **La fila del compás:** una casilla por pulso. El acorde vigente al empezar el compás va en la primera; un cambio, en la casilla de su pulso («›» si entra tarde, con 40 ms de tolerancia) y un punto donde no cambia nada. Debajo, una línea marca cuánto dura cada acorde, con las marcas de los pulsos y las subdivisiones («Nunca», «Solo en pulsos con cambios» o «En todos»).
- **Tamaños:** el del grupo y el de la fila por separado; en «Avanzados», el del siguiente y el de los pulsos respecto al actual (80 % y 60 %).
- **Destello:** en cada cambio, el fondo del acorde actual, 0,4 s.

**Dónde va y con qué tamaño** puede ser propio de cada canción: se cambia (arrastrando o en los ajustes) y se guarda con ella, sin tocar las demás.
«Restablecer» devuelve cada bloque (grupo, fila, tamaños) a la configuración general y «Usar como predeterminada» hace general lo de esta canción.
Mientras está abierta esa página o arrastras, se ven los contornos de los huecos (con datos de muestra marcados «Ejemplo» si no hay canción). La página y
el diálogo de exportar avisan si algo no cabe o se solapa con el metrónomo, la velocidad o la sección; «Ajustar al vídeo» reduce los tamaños lo justo.

### El texto (plantillas)

Cada elemento tiene su **plantilla**, con etiquetas entre llaves:

| Elemento | Etiquetas | De entrada |
|---|---|---|
| Acorde actual | `{current}`, `{grade}` (su grado en la tonalidad) | `{current}` |
| Acorde siguiente | `{next}`, `{next_grade}` | `{next}` |
| Pulsos | `{in}` («2 pulsos», «1,3 s»), `{beats}` («2») | `en {beats}` |

- Cada **línea** de la plantilla es una línea del elemento: la primera va grande y las demás, pequeñas y debajo. La fila del compás usa la primera línea de la del acorde actual.
- Una línea cuyas etiquetas no tienen valor no se escribe. Las mayúsculas dan igual; una etiqueta que no existe en ese elemento se deja tal cual y la página avisa.
- Lo que va entre **[corchetes]** es opcional: solo se escribe si todas sus etiquetas tienen valor (`{current}[ ({grade})]`). `\[` y `\]` escriben un corchete de verdad.
- Las plantillas son comunes a todas las canciones. Si tenías una sola plantilla con `{current}` y `{next}` mezclados en una línea, se reparte sola y la original se enseña en la página.
- El vídeo exportado dibuja exactamente lo mismo que la pantalla.

## Tonalidad y grados

Cada canción tiene una **tonalidad**: una tónica y uno de los siete modos (mayor, dórico, frigio, lidio, mixolidio, menor y locrio). Con ella, la app dice el **grado** de cada acorde en
números romanos: mayúscula si es mayor y minúscula si es menor (`I`, `vi`, `V7`, `vii°`), con ♭ o ♯ delante cuando su raíz no es de la escala (`♭VII`). Los grados se cuentan con la escala
del propio modo: en La menor, Am es `i`, Dm es `iv` y G7 es `VII7`. El grado sale en el cuadro de acordes con la etiqueta `{grade}` de la plantilla.

- **La app la propone** a partir de los acordes que has nombrado (no del audio) en cuanto hay al menos dos acordes distintos con nombre, y la recalcula sola al nombrar, renombrar, mover o deshacer.
  Es una heurística: puntúa las 84 combinaciones de tónica y modo según cuánto de cada acorde cae en la escala (contando lo que dura), cuánto se está en el acorde de tónica y si la canción empieza
  y acaba en él. Cuando varias casi empatan (las mismas notas con otra tónica, como Do mayor y La menor) lo dice: «También encajan: …».
- **La corriges** en **Ajustes → Tonalidad** (o Visualización → «Ajustes de la tonalidad…»): eligiendo la tónica y el modo, pulsando una de las que «también encajan» o dando por buena la propuesta con
  «Fijar …». Lo que fijas **no lo cambia la app** aunque después cambies los acordes: se guarda con la canción (en su `.strum.json`), se deshace con ⌘Z y se conserva al reanalizar el vídeo.
  «Volver a la propuesta» (o «Quitar la tonalidad», si no hay nada que proponer) la deja otra vez en manos de la app. La propuesta en sí no se guarda: se calcula al abrir la canción.
- **Para comprobar si cuadra**, la página lista los **acordes de la canción** con su grado (cada uno una vez, en el orden en que aparecen, con un guion si no tiene grado): un ♭ o una mayúscula inesperados
  delatan una tonalidad mal puesta.
- Sin tonalidad (ninguna fijada y menos de dos acordes distintos con nombre) no hay grados: `{grade}` y `{next_grade}` se quedan vacías.
- «Ayuda → Exportar información de depuración…» incluye la tonalidad vigente, de dónde sale (propuesta o fijada), lo que propone la app y los grados de cada acorde.

## Zoom del vídeo

Para ver de cerca la mano derecha o el mástil: eliges una zona y esa zona pasa a llenar el área del vídeo.

- **Elegir la zona**: mantén **⇧** y arrastra sobre el vídeo, o pulsa la **lupa** de la botonera flotante del vídeo (o Visualización → «Elegir la
  zona del zoom») y arrastra; la lupa se apaga sola al terminar. El rectángulo siempre tiene la **forma del vídeo** (lo que marcas es lo que verás
  y lo que se exportará), sale del punto pulsado y no se sale del vídeo. **Esc** lo cancela. Un clic o un arrastre diminuto no hacen nada, y se
  puede elegir una zona dentro de otra ya ampliada. El máximo es de 8 aumentos.
- **Acercar y alejar**: `+` (o `=`) y `−` un paso (×1,5) alrededor del centro de lo que ves; `0` o el botón **ver todo** vuelven al vídeo entero.
  Los cuatro botones (lupa, −, +, ver todo) están en la botonera flotante del vídeo, tras una raya, y se muestran y ocultan con ella según su
  ajuste; también están en Visualización. El zoom de la línea de tiempo es otro (⌘+, ⌘−, ⌘0).
- **Moverte**: con zoom, **arrastra el vídeo con el ratón** (la imagen sigue al ratón y la zona no sale del vídeo; un clic sin mover sigue siendo un
  clic). En «Marcar acordes», donde pulsar marca un acorde al instante, mantén **⌥** mientras arrastras; ⌥ + arrastrar vale en cualquier modo.
  También desplazan la zona la rueda del ratón (arriba y abajo) y dos dedos en el trackpad.
- La superposición (metrónomo, acordes, velocidad y sección) se dibuja sobre lo que ves y se sigue arrastrando igual. Mayús + arrastrar elige zona
  aunque empiece encima de un recuadro; sin Mayús, lo mueve (con ⌥ encima de un recuadro mueves la zona). En «Marcar acordes» el clic sigue marcando
  al pulsar, pero no mientras eliges o mueves la zona.
- El zoom **no cambia el vídeo ni su análisis** (la línea de tiempo, «Marcar la mano de rasgueo», «Guardar un segmento» y el vídeo recortado lo
  ignoran) y **no se guarda**: se conserva al cambiar la velocidad del mismo vídeo y vuelve a «ver todo» al abrir otro vídeo o cerrar la app.
- Al **exportar** con zoom, ver «Exportar el vídeo con la superposición».

## Deshacer y rehacer

Hay **un único historial** para todo lo que modifica el análisis: rasgueos (arrastrar, añadir, borrar, cambiar tipo o
dirección, invertir y desplazar en bloque), acordes (marcar, mover, nombrar, borrar, insertar), inicio de la canción,
cuadrícula (BPM, pulsos, subdivisión, primer pulso) y un **reanálisis**.

- **⌘Z** deshace y **⇧⌘Z** rehace; también los iconos ↶ ↷ de la barra superior y el menú **Edición**. El tooltip y el menú
  dicen qué se va a deshacer («Deshacer: borrar cambio de acorde»); los iconos se apagan cuando no hay nada.
- Una acción compuesta (p. ej. fijar el inicio de la canción) es un solo paso, y girar un mismo control seguido (el BPM) se
  agrupa en uno. Un clic que no cambia nada no deja paso. Hacer una edición nueva tras deshacer descarta lo «rehacible».
- Quedan fuera lo que no es una edición del análisis: exportar, abrir vídeos, volumen, ajustes de la superposición y cambiar de modo.
- Guarda hasta 100 pasos y **se vacía al cerrar la aplicación o abrir otro vídeo**. Lo guardado en el archivo `.strum.json`
  sigue siempre el estado actual; para recuperar sesiones anteriores están las copias (`./strumming backups` / `restore`).

## Disposición de la ventana

Tras probar tres direcciones (A «Escenario», B «Estudio», C «Nativo») se eligió la **B**: tema oscuro, con el vídeo y la línea de
tiempo mandando.

- **Barra de menús** habitual: Archivo, Edición, Modo, Visualización, Reproducción, Ventana y Ayuda. Cada atajo vive en su menú;
  los elementos que no valen en el modo actual aparecen desactivados (p. ej. «Marcar cambio de acorde» fuera del modo Marcar).
  Ayuda → *Atajos de teclado…* (⌘/) abre una ayuda con una tarjeta por menú, teclas dibujadas y búsqueda por acción o por tecla. Se
  **genera desde las propias acciones del menú**, igual que el atajo que muestra el tooltip de cada botón: si cambias un atajo,
  la ayuda y los tooltips cambian solos. Solo falta a mano la sección de ratón y línea de tiempo.
- **Barra superior**: abrir, deshacer/rehacer a la izquierda; las pestañas de modo en el centro; a la derecha los interruptores
  de la superposición sobre el vídeo (metrónomo visual, acordes, siguiente, ajustes) y exportar. Todos los iconos son vectoriales, del
  mismo estilo.
- **Franja de transporte**, justo bajo el vídeo: **saltos** `−5 −1 −0,5 [▶] +0,5 +1 +5` (segundos del vídeo original, sin pasar
  de 0 ni del final), reproducir/pausa, tiempo, posición, **modo de repetición** (sin repetir · repetir todo · bucle),
  el **clic** (metrónomo sonoro, distinto del metrónomo visual de arriba) con su botón de ajustes ⚙ al lado (o clic derecho sobre él,
  o Reproducción → «Ajustes del clic…») y volumen/silencio.
- **Panel de opciones** a la derecha: muestra las secciones del modo activo. *Velocidad* solo en Ralentizar (la velocidad
  elegida se mantiene al cambiar de modo); *Análisis*, *Cuadrícula e inicio*, *Ajustar en bloque* y *Patrón dominante* en
  Rasgueos; *Marcar cambios* en Marcar; *Nombrar* en Nombrar; y la lista de **Tramos de acorde** solo en Marcar y Nombrar.
  Se oculta con Visualización → *Mostrar el panel de opciones* (⌥⌘P).
- El vídeo no cambia de tamaño al cambiar de modo.


## Instalar como aplicación de macOS

`packaging/build_app.sh --install` construye **Strumming.app** (con su icono) y la copia a `/Applications`; sin `--install`, solo
la deja en `dist/`. Se abre desde Launchpad o Spotlight, y también con «Abrir con…» o arrastrando un vídeo sobre el icono.

- La app lleva dentro Python y todas las librerías; **`ffmpeg` y `rubberband` siguen siendo de Homebrew** (`brew install ffmpeg rubberband`).
  Si faltan, la app lo avisa con el comando a ejecutar.
- Se compila con un entorno aparte en `~/Library/Caches/strumming-build` (se crea solo) y no en `~/Documents`: allí iCloud hace muy lenta la
  primera lectura de cada fichero y añade atributos que rompen la firma. La firma es *ad hoc*: vale para este Mac.
- La app guarda sus ajustes con su propio nombre; la primera vez copia los que tenías al lanzarla con `./strumming`.
- `Strumming --selftest VÍDEO` (dentro de la app) analiza un vídeo sin abrir ventana, para comprobar el paquete.
- Para actualizar tras cambiar el código: volver a ejecutar `packaging/build_app.sh --install`.


## Modo Práctica (stems, velocidad en vivo y subida progresiva)
Para tocar encima de una canción ya preparada. Elige el modo «Práctica» (⌘6): la primera vez separa el audio en stems (necesita
descargar PyTorch y el modelo, unos 700 MB; la app te lo pregunta antes) y después oyes solo los que elijas, con su volumen, a
cualquier velocidad en vivo y con la calidad del estirado fino. Requiere `rubberband` (`brew install rubberband`, ya necesario).
Detalles y decisiones: `docs/prd/0008-practica-con-stems.md`, `docs/adr/0004-practica-con-stems-y-audio-propio.md`.

**Compases visibles.** Con la fila del compás encendida, «Número de compases visibles» (ajustes de Acordes, 1–4; también por canción) añade debajo, atenuados, los compases que vienen, con los pulsos alineados. «Los que vienen» son los que de verdad van a sonar: con un bucle activo dan la vuelta (igual que el acorde siguiente y los pulsos restantes), y un vídeo exportado no anuncia nada de después de su final. Detalles: `docs/prd/0027-compases-visibles.md`.

**Ventana de la letra.** El botón de la hoja, junto al engranaje, abre la Letra en una ventana aparte (o la trae al frente si quedó detrás), para leerla o corregirla desde cualquier modo —también mientras se practica, sin que la práctica se detenga—. Es el mismo texto que el del modo «Letra», con «Pegar acordes» y «Exportar letra…». No controla la reproducción: para eso se usa la ventana principal.

**Bucles en la Práctica.** El botón **Marcar bucle** (fila del zoom, bajo la línea de tiempo; tecla **B**) se usa con dos clics: el primero marca el inicio y el
segundo el final. El bucle se guarda como una **sección** llamada «Bucle 1», «Bucle 2»… (con el análisis, como las demás), queda elegido y se repite. Dónde caen sus extremos lo decide el **modo de los bucles**, que se elige con los tres iconos (Libre, Pulsos, Compases) de la fila del zoom, tras la raya que los junta con «Marcar bucle»
(o en Reproducción ▸ «Modo de los bucles») y se recuerda: **Libre** (el de entrada) los deja donde está la línea de reproducción, **Pulsos** los pega al pulso más cercano y **Compases** a la raya de compás más cercana. Libre y Pulsos guardan el bucle **en segundos**; Compases, como compases (los que ofrece la Letra). Lo mismo vale para Mayús+arrastrar, que se pega mientras se arrastra, y para «Guardar el bucle como sección…». Sin cuadrícula (un vídeo sin analizar, por ejemplo) Pulsos y Compases se apagan y se aplica Libre; el vídeo sin analizar crea su archivo con solo sus bucles, y analizarlo después no los pierde. La franja sobre la línea de tiempo enseña los bucles como los segmentos de Recortar: un clic en un bloque lo elige y lo repite, el doble
clic lo repite, arrastrar su borde izquierdo o derecho lo alarga o acorta (conservando su tipo y sin pisar al vecino), el clic derecho ofrece «Renombrar…», «Ajustar compases…» (no en uno en segundos) y «Borrar»; la papelera junto al botón borra el elegido (⌘Z lo recupera), quita un bucle temporal (el de Mayús+arrastrar) o descarta un inicio marcado a medias, y un clic en la franja vacía de la Práctica quita el bucle (también se quita con `L`). Un
bucle guardado no puede cruzarse con otra sección. Detalles: `docs/prd/0017-bucles-como-secciones.md`.

## Modo Pulso (practicar el tiempo con la guitarra)
Para practicar a tocar **sobre** el pulso, **antes** de él o **después**, sin vídeo: la app hace de metrónomo, oye lo que tocas y enseña dónde cae cada
rasgueo. Elige el modo «Pulso» (⌘9). Detalles y decisiones: `docs/prd/0020-pulso.md`, `docs/adr/0005-audio-duplex-con-portaudio.md`.

**Qué hace falta.** Una **tarjeta de audio** con entrada y salida y la guitarra eléctrica conectada **directa** a su entrada (los auriculares o los monitores,
a su salida). La app usa la entrada y la salida de la misma tarjeta; no usa el micrófono del Mac. La primera vez macOS pide permiso para usar el micrófono
(Ajustes del Sistema → Privacidad y seguridad → Micrófono): una tarjeta de audio cuenta como micrófono.

**Cómo se usa.**
1. En **Tarjeta de audio**, elige la tarjeta y la entrada de la guitarra; el medidor de nivel se mueve al tocar (si llega al rojo, baja la ganancia en la tarjeta).
2. En **Metrónomo**, el tempo, el compás, las subdivisiones, los sonidos del clic (propios de este modo) y la cuenta atrás.
3. En **Objetivo**, dónde quieres que caiga cada rasgueo: sobre el pulso (0 ± 15 ms), antes (−30 ± 15) o después (+30 ± 15), o el desvío y el margen que prefieras.
4. Opcional, en **Plan de práctica**: de A a B BPM, subiendo N BPM cada M compases (con «Saltar escalón» y «Reiniciar» mientras suena).
5. ● o la barra espaciadora empieza; otra vez, para.

Mientras tocas ves el último desvío en grande y, debajo, la **Franja** (un punto por rasgueo respecto al pulso: verde dentro de la zona, naranja fuera) o los
**Huecos del compás** (la media de cada hueco: si tus «y» caen más tarde que tus pulsos), y la **línea de la toma**, que crece con un punto por rasgueo, la
mediana de cada pocos segundos y el BPM de cada escalón.

**Las tomas.** Al parar, la toma se guarda sola, con el nombre `Toma AAAA-MM-DD HH.MM`: el audio (FLAC, sin pérdida) y su análisis (`.pulso.json`). La primera vez
se pregunta la carpeta (se propone `~/Documents/Strumming/Tomas`; se cambia en la sección **Tomas**). Una toma de menos de 10 s o sin ningún rasgueo no se guarda.
La lista de **Tomas** es lo que hay en la carpeta: un clic abre una para **revisarla** (resumen y tabla por escalón; un clic en la línea coloca el cursor, arrastrar
elige un tramo, Mayús + rueda acerca, doble clic vuelve a verla entera; ▶ la oye con el clic regenerado encima, con las casillas Guitarra y Clic; los Huecos del
compás son los del tramo elegido). «Borrar el audio…» deja solo el análisis; «Mostrar en el Finder» y «Borrar la toma…» hacen lo que dicen. Con el audio solo en iCloud,
la app lo pide y lo dice. «← Volver a tocar» vuelve a la preparación.

**Qué limita la precisión.** La app descuenta la latencia de ida y vuelta que **declara** la tarjeta; si no es exacta, la «Corrección (ms)» la ajusta, y se
puede medir con un cable de la salida a la entrada: `venv/bin/python tools/pulso_latencia.py "Nombre de la tarjeta" 1 5`. Luego está el detector de ataques
(pensado para guitarra eléctrica limpia: con mucha distorsión o ruido puede fallar) y, con huecos de menos de 60 ms entre rasgueos (un tempo muy alto con muchas
subdivisiones), no se pueden distinguir los ataques y la app avisa.

## Arquitectura
Arquitectura hexagonal (puertos y adaptadores), decidida en `docs/adr/0003-arquitectura-hexagonal.md`. Todo apunta hacia el dominio:

- `domain/` — reglas puras (cuadrícula, acordes, línea de tiempo, calidad…); solo numpy.
- `application/` — casos de uso (`AnalyzeSong`, `SlowVideo`, `ExportVideo`, `ExportPractice`, `SeparateStems`, `SongService`), el motor de la
  Práctica (`LivePlayer`), la sesión del modo Pulso (`PulseSession`) y el motor que oye una toma (`TakePlayer`) y los puertos que necesitan.
- `adapters/` — ffmpeg, rubberband (archivo y en vivo), Demucs, librosa, OpenCV, JSON, PortAudio (la tarjeta de audio del modo Pulso), las tomas en disco, macOS (salida) y `gui`, `cli` (entrada).
- `bootstrap.py` — único sitio que conecta puertos con adaptadores; elige por nombre el estirador de audio y el método de tempo
  (menú Archivo o `--stretch` / `--tempo`).

Para sustituir una librería (p. ej. rubberband): un fichero nuevo en `adapters/` que cumpla el puerto y una línea en `bootstrap.py`.
`tests/test_architecture.py` falla si alguien rompe la regla de dependencia.

## Versiones y registro de cambios

La versión actual está en `src/strumming/__init__.py` (`__version__`); de ahí la leen la app («Acerca de Strumming»),
`strumming --version`, el paquete y el `Info.plist` de la app de macOS. Todos los cambios se anotan en **`changes.log`**.

Flujo para cada versión:

1. Mientras trabajas, apunta cada cambio bajo `## [Sin publicar]` (Añadido · Cambiado · Corregido · Eliminado).
2. Al publicar: `python packaging/bump_version.py 0.2.0` pasa esas notas a su sección con la fecha y sube el número
   (rechaza una versión que no sea posterior o si «Sin publicar» está vacío).
3. `packaging/build_app.sh --install` construye e instala la app con esa versión.

Un test comprueba que la última versión de `changes.log` coincide con `__version__`.
