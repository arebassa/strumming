# PRD: Práctica — tocar encima de la canción con stems, velocidad en vivo y subida progresiva

Estado: listo para implementar (`ready-for-agent`). Archivo local, igual que los PRD anteriores (el proyecto no tiene gestor de incidencias).
Decisión de arquitectura: `docs/adr/0004-practica-con-stems-y-audio-propio.md`. Vocabulario: `CONTEXT.md` (Stem, Práctica, Escalón, Cuadrícula, Superposición).

## Problem Statement

Cuando ya tengo preparada una canción (rasgueos, cuadrícula, acordes) quiero tocar encima y mejorar mi rasgueo. Hoy el audio ralentizado
suena con la mezcla completa: la voz y los demás instrumentos tapan la guitarra que intento seguir, y subir la velocidad poco a poco
obliga a cambiarla a mano, a renderizar cada velocidad o a conformarme con la calidad del modo rápido. Además, el vídeo no me
aporta nada mientras toco y consume CPU y batería.

## Solution

Un modo **Práctica**, aparte de los demás, en el que oigo solo los **stems** que elijo (guitarra, voz, bajo, batería, piano…), con
volumen propio, a cualquier velocidad en vivo y con la calidad del estirador fino. El clic del metrónomo es una fila más del
mezclador. Puedo configurar una **subida progresiva** por **escalones** (60 → 70 → 80 → 90 → 100 %), cada uno repetido unas vueltas del
bucle (o de la canción entera si no hay bucle), con una escalera que muestra por dónde voy. Puedo apagar el vídeo y ver solo la
superposición (metrónomo, acordes grandes, velocidad y escalón). Puedo exportar el vídeo con los stems elegidos, a una velocidad
fija o con la subida completa, para practicar fuera de la app.

## User Stories

1. Como guitarrista, quiero entrar en un modo Práctica, para tocar encima de una canción ya preparada sin los controles de edición.
2. Como guitarrista, quiero que al entrar por primera vez en la Práctica de una canción se separe el audio en stems con una barra de progreso, para no tener que hacer nada más.
3. Como guitarrista, quiero que los stems se guarden junto a la canción, para que las siguientes veces la Práctica abra al instante.
4. Como guitarrista, quiero que solo aparezcan los stems que suenan de verdad en mi vídeo, para no ver filas vacías.
5. Como guitarrista, quiero un interruptor por stem, para elegir qué instrumentos oigo.
6. Como guitarrista, quiero un deslizador de volumen por stem, para dejar la voz o el bajo de fondo sin silenciarlos.
7. Como guitarrista, quiero hacer doble clic en un stem para oírlo en solitario, para aislarlo rápido.
8. Como guitarrista, quiero oír solo la guitarra ralentizada, para seguir mi instrumento sin que lo tape nada.
9. Como guitarrista, quiero que el audio ralentizado conserve la calidad del estirador fino, para distinguir los ataques de cada rasgueo.
10. Como guitarrista, quiero cambiar la velocidad en vivo, sin renderizar ni esperar, para probar velocidades al vuelo.
11. Como guitarrista, quiero que el tono no cambie al ralentizar, para que suene afinado.
12. Como guitarrista, quiero que el audio no se corte ni se desincronice al cambiar la velocidad, para no perder el hilo.
13. Como guitarrista, quiero pausar, saltar por la línea de tiempo y cambiar el bucle con el audio reaccionando al instante, para practicar un tramo sin esperas.
14. Como guitarrista, quiero que el audio sea el reloj y el vídeo le siga, para que el sonido nunca salte aunque el vídeo se retrase un fotograma.
15. Como guitarrista, quiero que la latencia del audio se compense, para que lo que veo coincida con lo que oigo.
16. Como guitarrista, quiero oír el clic del metrónomo como una fila más del mezclador, con su interruptor y su volumen.
17. Como guitarrista, quiero que el clic siga la cuadrícula a la velocidad actual, para tocar a tiempo.
18. Como guitarrista, quiero una cuenta atrás de un compás con ese clic antes de empezar el bucle, para entrar a tiempo.
19. Como guitarrista, quiero configurar una subida progresiva (velocidad inicial, final, incremento y vueltas por escalón), para ir subiendo sin tocar nada.
20. Como guitarrista, quiero que cada vuelta sea una pasada por el bucle marcado o, sin bucle, por la canción entera, para que funcione siempre.
21. Como guitarrista, quiero ver la subida como una escalera con el escalón actual resaltado, para saber por dónde voy.
22. Como guitarrista, quiero ver «escalón 2 de 5 · vuelta 3 de 4 · después 80 %», para saber cuánto falta.
23. Como guitarrista, quiero saltar un escalón o reiniciar la subida, para adaptarme a cómo me va.
24. Como guitarrista, quiero poder parar la subida y quedarme en la velocidad actual, para repetir un escalón que me cuesta.
25. Como guitarrista, quiero apagar el vídeo en la Práctica, para ahorrar CPU y batería.
26. Como guitarrista, quiero que con el vídeo apagado se vea la superposición (metrónomo visual, acorde actual y siguiente, velocidad y escalón) sobre fondo oscuro, para leer los acordes con la guitarra en el regazo.
27. Como guitarrista, quiero que el interruptor del vídeo se recuerde entre sesiones, para no tener que cambiarlo cada vez.
28. Como guitarrista, quiero que la línea de tiempo, los acordes y el bucle sigan disponibles en la Práctica, para practicar un compás concreto.
29. Como guitarrista, quiero que la app me pregunte antes de descargar PyTorch y el modelo (~700 MB), para decidir si quiero hacerlo.
30. Como guitarrista, quiero ver el progreso de esa instalación y poder cancelarla, para saber que sigue trabajando.
31. Como guitarrista, quiero que los demás modos funcionen igual aunque no instale nada, para no depender de la separación.
32. Como guitarrista, quiero que, si la separación falla, la app me lo explique y me deje seguir con la mezcla completa, para no quedarme bloqueado.
33. Como guitarrista, quiero exportar el vídeo con los stems elegidos y sus volúmenes, para llevarme mi mezcla de práctica al móvil o al iPad.
34. Como guitarrista, quiero exportar a la velocidad fija que tengo puesta, con la superposición como en la exportación actual.
35. Como guitarrista, quiero exportar la subida completa (cada escalón repetido sus vueltas), para practicar fuera de la app con la progresión ya hecha.
36. Como guitarrista, quiero que la exportación use el estiramiento por archivo, para tener la mejor calidad.
37. Como guitarrista, quiero que la exportación con la subida muestre el escalón actual en la superposición, para ver la velocidad por la que voy.
38. Como guitarrista, quiero que el audio de la Práctica quede alineado con el vídeo al milisegundo útil para tocar (≤ 20 ms), para que no se note desfase.

## Implementation Decisions

- **Modo aparte.** La Práctica no sustituye al reproductor actual (`QMediaPlayer`): los demás modos siguen como hasta ahora. En la Práctica el audio propio es el reloj y el vídeo, mudo, le sigue.
- **Puertos nuevos** (en `application/ports.py`): separador de stems, motor de audio de Práctica (reproducción de una mezcla de stems con velocidad variable en vivo, posición, bucle, latencia), instalador de dependencias de separación.
- **Adaptadores nuevos.** Separación con Demucs `htdemucs_6s` ejecutada **en un intérprete aparte** (el de la carpeta propia donde se instala PyTorch), por `subprocess`: la app no importa PyTorch. Motor de audio con rubberband (API en C, por `ctypes`, motor fino, tiempo real, canales juntos) y salida con `QAudioSink`. Ambos respetan las reglas de `tests/test_architecture.py` (los adaptadores no se importan entre sí; solo `bootstrap.py` los conoce).
- **Dominio puro y probable sin pantalla:** plan de escalones (velocidades, vueltas, escalón actual y siguiente, saltar, reiniciar), mezcla de stems con volúmenes, detección de stems con sonido (energía), compensación de latencia.
- **Caché de stems** junto a la canción, con identificación del vídeo y del modelo para invalidarla.
- **Instalación bajo demanda** en `~/Library/Application Support/Strumming`, previa confirmación, con progreso y cancelación. La separación se hace al primer uso de la Práctica en cada canción (~4 s por cada 20 s de audio con la GPU del M4).
- **El clic del metrónomo** es una fila más del mezclador y reutiliza el generador de clic existente, sincronizado con la cuadrícula y la velocidad actual; la cuenta atrás de un compás usa el mismo clic.
- **Interruptor «Ver vídeo»:** apagado, el área del vídeo muestra solo la superposición sobre fondo oscuro (metrónomo, acordes, velocidad, escalón).
- **Exportación:** mezcla los stems elegidos con sus volúmenes, la estira por archivo con rubberband fino y la une al vídeo ya ralentizado con la superposición. Con la subida progresiva, concatena cada escalón repetido sus vueltas (una vuelta = bucle o canción entera), con el escalón en la superposición. Reutiliza `ExportVideo`/`SlowVideo`.
- **Latencia:** el motor fino añade 46 ms (el rápido, 23 ms); el vídeo se retrasa esa cantidad.
- Cambio de velocidad en vivo sin cortes: probado con bloques de 512 muestras y cambios 60→70→80→100 %, sin quedarse sin tiempo de cálculo (peor caso 5,2 ms de 11,6 ms).
- Antes de implementar los nombres de puertos y adaptadores, se confirman con la persona usuaria (como en el ADR 0003).

## Testing Decisions

- **Qué es un buen test aquí:** comprueba comportamiento externo (qué se oye, qué velocidad hay en cada vuelta, qué stems suenan, qué queda en el archivo exportado), no cómo se llaman las clases internas.
- **Costuras propuestas (a confirmar):** (1) dominio puro, con pruebas directas; (2) casos de uso con puertos falsos (como `tests/support.py`), sin PyTorch ni sonido; (3) ventana sin pantalla (`QT_QPA_PLATFORM=offscreen`) para el flujo de la Práctica con motor de audio falso; (4) pruebas de adaptadores marcadas aparte, que solo se ejecutan si están rubberband y PyTorch.
- **Medidas, no solo pruebas:** latencia y alineación audio-vídeo (≤ 20 ms), margen de CPU por bloque (como `rb_live.py`), calidad de separación comparada con el audio original (energía de los stems silenciosos, suma de stems ≈ mezcla).
- **Arte previo:** `tests/test_slowdown_alignment.py` (alineación al milisegundo), `tests/test_timeline_zoom.py` y `tests/test_menus_layout.py` (ventana sin pantalla), `tests/test_architecture.py` (reglas de dependencia).
- **Se queda sin validar por máquina:** cómo suena y cómo se siente al tocar; va en «Pendiente de validar» de las fases.

## Out of Scope

- Separar en tiempo real o durante la reproducción.
- Separar dos guitarras en stems distintos (salen juntas).
- Otros modelos de separación y Core ML (mejora futura, solo afectaría al adaptador).
- Grabar al usuario tocando y compararlo con el patrón. (El PRD 0020 añade el modo «Pulso», que oye al usuario contra un metrónomo propio; compararlo con el patrón de un vídeo sigue fuera.)
- Registro de práctica, diagramas de acordes y transposición.
- Sustituir `QMediaPlayer` en los demás modos.

## Further Notes

- Los modelos con guitarra aislada son menos finos para guitarra y piano que los de cuatro stems; en una mezcla densa pueden quedar restos de otros instrumentos.
- PyTorch pesa unos 600 MB; el `.app` hoy pesa unos 366 MB y no cambia.
- La primera Práctica de cada canción espera la separación (~40 s para 3 minutos).
