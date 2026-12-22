# El desfase audio-vídeo se aplica con el signo contrario

Estado a 2026-12-22: implementada en la rama `lectura-estable-acordes`, sin fusionar. Tipo: **AFK**. Independiente del PRD 0021. Archivo local (`README.md`).

## Parent
Auditoría `instructions/Strumming_auditoria_para_agente.md`, hallazgo A. Respeta el ADR 0001.

## What to build
La estimación del desfase devuelve «mano − audio» y el cruce de audio y mano lo usa como «audio − mano». Hacer que ambos usen el mismo signo. Reproducido el 2026-12-22: con un ataque a 80 o 150 ms de la mano sale un fantasma más un golpe sonoro sin dirección; solo acierta con desfase 0. No hay pruebas del cruce.

## Acceptance criteria
- [x] Antes del arreglo fallan y después pasan: ataque a 1,000 con mano a 1,000, 0,920 y 1,080, y en ±150 ms: un solo golpe sonoro con dirección, sin fantasma extra.
- [x] Una serie con un movimiento de verdad silencioso sigue dando su fantasma.
- [x] Ningún proyecto existente se modifica al abrirlo; no se invierte solo el valor guardado.
- [x] Reanalizar conserva las marcas de acorde con las dos opciones de conservar lo manual.

## Aviso para la persona
En «Les dotze van tocant», con el signo corregido (medido en memoria, sin tocar el proyecto): los golpes hacia abajo sonoros bajan de 26 a 17 y los pulsos de la cuadrícula se desplazan unos 336 ms (medio pulso), porque el desfase (150 ms) es casi una semicorchea (164 ms). El arreglo es correcto pero no garantiza por sí solo una cuadrícula mejor en esa canción: conviene comparar antes de reanalizarla, y decidirlo es de la persona.

## Blocked by
None - can start immediately.
