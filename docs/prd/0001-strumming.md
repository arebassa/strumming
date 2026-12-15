# PRD: Strumming — ralentizar vídeo y deducir el patrón de rasgueo

Estado: listo para implementar (`ready-for-agent`). Publicado como archivo local porque el proyecto aún no tiene gestor de incidencias.

## Problem Statement

Quiero aprender canciones de guitarra grabándome en primer plano con el iPhone. Para sacar el patrón de rasgueo necesito ver y oír el vídeo a menor velocidad, pero los reproductores habituales degradan el audio al ralentizar o cambian el tono. Además, a simple vista y de oído es difícil saber si cada movimiento de la mano toca las cuerdas o no (rasgueo fantasma), y qué dirección lleva cada uno. No tengo una herramienta que me dé el patrón de rasgueo completo y que pueda repasar en bucle.

## Solution

Una aplicación de escritorio para macOS que carga un vídeo mío y:

1. Lo reproduce a velocidad reducida sin cambiar el tono y con la máxima calidad de audio posible, con dos modos que yo elijo: **calidad** (renderizado previo con caché) y **rápido** (tiempo real).
2. Analiza el vídeo cruzando audio y vídeo: el audio da el instante de cada **rasgueo sonoro**; el vídeo de la mano da la **dirección** y los **rasgueos fantasma**.
3. Estima una **cuadrícula** (BPM, compás y primer pulso) que puedo ajustar a mano, y expresa el **patrón de rasgueo** por **subdivisión**.
4. Muestra una línea de tiempo con flechas (sonoras y fantasma) que se iluminan al reproducir, permite repetir un tramo en bucle y corregir marcas a mano. Todo se guarda junto al vídeo.

## User Stories

1. Como guitarrista, quiero abrir un vídeo `.MOV` grabado con mi iPhone, para trabajar con mis propias grabaciones.
2. Como guitarrista, quiero reproducir el vídeo a una velocidad reducida (por ejemplo 50 % o 70 %), para ver y oír los rasgueos con calma.
3. Como guitarrista, quiero que al ralentizar el audio no cambie de tono, para que la canción suene afinada.
4. Como guitarrista, quiero que el audio ralentizado conserve la máxima calidad, para distinguir bien los ataques y los matices.
5. Como guitarrista, quiero elegir entre modo calidad y modo rápido, para decidir si priorizo la calidad o la comodidad.
6. Como guitarrista, quiero que el modo calidad guarde en caché cada velocidad ya renderizada, para no esperar la segunda vez.
7. Como guitarrista, quiero ver el progreso del renderizado en modo calidad, para saber cuánto falta.
8. Como guitarrista, quiero que el modo rápido me deje cambiar la velocidad con un deslizador continuo, para probar velocidades al vuelo.
9. Como guitarrista, quiero poder vaciar la caché de vídeos ralentizados, para recuperar espacio en disco.
10. Como guitarrista, quiero que el vídeo y el audio ralentizados estén sincronizados, para que lo que veo coincida con lo que oigo.
11. Como guitarrista, quiero marcar la región del vídeo donde está la mano de rasgueo cuando la detección automática falle, para que el análisis siga funcionando.
12. Como guitarrista, quiero que la herramienta detecte automáticamente mi mano de rasgueo, para no tener que marcar nada en la mayoría de los vídeos.
13. Como guitarrista, quiero que el análisis detecte cada rasgueo sonoro con su instante exacto, a partir del audio.
14. Como guitarrista, quiero que cada rasgueo tenga su dirección (abajo o arriba), obtenida del vídeo de la mano.
15. Como guitarrista, quiero que los movimientos de la mano sin ataque en el audio se marquen como rasgueos fantasma, para ver el patrón completo.
16. Como guitarrista, quiero ver una barra de progreso durante el análisis, para saber que sigue trabajando.
17. Como guitarrista, quiero que el análisis funcione con vídeos a 30 fps y a 60 fps, para poder usar mis grabaciones actuales y futuras.
18. Como guitarrista, quiero que la herramienta estime automáticamente la cuadrícula (BPM, compás y primer pulso), para no empezar de cero.
19. Como guitarrista, quiero ajustar el BPM, el compás y el primer pulso a mano, para corregir la estimación hasta que encaje con lo que oigo.
20. Como guitarrista, quiero oír un metrónomo sobre la cuadrícula, para comprobar a oído que está bien alineada.
21. Como guitarrista, quiero ver el patrón de rasgueo expresado por subdivisión (por ejemplo `1 y 2 y 3 y 4 y` con `↓ · ↓ ↑ · ↑ ↓ ↑`), para leerlo como patrón de compás.
22. Como guitarrista, quiero distinguir visualmente los rasgueos sonoros de los fantasma en el patrón, para saber cuáles toco y cuáles solo marco con la mano.
23. Como guitarrista, quiero alternar a una vista de marcas sin cuantizar, para comprobar el patrón cuando la cuadrícula falle.
24. Como guitarrista, quiero ver una línea de tiempo con una flecha por rasgueo bajo el vídeo, para localizar cada rasgueo en el tiempo.
25. Como guitarrista, quiero que la flecha del rasgueo actual se ilumine durante la reproducción, para seguir el patrón mientras veo el vídeo.
26. Como guitarrista, quiero seleccionar un tramo y repetirlo en bucle, para practicar un compás concreto hasta dominarlo.
27. Como guitarrista, quiero que el bucle funcione igual en cualquier velocidad, para ir subiendo la velocidad gradualmente.
28. Como guitarrista, quiero saltar al rasgueo anterior o siguiente con el teclado, para revisar un rasgueo concreto.
29. Como guitarrista, quiero añadir un rasgueo que la detección no encontró, para completar el patrón.
30. Como guitarrista, quiero borrar un rasgueo detectado por error, para quitar falsos positivos.
31. Como guitarrista, quiero mover un rasgueo en el tiempo, para ajustar su posición.
32. Como guitarrista, quiero cambiar la dirección o el tipo (sonoro o fantasma) de un rasgueo, para corregir un error de clasificación.
33. Como guitarrista, quiero que mis correcciones se guarden junto al vídeo en un archivo `.strum.json`, para no perderlas al cerrar la aplicación.
34. Como guitarrista, quiero que al volver a abrir un vídeo se carguen el análisis y las correcciones, para no repetir el análisis.
35. Como guitarrista, quiero poder volver a analizar un vídeo, descartando o conservando mis correcciones, para probar con un ajuste distinto.
36. Como guitarrista, quiero que el archivo de análisis sea legible y copiable, para respaldarlo o moverlo con el vídeo.
37. Como guitarrista, quiero recibir un aviso claro si el vídeo no tiene audio o no se ve la mano, para saber por qué falla el análisis.
38. Como guitarrista, quiero que la herramienta funcione sin conexión a Internet, para usarla en cualquier sitio.

## Implementation Decisions

- **Plataforma:** aplicación de escritorio para macOS, escrita en Python, con interfaz PySide6.
- **Detección (ver ADR 0001):** el audio manda en el tiempo (instante de los rasgueos sonoros, por detección de ataques) y el vídeo aporta dirección y presencia de movimiento. Un movimiento de mano sin ataque cercano en el audio es un rasgueo fantasma.
- **Seguimiento de la mano:** flujo óptico (Farnebäck) dentro de una región de la mano, detectada automáticamente por la piel en movimiento o marcada por el usuario. La dirección sale de la velocidad de la mano proyectada sobre su eje principal. (Decisión revisada durante la implementación: el PRD original preveía MediaPipe como método principal; ver ADR 0001.)
- **Vídeos de entrada:** grabados por el usuario con iPhone (1080p, 30 o 60 fps), encuadre estable y mano de rasgueo entera visible. Se aceptan los dos fps; 60 es lo recomendado.
- **Ralentización:** Rubber Band en modo de alta calidad, con conservación del tono, vía ffmpeg. El vídeo se ralentiza por duplicación de fotogramas para mantener la sincronía.
  - **Modo calidad:** renderizado previo por velocidad, con caché reutilizable en una carpeta aparte y regenerable.
  - **Modo rápido:** reproducción con estiramiento en tiempo real y velocidad continua. Se construye después del modo calidad, sobre el mismo reproductor.
- **Cuadrícula:** BPM, compás y primer pulso estimados automáticamente a partir del audio, y ajustables a mano. Se fija una vez por vídeo (tempo constante).
- **Cuantización:** cada rasgueo se asigna a la subdivisión más cercana de la cuadrícula. Existe una vista alternativa sin cuantizar.
- **Módulos principales:**
  - Analizador de vídeo: orquesta audio, vídeo y cuadrícula, y devuelve rasgueos y cuadrícula.
  - Detección de ataques en el audio.
  - Seguimiento de mano y dirección.
  - Estimación de cuadrícula.
  - Cuantizador de patrón.
  - Ralentizador con caché.
  - Almacén del análisis (`.strum.json`).
  - Interfaz del reproductor y de la línea de tiempo.
- **Persistencia:** el análisis, la cuadrícula y las correcciones manuales se guardan en `<nombre del vídeo>.strum.json`, junto al vídeo. La caché de vídeos ralentizados vive aparte y se puede borrar sin pérdida.
- **Glosario:** el proyecto usa los términos de `CONTEXT.md` (Rasgueo, Dirección, Rasgueo sonoro, Rasgueo fantasma, Cuadrícula, Subdivisión, Patrón de rasgueo).
- **Instalación:** requiere ffmpeg con Rubber Band, instalado con Homebrew, porque no está presente en el sistema.

## Testing Decisions

- **Qué hace buena una prueba:** comprueba el comportamiento externo (qué entra y qué sale), no los detalles internos. No se prueban los nombres de funciones ni los pasos intermedios.
- **Puntos de prueba (los más altos posibles; todos son nuevos porque el repositorio está vacío):**
  1. **Análisis de un vídeo completo:** entra un vídeo y salen los rasgueos con instante, dirección y tipo, más la cuadrícula estimada. Se usan clips cortos generados a propósito (incluido un rasgueo fantasma conocido) y `Quan Somrius.MOV` como caso real.
  2. **Cuantización:** entran rasgueos con tiempos y una cuadrícula, y sale el patrón por subdivisión. Es lógica pura.
  3. **Ralentización:** entran un vídeo y una velocidad, y sale un archivo con la duración esperada, el tono sin cambios (frecuencia dominante) y la caché reutilizada en la segunda llamada.
  4. **Archivo `.strum.json`:** guardar y cargar el análisis con correcciones, sin pérdida.
- **Interfaz PySide6:** sin pruebas automáticas; se valida a mano, por su coste de prueba y su poca lógica propia.
- **Prior art:** ninguno todavía (repositorio nuevo).

## Out of Scope

- Versiones para Windows, Linux, móvil o navegador.
- Vídeos de terceros (YouTube, ángulos o encuadres variados) y mano parcialmente visible.
- Tempo variable o cambios de compás dentro de un mismo vídeo.
- Reconocimiento de acordes, notas o tablatura.
- Detección de las técnicas de la mano izquierda.
- Distinguir tipos de rasgueo más finos (apagados, golpes de percusión, arpegios).
- Grabar o importar desde el iPhone dentro de la aplicación.
- Compartir análisis entre usuarios o sincronización en la nube.

## Further Notes

- El vídeo de ejemplo `Quan Somrius.MOV` mide 1920×1080 a 30 fps, dura 84 s y tiene audio estéreo. Sirve como primer caso real de prueba.
- A 30 fps un rasgueo rápido ocupa solo 4-5 fotogramas, así que la dirección y los fantasmas serán menos fiables en pasajes rápidos. De ahí la recomendación de grabar a 60 fps.
- Orden de construcción sugerido: primero una versión mínima de punta a punta (cargar, ralentizar en modo calidad y mostrar los rasgueos sonoros en la línea de tiempo), y después dirección y fantasmas, cuadrícula, corrección manual y modo rápido.
