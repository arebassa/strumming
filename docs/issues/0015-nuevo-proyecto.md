# Fases (tracer bullets) del PRD 0015 — Nuevo proyecto

Estado a 2026-12-17: implementadas en la rama `nuevo-proyecto`. El dominio y el caso de uso están probados con ficheros reales; las pruebas de ventana (`tests/test_new_project.py`) están escritas pero **no se han podido ejecutar** (ver README de la rama / aviso al revisar). Nada se ha visto en la app real.
Padre: `docs/prd/0015-nuevo-proyecto.md`. Vocabulario: `CONTEXT.md` (Proyecto, Versión anterior). Archivo local (`README.md`).
HITL = necesita que una persona lo juzgue; se deja implementado pero **sin validar a ojo** hasta que lo vea.

| # | Fase | Tipo | Bloqueada por | Historias | Estado |
|---|------|------|---------------|-----------|--------|
| 1 | Nuevo proyecto de un vídeo nuevo | HITL | — | 1–16, 21, 25, 27–29 | Hecha; pruebas de ventana sin ejecutar. **Sin validar a ojo** |
| 2 | Nuevo proyecto de un vídeo que ya tiene análisis | AFK | 1 | 17–20 | Hecha; pruebas de ventana sin ejecutar |
| 3 | Fallos y comprobaciones previas | AFK | 1 | 22–24, 26 | Hecha; pruebas de ventana sin ejecutar |

---

## 1. Nuevo proyecto de un vídeo nuevo

### Parent
`docs/prd/0015-nuevo-proyecto.md`

### What to build
Archivo ▸ «Nuevo proyecto…» (⌘N, siempre activa) abre un selector de archivos de vídeo que arranca en el vídeo abierto, si lo hay. Tras elegir, sale el diálogo «Crear
proyecto» existente en un modo «Nuevo»: título y texto propios, un campo «Nombre» editable que arranca con el nombre del vídeo (sin numerar), la carpeta de
destino con «Cambiar carpeta…», Copiar (con el tamaño) o Mover, y los botones «Cancelar» y «Crear proyecto» (sin «Abrir sin proyecto»). «Crear proyecto» solo se
activa con un nombre válido y no usado: si ya existe un proyecto con ese nombre lo dice («Ya existe un proyecto con ese nombre»); un nombre vacío o con
caracteres no válidos en una carpeta (`/`, `:`) también lo bloquea y dice por qué. Crear deja una carpeta con el nombre elegido y dentro el vídeo con ese mismo
nombre, sin ningún análisis, y la app abre el proyecto con el aviso de pulsar «Analizar» y dice en el pie dónde se creó. El proyecto en el que estaba queda
como estaba y recientes y título distinguen los dos por el nombre. La acción queda en el informe de depuración. «Abrir vídeo…», «Abrir reciente», arrastrar un vídeo y
el diálogo automático de un vídeo nuevo no cambian (incluida su numeración).

### Acceptance criteria
- [ ] La entrada existe con ⌘N y está activa sin vídeo abierto; cancelar el selector o el diálogo no crea nada.
- [ ] El diálogo en modo «Nuevo» propone el nombre del vídeo; un nombre existente, vacío o con caracteres no válidos desactiva «Crear proyecto» y lo explica; lo escrito nunca se numera solo.
- [ ] Crear (copiando o moviendo un vídeo nuevo) deja una carpeta con solo el vídeo con el nombre del proyecto, abre ese vídeo con el mensaje de analizar y no crea ningún análisis; el original no se toca al copiar.
- [ ] El diálogo automático al abrir un vídeo nuevo se comporta igual que antes (pruebas existentes en verde).
- [ ] Pruebas de ventana sin pantalla, del caso de uso con carpeta temporal y de las reglas del nombre; la prueba de arquitectura sigue en verde. El aspecto del diálogo se valida a ojo.

### Blocked by
None - can start immediately

---

## 2. Nuevo proyecto de un vídeo que ya tiene análisis

### Parent
`docs/prd/0015-nuevo-proyecto.md`

### What to build
Si el vídeo elegido ya tiene análisis (al lado, o porque está dentro de un proyecto), el diálogo en modo «Nuevo» avisa de que «ya tiene análisis y el proyecto nuevo
empezará de cero», deshabilita Mover (solo se copia el vídeo) y, como el nombre propuesto es el del vídeo y su proyecto ya existe, exige escribir otro. Crear deja
solo el vídeo copiado con el nombre nuevo: no se lleva ni se copia ningún análisis. Es el caso que motiva el PRD (volver a analizar «Gloria in excelsis Deo» sin
tocar el proyecto actual). El proyecto o el análisis de partida no cambian.

### Acceptance criteria
- [ ] Con un vídeo con análisis al lado, o dentro de un proyecto, el diálogo muestra el aviso, no ofrece Mover y bloquea «Crear» hasta que el nombre no exista.
- [ ] El proyecto nuevo contiene solo el vídeo (con el nombre elegido) y se abre sin análisis; el proyecto o el `.strum.json` de origen quedan intactos (mismo contenido y fecha).
- [ ] Un caso de uso que pida mover un vídeo con análisis o dentro de un proyecto se niega con un error de proyecto, aunque la interfaz no lo permita.
- [ ] Pruebas de ventana sin pantalla y con ficheros reales en carpeta temporal.

### Blocked by
- 1

---

## 3. Fallos y comprobaciones previas

### Parent
`docs/prd/0015-nuevo-proyecto.md`

### What to build
Sin espacio para copiar el vídeo, el diálogo avisa y desactiva «Crear». Un fallo a mitad de la copia o del traslado no deja carpetas ni ficheros a medias, lo dice y deja
abierto, sin cambios, el proyecto en el que estaba. Antes de crear nada se comprueba que se puede cambiar de vídeo (sin recortes pendientes de aplicar ni una
tarea larga que no se pueda abandonar); si no, no se crea nada. Un vídeo que está solo en iCloud no se copia: el diálogo dice que hay que descargarlo antes. Mientras
copia, cursor de espera y el mensaje «Creando el proyecto…».

### Acceptance criteria
- [ ] Sin espacio (simulado) «Crear» queda desactivado con el aviso; un fallo a mitad no deja carpeta ni ficheros y el proyecto actual sigue abierto.
- [ ] Con recortes pendientes o una tarea en marcha que no se abandona, no se crea ninguna carpeta.
- [ ] Un vídeo solo en iCloud no deja crear y explica por qué.
- [ ] Pruebas con carpeta temporal y de ventana sin pantalla (antecedentes: las de crear proyecto y falta de espacio del PRD 0012).

### Blocked by
- 1
