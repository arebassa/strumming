# PRD: Pulso: practicar a tocar sobre, antes o después del pulso con la guitarra conectada a una tarjeta de audio

Estado: **implementado y fusionado en `main`** (2026-12-20, merge `0ef6427` de la rama `pulso`: siete fases, un commit por fase), sin publicar y **sin validar con la tarjeta, la guitarra ni la pantalla reales**: todo está probado con una tarjeta de audio falsa y una salida de sonido falsa (ver «Decisiones tomadas al implementar» al final y `docs/issues/0020-pulso.md`). Diseño cerrado el 2026-12-19 en una sesión de preguntas con la persona que usa la app, que dio el visto bueno a la pantalla dibujada (dos estados: tocando y revisando una toma) y a los supuestos que se listan en «Further Notes». Vocabulario: `CONTEXT.md` (Pulso, Toma, Carpeta de tomas, Objetivo, Desvío, Tarjeta de audio, Franja de desvío, Línea de la toma, Clic, Hueco del compás, Cuadrícula, Escalón, Rasgueo). Decisión de audio: `docs/adr/0005-audio-duplex-con-portaudio.md`.

## Problem Statement

Quiero afinar mi sentido del tiempo con la guitarra: caer exactamente sobre el pulso y también adelantarme o retrasarme a propósito (tocar «antes» o «después» del pulso). Hoy lo hago de oído: no sé si caigo 5 ms o 40 ms antes, ni si voy mejorando, ni a qué tempo empiezo a descomponerme. La app solo sabe analizar vídeos de rasgueos: no tiene un metrónomo con el que practicar ni oye lo que toco (el PRD 0008 dejó fuera «grabar al usuario tocando»).

## Solution

Un modo nuevo de la barra, «Pulso» (⌘9), que funciona sin vídeo. La app hace de metrónomo (el **Clic** de siempre) y oye mi guitarra eléctrica, conectada directa a una tarjeta de audio, y me enseña en vivo dónde cae cada rasgueo respecto al pulso, en milisegundos. Elijo un **objetivo** (sobre el pulso, antes o después, con un desvío y un margen) y la app pinta cada rasgueo de verde si cae en la zona o de naranja si no, y me dice de qué lado me pasé. Debajo, la **línea de la toma** crece mientras toco, para ver dónde estoy tocando en cada momento y no solo un resumen al final. Un plan de subida («De 60 a 100 BPM, subir 5 cada 8 compases», como el de la Práctica) sube el tempo solo. Cada **toma** se guarda sola en una carpeta que elijo, y luego puedo verla y oírla con el clic encima, ver qué huecos del compás fallo y a qué tempo me rompo.

## User Stories

### Entrar y preparar la tarjeta

1. Como guitarrista, quiero un modo «Pulso» en la barra de modos (⌘9), para practicar el sentido del tiempo sin abrir ningún vídeo.
2. Como guitarrista, quiero que «Pulso» sea el único modo que se pueda usar sin vídeo abierto, y que la app arranque en él si fue el último que usé, para ponerme a tocar nada más abrirla.
3. Como guitarrista con una tarjeta de audio, quiero elegir la tarjeta entre las que tienen entrada y salida y que se recuerde, para no repetirlo cada vez.
4. Como guitarrista, quiero elegir en qué entrada de la tarjeta tengo conectada la guitarra, para usar la que tenga a mano.
5. Como guitarrista, quiero ver el nivel de la entrada moviéndose (y en rojo cerca de saturar), para saber que la guitarra llega y con qué fuerza.
6. Como guitarrista, quiero que, si macOS me pide el permiso del micrófono y lo niego, el modo me diga dónde concederlo y el resto de la app siga funcionando, para no quedarme sin saber por qué no oye nada.
7. Como guitarrista, quiero que, si no hay tarjeta o se desconecta, el modo lo diga con claridad y el botón de empezar explique por qué está desactivado, para no pelearme con una app que parece colgada.
8. Como guitarrista, quiero un campo «Corrección (ms)», positivo o negativo, que se suma a la latencia que declara la tarjeta, para compensar cuando la guitarra me llega con retraso (por ejemplo, por un simulador de amplificador).
9. Como guitarrista, quiero ver qué latencia de ida y vuelta declara mi tarjeta, para decidir la corrección con un dato.

### El metrónomo

10. Como guitarrista, quiero poner los BPM (30–300), los pulsos por compás (1–12) y las subdivisiones por pulso (1–4), igual que en el panel de la cuadrícula del vídeo, para practicar cualquier compás.
11. Como guitarrista, quiero «Sonidos del clic…», con el mismo editor del clic del vídeo (un sonido y un volumen por hueco del compás), para acentuar o callar los huecos que quiera.
12. Como guitarrista, quiero que, de entrada, el clic suene en los pulsos y calle en las «y», para empezar sin configurar nada.
13. Como guitarrista, quiero que esos sonidos sean ajustes de este modo y no de ninguna canción, y que no cambien los de mis canciones, para no estropear lo que ya tengo.
14. Como guitarrista, quiero una casilla «Cuenta atrás de 1 compás», activada de serie, para entrar en el pulso sin atropellarme.
15. Como guitarrista, quiero que el clic sea exacto —sin que el tempo se desvíe ni se oigan saltos aunque la ventana esté ocupada—, para fiarme de él como referencia.
16. Como guitarrista, quiero empezar y parar con la barra espaciadora, para no soltar la guitarra.

### El objetivo

17. Como guitarrista, quiero elegir mi objetivo —sobre el pulso, antes o después—, para practicar cada una de las tres formas de tocar.
18. Como guitarrista, quiero que cada objetivo tenga un desvío y un margen de partida (0 ± 15, −30 ± 15 y +30 ± 15 ms) que pueda editar (desvío de −100 a +100 ms, margen de 1 a 50 ms), para adaptarlo a mi nivel.
19. Como guitarrista, quiero que el objetivo valga para todos los huecos de la cuadrícula y para toda la toma, para que la medida sea una sola y clara.
20. Como guitarrista, quiero que el objetivo, el tempo y el compás no se puedan cambiar a mano mientras dura la toma (salvo lo que haga el plan), para que lo guardado sea coherente.

### Tocar y ver en vivo

21. Como guitarrista, quiero empezar con «● Empezar» (o la barra espaciadora), con la cuenta atrás y luego la toma, y parar con la misma tecla.
22. Como guitarrista, quiero que cada rasgueo se marque en el instante en que empieza a sonar (no en su punto más fuerte), para que la medida no dependa de lo fuerte que rasgueo.
23. Como guitarrista, quiero que cada rasgueo se compare con el hueco más cercano de la cuadrícula, suene o no ese hueco, para practicar también con el clic callado en parte.
24. Como guitarrista, quiero ver cada rasgueo como un punto en la franja de desvío (verde dentro de la zona del objetivo, naranja fuera), con el pulso en el 0 y los antiguos apagándose, para ver dónde caigo.
25. Como guitarrista, quiero el último desvío en grande, con «en zona» o «fuera de la zona: N ms tarde» / «N ms pronto», para corregir al instante.
26. Como guitarrista, quiero ver cuántos de los últimos 16 están en zona, la media de los últimos 8 y la dispersión, para ver la tendencia.
27. Como guitarrista, quiero que el punto aparezca en menos de una décima de segundo desde que suena, para que sea de verdad en vivo.
28. Como guitarrista, quiero que lo que toque durante la cuenta atrás no cuente, para no ensuciar la toma.
29. Como guitarrista, quiero que el ruido de fondo o un zumbido no cuenten como rasgueo, y que dos ataques casi juntos cuenten como uno, para no ver puntos fantasma.
30. Como guitarrista, quiero un aviso cuando la cuadrícula sea tan rápida que no se distingan los ataques (huecos a menos de unos 60 ms), para no fiarme de una medida imposible.
31. Como guitarrista, quiero una segunda vista, «Huecos del compás», que en vivo enseñe los últimos 8 compases hueco a hueco, para ver si mis «y» caen más tarde que mis pulsos.

### La línea de la toma

32. Como guitarrista, quiero ver la línea temporal de toda la toma, que crece mientras toco con «ahora» en el borde derecho (a los 10 minutos veo los 10 minutos), para ver dónde estoy tocando en tiempo real y no solo un resumen.
33. Como guitarrista, quiero en esa línea un punto por rasgueo según su desvío y una línea gruesa con la mediana de cada pocos segundos (verde en zona, naranja fuera), para ver las tendencias.
34. Como guitarrista, quiero encima de la línea un resumen (duración, rasgueos, % en zona, media y dispersión) y poder acercar un tramo con Mayús + rueda al revisar (mientras toco la vista no se mueve), para tener el resumen a mano y mirar de cerca.

### El plan de subida

35. Como guitarrista, quiero un plan «De [60] a [100] BPM, subir [5] BPM cada [8] compases» con la escalera dibujada y el escalón actual resaltado, como en la Práctica, para subir el tempo sin tocar nada.
36. Como guitarrista, quiero que un plan «de 100 a 60» baje, para practicar también a menos velocidad.
37. Como guitarrista, quiero empezar a un tempo fijo («● Empezar») o con la subida («▶ Empezar con subida»), para practicar de las dos formas.
38. Como guitarrista, quiero que el tempo cambie justo al empezar el siguiente compás, sin huecos ni saltos del clic, para no perder el pulso en el cambio.
39. Como guitarrista, quiero «Saltar escalón» y «Reiniciar» mientras toco, que actúen en el siguiente compás.
40. Como guitarrista, quiero que al acabar el último escalón la toma siga a ese tempo hasta que pare, para no quedarme sin clic.
41. Como guitarrista, quiero ver cuánto durará el plan («9 escalones: 60 → 100 BPM · 3,7 min en 4/4»), para saber a qué me comprometo.
42. Como guitarrista, quiero que la línea de la toma marque cada cambio de escalón con una raya y el BPM, para ver a qué tempo empiezo a salirme de la zona.

### Las tomas

43. Como guitarrista, quiero que la primera vez que toque la app me pregunte la carpeta de tomas (proponiendo Documentos/Strumming/Tomas) y que luego pueda cambiarla, para guardarlas donde yo quiera, también en iCloud Drive.
44. Como guitarrista, quiero que la toma se guarde sola al parar (el audio sin pérdida y el análisis), para no perder lo que he tocado.
45. Como guitarrista, quiero que una toma de menos de 10 segundos o sin ningún rasgueo no se guarde (y que me lo diga), para no llenar la carpeta de pruebas.
46. Como guitarrista, quiero que, si la tarjeta se desconecta o falla durante la toma, se guarde lo tocado hasta ese momento y me lo diga, para no perder diez minutos de práctica.
47. Como guitarrista, quiero que, si no se puede guardar (disco lleno, carpeta que ya no existe), me lo diga y me deje elegir otra carpeta sin perder la toma.
48. Como guitarrista, quiero una lista de tomas con fecha, duración, tempo o plan, objetivo y % en zona, la más reciente arriba, para ver mi progreso.
49. Como guitarrista, quiero que la lista sea lo que hay en la carpeta (si muevo o borro tomas desde el Finder, la lista lo sigue), para no depender de un índice escondido.
50. Como guitarrista, quiero «Mostrar en el Finder», «Borrar el audio y quedarme solo con el análisis» y «Borrar», con confirmación, para gestionar el espacio.
51. Como guitarrista, quiero que abrir una toma que está solo en iCloud la descargue y lo diga, como con los vídeos.

### Revisar una toma

52. Como guitarrista, quiero abrir una toma y ver su resumen y una tabla por escalón (BPM, compases, % en zona, media), para saber a qué tempo se rompió.
53. Como guitarrista, quiero un cursor en la línea de la toma que se mueva con un clic, y elegir un tramo arrastrando, para mirar un trozo concreto.
54. Como guitarrista, quiero ▶ para oír la toma con mi guitarra y el clic regenerado con el tempo de cada escalón (casillas Guitarra y Clic), y que la franja repita lo que pasó en cada momento, para revivir la toma.
55. Como guitarrista, quiero la vista «Huecos del compás» del tramo elegido (o de toda la toma): un punto por compás en cada hueco, la media de cada uno y los huecos sin tocar, para descubrir, por ejemplo, que mis «y» llegan tarde.
56. Como guitarrista, quiero poder ver el análisis de una toma cuyo audio borré, con la reproducción desactivada y diciendo por qué.
57. Como guitarrista, quiero «← Volver a tocar» para volver a la preparación.

### Convivencia con el resto de la app

58. Como guitarrista, quiero que mientras dura una toma estén desactivados los demás modos y «Abrir…» y «Nuevo…» (con el motivo en su ayuda), y que cerrar la ventana la pare y la guarde, para no cortarla sin querer.
59. Como guitarrista, quiero que en este modo las teclas del vídeo no actúen, para no mover nada sin querer mientras toco.
60. Como guitarrista, quiero que entrar y salir del modo no toque el vídeo abierto (posición, bucle, velocidad) y que pare la Práctica si sonaba, para no perder mi sitio.
61. Como guitarrista, quiero que se recuerden entre sesiones la tarjeta, la entrada, la corrección, el tempo, el compás, las subdivisiones, los sonidos del clic, la cuenta atrás, el objetivo, el plan y la carpeta de tomas, para empezar a tocar sin preparar.
62. Como guitarrista, quiero que el modo tenga el aspecto de la app (oscuro, controles planos, los mismos iconos), para que no parezca un añadido.

### Paquete

63. Como guitarrista, quiero que la app empaquetada pida el permiso del micrófono con un texto claro y lleve lo necesario para el audio de la tarjeta, para que funcione igual que desde el código.

## Implementation Decisions

- **El modo.** Modo nuevo de la barra tras «Práctica», con ⌘9, icono 🥁 y entrada en el menú Modo. Es el único disponible sin vídeo abierto (el resto sigue desactivado como hasta ahora). Al entrar, su pantalla ocupa el sitio del vídeo, del transporte y de la línea de tiempo del vídeo, con la disposición de los demás modos: zona principal a la izquierda, panel de opciones a la derecha y la línea de la toma abajo. La pantalla es una pieza autónoma, que no sabe de vídeos, para poder pasarla a una ventana aparte si en el uso no convence en la barra.
- **Arranque y teclado.** Si fue el último modo usado, la app arranca en él aunque no haya vídeo; abrir un vídeo con este modo activo no cambia de modo. Entrar y salir no toca el vídeo abierto; entrar para la Práctica si sonaba. La barra espaciadora empieza (a tempo fijo) y para; las teclas del vídeo no actúan; la subida solo se empieza con su botón.
- **Durante una toma.** Los demás modos, «Abrir…» y «Nuevo…» se desactivan con una ayuda que lo explica (el mismo mecanismo con el que «Recortar» bloquea los otros modos); cerrar la ventana o salir de la app para la toma y la guarda.
- **El metrónomo.** Es el **Clic**: la misma síntesis de sonidos, un sonido y un volumen por hueco del compás y el mismo editor, pero con ajustes propios del modo, guardados aparte de los de las canciones y de la preferencia global de estas. De entrada, clic en los pulsos y silencio en las «y». BPM 30–300, pulsos por compás 1–12, subdivisiones 1–4, como el panel de la cuadrícula.
- **El clic se genera por muestras.** Una línea temporal del metrónomo (pura) da, para un plan, un compás, una subdivisión, unos ajustes del clic y una frecuencia de muestreo, la posición de cada hueco y el audio del clic de cualquier tramo. No hay reloj de ventana de por medio: no se desvía ni da saltos. Los sonidos del Clic se llevan a la frecuencia de la tarjeta.
- **El plan.** Tempo inicial y final, salto en BPM y compases por escalón: la idea del plan de la Práctica, pero en BPM y compases, en un tipo propio (la Práctica no cambia). Un plan que baja vale. El tempo cambia justo en la línea del siguiente compás; «Saltar escalón» y «Reiniciar» también actúan en ella. Sin plan (tempo fijo) es un único escalón sin final. Al acabar el último, sigue a ese tempo hasta parar.
- **Cuenta atrás.** Un compás opcional (activado de serie) al tempo del primer escalón; sus rasgueos no cuentan. La toma empieza en el primer pulso tras ella: el audio guardado incluye también la cuenta atrás y el análisis se refiere al primer pulso.
- **El puerto de audio y la tarjeta.** Un puerto nuevo de audio dúplex: listar las tarjetas con entrada y salida (nombre, canales, frecuencia, latencias declaradas) y abrir una corriente que, en cada llamada, recibe un bloque de la guitarra y entrega el del clic. Un adaptador de PortAudio (`sounddevice`) y otro falso para las pruebas (ADR 0005); Qt sigue para todo lo demás, también para oír una toma. La guitarra es mono y se elige el canal de entrada; el clic sale por las dos primeras salidas; la tarjeta elegida se recuerda por nombre y, si ya no está, se avisa y se enseña la lista.
- **Latencia.** La de ida y vuelta que declara la tarjeta para la corriente abierta, más el campo «Corrección (ms)» (de −50 a +50, con decimales). El desvío ya sale con ambas aplicadas. Sin calibración con cable en la primera versión (ADR 0005).
- **La guitarra se oye por el monitor directo de la tarjeta;** la app no la reproduce. Entrada y salida son de la misma tarjeta.
- **Nivel y permisos.** Un medidor de pico con rojo cerca de saturar. Sin permiso de micrófono, sin tarjeta o con una tarjeta que desaparece a mitad: mensajes claros en el panel, el botón de empezar dice por qué está desactivado y nada se cuelga.
- **El detector de ataques.** Propio, en el dominio, causal y por bloques (mira al futuro solo unos milisegundos): filtro paso alto, relación de energía entre una ventana corta tras el instante y una larga antes (en decibelios), umbral y suelo absoluto para ignorar el zumbido, y un tiempo de reposo entre ataques (60 ms como mucho, recortado a la mitad del hueco en cuadrículas rápidas). Marca el comienzo de la subida, no el pico. La precisión buscada es de pocos milisegundos; los valores concretos se ajustan con la guitarra real (fase 4).
- **Desvío y veredicto.** Cada ataque se asigna al hueco más cercano de la línea temporal del metrónomo, suene o no, y su desvío es la diferencia en ms (negativo = antes). Respecto al objetivo, un rasgueo está en zona o fuera (con los ms que le faltan para la zona y el lado). Resúmenes: rasgueos, % en zona, media y dispersión, de los últimos 16, de los últimos 8, de cada escalón y de toda la toma.
- **Hilos.** La llamada de audio solo copia y mezcla: no analiza, no dibuja y no escribe a disco. El análisis y la escritura van en otros hilos; la ventana lee los resultados unas 30 veces por segundo.
- **Las vistas.** Franja de desvío (los últimos 16 rasgueos, con el último en grande), Huecos del compás (en vivo, los últimos 8 compases; al revisar, el tramo elegido o toda la toma) y línea de la toma (un punto por rasgueo, la mediana de cada 4 s en verde o naranja, una raya con el BPM por escalón, «ahora» o cursor, selección y zoom con Mayús + rueda salvo mientras se toca). Todas con el aspecto de la app.
- **La toma.** Un archivo de análisis (versión, fecha, tarjeta, frecuencia, latencia declarada y corrección, ajustes del clic, objetivo, plan o tempo fijo, tramos con su tempo y sus compases, y cada ataque con su hueco y su desvío) y el audio sin pérdida (mono, con el mismo nombre). Se llaman «Toma AAAA-MM-DD HH.MM». La lista es lo que hay en la carpeta, sin índice aparte. El audio se escribe mientras se toca y el análisis al parar; una toma de menos de 10 s o sin rasgueos se descarta y se borra su audio. Un audio suelto (la app se cerró a mitad) no aparece en la lista.
- **La carpeta.** Se pregunta la primera vez que se empieza (propuesta: Documentos/Strumming/Tomas) y se cambia desde el panel; las tomas viejas no se mueven. Un archivo de iCloud «solo en la nube» se descarga al abrir la toma, con la misma comprobación que usan los vídeos. Si el guardado falla, la toma se conserva en una carpeta temporal hasta que se elija otra.
- **Revisar.** La reproducción mezcla el audio de la toma con el clic regenerado a partir de los tramos y los ajustes guardados, y lo manda por la salida normal de Qt; el cursor sigue el reloj de esa reproducción y la franja repite lo ocurrido en ese instante. «Borrar el audio» deja el análisis (se ve, no se oye); «Borrar» quita los dos; ambos piden confirmación.
- **Ajustes recordados.** Tarjeta, canal, corrección, BPM, pulsos, subdivisiones, sonidos del clic, cuenta atrás, objetivo (tipo, desvío, margen), plan y carpeta de tomas, como ajustes propios del modo.
- **Paquete.** `sounddevice` declarada como dependencia; la biblioteca de PortAudio que trae entra en el paquete; el texto del permiso de micrófono en el `Info.plist`. La firma de la app es ad hoc: si el permiso exigiera algo más, se verá al construir.
- **Arquitectura.** Dominio puro: línea temporal del metrónomo, plan, detector, asignación y veredicto, resúmenes y formato de la toma. Aplicación: el puerto de audio dúplex, el caso de uso «tomar» y el almacén de tomas. Adaptadores: PortAudio, FLAC (`soundfile`, ya declarada), la carpeta de tomas y la interfaz. `tests/test_architecture.py` sigue en verde.
- **Glosario.** Entran Pulso, Tarjeta de audio, Objetivo, Desvío, Toma, Carpeta de tomas, Franja de desvío y Línea de la toma; se amplían Rasgueo, Cuadrícula, Escalón y Clic. Un ADR (0005) recoge el audio dúplex.

## Testing Decisions

- Un buen test comprueba lo que se ve y se obtiene (qué desvío sale, qué dibuja la franja, qué hay en el archivo, qué se oye al revisar, qué hace cada control), no cómo se calcula por dentro.
- **Punto más alto: la ventana principal sin pantalla con una tarjeta falsa.** En lugar de PortAudio, la tarjeta falsa entrega a la corriente rasgueos sintéticos colocados a desvíos conocidos respecto a las posiciones exactas del clic (y corre sin esperar el tiempo real). Así una sola prueba cubre del clic al dibujo, y a lo guardado.
- **Dominio (tablas de casos):** la línea temporal del metrónomo (huecos, cambio de tempo en la línea del compás, cuenta atrás, plan que sube, que baja y de un solo escalón); el detector con rasgueos sintéticos (seis cuerdas repartidas en 15–50 ms, bajadas y subidas, con ruido, con zumbido, con un acorde sonando, dos ataques juntos, cuadrícula rápida) y su precisión en ms; la asignación y el veredicto (antes y después, bordes de la zona); los resúmenes; el archivo de la toma (guardar y abrir, versión desconocida, valores que sobran, audio borrado).
- **Ventana sin pantalla:** modo y teclas, desactivación durante la toma, ajustes recordados, panel de la tarjeta (lista, canal, nivel, mensajes), objetivo, plan, lista de tomas, revisar y reproducir, borrar.
- **Dibujo con `QImage`** de la franja, los huecos y la línea, como las pruebas del cuadro de acordes (se miden las marcas de tinta que importan, no los píxeles uno a uno).
- **La corriente real de PortAudio:** solo lo que no necesita tarjeta (listar dispositivos, errores). La cadena real —tarjeta, guitarra, latencia y la sensación de caer sobre el clic— solo la comprueba la persona (fases de tipo HITL).
- Antecedentes: `tests/test_click.py` y `tests/test_click_ui.py` (clic y su editor), `tests/test_practice_ui.py` y `tests/test_practice_session.py` (la ventana sin pantalla y la sesión), `tests/test_modes_chords.py` (dibujo con `QImage`), `tests/test_slow_cache.py` (la carpeta como lista), `tests/test_architecture.py`.
- El aspecto no se verá en la app real hasta que la persona lo mire; el audio con su guitarra, tampoco.

## Out of Scope

- El micrófono del Mac y las tarjetas con la entrada y la salida en dispositivos distintos (la primera versión es solo tarjeta de audio con la guitarra conectada directa).
- Calibrar la latencia con un cable (se añadirá si la prueba con la tarjeta real muestra que la declarada no basta).
- Que la app reproduzca la guitarra (monitor por software) y los simuladores de amplificador.
- Alternar objetivos dentro de una toma, cambiar el objetivo o el tempo en vivo y medir el escalón en segundos en vez de compases.
- Compases en silencio (el clic calla unos compases y sigues tú el pulso), registro de práctica entre tomas y comparar tomas.
- Detectar la dirección (↓↑) o juzgar el patrón de rasgueo, y corregir a mano los ataques detectados.
- Copiar el tempo y el compás del vídeo abierto.
- Exportar tomas (CSV o vídeo) y compartirlas.
- Windows y Linux.

## Further Notes

- Origen (2026-12-19): «una pestaña para practicar ritmos. La app se comportará como un metrónomo e irá grabando lo que yo toco y quiero ver lo que yo toco respecto del pulso. Quiero practicar tocar sobre el pulso, tocar antes del pulso o después del pulso». Es la idea de «grabarte y compararte» que el PRD 0008 dejó fuera, con un metrónomo propio en lugar de la cuadrícula de un vídeo.
- Las respuestas del grill: se ve en vivo y se guarda la toma; objetivo con margen editable; tarjeta de audio con la guitarra directa; latencia declarada más corrección; franja de desvío más una línea de toda la toma («si practico 10 minutos, que vea la línea temporal de esos 10»); carpeta de tomas elegida por la persona (en lugar de la de datos de la app que se recomendó); un plan «parecido al de la Práctica», medido en compases; un modo de la barra.
- Supuestos dichos en voz alta y aceptados: se evalúan todos los huecos de la cuadrícula, suenen o no; la toma se guarda sola al parar; cuenta como rasgueo cualquier ataque que se oiga; la guitarra se oye por el monitor directo de la tarjeta y la app solo hace sonar el clic por la misma tarjeta; macOS pide el permiso de micrófono la primera vez; las tomas no se editan a mano.
- Precisión (guiones desechables, no van al repositorio): con rasgueos sintéticos (seis cuerdas repartidas, ataque con ruido, bajadas y subidas alternas) un detector causal en el dominio del tiempo dio ±0,5–3 ms con un sesgo de unos 1 ms (calibrable); el detector de ataques del análisis de vídeo, probado con 60 s de «Quan somrius», marca los ataques una mediana de 28 ms tarde por su ventana de 93 ms. Este modo necesita el suyo; el del vídeo queda como está, anotado por si algún día se quiere corregir. Lo que no se pudo comprobar sin tarjeta: la latencia real frente a la declarada y su variación entre arranques; cómo separa el detector la guitarra eléctrica directa real.
- Un margen de ±15 ms es realista con esta precisión; por debajo de unos 10 ms ya manda la variación natural de quien toca.

### Decisiones tomadas al implementar (2026-12-20, sin la persona delante)

La persona aprobó el PRD y las siete fases y se fue a dormir («lo reviso mañana»); estas son las decisiones pequeñas que se tomaron por ella, siempre por la opción más simple. Todo lo que dependa de la tarjeta, la guitarra o la pantalla real está marcado «sin validar a ojo» en `docs/issues/0020-pulso.md`.

**Fase 1 — el modo y su metrónomo**
- Al entrar en Pulso el vídeo se pausa (no se toca su posición, su bucle ni su velocidad) y se queda así al salir.
- Los ajustes del clic del modo se guardan aparte de los de la Práctica (`pulso/click`): el clic de Pulso es «el Clic», pero con su propia configuración.
- Mientras suena se bloquean los demás modos, «Abrir…» y «Nuevo…», con el motivo en la ayuda emergente.

**Fase 2 — el plan de subida**
- «Saltar escalón» y «Reiniciar» actúan en la primera barra de compás que llega al menos 0,3 s después de pulsar (nunca dentro de la cuenta atrás). Saltar varias veces seguidas suma; en el último escalón no hace nada.
- Mientras corre el plan, el campo de BPM enseña el escalón de ahora y, al parar, vuelve al tempo fijo que había. El plan se recuerda aparte del tempo fijo.

**Fase 3 — la tarjeta**
- La corriente se abre al entrar en el modo (no al empezar) para que el medidor de nivel siga la guitarra; se queda abierta hasta salir.
- Si no se recordaba ninguna y solo hay una tarjeta, se elige sola; si la recordada ya no está, se avisa y no se elige otra.
- **Sin tarjeta (o si no se puede abrir) no suena nada**: el botón de empezar y la barra espaciadora explican por qué. Ya no se reproduce el clic por la salida del Mac como en la fase 1.
- La lista de tarjetas solo se vuelve a pedir a PortAudio con la corriente cerrada (si no, se rompería la que está abierta).
- La tarjeta, la entrada y la corrección se bloquean mientras suena.
- PortAudio no avisa de que macOS ha negado el micrófono: se deduce de tres segundos de silencio digital exacto y se enseña un aviso con el motivo probable.
- Desenchufar la tarjeta se detecta porque la corriente deja de estar activa; **no se ha comprobado con una tarjeta real**.
- La comprobación de latencia con un cable (`tools/pulso_latencia.py`) queda para la persona; su resultado va en el ADR 0005.

**Fase 4 — cada rasgueo respecto al pulso**
- Valores de partida del detector, medidos con rasgueos sintéticos: salto de **7 dB** (con 9 se perdían subidas tras un acorde sonando; con 5–6 aparecían ataques de más), suelo 0,0015, reposo 60 ms recortado a la mitad del hueco más rápido, sesgo 0. Quedan **por ajustar con la guitarra real**.
- El análisis va en un hilo propio alimentado por una cola; la llamada de audio solo copia el bloque. Los tests usan `drain()` para no depender del hilo.
- «Huecos del compás» enseña la media por celda y, debajo, la media de cada hueco. La franja tiene una escala fija de ±100 ms; lo que cae fuera se dibuja como un aro pegado al borde.
- Se descarta el BPM grande de la fase 1 (el tempo ya está en la barra inferior); se conserva una fila pequeña de puntos con el hueco que suena.
- Cada objetivo (Sobre, Antes, Después) recuerda su propio desvío y su margen.
- Con huecos de menos de 60 ms el modo avisa (bajo el metrónomo, en la descripción del plan y en el pie de la pantalla) de que no se pueden distinguir los ataques.
- Al cambiar el objetivo con la toma parada, la franja vuelve a medir lo mismo con la zona nueva.

**Fase 5 — la toma**
- El audio de la toma (FLAC mono de 16 bits, cuenta atrás incluida) se escribe en una carpeta **provisional** del sistema mientras suena y se copia a la carpeta de tomas, junto con el análisis, al parar. Si la carpeta falla (disco lleno, ya no existe, es un archivo) la toma no se pierde: espera, el botón de empezar se desactiva con el motivo en su ayuda y se ofrece «Guardar en otra carpeta…» o «Descartar la toma». Si el audio no se puede escribir, la toma se guarda solo con el análisis y lo dice.
- **La carpeta se pregunta al guardar la primera toma que merezca guardarse** (no al empezar, para no estorbar): se propone Documentos/Strumming/Tomas y se puede elegir otra o dejarlo para luego (la toma espera). Una toma descartada nunca pregunta nada.
- Cerrando la ventana en mitad de una toma se guarda sin preguntar; si aún no había carpeta elegida va a la propuesta, esta vez, y no se recuerda. Si falla justo entonces, el audio provisional se queda en la carpeta temporal del sistema (no hay recuperación al volver a abrir).
- La duración de la toma cuenta desde el primer pulso hasta que se para (la cuenta atrás no suma); por eso «menos de 10 s» se mide sin ella, aunque el audio la incluya.
- Dos tomas en el mismo minuto no se pisan: la segunda lleva « (2)».
- Si la tarjeta se va a mitad, se para, se guarda lo tocado con una nota (también dentro del análisis) y se avisa.
- Archivo de análisis, versión 1: cada rasgueo como `[instante, hueco, desvío]` (el compás, el escalón y el tempo se recalculan con los tramos), los tramos con su escalón, tempo, inicio, fin y compases (los del último, con decimales) y un resumen para la lista de la fase 6. Lo que sobra se ignora y una versión de más adelante se ignora entera.
- La línea de la toma enseña al menos 10 s (mientras dura menos) y después toda la toma con «ahora» en el borde derecho; arriba es «después del pulso». La mediana de cada 4 s va como una raya gruesa (verde en zona, naranja fuera). El zoom con Mayús + rueda y la selección se dejan para la fase 6 (revisar).
- Un retoque general: un chip bloqueado que estaba elegido se sigue viendo elegido (antes parecía apagado, y con el objetivo bloqueado no se sabía cuál era).

**Fase 6 — las tomas: la lista y revisar una**
- La lista vive dentro de la sección «Tomas» (tras «Plan de práctica»). Al abrir una toma, la sección «Revisión» (cabecera, cuatro números, tabla por escalón, «Mostrar en el Finder», «Borrar el audio…», «Borrar la toma…») ocupa el sitio de Tarjeta de audio, Metrónomo, Objetivo y Plan, y «Tomas» queda justo debajo, con la abierta resaltada. **Por ver a ojo:** tocando, la lista queda al final del panel (hay que bajar); si estorba, se sube.
- La carpeta es la lista, sin vigilarla: se vuelve a leer al entrar en el modo, al guardar una toma, al cambiar de carpeta, al volver a «Tomas» desde la revisión y al volver a la app desde el Finder. Se ordena por la fecha que lleva la toma (no por el nombre del archivo), se enseñan las 100 más recientes y se dice cuántas más hay. Un análisis que no se puede leer o es de una versión de más adelante no sale.
- El audio de una toma es solo un **nombre junto al análisis**: una ruta con carpetas se reduce a su nombre y nunca se sale de la carpeta de tomas.
- Se oye por la salida de sonido de siempre del Mac (no por la tarjeta), con el volumen y el silencio de la franja de abajo. La guitarra se adelanta lo que tardó en llegar (la latencia de ida y vuelta de la toma) para que caiga a la vez que el clic que la persona oyó; el clic se regenera con los tramos y los sonidos que se guardaron con la toma (o los de por defecto si no los había). El audio se lee del disco a trozos mientras suena (no se carga entero).
- ▶ toca desde el cursor hasta el final de la toma y se para solo; si ya estaba al final, empieza desde el principio, cuenta atrás incluida. El tramo elegido no limita lo que suena: solo cambia los números, la tabla y los huecos. Elegir un tramo con la toma parada coloca el cursor en su principio; con la toma sonando no lo mueve. La barra espaciadora oye y pausa; para empezar otra toma hay que «Volver a tocar».
- Cursor: un clic. Tramo: arrastrar. Acercar: Mayús + rueda alrededor del puntero (×1,25 por muesca, no más de 2 s); la rueda horizontal desplaza; un doble clic vuelve a ver la toma entera y quita el tramo. Mientras la toma sigue creciendo (tocando) la vista no se acerca.
- La franja, al revisar, enseña los 16 rasgueos anteriores al cursor y el número grande es el del último antes de él. Los huecos del compás son un gráfico de puntos (un punto por compás, la raya blanca es la media del hueco, escala ±75 ms con lo de fuera pegado al borde) en lugar de la tabla de los últimos 8 compases de cuando se toca.
- La tabla por escalón asigna cada rasgueo al tramo en que cae su hueco (el último tramo llega hasta el final); a tempo fijo hay una sola fila sin número de escalón. El % en zona se pinta verde desde el 60 %.
- Una toma sin audio (borrado, o que no se pudo escribir) se ve igual y suena solo el clic; lo dice en «Revisión» y apaga la casilla «Guitarra». Si el audio está solo en iCloud se pide con `brctl download`, se mira cada 2 s durante 5 minutos y mientras tanto se ve y suena el clic; el análisis (pequeño) se baja solo al leerlo. **No se ha probado con iCloud de verdad.**
- «Borrar el audio…» deja el análisis con el audio vacío (se escribe a un archivo `.part` y se cambia de golpe) y «Borrar la toma…» borra los dos archivos; los dos piden confirmación y avisan de que no se puede deshacer.
- Con una toma en marcha la lista se apaga (y dice por qué en su ayuda). Salir del modo mientras se revisa cierra la revisión: al volver se está tocando. Elegir otra vez «Pulso» estando en la revisión no la deshace.
- En las pruebas, un diálogo de confirmación o abrir el Finder de verdad es un error (el `conftest` los prohíbe) y la salida de sonido es un doble que recoge lo que el motor entrega.
