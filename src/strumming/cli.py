"""Línea de comandos: strumming slow|analyze|clear-cache|gui."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, engines
from .domain.quality import DEFAULT, LEVELS


def _print_pattern(a) -> None:
    from .domain.grid import dominant_pattern, format_pattern, quantize
    if not a.grid:
        print("No hay suficientes rasgueos para estimar la cuadrícula.")
        return
    g = a.grid
    print(f"Cuadrícula: {g.bpm:g} bpm, {g.beats_per_bar} pulsos/compás, "
          f"{g.subdivisions} subdivisiones/pulso, primer pulso en {g.first_beat:.2f} s")
    top, bottom = format_pattern(dominant_pattern(quantize(a.strums, g), g), g)
    print("Patrón dominante  ( ) = rasgueo fantasma, ? = sin dirección")
    print("  " + top)
    print("  " + bottom)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="strumming")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("slow", help="ralentiza un vídeo conservando el tono (modo calidad)")
    s.add_argument("video")
    s.add_argument("speed", type=float, help="0.5 = mitad de velocidad")
    s.add_argument("--quality", choices=LEVELS, default=DEFAULT, help="calidad frente a tiempo (por defecto: max)")
    s.add_argument("--stretch", choices=[e.name for e in engines.choices(engines.STRETCH)], default=engines.DEFAULTS[engines.STRETCH],
                   help="motor de estirado del audio (por defecto: rubberband)")
    s = sub.add_parser("analyze", help="analiza un vídeo y guarda <vídeo>.strum.json")
    s.add_argument("video")
    s.add_argument("--keep-manual", action="store_true", help="conserva correcciones previas")
    s.add_argument("--audio-only", action="store_true")
    s.add_argument("--quality", choices=LEVELS, default=DEFAULT, help="calidad frente a tiempo (por defecto: max)")
    s.add_argument("--tempo", choices=[e.name for e in engines.choices(engines.TEMPO)], default=engines.DEFAULTS[engines.TEMPO],
                   help="método de tempo (por defecto: strokes = rasgueos detectados)")
    s = sub.add_parser("backups", help="lista las copias con historial de un vídeo")
    s.add_argument("video")
    s = sub.add_parser("restore", help="restaura una copia con historial (número de «backups»; 1 = la más reciente)")
    s.add_argument("video"); s.add_argument("n", type=int)
    sub.add_parser("clear-cache", help="borra los vídeos ralentizados en caché")
    s = sub.add_parser("gui", help="abre el reproductor")
    s.add_argument("video", nargs="?")
    ap.add_argument("--version", action="version", version=f"strumming {__version__}")
    args = ap.parse_args(argv)

    if args.cmd == "slow":
        engines.select(engines.STRETCH, args.stretch)
        from .slowdown import slow_video
        print(slow_video(args.video, args.speed, quality=args.quality, progress=lambda m: print(m, file=sys.stderr)))
    elif args.cmd == "analyze":
        engines.select(engines.TEMPO, args.tempo)
        from . import store
        from .analyzer import analyze
        try:
            a = analyze(args.video, use_video=not args.audio_only, quality=args.quality,
                        progress=lambda m, f: print(f"[{f:4.0%}] {m}", file=sys.stderr))
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        if args.keep_manual:
            a = store.merge_keep_manual(a, store.load(args.video))
        print(f"Guardado en {store.save(a)}")
        n = len(a.strums)
        f = sum(s.kind == "fantasma" for s in a.strums)
        print(f"{n} rasgueos ({n - f} sonoros, {f} fantasma)")
        _print_pattern(a)
    elif args.cmd == "backups":
        from . import store
        for i, b in enumerate(store.list_backups(args.video), 1):
            n = store._counts(b.read_bytes())
            print(f"{i:>2}  {b.name}   {n[0]} rasgueos, {n[1]} cambios de acorde ({n[2]} con nombre)")
    elif args.cmd == "restore":
        from . import store
        bs = store.list_backups(args.video)
        if not 1 <= args.n <= len(bs):
            print("Número de copia no válido (usa «backups»).")
            return 1
        print("Restaurado:", store.restore(args.video, bs[args.n - 1]))
    elif args.cmd == "clear-cache":
        from .slowdown import clear_cache
        print(f"{clear_cache()} archivos borrados")
    elif args.cmd == "gui":
        from .ui.main import run
        return run(args.video)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
