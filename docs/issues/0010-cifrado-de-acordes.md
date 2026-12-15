# Fases (tracer bullets) del PRD 0010 — Exportar los acordes como cifrado

**Sustituido por `0011-chordpro-y-letra.md`:** el cifrado como texto ya no se exporta; se conserva el cálculo de acordes por compás. Estado a 2026-12-15: las 4 fases están implementadas en la rama `cifrado` y probadas sin pantalla; la ventana real no se ha visto. Archivo local, igual que las fases de los PRD anteriores (`README.md`).
Padre: `docs/prd/0010-cifrado-de-acordes.md`. Vocabulario: `CONTEXT.md` (Cifrado, Tramo de acorde, Cuadrícula, Sección).
HITL = necesita que una persona lo juzgue; se deja implementado pero **sin validar a ojo** hasta que lo vea.

| # | Fase | Tipo | Bloqueada por | Historias | Estado |
|---|------|------|---------------|-----------|--------|
| 1 | Cifrado simple: la ventana copia los acordes por compases | AFK | — | 1–4, 16, 17, 19–22, 24, 25, 28 | Hecha y probada |
| 2 | Pulsos: indicar en qué pulso entra cada acorde | AFK | 1 | 5–10 | Hecha y probada |
| 3 | Secciones: títulos, líneas por sección y elegir cuáles | AFK | 1 | 11–14, 18, 26, 27 | Hecha y probada |
| 4 | Compases por línea, guardar como .txt y recordar opciones | AFK | 1 | 15, 23, 29 | Hecha y probada |

---

## 1. Cifrado simple

### Parent
`docs/prd/0010-cifrado-de-acordes.md`

### What to build
De extremo a extremo: menú Archivo → «Exportar acordes…», una ventana con la vista previa en texto monoespaciado de solo lectura y un
botón «Copiar». Escribe el cifrado de toda la canción con 4 compases por línea (`| G | C | F | G C |`), repitiendo el nombre cuando el
acorde no cambia, `N.C.` en los compases sin acorde y `?` donde el tramo no tiene nombre. Cada cambio se asigna al compás en que cae
(redondeo y tolerancia, ver el PRD). Cuenta desde el compás 1. La entrada del menú queda desactivada, con el motivo, sin cuadrícula o
sin acordes con nombre.

### Acceptance criteria
- [ ] Una progresión de acordes de un compás cada uno sale como `| G | C | F | G |`; un acorde largo se repite en cada compás.
- [ ] Un compás con dos acordes sale como `G C`.
- [ ] Un cambio marcado dentro de medio pulso del inicio del compás cuenta como en el pulso 1; un acorde de menos de un pulso no sale.
- [ ] `N.C.` y `?` donde corresponde; los acordes anteriores al inicio de la canción se ignoran.
- [ ] La entrada del menú está desactivada con motivo sin cuadrícula o sin acordes con nombre.
- [ ] «Copiar» deja el texto de la vista previa en el portapapeles.
- [ ] Pruebas de dominio (casos del PRD) y de ventana sin pantalla.

### Blocked by
None - can start immediately

---

## 2. Pulsos

### Parent
`docs/prd/0010-cifrado-de-acordes.md`

### What to build
La etiqueta «Indicar el pulso del cambio» (apagada por defecto): con ella, los compases con más de un acorde pasan a un hueco por pulso
(`G . C .`, `G . . C`); un cambio entre pulsos se redondea al más cercano y, si dos caen en el mismo pulso, gana el último. Los compases con un solo acorde no cambian.

### Acceptance criteria
- [ ] Apagada, el texto es el de la fase 1; encendida, `Am G` pasa a `Am . G .`.
- [ ] Un cambio solo en el último pulso sale como `G . . C`.
- [ ] Dos cambios en el mismo pulso: queda el último.
- [ ] Un compás de un acorde no cambia con la etiqueta encendida.
- [ ] Pruebas de dominio y de ventana.

### Blocked by
- Blocked by 1

---

## 3. Secciones

### Parent
`docs/prd/0010-cifrado-de-acordes.md`

### What to build
Las secciones salen como título de su propia línea, con una línea en blanco entre ellas; cada aparición va por separado y las líneas no
cruzan de una a otra (la última de cada sección puede ser más corta). Los compases fuera de toda sección salen igual, sin título. Etiquetas
en la ventana para incluir solo algunas secciones; sin secciones se exporta todo sin títulos; con todas desmarcadas se avisa y se
desactivan Copiar y Guardar.

### Acceptance criteria
- [ ] Cada sección empieza en línea nueva con su nombre encima; dos «Estribillo» salen los dos.
- [ ] Los compases sin sección salen sin título.
- [ ] Desmarcar secciones las quita del texto; todas desmarcadas avisa y desactiva Copiar y Guardar.
- [ ] Sin secciones, el texto es el de la fase 1.
- [ ] Pruebas de dominio y de ventana.

### Blocked by
- Blocked by 1

---

## 4. Compases por línea, guardar y recordar

### Parent
`docs/prd/0010-cifrado-de-acordes.md`

### What to build
Un desplegable de 2, 4, 6 u 8 compases por línea (por defecto 4); el botón «Guardar como .txt…» con el nombre propuesto «<vídeo> - acordes.txt» en la carpeta del vídeo, que escribe a través de un puerto de archivos de texto; y los ajustes (compases por línea e indicar el pulso) se recuerdan entre sesiones.

### Acceptance criteria
- [ ] El desplegable cambia el reparto de las líneas en la vista previa.
- [ ] «Guardar como .txt…» escribe el archivo con el mismo texto que la vista previa.
- [ ] El nombre propuesto es el del vídeo más « - acordes.txt».
- [ ] Las opciones se recuerdan al volver a abrir la ventana.
- [ ] Pruebas de ventana sin pantalla (el guardado con un puerto de prueba).

### Blocked by
- Blocked by 1
