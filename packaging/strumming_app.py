"""Punto de entrada de la app empaquetada (Strumming.app). Un vídeo como argumento lo abre al arrancar.

`--selftest VÍDEO` analiza el vídeo sin abrir ventana y muestra el resultado: comprueba que la app empaquetada trae todo lo necesario."""
import sys

if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--selftest":
        from strumming import app as boot
        boot.prepare_environment()
        print("herramientas que faltan:", boot.missing_tools() or "ninguna", flush=True)
        from strumming import bootstrap
        a = bootstrap.services().analyze.run(sys.argv[2])
        print(f"OK: {len(a.strums)} rasgueos, {a.grid.bpm:.1f} bpm, mano={'sí' if a.roi else 'no'}", flush=True)
        raise SystemExit(0)
    from strumming.adapters.gui.main import run
    video = next((a for a in sys.argv[1:] if not a.startswith("-")), None)       # macOS añade -psn_… al abrir desde el Finder
    raise SystemExit(run(video))
