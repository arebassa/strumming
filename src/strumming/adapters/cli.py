"""Línea de comandos: strumming slow|analyze|export|clear-cache|gui.

Códigos de salida: 0 bien, 1 fallo, 2 opciones mal escritas, 130 interrumpida."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .. import __version__, bootstrap
from ..domain.quality import DEFAULT, LEVELS


def _print_pattern(a) -> None:
    from ..domain.grid import dominant_pattern, format_pattern, quantize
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
    s.add_argument("--stretch", choices=[e.name for e in bootstrap.choices(bootstrap.STRETCH)], default=bootstrap.DEFAULTS[bootstrap.STRETCH],
                   help="motor de estirado del audio (por defecto: rubberband)")
    s = sub.add_parser("analyze", help="analiza un vídeo y guarda <vídeo>.strum.json")
    s.add_argument("video")
    s.add_argument("--keep-manual", action="store_true", help="conserva correcciones previas")
    s.add_argument("--audio-only", action="store_true")
    s.add_argument("--quality", choices=LEVELS, default=DEFAULT, help="calidad frente a tiempo (por defecto: max)")
    s.add_argument("--tempo", choices=[e.name for e in bootstrap.choices(bootstrap.TEMPO)], default=bootstrap.DEFAULTS[bootstrap.TEMPO],
                   help="método de tempo (por defecto: strokes = rasgueos detectados)")
    s = sub.add_parser("export", help="exporta un vídeo de práctica con la superposición, sin abrir la app (necesita el análisis)",
                       description="El mismo vídeo que «Exportar» en la app: con tus ajustes y los de la canción, sin modificarlos. "
                                   "Códigos de salida: 0 bien, 1 fallo, 2 opciones mal escritas, 130 interrumpida.")
    s.add_argument("video")
    s.add_argument("--output", "-o", required=True, help="el .mp4 que se escribe")
    s.add_argument("--speed", type=float, default=1.0, help="0.6 = al 60 %% (por defecto 1)")
    s.add_argument("--start", type=float, default=0.0, help="segundo del vídeo original donde empieza")
    s.add_argument("--end", type=float, help="segundo del vídeo original donde acaba (por defecto, el final)")
    s.add_argument("--analysis", help="fichero de análisis (por defecto, <vídeo>.strum.json)")
    s.add_argument("--max-height", type=int, help="alto máximo (por defecto, el que recuerda el diálogo)")
    s.add_argument("--quality", choices=LEVELS, help="por defecto, la elegida en la app")
    for flag, what in (("metronome", "el metrónomo"), ("chords", "los acordes"), ("next", "el acorde siguiente y sus pulsos"),
                       ("speed-label", "la etiqueta de velocidad"), ("section", "el nombre de la sección")):
        s.add_argument(f"--no-{flag}", action="store_true", help=f"sin {what}")
    s.add_argument("--click", action="store_true", help="mezcla el clic del metrónomo en el audio")
    s.add_argument("--config", help="JSON con campos de la superposición que cambiar solo en esta exportación (vale un .export.json)")
    s.add_argument("--metadata", action="store_true", help="escribe <salida>.export.json con cómo se ha hecho")
    s.add_argument("--force", action="store_true", help="sobrescribe la salida si existe")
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
        bootstrap.select(bootstrap.STRETCH, args.stretch)
        print(bootstrap.services().slow_video.run(args.video, args.speed, quality=args.quality, progress=lambda m: print(m, file=sys.stderr)))
    elif args.cmd == "analyze":
        bootstrap.select(bootstrap.TEMPO, args.tempo)
        svc = bootstrap.services()
        from ..domain.merge import merge_keep_manual
        try:
            a = svc.analyze.run(args.video, use_video=not args.audio_only, quality=args.quality,
                        progress=lambda m, f: print(f"[{f:4.0%}] {m}", file=sys.stderr))
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        if args.keep_manual:
            a = merge_keep_manual(a, svc.repository.load(args.video))
        print(f"Guardado en {svc.repository.save(a)}")
        n = len(a.strums)
        f = sum(s.kind == "fantasma" for s in a.strums)
        print(f"{n} rasgueos ({n - f} sonoros, {f} fantasma)")
        _print_pattern(a)
    elif args.cmd == "export":
        from .gui.headless_export import run as export
        return export(args)
    elif args.cmd == "backups":
        repo = bootstrap.services().repository
        for i, b in enumerate(repo.backups(args.video), 1):
            n = repo.describe_backup(b)
            print(f"{i:>2}  {b.name}   {n[0]} rasgueos, {n[1]} cambios de acorde ({n[2]} con nombre)")
    elif args.cmd == "restore":
        repo = bootstrap.services().repository
        bs = repo.backups(args.video)
        if not 1 <= args.n <= len(bs):
            print("Número de copia no válido (usa «backups»).")
            return 1
        print("Restaurado:", repo.restore(args.video, bs[args.n - 1]))
    elif args.cmd == "clear-cache":
        from ..application.slow_video import SlowVideo
        print(f"{SlowVideo.clear_cache()} archivos borrados")
    elif args.cmd == "gui":
        from .gui.main import run
        return run(args.video)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
