# Fases (tracer bullets) del PRD 0011 — Letra y ChordPro

Estado a 2026-12-15: las 4 fases están implementadas en la rama `chordpro` (parte de `cifrado`) y probadas sin pantalla; el panel real no se ha visto.
Padre: `docs/prd/0011-chordpro-y-letra.md`. Vocabulario: `CONTEXT.md` (Cifrado, Letra, Sección). Archivo local (`README.md`).
HITL = necesita que una persona lo juzgue; se deja implementado pero **sin validar a ojo** hasta que lo vea.

| # | Fase | Tipo | Bloqueada por | Historias | Estado |
|---|------|------|---------------|-----------|--------|
| 1 | Panel «Letra»: texto libre que se guarda con la canción, con cabecera inicial | HITL | — | 1–6, 17, 18, 20, 25, 27 | Hecha y probada. **Panel sin validar a ojo** |
| 2 | Pegar acordes en línea, con su directiva | AFK | 1 | 7–11, 13–16, 19, 26 | Hecha y probada |
| 3 | Pegar acordes como rejilla | AFK | 2 | 12 | Hecha y probada |
| 4 | Exportar en ChordPro (.cho) desde «Exportar letra…» | AFK | 1 | 21–24, 26 | Hecha y probada |

---

## 1. Modo y panel «Letra»

### Parent
`docs/prd/0011-chordpro-y-letra.md`

### What to build
Un modo de trabajo «Letra» entre «Nombrar acordes» y «Práctica» (Ctrl+7), cuyo inspector es solo el panel «Letra» con un único área de texto libre. El texto se guarda con la
canción y se recupera al abrirla; reanalizar lo conserva y un fichero antiguo se abre con el área vacía. Al abrir una canción sin letra el área
muestra una cabecera como texto normal (`{title}`, `{time: N/4}`, `{tempo}`) que no se guarda hasta que se edita y que la app nunca reescribe. Un
resumen dice cuántas líneas hay y el cambio de sección no toca el texto.

### Acceptance criteria
- [ ] El texto escrito se guarda y vuelve al reabrir la canción; reanalizar lo conserva; un fichero sin el campo se abre vacío.
- [ ] Con letra vacía el área muestra la cabecera como texto editable; la app no la reescribe si cambia el tempo.
- [ ] Pruebas de persistencia y de ventana sin pantalla; el aspecto se valida a ojo.

### Blocked by
None - can start immediately

---

## 2. Pegar acordes en línea

### Parent
`docs/prd/0011-chordpro-y-letra.md`

### What to build
Selector de sección, compases por línea (2 por defecto, recordado) y «Pegar acordes» en línea: inserta, debajo de la línea del cursor y sin borrar ni
sustituir nada, `{start_of_<tipo>: Nombre}`, las líneas de acordes (`[C]  [G]`, sin repetir el acorde seguido) y `{end_of_<tipo>}`. Tipo `chorus` para
estribillo/coro, `bridge` para puente y `verse` para el resto. Desactivado, con el motivo, sin cuadrícula, acordes con nombre o secciones.

### Acceptance criteria
- [ ] El bloque lleva su directiva con el nombre de la sección y el tipo correcto.
- [ ] Un compás con dos acordes los deja en orden; un acorde igual al anterior de la línea no se repite.
- [ ] Con el cursor al final, a mitad de línea, con todo seleccionado o con el área vacía no se pierde texto.
- [ ] Botón desactivado con motivo cuando falta algo.
- [ ] Pruebas de dominio y de ventana.

### Blocked by
- Blocked by 1

---

## 3. Pegar acordes como rejilla

### Parent
`docs/prd/0011-chordpro-y-letra.md`

### What to build
La forma «Rejilla» del mismo botón: `{start_of_grid: Nombre}`, filas `| C | G |` con los compases por línea elegidos (un compás con dos acordes como `Am G`) y `{end_of_grid}`.

### Acceptance criteria
- [ ] El bloque lleva `start_of_grid`/`end_of_grid` y filas con barras.
- [ ] Respeta los compases por línea y no borra nada.
- [ ] La forma elegida se recuerda.
- [ ] Pruebas de dominio y de ventana.

### Blocked by
- Blocked by 2

---

## 4. Exportar en ChordPro

### Parent
`docs/prd/0011-chordpro-y-letra.md`

### What to build
En la ventana «Exportar letra…», un selector «ChordPro / Cifrado» (ChordPro, por defecto). En ChordPro se ocultan las opciones del cifrado y la vista previa es el texto de
la letra tal cual (la cabecera si está vacía); «Copiar» y «Guardar como .cho…» con el nombre propuesto «<vídeo> - acordes.cho». El formato se recuerda.

### Acceptance criteria
- [ ] ChordPro muestra exactamente el texto del área; vacío, la cabecera.
- [ ] «Guardar como .cho…» escribe ese texto con la extensión `.cho`.
- [ ] El formato elegido se recuerda.
- [ ] Pruebas de ventana sin pantalla.

### Blocked by
- Blocked by 1
