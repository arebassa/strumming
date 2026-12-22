# Instrucciones para agentes

- Idioma: código en inglés; interfaz y documentación en castellano. Arquitectura hexagonal (`docs/adr/`), vocabulario en `CONTEXT.md`.
- Pruebas: `venv/bin/python -B -m pytest -q`.
- No publiques, subas de versión, construyas ni instales la app sin que te lo pidan.

## Vídeos de prueba

Si un cambio afecta a lo que se ve o cuándo se ve (superposición, tiempos, audio de la exportación), genera un vídeo antes y después con los mismos parámetros:

```bash
./strumming export "Projects/Les dotze van tocant/Les dotze van tocant.MOV" \
    --output exports/fragmento.mp4 --speed 0.6 --start 6 --end 18 --metadata
```

No abre ventanas, no reanaliza y no modifica el proyecto ni los ajustes. Código 0 solo si el vídeo está completo. `exports/` no va al repositorio.
Opciones y errores: README, «Exportar desde la línea de comandos».
