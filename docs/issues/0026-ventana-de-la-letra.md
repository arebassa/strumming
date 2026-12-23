# 0026 — Ventana de la letra

Estado: implementada y fusionada en `main`, sin publicar.

## Problema

Para ver la letra había que cambiar al modo «Letra», y eso detenía la Práctica.

## Qué hace

Un botón en la barra superior abre la **Ventana de la letra** (ver CONTEXT.md), o la trae al frente si ya estaba abierta. Se cierra con su botón rojo.

- Lo mismo que el modo «Letra», que se mantiene: texto editable, «Pegar acordes» y exportar. Las dos vistas comparten el texto y los ajustes de pegado.
- Es una ventana normal: puede quedar detrás de la principal. Recuerda tamaño y posición; no se abre sola al arrancar. Se cierra con la principal.
- Sin controles de reproducción.
- Sin vídeo, el botón está apagado. Con un vídeo sin analizar, la letra es de solo lectura (no hay dónde guardarla), también en el modo «Letra», donde antes lo escrito se perdía.

Solo la Letra, de momento; otros elementos flotantes quedan para más adelante.
