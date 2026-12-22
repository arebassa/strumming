# Fases (tracer bullets) del PRD 0021 — Lectura estable de los acordes

Estado a 2026-12-22: implementadas las ocho en la rama `lectura-estable-acordes`, sin fusionar. Quedan las validaciones que solo se pueden hacer a ojo (pantalla real, el móvil en el atril) y por eso las casillas siguen sin marcar. Padre: `docs/prd/0021-lectura-estable-de-acordes.md`. Archivo local (`README.md`).
HITL = necesita que una persona lo juzgue; se implementa y queda **sin validar a ojo** hasta que lo vea.

| # | Fase | Tipo | Bloqueada por | Historias | Estado |
|---|------|------|---------------|-----------|--------|
| 1 | Grupo estable: actual, siguiente y pulsos | HITL | — | 1–3, 5, 6, 15, 22 | Pendiente |
| 2 | Plantillas, distribución y flecha | AFK | 1 | 4, 7–9 | Pendiente |
| 3 | La fila por casillas, unida o suelta | AFK | 1 | 10, 11 | Pendiente |
| 4 | Línea de duración, subdivisiones y pulso actual | AFK | 3 | 12–14 | Pendiente |
| 5 | Por canción y tamaños | AFK | 2, 3 | 16–18 | Pendiente |
| 6 | Contornos, previsualización y avisos | AFK | 2, 4, 5 | 19, 21 | Pendiente |
| 7 | «Ajustar al vídeo» | AFK | 6 | 20 | Pendiente |
| 8 | Validación en el móvil y documentación | HITL | 4 (primera pasada: 1) | — | Pendiente |

**Paralelo:** 2 y 3 salen las dos de la 1 y pueden ir a la vez; tocan el mismo dibujo, así que la segunda en fusionarse resuelve conflictos. La issue 0022 (desfase) es independiente de todas.
**Primera prueba real:** al acabar la 1 ya se puede exportar y mirar en el móvil, sin esperar al resto.

---

## 1. Grupo estable: actual, siguiente y pulsos

### Parent
`docs/prd/0021-lectura-estable-de-acordes.md`

### What to build
El acorde actual, el siguiente (a la derecha) y los pulsos (bajo el siguiente) como elementos separados con hueco reservado para toda la canción y punto de referencia en el centro del nombre actual. Interruptores propios, plantillas por defecto con `{beats}`, reparto de los ajustes y la plantilla antiguos, corrección de borde, destello solo en el actual. Igual en pantalla y exportado, arrastrando el grupo entero.

### Acceptance criteria
- [ ] En una canción con nombres cortos y largos, grados y último acorde, el rectángulo del nombre actual es idéntico en todos los instantes, en pantalla y en el exportado.
- [ ] Actual, siguiente, pulsos y destello se apagan por separado sin mover a los demás.
- [ ] `{beats}` da `2` y `{in}`, `2 pulsos`; cada plantilla solo rellena sus etiquetas.
- [ ] Una configuración antigua (siguiente activado, posición, plantilla simple y mezclada) se convierte como dice el PRD y la plantilla original sigue guardada.
- [ ] Un grupo pegado a un borde queda entero dentro, en el mismo sitio toda la canción, sin cambiar la posición guardada.
- [ ] No hay destello alrededor del vídeo; el del actual dura 0,40 s del original.
- [ ] Exportar un fragmento coloca igual que la canción entera.

### Blocked by
None - can start immediately.

---

## 2. Plantillas, distribución y flecha

### Parent
`docs/prd/0021-lectura-estable-de-acordes.md`

### What to build
En los ajustes: las tres cajas de plantilla con sus etiquetas, ejemplos y avisos; lado del siguiente; a qué acorde van los pulsos; interruptor de la flecha.

### Acceptance criteria
- [ ] Las ocho combinaciones quedan sin solapes; los pulsos van debajo de su acorde o, si está el otro, encima, y más cerca de su acorde que los acordes entre sí.
- [ ] Por defecto: derecha, con el siguiente, debajo.
- [ ] La flecha apunta del actual al siguiente en los cuatro lados; no sale sin siguiente; encenderla o apagarla no mueve nada.
- [ ] Texto libre, partes opcionales y varias líneas funcionan en cada plantilla sin mover el nombre del actual.
- [ ] Una plantilla con flecha escrita, con la flecha encendida, muestra el aviso.

### Blocked by
- Fase 1

---

## 3. La fila por casillas, unida o suelta

### Parent
`docs/prd/0021-lectura-estable-de-acordes.md`

### What to build
La fila con una casilla por pulso (modelo puro y dibujo): vigente en el 1, puntos, `›`, tolerancia, cambio de compás; unida debajo (o encima) del grupo, o suelta al arrastrarla; tamaño propio.

### Acceptance criteria
- [ ] `C · G ·`, `C · · G` y `C G · ·` se distinguen; el número de casillas es el de pulsos del compás (probado con 3/4 y 4/4).
- [ ] Pruebas a ±39 y ±41 ms de un pulso y del pulso 1; con tempo alto manda media subdivisión.
- [ ] Dos y tres cambios en un pulso quedan en su casilla, en orden; ningún nombre sale de ella.
- [ ] Durante el compás nada cambia de sitio; el resaltado cambia en el instante real y no cambia tamaños.
- [ ] La fila sale con un solo acorde; no sale sin cuadrícula ni antes del inicio.
- [ ] Apagar la fila no mueve el grupo; unida, pasa arriba si no cabe abajo.

### Blocked by
- Fase 1

---

## 4. Línea de duración, subdivisiones y pulso actual

### Parent
`docs/prd/0021-lectura-estable-de-acordes.md`

### What to build
Bajo las casillas: la línea con los tramos exactos, marcas de pulso y de subdivisión con su selector, tramo activo del color del resaltado y más grueso, y el subrayado del pulso actual con su interruptor.

### Acceptance criteria
- [ ] Con pulsos de distinta duración, cada cambio cae en la proporción de **su** pulso y las casillas miden igual.
- [ ] «Ninguna», «Todas» y «Solo con cambios» (por defecto); en la última, las marcas están desde el inicio del compás y no salen si el cambio está dentro de la tolerancia.
- [ ] El tramo activo se distingue también en escala de grises.
- [ ] Cambiar de modo o apagar el subrayado no cambia ninguna medida.
- [ ] Las marcas guardadas no cambian.

### Blocked by
- Fase 3

---

## 5. Por canción y tamaños

### Parent
`docs/prd/0021-lectura-estable-de-acordes.md`

### What to build
Guardado de diferencias en la canción (ADR 0006), proporciones en «Avanzados», los tres bloques con «propio de esta canción · restablecer» y «Usar como predeterminada».

### Acceptance criteria
- [ ] Mover el grupo en una canción y cambiar luego el tamaño global: la canción toma el tamaño y conserva su posición.
- [ ] Restablecer un bloque borra solo sus atributos; restablecer proporciones vuelve a 80/60.
- [ ] Persiste al cerrar y abrir, al exportar, al empaquetar y al restaurar una versión; ⌘Z lo deshace.
- [ ] Un proyecto anterior se abre sin nada propio; otra configuración global aplica lo propio encima.
- [ ] Sin canción abierta, los cambios van a la global.

### Blocked by
- Fases 2 y 3

---

## 6. Contornos, previsualización y avisos

### Parent
`docs/prd/0021-lectura-estable-de-acordes.md`

### What to build
Contornos de los huecos y del punto de referencia al configurar, previsualización inmediata (instante actual o «Ejemplo»), y avisos de solape y de «no cabe» con su causa en los ajustes y al exportar.

### Acceptance criteria
- [ ] Cada ajuste se ve al momento sin reproducir; los datos de ejemplo van rotulados.
- [ ] «No cabe» dice cuánto sobra y qué acorde, compás y pulso lo causan.
- [ ] Solapes entre grupo, fila, metrónomo, velocidad y sección nombran los dos elementos; nada se recoloca solo.
- [ ] Un elemento apagado (o excluido de la exportación) no genera aviso.
- [ ] Exportar sigue permitido; ni contornos ni avisos salen en el vídeo ni al practicar.

### Blocked by
- Fases 2, 4 y 5

---

## 7. «Ajustar al vídeo»

### Parent
`docs/prd/0021-lectura-estable-de-acordes.md`

### What to build
La acción explícita que reduce grupo y/o fila al mayor tamaño que cabe, solo en la canción actual.

### Acceptance criteria
- [ ] Solo está disponible cuando algo no cabe; después todo cabe y las proporciones no cambian.
- [ ] Solo cambia la canción actual, se ve al momento y ⌘Z lo deshace.
- [ ] El tamaño es el mismo toda la canción.

### Blocked by
- Fase 6

---

## 8. Validación en el móvil y documentación

### Parent
`docs/prd/0021-lectura-estable-de-acordes.md`

### What to build
Un vídeo de muestra exportado con la canción real en varias combinaciones de tamaño, para verlo en el atril; ajustar los valores por defecto con lo que diga la persona. README, ayuda, registro de cambios y `CONTEXT.md` al día.

### Acceptance criteria
- [ ] La persona ha leído actual, siguiente, pulsos y fila en su móvil a la distancia de tocar y ha fijado los valores.
- [ ] Ha confirmado que no le tapa las manos y que el destello le vale (o se anota el cambio).
- [ ] Documentación al día; suite completa en verde.

### Blocked by
- Fase 4 (se puede hacer una primera pasada tras la 1)
