# Fases (tracer bullets) del PRD 0012 — Proyectos, versiones anteriores y paquetes

Estado a 2026-12-16: las 7 fases están implementadas en la rama `proyectos` y probadas sin pantalla; ningún diálogo se ha visto en la app real. Padre: `docs/prd/0012-proyectos-y-versiones.md`. Vocabulario: `CONTEXT.md` (Proyecto, Versión anterior).
HITL = necesita que una persona lo juzgue; se deja implementado pero **sin validar a ojo** hasta que lo vea.

| # | Fase | Tipo | Bloqueada por | Historias | Estado |
|---|------|------|---------------|-----------|--------|
| 1 | Ventana «Ajustes…» (Cmd+,) con la carpeta de proyectos | HITL | — | 1–3 | Hecha y probada. **Sin validar a ojo** |
| 2 | Crear proyecto al abrir un vídeo nuevo | HITL | 1 | 4–13, 29 | Hecha y probada. **Sin validar a ojo** |
| 3 | Ventana «Versiones anteriores…» (ver, restaurar, borrar, Finder) | HITL | — | 14–18 | Hecha y probada. **Sin validar a ojo** |
| 4 | Versiones dentro del proyecto y fin del `.bak` | AFK | 2, 3 | 19–21 | Hecha y probada |
| 5 | Exportar paquete `.zip` | AFK | 4 | 22–23 | Hecha y probada |
| 6 | Importar proyecto desde un paquete | HITL | 1, 2, 5 | 24–26 | Hecha y probada. **Sin validar a ojo** |
| 7 | Exportar la letra a la carpeta del proyecto | AFK | 2 | 27–28 | Hecha y probada |

---

## 1. Ventana «Ajustes…» con la carpeta de proyectos

### Parent
`docs/prd/0012-proyectos-y-versiones.md`

### What to build
Una ventana «Ajustes…» (Cmd+,, menú de la app) con la carpeta de proyectos: muestra la ruta actual (por defecto `~/Documents/Strumming`, que no se crea
hasta que hace falta), «Cambiar…» abre un selector de carpeta y «Mostrar en Finder» la abre. El valor se recuerda entre sesiones.

### Acceptance criteria
- [ ] Cmd+, abre la ventana; sin haber elegido nada muestra la ruta por defecto sin crearla.
- [ ] Cambiar la carpeta se recuerda al reiniciar; «Mostrar en Finder» abre la carpeta (por `QProcess`).
- [ ] Pruebas de ventana sin pantalla; el aspecto se valida a ojo.

### Blocked by
None - can start immediately

---

## 2. Crear proyecto al abrir un vídeo nuevo

### Parent
`docs/prd/0012-proyectos-y-versiones.md`

### What to build
Al abrir un vídeo fuera de la carpeta de proyectos y sin `.strum.json` al lado, un diálogo «Crear proyecto» (variante A: destino con «Cambiar carpeta…», Copiar
por defecto con el tamaño / Mover, «Abrir sin proyecto» y «Crear proyecto») crea una carpeta con el vídeo y, si lo hubiera, su JSON, y abre el vídeo del
proyecto. Un vídeo ya dentro de un proyecto, o con JSON al lado, se abre sin preguntar. Nombre repetido → «… 2». Sin espacio o fallo a mitad →
aviso y no queda nada a medias. El informe de depuración indica si el vídeo está en un proyecto.

### Acceptance criteria
- [ ] Los tres casos de apertura se comportan como en la tabla del PRD; «Abrir sin proyecto» abre como hasta ahora y no crea nada.
- [ ] Copiar deja el original intacto; mover lo traslada junto con su JSON.
- [ ] Nombre repetido se numera y el diálogo lo muestra; un fallo deshace lo hecho.
- [ ] Pruebas con carpeta temporal y de ventana sin pantalla; el diálogo se valida a ojo.

### Blocked by
- 1

---

## 3. Ventana «Versiones anteriores…»

### Parent
`docs/prd/0012-proyectos-y-versiones.md`

### What to build
Entrada en Archivo que abre la lista de versiones anteriores de la canción abierta (fecha/hora, recuentos de acordes, rasgueos y nombres, y si es
automática o «antes de restaurar»), con «Restaurar» (guarda antes la actual), «Borrar» (una o todas) y «Mostrar en Finder». Usa el almacén actual.

### Acceptance criteria
- [ ] La lista coincide con las copias existentes y se refresca al restaurar o borrar.
- [ ] Restaurar guarda antes la versión actual y recarga el análisis en pantalla; se puede volver atrás.
- [ ] Borrar una y borrar todas piden confirmación.
- [ ] Pruebas sin pantalla; el aspecto se valida a ojo.

### Blocked by
None - can start immediately

---

## 4. Versiones dentro del proyecto y fin del `.bak`

### Parent
`docs/prd/0012-proyectos-y-versiones.md`

### What to build
Las versiones de una canción que está en un proyecto se guardan en una subcarpeta del proyecto (empiezan de cero; no se migra el historial antiguo);
las demás siguen en `Application Support`. Se deja de crear el `.strum.json.bak`.

### Acceptance criteria
- [ ] En un proyecto, guardar crea las versiones dentro de su carpeta; fuera, donde hasta ahora.
- [ ] No se crea ningún `.bak`; un proyecto recién creado no trae versiones.
- [ ] La ventana de versiones y el CLI (`backups`, `restore`) leen la ubicación correcta. Pruebas con carpeta temporal.

### Blocked by
- 2
- 3

---

## 5. Exportar paquete `.zip`

### Parent
`docs/prd/0012-proyectos-y-versiones.md`

### What to build
«Exportar paquete…» genera un `.zip` con el `.strum.json` y las versiones anteriores; la casilla «Incluir el vídeo» (desmarcada) añade el vídeo y el diálogo
muestra el tamaño final.

### Acceptance criteria
- [ ] El `.zip` trae el JSON y las versiones; con la casilla, también el vídeo; el tamaño mostrado coincide.
- [ ] Un fallo no deja un `.zip` a medias. La capa de aplicación no importa `zipfile` (test de arquitectura).

### Blocked by
- 4

---

## 6. Importar proyecto desde un paquete

### Parent
`docs/prd/0012-proyectos-y-versiones.md`

### What to build
«Importar proyecto…» elige un `.zip`, lo descomprime en una carpeta nueva de la carpeta de proyectos (numerada si ya existe) y abre la canción. Si
el paquete no trae vídeo, un selector lo pide y se copia o mueve al proyecto; sin vídeo, el proyecto queda importado y la app avisa de que hay que poner el vídeo en su carpeta (no se abre un análisis sin vídeo). Avisa si la canción ya existe y deja
abrir la existente.

### Acceptance criteria
- [ ] Importar un paquete con y sin vídeo; sin vídeo, el selector y copiar/mover funcionan; cancelarlo deja el proyecto importado sin vídeo y lo dice.
- [ ] No pisa nada existente. Pruebas con carpeta temporal y sin pantalla.

### Blocked by
- 1
- 2
- 5

---

## 7. Exportar la letra a la carpeta del proyecto

### Parent
`docs/prd/0012-proyectos-y-versiones.md`

### What to build
En «Exportar letra…», si el vídeo está en un proyecto, el `.cho` se propone en la carpeta del proyecto; fuera de un proyecto, como hasta ahora.

### Acceptance criteria
- [ ] Dentro de un proyecto la carpeta propuesta es la del proyecto; fuera, la de siempre. Prueba de ventana sin pantalla.

### Blocked by
- 2
