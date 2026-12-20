# Fases (tracer bullets) del PRD 0020 — Pulso: practicar a tocar sobre, antes o después del pulso

Estado a 2026-12-20: reparto aprobado por la persona; las siete fases implementadas en la rama `pulso`, un commit por fase, y fusionadas en `main` (merge `0ef6427`); sin publicar y sin construir el paquete. Lo marcado «sin validar a ojo» está hecho y probado con la tarjeta falsa, pero nadie lo ha visto ni oído en la app real.
Padre: `docs/prd/0020-pulso.md`. Vocabulario: `CONTEXT.md` (Pulso, Toma, Carpeta de tomas, Objetivo, Desvío, Tarjeta de audio, Franja de desvío, Línea de la toma, Clic, Escalón). Archivo local (`README.md`).
HITL = necesita que una persona lo juzgue; se deja implementado pero **sin validar a ojo** hasta que lo vea. Las fases que tocan la tarjeta además piden su tarjeta de audio y su guitarra para la comprobación final; todo lo demás se prueba sin pantalla y con una tarjeta falsa.

| # | Fase | Tipo | Bloqueada por | Historias | Estado |
|---|------|------|---------------|-----------|--------|
| 1 | El modo «Pulso» y su metrónomo | HITL | — | 1, 2, 10–16, 59–62 | Hecha (sin validar a ojo) |
| 2 | El plan de subida | AFK | 1 | 35–41 | Hecha (sin validar a ojo) |
| 3 | Oír la guitarra: tarjeta, entrada, nivel y corrección | HITL | 1 | 3–9 | Hecha, falta la tarjeta real |
| 4 | Cada rasgueo respecto al pulso, en vivo | HITL | 3 | 17–31 | Hecha, falta la guitarra real |
| 5 | La toma: la línea temporal, parar y guardar | HITL | 2, 4 | 32–34, 42–47, 58 | Hecha, falta la tarjeta real |
| 6 | Las tomas: la lista y revisar una toma | HITL | 5 | 48–57 | Hecha, falta verla y oírla de verdad |
| 7 | Documentación y paquete | AFK | 3, 6 | 63 | Hecha (el paquete, sin construir) |

Las fases 2 y 3 salen las dos de la 1 y no dependen una de otra: la 2 se puede hacer sin tarjeta; la 3 es la que necesita la tarjeta de verdad.

---

## 1. El modo «Pulso» y su metrónomo

### Parent
`docs/prd/0020-pulso.md`

### What to build
El modo en la barra (⌘9), que funciona sin vídeo, con su pantalla en lugar del vídeo, el transporte y la línea de tiempo, y un metrónomo que suena: BPM, pulsos por compás, subdivisiones, «Sonidos del clic…» (el editor del clic, con ajustes propios del modo) y la cuenta atrás. La barra espaciadora lo empieza y lo para. Todavía no hay entrada de guitarra: el clic sale por la salida del sistema, generado por muestras desde una línea temporal pura, a través del puerto de audio nuevo con su adaptador de PortAudio (el ADR 0005, `sounddevice` declarada).

### Acceptance criteria
- [x] «Pulso» aparece tras «Práctica» y en el menú Modo, con ⌘9; sin vídeo abierto es el único modo activo; si fue el último usado, la app arranca en él sin vídeo, y abrir un vídeo con él activo no cambia de modo.
- [x] Al entrar, el vídeo, el transporte y la línea de tiempo dejan su sitio a la pantalla del modo (zona principal, panel de opciones a la derecha y, abajo, el sitio de la línea de la toma); al salir vuelven tal como estaban (posición, bucle, velocidad); si la Práctica sonaba, se para.
- [x] La barra espaciadora empieza y para el metrónomo; las teclas del vídeo no actúan en este modo.
- [x] BPM (30–300, un decimal), pulsos por compás (1–12) y subdivisiones (1–4) con los rangos del panel de la cuadrícula; de serie 4 pulsos, 2 subdivisiones, clic en los pulsos y silencio en las «y».
- [x] «Sonidos del clic…» abre el editor del clic (un sonido y un volumen por hueco) con ajustes propios del modo: no tocan los de las canciones ni la preferencia global, y se recuerdan; cambian al cambiar los pulsos o las subdivisiones, conservando lo que sigue existiendo (como en el clic del vídeo).
- [x] La casilla «Cuenta atrás de 1 compás» (activada de serie) hace sonar un compás completo antes del primer pulso.
- [x] La línea temporal del metrónomo es pura y exacta: en una prueba, la posición de cada hueco coincide con el tempo sin deriva acumulada (menos de una muestra de error en 10 minutos), y el audio del clic se corresponde con los sonidos y volúmenes de cada hueco, llevados a la frecuencia de la salida.
- [x] Con el metrónomo sonando, BPM, pulsos y subdivisiones están bloqueados; parado, valen.
- [x] El puerto de audio y su adaptador de PortAudio (salida) y el falso para pruebas existen; `sounddevice` está declarada en `pyproject.toml`; `tests/test_architecture.py` sigue en verde; el ADR 0005 está escrito.
- [x] Pruebas puras (línea temporal) y de la ventana sin pantalla (modo, teclas, ajustes, sin vídeo y con vídeo) con la tarjeta falsa.


**Hecha el 2026-12-19, sin validar a ojo ni de oído.** Probada sin pantalla y con la tarjeta falsa (el audio exacto de cada hueco, la ventana, las teclas, los bloqueos) y con capturas de la ventana; falta que una persona vea la pantalla en la app real y oiga el metrónomo por la salida del Mac. Decisiones al hacerla: al entrar en el modo el vídeo, si sonaba, se pausa (no se mueve); la corriente de audio se abre la primera vez que se empieza y se mantiene abierta hasta salir del modo; sin tarjeta elegida (todavía no hay panel de tarjeta) suena por la salida por defecto del sistema.

### Blocked by
None - can start immediately.

---

## 2. El plan de subida

### Parent
`docs/prd/0020-pulso.md`

### What to build
La sección «Plan de práctica» del panel: «De [60] a [100] BPM», «Subir [5] BPM cada [8] compases», la escalera dibujada con el escalón actual resaltado (como la de la Práctica), el texto de lo que durará, «▶ Empezar con subida», «Saltar escalón» y «Reiniciar». La línea temporal del metrónomo sigue el plan y cambia de tempo en la línea del compás; sin plan, un único escalón sin final.

### Acceptance criteria
- [x] «De 60 a 100 BPM, subir 5 cada 8 compases» da 9 escalones, la escalera los dibuja con el actual resaltado y el texto dice «9 escalones: 60 → 100 BPM · 3,7 min en 4/4».
- [x] Un plan de 100 a 60 baja; si el salto no cae justo en el final, el último escalón es el final (como en la Práctica).
- [x] El tempo cambia exactamente en la línea del siguiente compás, sin huecos ni saltos del clic (se comprueba en la línea temporal pura y en la salida de la tarjeta falsa).
- [x] «Saltar escalón» y «Reiniciar» actúan en la línea del siguiente compás; saltar en el último escalón no hace nada.
- [x] Al acabar el último escalón, el metrónomo sigue a ese tempo hasta que se pare.
- [x] Empezar a tempo fijo («● Empezar» o la barra espaciadora) sigue siendo lo de la fase 1; solo el botón de la subida sigue el plan.
- [x] Los campos del plan se recuerdan; el campo de BPM refleja el escalón actual y está bloqueado mientras corre el plan.
- [x] Pruebas de dominio (plan, línea temporal con cambios de tempo) y de la ventana sin pantalla.


**Hecha el 2026-12-19, sin validar a ojo ni de oído.** Probada sin pantalla con la tarjeta falsa (el audio de cada cambio de tempo, bajar y subir, saltar y reiniciar en el compás que viene) y con capturas de la ventana. Decisiones al hacerla: «Saltar escalón» y «Reiniciar» actúan en el primer compás que empieza al menos 0,3 s después de lo ya entregado a la tarjeta (nunca durante la cuenta atrás); «Saltar escalón» lleva al escalón siguiente al que sonaría justo antes de ese compás y, si se vuelve a pulsar antes de que llegue, salta uno más (no hace nada en el último); el campo de BPM enseña el escalón mientras corre el plan y recupera el tempo fijo al parar; el plan se recuerda aparte del tempo fijo.

### Blocked by
- 1

---

## 3. Oír la guitarra: tarjeta, entrada, nivel y corrección

### Parent
`docs/prd/0020-pulso.md`

### What to build
La sección «Tarjeta de audio» del panel: elegir la tarjeta (entre las que tienen entrada y salida) y el canal de la guitarra, el medidor de nivel y el campo «Corrección (ms)» con la latencia que declara la tarjeta. El metrónomo pasa a sonar por una corriente dúplex abierta sobre esa tarjeta, de modo que cada bloque de guitarra que llega y de clic que sale comparten posición. Permiso de micrófono y fallos (sin permiso, sin tarjeta, tarjeta que se desconecta) con mensajes claros. Incluye la comprobación con la tarjeta real que el ADR 0005 deja pendiente.

### Acceptance criteria
- [x] El panel lista las tarjetas con entrada y salida; la elegida y el canal se recuerdan; si la guardada ya no está, lo dice y enseña la lista.
- [x] El metrónomo suena por la tarjeta elegida y la guitarra entra por el mismo bloque de la misma corriente (con la tarjeta falsa, una prueba comprueba posición a posición que lo que sale y lo que entra comparten reloj).
- [x] El medidor de nivel sigue la entrada (con una señal conocida marca el valor esperado) y se pone rojo cerca de saturar.
- [x] «Corrección (ms)» acepta valores negativos y positivos (−50 a +50) y se recuerda; el panel dice la latencia de ida y vuelta que declara la tarjeta.
- [x] Sin permiso de micrófono: el modo dice dónde concederlo y el resto de la app sigue; sin tarjeta, o con la tarjeta desconectada a mitad: aviso claro y el botón de empezar explica por qué está desactivado; nada se cuelga.
- [x] El texto del permiso de micrófono está en el `.spec` del paquete (la comprobación en un paquete construido es de la fase 7).
- [ ] **(La persona, con su tarjeta)** Con un cable de la salida a la entrada, un guion de comprobación compara la latencia medida con la declarada y su variación entre arranques; el resultado se anota en el ADR 0005 y, si se desvía más de 2–3 ms, se propone «Calibrar con cable» como fase aparte.
- [x] Pruebas de la ventana sin pantalla con la tarjeta falsa (lista, elección, nivel, mensajes) y de lo que no necesita tarjeta en el adaptador de PortAudio (listar, errores).


**Hecha el 2026-12-19 salvo lo que pide la tarjeta de verdad; sin validar a ojo ni de oído.** Probada sin pantalla con la tarjeta falsa (lista, elección, recuerdo, nivel, corrección, desconexión, silencio) y con capturas. Falta, para la persona: (1) ver que la lista, el canal y el medidor funcionan con su tarjeta y su guitarra; (2) que macOS pide el permiso del micrófono al abrir la tarjeta y que, si se niega, el aviso de «no llega señal» aparece (se sospecha por tres segundos de silencio digital, porque PortAudio no avisa); (3) desenchufar la tarjeta con el modo abierto; (4) ejecutar el guion de latencia con un cable (`tools/pulso_latencia.py`) y anotar el resultado en el ADR 0005. Decisiones al hacerla: la corriente se abre al entrar en el modo (no al empezar) para que el medidor de nivel siga la guitarra; con una sola tarjeta y nada recordado se elige sola, con varias se obliga a elegir; si la recordada ya no está se dice y no se elige otra; sin tarjeta (o sin poder abrirla) el botón de empezar y la barra espaciadora dicen por qué y no suena nada (el metrónomo de la fase 1 por la salida del Mac ya no se usa); la lista de tarjetas se vuelve a pedir a PortAudio solo con la corriente cerrada (hacerlo con una abierta la corta) y la corrección no se cambia mientras suena.

### Blocked by
- 1

---

## 4. Cada rasgueo respecto al pulso, en vivo

### Parent
`docs/prd/0020-pulso.md`

### What to build
La pieza central: el detector de ataques propio, la asignación de cada ataque al hueco más cercano, el objetivo (Sobre, Antes o Después, con su desvío y su margen) y la franja de desvío en la zona principal, con el último desvío en grande y los contadores; la vista «Huecos del compás» en vivo (los últimos 8 compases). «● Empezar» arranca la cuenta atrás y la toma (todavía sin guardar).

### Acceptance criteria
- [x] Con la tarjeta falsa tocando rasgueos sintéticos a −30 ms del pulso, la franja coloca los puntos en −30 ± 2 ms y verdes con el objetivo «Antes −30 ± 15»; a +40 ms los pinta naranjas y el texto dice «fuera de la zona: N ms tarde» (o «pronto» al otro lado).
- [x] El detector, con rasgueos sintéticos (seis cuerdas repartidas en 15–50 ms, bajadas y subidas, ruido), marca el comienzo del ataque con un error de menos de 3 ms; no marca zumbido ni ruido de fondo; dos ataques más juntos que el tiempo de reposo cuentan como uno; con un acorde sonando detecta el siguiente rasgueo; en una cuadrícula rápida el reposo se recorta a la mitad del hueco y, con huecos de menos de unos 60 ms, la pantalla avisa de que no se pueden distinguir.
- [x] Cada rasgueo se asigna al hueco más cercano de la cuadrícula, suene o no ese hueco; los de la cuenta atrás no cuentan.
- [x] El objetivo: tres opciones con sus valores de partida (0 ± 15, −30 ± 15, +30 ± 15 ms), desvío de −100 a +100 y margen de 1 a 50; se recuerdan y se bloquean mientras suena.
- [x] La franja muestra el último desvío en grande con «en zona» o «fuera de la zona…», cuántos de los últimos 16 están en zona, la media de los últimos 8 y la dispersión; los puntos antiguos se apagan.
- [x] El punto aparece en menos de 100 ms desde el instante del ataque (medido con la tarjeta falsa: de la muestra del ataque al dibujo).
- [x] «Huecos del compás» en vivo muestra, por hueco, los últimos 8 compases, la media de cada uno y «sin tocar» donde no hay ataques.
- [x] Aunque la ventana esté ocupada, no se pierde ningún bloque de audio (prueba con la ventana bloqueada medio segundo); la llamada de audio no analiza ni escribe.
- [ ] **(La persona, con su guitarra)** Con la guitarra real: los puntos caen donde ella nota que toca; se ajustan el umbral, el reposo y el sesgo del detector y se anotan los valores en el PRD.
- [x] Pruebas de dominio (detector, asignación, veredicto, resúmenes), de dibujo con `QImage` y de la ventana sin pantalla con la tarjeta falsa.


**Estado (2026-12-20):** hecha, falta la guitarra real. Detector propio causal (paso alto de 1500 Hz, energía de los 1,5 ms siguientes frente a la de los 40 ms anteriores, salto de 7 dB, suelo 0,0015, reposo de 60 ms recortado a la mitad del hueco, refinado al 25 % del máximo local); medido con rasgueos sintéticos (seis cuerdas, bajadas y subidas, ruido de −55 a −40 dB): 60 de 60 encontrados, ninguno de más, sesgo ≈ −0,1 ms y desviación de 0,2–0,4 ms. Con un salto de 9 dB se perdían 5–9 de 60 subidas tras un acorde sonando, y con 5–6 dB aparecían ataques de más dentro de un rasgueo lento; por eso 7 dB. El análisis va en un hilo propio alimentado por una cola desde la llamada de audio (que solo copia el bloque). **Pendiente de la persona:** con la guitarra real, comprobar que los puntos caen donde ella nota que toca y, si no, ajustar el salto, el reposo, el suelo y el sesgo (los valores de partida están en el dominio, en `DetectorParams`) y anotar aquí los definitivos.

### Blocked by
- 3

---

## 5. La toma: la línea temporal, parar y guardar

### Parent
`docs/prd/0020-pulso.md`

### What to build
La línea de la toma debajo de la franja, que crece mientras se toca, con su resumen y la raya con el BPM en cada escalón; y parar: la toma se guarda sola (audio sin pérdida y análisis) en la carpeta de tomas, que se pregunta la primera vez. Mientras dura la toma se bloquean los otros modos y «Abrir…»/«Nuevo…». Todavía no hay lista de tomas ni revisión.

### Acceptance criteria
- [x] Mientras se toca, la línea muestra toda la toma con «ahora» en el borde derecho, un punto por rasgueo, la mediana de cada 4 s en verde o naranja y una raya con el BPM en cada cambio de escalón; encima, el resumen (duración, rasgueos, % en zona, media y dispersión). La vista no se mueve mientras se toca.
- [x] Al parar, la toma queda guardada con el nombre «Toma AAAA-MM-DD HH.MM»: el audio mono sin pérdida y el análisis; una toma de menos de 10 s o sin ningún rasgueo no se guarda y la pantalla lo dice.
- [x] La primera vez se pregunta la carpeta de tomas (propuesta: Documentos/Strumming/Tomas); se cambia desde el panel y las tomas viejas no se mueven.
- [x] El audio se escribe mientras se toca; si la tarjeta falla a mitad, se guarda lo tocado y se avisa; si no se puede guardar, se avisa y se deja elegir otra carpeta sin perder la toma.
- [x] El archivo de análisis se guarda y se abre (versión, valores que sobran ignorados, versión futura ignorada sin error); guarda los tramos de cada escalón con su tempo y sus compases.
- [x] Mientras dura la toma, los demás modos, «Abrir…» y «Nuevo…» están desactivados (con su motivo en la ayuda); cerrar la ventana la para y la guarda; antes y después, todo vale.
- [x] Con la tarjeta falsa, una toma con un plan de tres escalones queda con tres tramos y los números de resumen esperados.
- [x] Pruebas de dominio (formato de la toma, resúmenes), de dibujo con `QImage` y de la ventana sin pantalla.


**Estado (2026-12-20):** hecha, con la tarjeta falsa. Cada toma se escribe como FLAC mono de 16 bits en una carpeta provisional del sistema mientras suena (en el hilo de análisis, nunca en la llamada de audio) y, al parar, se copia a la carpeta de tomas junto con su análisis `.pulso.json` (versión 1: tramos con su tempo y compases, cada rasgueo con su hueco y su desvío, y un resumen para la lista). Así, una carpeta que falla no pierde la toma. **Sin validar a ojo ni con la tarjeta real:** el aspecto de la línea de la toma, la pregunta de la carpeta la primera vez y qué hace PortAudio al desenchufar la tarjeta a mitad de una toma (la prueba usa una tarjeta falsa que deja de estar activa).

### Blocked by
- 2
- 4

---

## 6. Las tomas: la lista y revisar una toma

### Parent
`docs/prd/0020-pulso.md`

### What to build
La lista de tomas en el panel (la carpeta es la lista) y abrir una: su resumen y la tabla por escalón, el cursor y la selección en la línea de la toma, la reproducción con la guitarra y el clic regenerado, la franja repitiendo lo ocurrido en cada instante, la vista «Huecos del compás» del tramo elegido, y borrar el audio, borrar la toma y mostrarla en el Finder.

### Acceptance criteria
- [x] La lista enseña, la más reciente arriba, fecha, duración, tempo o plan, objetivo y % en zona; es lo que hay en la carpeta (mover o borrar desde el Finder la actualiza al volver a ella); «← Volver a tocar» vuelve a la preparación.
- [x] Abrir una toma muestra su resumen y una tabla por escalón (BPM, compases, % en zona, media).
- [x] Un clic en la línea mueve el cursor; arrastrar elige un tramo; Mayús + rueda acerca.
- [x] ▶ reproduce la guitarra con el clic regenerado desde los tramos y los ajustes guardados (casillas Guitarra y Clic); el cursor sigue la reproducción y la franja enseña los últimos 16 rasgueos hasta el cursor.
- [x] «Huecos del compás» muestra el tramo elegido (o toda la toma): un punto por compás en cada hueco, la media y «sin tocar».
- [x] «Mostrar en el Finder», «Borrar el audio y quedarme solo con el análisis» y «Borrar» funcionan, con confirmación; una toma sin audio se ve pero no se oye, y lo dice.
- [x] Abrir una toma que está solo en iCloud la descarga y lo dice.
- [x] Pruebas de la ventana sin pantalla (lista, abrir, cursor, selección, reproducir en un búfer, borrar) y de dibujo con `QImage`.


**Estado (2026-12-20):** hecha, con la tarjeta falsa y una salida de sonido falsa (la prueba «oye» lo que el motor entrega). La lista vive en la sección «Tomas»; al abrir una, la sección «Revisión» (cabecera, números, tabla por escalón y qué hacer con la toma) ocupa el sitio de Tarjeta, Metrónomo, Objetivo y Plan. **Sin validar a ojo ni a oído:** el aspecto de la revisión (la lista queda abajo del panel cuando se toca), que ▶ suene sin cortes por la salida del Mac (el motor lee el audio del disco a trozos), que la guitarra y el clic caigan a la vez con la tarjeta y la guitarra reales, y la descarga de iCloud (la prueba simula el estado «solo en la nube»).

### Blocked by
- 5

---

## 7. Documentación y paquete

### Parent
`docs/prd/0020-pulso.md`

### What to build
Lo que falta para poder usarlo fuera del código: la sección del README, el registro de cambios, el glosario al día, y el paquete con la biblioteca de PortAudio y el texto del permiso. La construcción y la instalación las pide la persona.

### Acceptance criteria
- [x] README: una sección «Pulso» (qué es, qué hace falta —tarjeta de audio y guitarra conectada directa—, cómo se usa, dónde quedan las tomas y qué limita la precisión); `changes.log`: «Sin publicar → Añadido».
- [x] `CONTEXT.md` y los estados del PRD y de estas fases, al día.
- [x] El `.spec` incluye la biblioteca nativa de PortAudio y el texto del permiso de micrófono.
- [ ] **(Cuando la persona construya una versión)** En el paquete, macOS pide el permiso con ese texto y el modo suena y oye igual que desde el código; si hiciera falta algo más para la firma de la app, se anota.


**Estado (2026-12-20):** hecha sin construir nada. El README tiene su sección «Modo Pulso», `changes.log` lo anota en «Sin publicar → Añadido» y el `.spec` recoge la biblioteca de PortAudio de macOS (solo el `.dylib`; el paquete `_sounddevice_data` trae también las de Windows) y declara el permiso de micrófono; una prueba (`tests/test_pulse_packaging.py`) comprueba las tres cosas. **Queda para la persona**, cuando construya una versión: que macOS pida el permiso con ese texto y que el modo suene y oiga igual que desde el código. Si algún día se firma con el *runtime* reforzado (notarización), la app necesitará además el permiso `com.apple.security.device.audio-input`; con la firma ad-hoc de PyInstaller basta con el texto del `Info.plist`.

### Blocked by
- 3
- 6
