# Fases del PRD 0003 (clic del metrónomo) y su estado

Estado a 2026-12-14. «Verificado» = hay prueba automática. HITL = necesita que una persona lo juzgue.

| # | Fase | Tipo | Bloqueada por | Estado |
|---|------|------|---------------|--------|
| 1 | Clic con ajustes por canción y diálogo básico (modelo por hueco, almacén, disparos, diálogo con rejilla/editor/«Probar», accesos desde menú y barra, volumen propio) | AFK | — | Hecha y verificada (`tests/test_click.py`, `tests/test_click_ui.py`) |
| 2 | Atajos «Aplicar a todos los pulsos / subdivisiones» y adaptación de la rejilla al cambiar la cuadrícula | AFK | 1 | Hecha y verificada. Las subdivisiones se conservan por lugar musical (la «y» sigue siendo la «y» al pasar de 2 a 4) |
| 3 | Preferencia global («Usar como predeterminado», «Restablecer») | AFK | 1 | Hecha y verificada |
| 4 | Deshacer y rehacer de los ajustes del clic | AFK | 1 | Hecha y verificada (edición continua = un paso, clave `click`) |
| 5 | Exportar el clic en el vídeo (casilla «Incluir el clic», a la velocidad de la imagen, con y sin audio original, con tramo) | AFK | 1 | Hecha y verificada midiendo energía del clic en el audio exportado a 100 % y 50 % |
| 6 | Validación a oído y a ojo con un vídeo real | HITL | 1, 5 | **Pendiente**: timbres frente a la guitarra, comodidad de la rejilla de 16 huecos, sincronía con el metrónomo visual en un vídeo ralentizado |

Decisiones tomadas al implementar (no estaban en el PRD):
- Pulsos por defecto: «Clic» al 80 %; subdivisiones: «Silencio» con 45 % guardado. Un fichero sin ajustes suena como antes (un clic por pulso).
- Los ajustes de una canción solo se escriben al editar; si la cuadrícula cambia, se adaptan al leerlos sin tocar lo guardado.
- El diálogo es modal y edita una copia: cada cambio se aplica y se guarda al instante.
