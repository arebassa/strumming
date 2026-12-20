"""Modos de trabajo (pasadas) de la ventana principal."""

# modos de trabajo (pasadas): clave, texto del botón
WORK_MODES = [("ver", "Ver"), ("recortar", "Recortar"), ("ralentizar", "Ralentizar"), ("rasgueos", "Rasgueos"),
              ("marcar", "Marcar acordes"), ("nombrar", "Nombrar acordes"), ("letra", "Letra"), ("practica", "Práctica"), ("pulso", "Pulso")]
DEFAULT_MODE = "rasgueos"
MODE_ICONS = {"ver": "👁", "recortar": "✂", "ralentizar": "🐢", "rasgueos": "🎸", "marcar": "📍", "nombrar": "🏷", "letra": "📝", "practica": "🎧", "pulso": "🥁"}
# atajo Ctrl+n de cada modo: el de Práctica sigue siendo Ctrl+6 aunque entre Nombrar y ella haya un modo nuevo
SHORTCUT_NUMBER = {"ver": 1, "ralentizar": 2, "rasgueos": 3, "marcar": 4, "nombrar": 5, "practica": 6, "letra": 7, "recortar": 8, "pulso": 9}
