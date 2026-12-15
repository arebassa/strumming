# 0004 · Práctica con stems, audio propio y PyTorch bajo demanda

**Estado:** aceptada e implementada en la rama `practica` (pendiente de validar a mano). **Fecha:** 2026-12-15.

## Contexto
Para practicar la guitarra interesa oír solo ciertos instrumentos, ralentizados con la mejor calidad y con una velocidad que suba por
escalones. El reproductor de Qt (`QMediaPlayer`) solo permite cambiar su velocidad de reproducción: no deja separar el audio ni
usar el estirador de mayor calidad. Pruebas hechas (vídeo «Quan Somrius», 20 s al 60 %): Demucs `htdemucs_6s` separa en ~4 s con la
GPU del M4 y deja la guitarra limpia; rubberband (motor fino) en tiempo real iguala al modo por archivo, con 46 ms de latencia y
sin quedarse sin tiempo de cálculo ni al cambiar la velocidad mientras suena.

## Decisión
- **Modo «Práctica» aparte**, que no sustituye al reproductor actual: un motor de audio propio (stems → rubberband → salida) es el
  reloj y el vídeo, sin sonido, le sigue. Los demás modos siguen como hasta ahora.
- **Stems con interruptor y volumen propio**; solo se ofrecen los que suenan. Se separan una vez por canción, al entrar por primera
  vez en la Práctica, y se guardan en caché (`~/Library/Caches/strumming/stems`, no junto al vídeo: así no ensucia la carpeta ni se sube
  a iCloud). Solo se guardan los stems con sonido, en 24 bits (~64 MB para una canción de 1,5 min con tres stems).
- **El clic del metrónomo es una fila más del mezclador** (interruptor y volumen), sincronizado con la cuadrícula y la velocidad
  actual; la cuenta atrás de un compás usa ese mismo clic.
- **Interruptor «Ver vídeo»:** apagado, el área del vídeo muestra solo la superposición (metrónomo, acordes, velocidad y escalón)
  sobre fondo oscuro. Ahorra la decodificación (~7 % de un núcleo con hardware, ~70 % por software) y evita sincronizar el vídeo.
- **PyTorch (≈600 MB) no se empaqueta en la app**: se instala bajo demanda, previa confirmación, en una carpeta propia en
  `~/Library/Application Support/Strumming`. El `.app` no engorda y la separación queda aislada tras un puerto/adaptador.
- **La exportación también lleva los stems elegidos**, y puede incluir la subida progresiva completa (cada escalón repetido
  su número de vueltas), con el estiramiento por archivo.

## Alternativas consideradas
- **Empaquetar PyTorch en la app:** funciona sin internet, pero la app pasa de ~366 MB a ~1 GB.
- **Core ML en lugar de PyTorch** (~70 MB con `coremltools`, y el modelo ya convertido): más ligero, pero no está probado que
  Demucs se convierta bien (la transformada de Fourier y la atención dan problemas). Queda como mejora futura; solo afecta al
  adaptador de separación.
- **Mantener `QMediaPlayer` y solo cambiar su velocidad:** más sencillo, pero sin stems ni la calidad del estirador fino.
- **Separar en tiempo real:** innecesario; basta separar una vez y guardar.

## Consecuencias
- Hay que escribir un reloj propio y compensar la latencia (el vídeo se retrasa lo que tarde el audio); el metrónomo, el bucle y la
  línea de tiempo se enganchan a ese reloj dentro de la Práctica.
- La primera Práctica de cada canción espera la separación (~40 s para 3 minutos) y, la primera vez en el equipo, la instalación.
- Los modelos con guitarra aislada (`htdemucs_6s`) son menos finos para guitarra y piano que los de cuatro stems; con varias
  guitarras juntas, salen en un solo stem.
