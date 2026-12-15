# 0003 · Arquitectura hexagonal (puertos y adaptadores)

**Estado:** aceptada e implementada (versión 0.2.0). **Fecha:** 2026-12-15.

## Contexto
Hasta la 0.1.0 la lógica está repartida en módulos que importan directamente las librerías (`librosa`, OpenCV, `subprocess` con
ffmpeg y rubberband, JSON) y una ventana de Qt de ~2200 líneas que mezcla pantalla y reglas. Cambiar una librería (otro estirador de
audio, otro detector de tempo) obliga a tocar varios módulos. Los «motores intercambiables» (`engines.py`) resolvieron dos casos
sueltos, pero no son una estructura.

## Decisión
Arquitectura hexagonal completa. Regla de dependencia: **todo apunta hacia el dominio**.

```
src/strumming/
  domain/        reglas y datos puros (solo numpy): models, grid, gridtime, viewport, chords, chord_reading, merge, quality, click,
                 strokes, crossing, timecodes
  application/   puertos (ports.py: Protocol) y casos de uso: AnalyzeSong, SlowVideo, ExportVideo, SongService, EditHistory
  adapters/
    ffmpeg.py            sondeo, audio, ralentizar y exportar vídeo      (VideoProbe, MediaTool, VideoComposer)
    rubberband.py · ffmpeg_atempo.py                                     (AudioStretcher)
    librosa_audio.py     ataques del audio y tempo                       (AudioAnalyzer, TempoEstimator)
    strokes_tempo.py     tempo por ajuste a los rasgueos                 (TempoEstimator)
    opencv_hand.py       seguimiento de la mano, fotogramas              (HandTracker, VideoInspector, FrameSource)
    json_store.py        .strum.json, copias de seguridad                (SongRepository)
    macos_desktop.py     mostrar un archivo en el Finder                 (Desktop)
    gui/                 PySide6 (antes ui/)                             (adaptador de entrada)
    cli.py                                                               (adaptador de entrada)
  bootstrap.py   raíz de composición: conecta cada puerto con su adaptador y elige por nombre los intercambiables
```

- El **dominio** no importa nada de `application` ni de `adapters`; `application` solo importa el dominio; los **adaptadores**
  importan `application`/`domain`, nunca entre sí ni a `bootstrap`; los de entrada (`gui`, `cli`) usan `bootstrap` pero no importan
  adaptadores de salida; solo `bootstrap` conoce a todos.
- Cada puerto tiene un adaptador por defecto y se puede elegir otro **por nombre** (ajustes de la app, `--opción` de la CLI).
  Cambiar rubberband por otra librería = un fichero en `adapters/` y una línea en `bootstrap`.
- Un test de arquitectura recorre los `import` y falla si se rompe la regla.
- Los tests actuales siguen valiendo: cada fase mueve código sin cambiar comportamiento, con la suite en verde.

## Fases (hechas; cada una terminó con la suite en verde y un commit en la rama `hexagonal`)
1. **Dominio**: mover `models`, `grid`, `chords`, `quality`, `click` a `domain/` y separar la parte pura de `hand.py` (`strokes`) y
   de `analyzer.py` (`crossing`) y de `export.py` (`timecodes`).
2. **Puertos y adaptadores de salida**: Protocols en `application/ports.py`; ffmpeg, rubberband, librosa, OpenCV y JSON pasan a
   `adapters/`; casos de uso con dependencias inyectadas; `bootstrap.py` reemplaza a `engines.py`.
3. **Adaptadores de entrada**: CLI y GUI (`ui/` → `adapters/gui/`) llaman solo a los casos de uso; los hilos de trabajo ejecutan
   casos de uso.
4. **Adelgazar la ventana**: las reglas que hoy viven en `MainWindow` (mover un cambio por pulsos, imán, acordes del compás,
   estados de la superposición, historial) pasan a servicios de `application/`; la ventana solo pinta y reenvía eventos.
5. **Cierre**: test de arquitectura, README y CONTEXT, `changes.log`, versión 0.2.0.
   **La app (`packaging/build_app.sh`) solo se construye cuando el usuario lo pida**, al hacer una release; y **no se toca
   `/Applications`** salvo petición expresa (`--install`).

## Restricción de uso
`./strumming gui "vídeo"` (y el resto de órdenes del lanzador) **debe seguir funcionando al final de cada fase**: es como se prueba
la app durante el desarrollo. Si el módulo de la CLI cambia de sitio, se actualiza `strumming` (el lanzador) en el mismo commit.

## Resultado
- La fase 4 se acotó a lo que de verdad es lógica de aplicación (historial, integrar análisis, reglas de acordes) y se completó con
  una línea de tiempo pura (`GridTime`, `Viewport`, `chord_reading`). después se sacaron de `MainWindow` los paneles, los menús, el tema, el sonido del clic, los recientes y la exportación
  (de ~2200 a ~1470 líneas): lo que queda es la conexión entre paneles, reproductor y casos de uso.
- `tests/test_architecture.py` hace cumplir la regla de dependencia sin excepciones.

## Consecuencias
- Más ficheros y algo de código de unión; a cambio, cualquier librería se sustituye en un solo sitio y el núcleo se prueba sin
  Qt, ffmpeg ni disco.
- Las rutas de importación cambian (`strumming.grid` → `strumming.domain.grid`…): hay que actualizar tests y el empaquetado.
- La fase 4 es la más larga y arriesgada; se hace por trozos pequeños, con la suite como red.
