# Fases (tracer bullets) del PRD 0016 — Caché de ralentización

Estado a 2026-12-17: implementadas en la rama `cache-ralentizacion`. El dominio, los casos de uso (con ficheros reales en carpeta temporal) y la ventana sin pantalla están probados. Nada se ha visto en la app real.
Padre: `docs/prd/0016-cache-de-ralentizacion.md`. Vocabulario: `CONTEXT.md` (Vídeo ralentizado, Obsoleto, Velocidad en caché, Proyecto). Archivo local (`README.md`).
HITL = necesita que una persona lo juzgue; se deja implementado pero **sin validar a ojo** hasta que lo vea.

| # | Fase | Tipo | Bloqueada por | Historias | Estado |
|---|------|------|---------------|-----------|--------|
| 1 | Ver y borrar los vídeos ralentizados de la caché | HITL | — | 1–3, 5, 12–14, 20, 21, 24–30, 34, 36 (y 4 a medias: vídeo, velocidad, tamaño y fecha) | Hecha y probada. **Sin validar a ojo** |
| 2 | Origen y estado: proyecto, calidad, ruta, obsoletos | AFK | 1 | 4, 6, 9–11, 15–18, 22, 23, 31–33, 35 | Hecha y probada |
| 3 | El vídeo abierto: arriba, marcado y «suena ahora» | HITL | 2 | 7, 8, 19 | Hecha y probada. **Sin validar a ojo** |

---

## 1. Ver y borrar los vídeos ralentizados de la caché

### Parent
`docs/prd/0016-cache-de-ralentizacion.md`

### What to build
Archivo ▸ «Caché de ralentización…» (siempre activa, junto a «Vaciar la caché de ralentización», que no cambia) abre una ventana con una fila por cada vídeo ralentizado de la caché: el vídeo (según el nombre del archivo), la velocidad, el tamaño y la fecha, y debajo el total de vídeos y el espacio que ocupan; sin ninguno, lo dice. Se abre con la primera fila elegida y se pueden elegir varias. **Borrar** (los elegidos) y **Borrar todos** preguntan diciendo cuántos son y cuánto liberan («Se pueden volver a ralentizar»), borran los archivos, actualizan la lista y los totales y dicen qué se borró. **Mostrar en Finder** revela los elegidos; el clic derecho sobre una fila ofrece las dos acciones. Se puede borrar el que suena, el desplegable de la pastilla de velocidad deja de ofrecer lo borrado y nunca se toca nada fuera de la carpeta de la caché (ni los stems de la Práctica). Borrar queda en el informe de depuración.

### Acceptance criteria
- [ ] La entrada existe en Archivo antes de «Vaciar la caché de ralentización», sin atajo, y está activa sin vídeo abierto; «Vaciar…» sigue borrando todo como antes.
- [ ] La ventana lista cada `.mp4` de la caché con vídeo, velocidad, tamaño y fecha, enseña el total, se abre con la primera fila elegida y dice «No hay vídeos ralentizados» cuando no hay ninguno.
- [ ] «Borrar» y «Borrar todos» piden confirmación con número y tamaño; si se dice que no, no se borra nada; si se dice que sí, solo desaparecen esos archivos, la lista y el total se actualizan y un aviso dice cuántos y cuánto espacio.
- [ ] Los botones se activan y desactivan según haya algo elegido o haya algo en la lista; el clic derecho ofrece «Borrar» y «Mostrar en Finder».
- [ ] Borrar un vídeo ralentizado hace que el desplegable de velocidades deje de ofrecer esa velocidad; borrar el que suena no rompe la ventana.
- [ ] No se borra nada que no sea un `.mp4` de la propia carpeta de la caché, aunque se pida (la caché de stems queda intacta).
- [ ] Pruebas de ventana sin pantalla con una caché de prueba en carpeta temporal y del caso de uso con ficheros reales; la prueba de arquitectura sigue en verde. El aspecto de la ventana se valida a ojo.

### Blocked by
None - can start immediately

---

## 2. Origen y estado: proyecto, calidad, ruta, obsoletos

### Parent
`docs/prd/0016-cache-de-ralentizacion.md`

### What to build
Ralentizar anota, al terminar de renderizar un vídeo ralentizado nuevo, de qué vídeo salió (ruta, tamaño, fecha) y con qué calidad, en un único registro junto a los vídeos ralentizados. Con él la ventana añade las columnas **Proyecto**, **Calidad** y **Estado**: «Vigente» si el vídeo sigue igual; «Obsoleto · su vídeo ha cambiado» o «Obsoleto · su vídeo ya no está»; y «Sin datos» para lo hecho antes del registro (que nunca cuenta como obsoleto). Debajo de la lista sale la ruta de la carpeta del vídeo elegido (la del proyecto si está en uno), en ámbar y con el motivo si ya no existe o ha cambiado, y también en el tooltip. El total dice cuántos son obsoletos y cuánto ocupan, y el botón **Borrar obsoletos** (desactivado si no hay) los borra con la misma confirmación. Anotar el origen nunca estropea un renderizado; un registro ilegible equivale a «todo sin datos»; los nombres y claves de la caché no cambian.

### Acceptance criteria
- [ ] Tras ralentizar un vídeo (con herramientas falsas), el registro tiene su ruta, tamaño, fecha y calidad; si ya estaba en la caché, ralentizar no lo toca; si no se puede escribir el registro, el renderizado se devuelve igual.
- [ ] El estado sale de las reglas: sin origen «Sin datos»; vídeo ausente «ya no está»; tamaño o fecha distintos «ha cambiado»; si no, «Vigente». Se comprueba con ficheros reales, moviendo, cambiando y borrando el vídeo.
- [ ] La columna Proyecto dice la carpeta del proyecto del vídeo (o «—» si no está en uno o no se sabe) y Calidad la etiqueta de calidad (o «—»).
- [ ] La ruta bajo la lista dice «Proyecto: …» o «Carpeta del vídeo: …»; en ámbar con el motivo si es obsoleto; «desconocida» para «Sin datos»; «La selección abarca N rutas distintas» con varias; una ayuda sin selección.
- [ ] «Borrar obsoletos» borra solo los obsoletos (nunca los «Sin datos» ni los vigentes), pide confirmación con número y tamaño y está desactivado si no hay obsoletos; el total los cuenta.
- [ ] Un registro corrupto o ausente no rompe la lista; al borrar un vídeo ralentizado su entrada desaparece del registro.
- [ ] Los vídeos ralentizados de antes siguen funcionando (mismos nombres y claves): el desplegable de velocidades los ofrece como siempre.
- [ ] Pruebas de reglas puras, del caso de uso con ficheros reales y de ventana sin pantalla.

### Blocked by
- 1

---

## 3. El vídeo abierto: arriba, marcado y «suena ahora»

### Parent
`docs/prd/0016-cache-de-ralentizacion.md`

### What to build
Los vídeos ralentizados del vídeo abierto salen los primeros, con un punto delante del nombre y un fondo distinto, y se reconocen con la misma clave que usa Ralentizar para cada velocidad y calidad, también los hechos antes del registro: salen como «Vigente», con su calidad y su proyecto, y coinciden con lo que ofrece el desplegable de velocidades. Si el registro dice que un vídeo ralentizado salió de la misma ruta pero ese vídeo cambió, también cuenta como del abierto (y es obsoleto). El que suena ahora (la velocidad y calidad cargadas en el reproductor) añade «· suena ahora» a su estado.

### Acceptance criteria
- [ ] Con un vídeo abierto, sus vídeos ralentizados (incluidos los hechos antes del registro) salen arriba, marcados y con estado «Vigente» y su calidad; los de otro vídeo con el mismo nombre en otra carpeta no.
- [ ] Un vídeo ralentizado cuyo registro apunta a la ruta del abierto pero con otro tamaño o fecha sale entre los del abierto, como obsoleto.
- [ ] El que suena (velocidad y calidad cargadas) lo dice en su estado; con el vídeo original cargado (100 %) ninguno lo dice.
- [ ] Sin vídeo abierto no hay ninguno marcado y el orden es por proyecto, vídeo y velocidad.
- [ ] Pruebas del caso de uso con ficheros reales y de ventana sin pantalla; el aspecto se valida a ojo.

### Blocked by
- 2
