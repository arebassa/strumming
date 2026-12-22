# PRD 0023 — Exportar vídeos de práctica desde la línea de comandos

Estado: **implementado** en la rama `exportar-cli` (2026-12-22), sin fusionar. Fases: `docs/issues/0023-exportar-desde-cli.md`. Depende del PRD 0021 (la superposición que se exporta).

## Problem Statement

Para auditar la app hace falta un vídeo exportado, y hoy solo se puede generar a mano desde la ventana. Los agentes que implementan cambios no pueden producirlo, así que cada auditoría espera a una persona.

## Solution

Una orden `strumming export` que genera, sin ventanas ni preguntas, el mismo vídeo que daría el diálogo de exportar con el mismo proyecto y los mismos ajustes, con un código de salida que dice si salió bien y, opcionalmente, un `.export.json` que dice cómo se hizo.

```
strumming export <vídeo> --output practica-60.mp4 [--speed 0.60] [--start 15] [--end 22]
    [--analysis FICHERO] [--max-height 720] [--quality max|balanced|fast]
    [--no-metronome] [--no-chords] [--no-next] [--no-speed-label] [--no-section] [--click]
    [--metadata] [--force] [--config FICHERO]
```

## User Stories

1. Como agente, quiero exportar una canción entera a una velocidad dada, para entregarla a la auditoría sin ayuda.
2. Como agente, quiero exportar solo un fragmento, en segundos del vídeo original, para comprobar un comportamiento concreto a cualquier velocidad.
3. Como agente, quiero que el audio original suene a la velocidad elegida conservando el tono.
4. Como agente, quiero que se use el análisis guardado, sin reanalizar, y un error claro si no lo hay.
5. Como persona que practica, quiero que el vídeo salga con mis ajustes y con lo propio de la canción, como desde la ventana.
6. Como agente, quiero apagar elementos (metrónomo, acordes, siguiente, velocidad, sección) o añadir el clic solo en esa exportación.
7. Como agente, quiero fijar resolución y calidad, y que sin decirlo valgan las que recuerda el diálogo.
8. Como agente, quiero código 0 solo si el archivo está completo, y distinto de 0 con un mensaje comprensible si no.
9. Como agente, quiero que no se sobrescriba un archivo sin `--force` y que un fallo no deje un archivo que parezca bueno.
10. Como agente, quiero ver el progreso en la salida de error.
11. Como persona, quiero que exportar así no cambie mis ajustes, el análisis ni el proyecto.
12. Como auditor, quiero un `.export.json` con la versión, el commit, las entradas, los parámetros, la configuración efectiva, el intervalo, los fotogramas, la duración, los avisos y el resultado.
13. Como agente, quiero repetir una exportación antes y después de un cambio con los mismos parámetros, para comparar.
14. Como agente, quiero dar la superposición en un fichero, para probar configuraciones sin tocar la habitual.
15. Como agente de desarrollo, quiero encontrar documentados la orden, los ejemplos y los códigos de salida.

## Implementation Decisions

- **Una sola preparación.** Lo que hoy calcula la ventana antes de exportar (configuración efectiva, estado de cada fotograma: posición, sección, acorde e inicio de la canción, y disparos del clic) pasa a un módulo sin ventana que usan la ventana y la CLI. El dibujo y la composición del vídeo ya son compartidos y no cambian.
- **Sin abrir ventanas**, con Qt creado para dibujar texto. Se usa la misma plataforma gráfica que la app para que las fuentes salgan iguales; el Mac con sesión iniciada es el entorno previsto.
- **Lo que la ventana hace al abrir un proyecto** (completar la cuadrícula y pegar acordes al pulso si el imán está activo) se aplica igual, pero solo en memoria: la CLI no escribe en el proyecto.
- **Ajustes:** se leen los guardados (superposición, clic, imán, calidad y alto máximo) y lo propio de la canción; nunca se escriben.
- **Opciones por defecto:** las mismas casillas que marca el diálogo al abrirse (el clic, apagado).
- **`--config`** es un JSON con los campos de la superposición que se quieren cambiar, encima de la efectiva; un campo desconocido es un error. Es el mismo formato que la configuración que guarda el `.export.json`, así que una exportación se puede repetir a partir de él. Los ajustes del clic y el imán no van en él en esta versión.
- **Salida:** `--output` obligatorio. Códigos: 0 bien; 1 fallo (entrada, análisis, exportación, archivo que ya existe); 2 opciones mal escritas; 130 interrumpida.
- **Metadatos:** con `--metadata`, junto al vídeo; también se escribe si la exportación falla, con el error.

## Testing Decisions

Se prueba desde fuera: ejecutar la orden con un vídeo sintético y mirar el código de salida, el archivo (duración, fotogramas, tamaño) y los metadatos. La equivalencia se comprueba en la preparación compartida: la ventana y la CLI dan la misma configuración y los mismos estados para el mismo proyecto. Con «Les dotze van tocant» se hace la prueba real a mano, sin que las pruebas automáticas dependan de vídeos personales.

## Out of Scope

Stems, subida progresiva, varias secciones en un vídeo, zoom, comparar vídeos, enviar resultados a ningún sitio y cualquier servidor o cola.

## Further Notes

- La arquitectura deja sitio para stems, subida y secciones: son más parámetros de la misma preparación.
- El vídeo de referencia real es un `.MOV` dentro de `Projects/`.
