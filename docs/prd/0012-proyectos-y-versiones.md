# PRD: Proyectos, versiones anteriores y paquetes de canción

Estado: implementado en la rama `proyectos` (2026-12-16), sin validar a ojo. Archivo local, igual que los PRD anteriores. Vocabulario: `CONTEXT.md` (**Proyecto**,
**Versión anterior**, Letra). Diseño cerrado en una sesión de preguntas; el diálogo «Crear proyecto» se prototipó (variantes A y B) y se eligió la A.
Sin ADR: todo se puede cambiar después sin coste grande.

## Problem Statement

La app guarda el análisis de una canción en un `.strum.json` junto al vídeo, y las copias de seguridad en una carpeta oculta de
`Application Support`. No dice dónde están ninguna de las dos cosas, las copias no se pueden ver, restaurar ni borrar desde la interfaz (solo
con el CLI) y no hay forma de guardar una canción (vídeo y análisis) como una unidad ni de llevarla a otro Mac.

## Solution

1. **Proyecto**: una carpeta por canción con el vídeo y su `.strum.json`, dentro de una **carpeta de proyectos** que se elige en una ventana
   **«Ajustes…» (Cmd+,)** (por defecto `~/Documents/Strumming`). Al abrir un vídeo nuevo la app ofrece crear el proyecto.
2. **Versiones anteriores…**: ventana en Archivo para ver, restaurar, borrar y mostrar en Finder las copias de seguridad. En un proyecto viven
   dentro de su carpeta.
3. **Paquete**: «Exportar paquete…» genera un `.zip` con el análisis y las versiones anteriores (y el vídeo solo si se marca); «Importar
   proyecto…» lo devuelve a la carpeta de proyectos.
4. **Exportar letra** propone, dentro de un proyecto, guardar el `.cho` en la carpeta del proyecto.

## User Stories

1. Como guitarrista, quiero elegir una carpeta donde se guarden mis proyectos, para saber dónde está todo.
2. Como guitarrista, quiero que la carpeta de proyectos tenga un valor por defecto (`~/Documents/Strumming`), para no tener que configurarla antes de empezar.
3. Como guitarrista, quiero cambiarla desde «Ajustes…» (Cmd+,) y abrirla en Finder, para gestionarla yo.
4. Como guitarrista, quiero que al abrir un vídeo nuevo (fuera de la carpeta de proyectos y sin `.strum.json` al lado) la app me ofrezca crear un proyecto.
5. Como guitarrista, quiero que un vídeo que ya está en un proyecto se abra sin preguntar.
6. Como guitarrista, quiero que un vídeo que ya tiene su `.strum.json` al lado se abra sin preguntar, para no cambiar cómo trabajo con mis vídeos actuales.
7. Como guitarrista, quiero que el diálogo me diga dónde se creará el proyecto y me deje cambiar la carpeta.
8. Como guitarrista, quiero que por defecto se **copie** el vídeo al proyecto y el original no se toque, con el tamaño a la vista.
9. Como guitarrista, quiero poder **mover** el vídeo en vez de copiarlo, para no duplicar un fichero grande.
10. Como guitarrista, quiero «Abrir sin proyecto», que abre el vídeo como hasta ahora y no crea nada, para no estar obligado a usar proyectos.
11. Como guitarrista, quiero que si ya existe una carpeta con ese nombre se numere («Quan Somrius 2») y verlo antes de aceptar, para que nunca se pise nada.
12. Como guitarrista, quiero que si no hay espacio para copiar el vídeo la app me lo diga, para no llenar el disco.
13. Como guitarrista, quiero que un fallo al copiar no pierda nada ni deje un proyecto a medias.
14. Como guitarrista, quiero «Versiones anteriores…» en Archivo con la lista de copias de la canción abierta, para ver qué hay guardado.
15. Como guitarrista, quiero ver de cada versión la fecha, la hora y cuántos acordes, rasgueos y nombres tenía, y si es automática o «antes de restaurar».
16. Como guitarrista, quiero restaurar una versión y que la actual se guarde antes, para poder deshacerlo.
17. Como guitarrista, quiero borrar una versión o todas las de la canción, para limpiar.
18. Como guitarrista, quiero «Mostrar en Finder» para abrir la carpeta de versiones.
19. Como guitarrista, quiero que en un proyecto las versiones estén dentro de su carpeta, para que viajen con la canción.
20. Como guitarrista, quiero que al crear un proyecto las versiones empiecen de cero, para que sea simple.
21. Como guitarrista, quiero que desaparezca el `.strum.json.bak` junto al JSON, que ya no hace falta.
22. Como guitarrista, quiero «Exportar paquete…» que genere un `.zip` con el análisis y las versiones anteriores, para tener una copia ligera.
23. Como guitarrista, quiero una casilla «Incluir el vídeo», desmarcada por defecto, y ver el tamaño final, para llevarme la canción completa solo cuando haga falta.
24. Como guitarrista, quiero «Importar proyecto…» que descomprima el paquete en la carpeta de proyectos y abra la canción.
25. Como guitarrista, quiero que si el paquete no trae el vídeo la app me lo pida al importar (copiar o mover, como al crear un proyecto), y que si no lo tengo el proyecto quede importado sin vídeo y la app me diga qué hacer (la app no abre un análisis sin vídeo).
26. Como guitarrista, quiero que importar un paquete de una canción que ya tengo no pise nada (nombre numerado) y me deje abrir la existente.
27. Como guitarrista, quiero que «Exportar letra…», dentro de un proyecto, proponga guardar el `.cho` en la carpeta del proyecto.
28. Como guitarrista, quiero que fuera de un proyecto la letra se proponga donde hasta ahora.
29. Como guitarrista, quiero que el informe de depuración incluya si el vídeo está en un proyecto y dónde están sus versiones, para poder diagnosticar.

## Implementation Decisions

- **Qué es un proyecto:** una carpeta que es hija directa de la carpeta de proyectos y contiene el vídeo y su `.strum.json` (mismo nombre base).
  No hay fichero de índice: la app lo deduce de la ubicación del vídeo.
- **Regla al abrir un vídeo** (única, sin excepciones): dentro de un proyecto → abrir; fuera pero con `.strum.json` al lado → abrir; fuera y sin
  JSON → diálogo «Crear proyecto». «Abrir sin proyecto» abre como siempre; la pregunta volverá mientras no haya JSON.
- **Carpeta de proyectos:** ajuste global, por defecto `~/Documents/Strumming`, creada solo cuando hace falta. Ventana «Ajustes…» (Cmd+,, menú de
  la app) con la carpeta, «Cambiar…» y «Mostrar en Finder». El diálogo «Crear proyecto» también tiene «Cambiar carpeta…».
- **Diálogo «Crear proyecto»** (variante A del prototipo): título «<vídeo> es un vídeo nuevo», frase, «Se creará en» + ruta + «Cambiar carpeta…»,
  elección Copiar (marcada, con el tamaño) / Mover, y botones «Abrir sin proyecto» (Esc) y «Crear proyecto» (por defecto). Aviso de espacio libre
  solo si el vídeo no cabe.
- **Crear:** copia (o mueve) el vídeo y copia (o mueve, igual que el vídeo) su `.strum.json` si lo hubiera; si algo falla se deshace y el
  vídeo original queda intacto. Nombre de carpeta repetido → numerar («… 2», «… 3»). Tras crear, la app abre el vídeo del proyecto.
- **Versiones anteriores:** ventana nueva en Archivo; usa el almacén existente (lista, restaurar, y ahora borrar). Cada fila: fecha/hora,
  recuentos y tipo. Restaurar guarda antes la versión actual (ya lo hace el almacén). En un proyecto las copias viven en una subcarpeta del
  proyecto; sin proyecto siguen en `Application Support`. Los proyectos empiezan sin versiones (no se migra el historial antiguo).
  Se elimina el `.strum.json.bak`.
- **Paquete:** adaptador de archivos `.zip` (por el puerto de ficheros; la capa de aplicación no importa `zipfile`). Contiene el JSON y las
  versiones; el vídeo solo con la casilla. «Importar proyecto…» descomprime en una carpeta de proyecto numerada y abre la canción; sin vídeo en el
  paquete, selector de vídeo y copiar/mover como al crear un proyecto (el vídeo toma el nombre de la canción para encajar con su análisis); si no se
  elige vídeo, el proyecto queda importado sin él y la app explica que hay que poner el vídeo en esa carpeta con ese nombre.
- **Exportar letra:** si el vídeo está en un proyecto, la carpeta propuesta es la del proyecto; si no, como ahora.
- **Arquitectura (ADR 0003):** reglas (¿es proyecto?, nombre numerado, qué incluye el paquete) en dominio o aplicación sin E/S; copiar/mover/
  comprimir/espacio libre en adaptadores de ficheros; los diálogos en `adapters/gui` sin `subprocess` (Finder con `QProcess`, como el informe de
  depuración).

## Testing Decisions

- Un buen test comprueba ficheros resultantes y comportamiento visible, no cómo se calcula por dentro.
- **Reglas puras:** ¿vídeo dentro de un proyecto?, nombre numerado, contenido del paquete.
- **Ficheros (carpeta temporal):** crear proyecto copiando y moviendo (con y sin JSON), fallo a mitad que no deja nada, nombre repetido, falta de
  espacio simulada; paquete con y sin vídeo; importar con y sin vídeo; versiones dentro del proyecto; borrar versión; que ya no se crea `.bak`.
- **Ventana (sin pantalla):** abrir un vídeo nuevo muestra el diálogo y los otros dos casos no; «Abrir sin proyecto»; la lista de versiones y
  restaurar; Ajustes cambia la carpeta; la letra propone la carpeta del proyecto.
- Antecedentes: `tests/test_video_loading.py`, `tests/test_lyrics_export_ui.py`, `tests/test_diagnostics.py`, `tests/test_architecture.py`.

## Out of Scope

- Migrar el historial de copias existente a los proyectos; mover automáticamente los vídeos y JSON actuales a proyectos.
- Sincronización en la nube, o abrir un proyecto con doble clic en Finder (tipo de documento propio).
- Biblioteca o lista de canciones dentro de la app.
- Cifrar o proteger paquetes; comprimir el vídeo.

## Further Notes

- El prototipo del diálogo fue desechable (fuera del repositorio); sus decisiones están aquí.
- Orden sugerido: Ajustes → Crear proyecto → Versiones anteriores (ventana) → versiones dentro del proyecto y sin `.bak` → paquete → importar → letra.
- Al implementar: un vídeo que está solo en iCloud (sin bajar) no ofrece crear proyecto (copiarlo obligaría a bajarlo); copiar un vídeo grande bloquea la
  ventana unos segundos (cursor de espera). «Abrir sin proyecto» y el argumento de `strumming gui <vídeo>` abren el vídeo tal cual.
