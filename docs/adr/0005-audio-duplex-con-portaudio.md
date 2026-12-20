# 0005 · Audio dúplex con PortAudio para el modo «Pulso»

**Estado:** propuesta; se confirma al probarla con la tarjeta de audio de la persona que usa la app (fase 3 del PRD 0020). **Fecha:** 2026-12-19.

## Contexto
El modo «Pulso» (PRD 0020) mide, en milisegundos, dónde cae cada rasgueo respecto a un clic que la propia app hace sonar. Para eso
necesita saber **exactamente** cuánto pasa entre que el clic sale y que la guitarra entra: salida y entrada tienen que compartir
reloj. Qt Multimedia ofrece la entrada (`QAudioSource`) y la salida (`QAudioSink`) como dos objetos que se arrancan por separado y
no dan marcas de tiempo del hardware: el desfase entre las dos corrientes puede cambiar en cada arranque y la app no tendría cómo
medirlo (no se ha medido: hace falta una tarjeta de verdad). Hoy todo el audio de la app sale por `QAudioSink` (ADR 0004) y no hay
ninguna entrada.

## Decisión
- Para este modo, **una corriente dúplex de PortAudio** (biblioteca `sounddevice`) abierta sobre una sola tarjeta: en cada llamada
  llega un bloque de la guitarra y se entrega el del clic, así que cada muestra de uno y de otro tienen una posición común. La app
  descuenta la latencia de ida y vuelta que la tarjeta declara y deja un campo «Corrección (ms)» para lo que falte.
- Va detrás de **un puerto propio** (listar tarjetas, abrir la corriente), con un adaptador de PortAudio y otro falso para las
  pruebas, como el resto de piezas intercambiables (ADR 0003).
- **Qt sigue haciendo todo lo demás**: la reproducción de los otros modos y también oír una toma ya grabada (ahí no hay nada que
  alinear: la guitarra y el clic se mezclan en el mismo búfer).
- `sounddevice` pasa a ser una dependencia declarada y su biblioteca nativa entra en el paquete; el `Info.plist` declara el permiso
  de micrófono (macOS trata la entrada de una tarjeta de audio como un micrófono).

## Alternativas consideradas
- **Entrada y salida con Qt Multimedia** (sin dependencia nueva): lo más sencillo, pero deja el desfase entre las dos corrientes sin
  controlar y sin poder medirlo; habría que calibrarlo con un cable en cada arranque. Descartada.
- **Calibrar con un cable de la salida a la entrada** antes de cada sesión: da el número real, pero obliga a tener el cable puesto y
  se estropea si cambia la tarjeta o el tamaño del búfer. Queda como mejora si la latencia declarada se desvía demasiado en la
  prueba con la tarjeta real (más de 2–3 ms): un botón «Calibrar con cable».
- **Core Audio directo** (con `pyobjc`): máximo control, pero mucho más código nativo que mantener para lo que PortAudio ya resuelve.

## Consecuencias
- Hay dos pilas de audio en la app (Qt y PortAudio); solo la de PortAudio toca la entrada.
- Una dependencia nativa más en el paquete y el aviso de permiso de micrófono la primera vez.
- La primera versión exige que entrada y salida sean de la misma tarjeta: el micrófono del Mac y las tarjetas separadas quedan fuera.
- Lo que declara la tarjeta puede no ser exacto: se comprueba con la tarjeta real (fase 3) y el resultado se anota aquí.
- La llamada de audio de PortAudio corre en un hilo suyo y no puede esperar: solo copia y mezcla; el análisis y la escritura a disco
  van en otros hilos.

## Comprobación con la tarjeta real (pendiente de la persona)
Hecho con la tarjeta falsa (2026-12-19): la corriente dúplex se abre al entrar en el modo y se mantiene abierta mientras se está en él, de modo
que el medidor de nivel sigue la guitarra antes de empezar; lo que sale y lo que entra comparten la posición de la corriente bloque a bloque;
la desconexión se detecta cuando PortAudio deja la corriente inactiva y el permiso de micrófono denegado se sospecha cuando la entrada lleva
tres segundos en silencio digital (PortAudio no avisa del permiso). **Ninguna de las tres cosas se ha visto con una tarjeta de verdad.**

Falta: conectar con un cable la salida de la tarjeta a la entrada que se vaya a usar y ejecutar
`venv/bin/python tools/pulso_latencia.py "Nombre de la tarjeta" 1 5`. Compara la latencia medida con la declarada y su variación entre
arranques, y dice qué hacer. Anotar aquí el resultado (tarjeta, frecuencia, declarada, medida, variación); si la variación pasa de 1 ms o la
diferencia de 2–3 ms que no se arregle con «Corrección (ms)», proponer «Calibrar con cable» como fase aparte y cambiar el estado de esta
decisión.
