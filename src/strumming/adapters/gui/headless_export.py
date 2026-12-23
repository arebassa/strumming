"""«strumming export»: el mismo vídeo que el diálogo de exportar, sin ventanas (PRD 0023). No escribe en el proyecto ni en los ajustes."""
from __future__ import annotations

import dataclasses
import hashlib
import json
import signal
import sys
import tempfile
import threading
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QCoreApplication, QSettings
from PySide6.QtGui import QGuiApplication

from ... import __version__, bootstrap
from ...application import export_plan
from ...application.errors import Cancelled
from ...domain import click as clickmod
from ...domain import quality as Q
from ...domain.chord_reading import song_chords
from ...domain.models import Analysis
from ...domain.timecodes import frame_times
from ...domain.video_zoom import output_size
from .chord_overlay import composition_warnings
from .exporter import render_export
from .overlay import OverlayConfig, SpeedInfo, export_config, other_boxes


class ExportError(Exception):
    pass


def _qt() -> None:
    """Qt para dibujar texto, sin ventanas. Con la misma plataforma gráfica que la app, para que las fuentes salgan iguales."""
    if QCoreApplication.instance() is None:
        global _app
        _app = QGuiApplication(["strumming"])
    if not QCoreApplication.organizationName():
        QCoreApplication.setOrganizationName("Strumming")
        QCoreApplication.setApplicationName("Strumming")


def _with_changes(cfg: OverlayConfig, path: Path, folder: Path) -> OverlayConfig:
    """La configuración con lo que nombra el fichero de `--config` (o la de un `.export.json`) encima."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        changes = data.get("overlay", data)
        known = {f.name for f in dataclasses.fields(OverlayConfig)}
        unknown = sorted(set(changes) - known)
    except (OSError, ValueError, AttributeError, TypeError) as e:
        raise ExportError(f"No se puede leer la configuración {path}: {e}")
    if unknown:
        raise ExportError("Campos de configuración desconocidos: " + ", ".join(unknown))
    st = QSettings(str(folder / "config.ini"), QSettings.IniFormat)       # pasa por la misma validación que los ajustes guardados
    dataclasses.replace(cfg).save(st)
    for key, value in changes.items():
        st.setValue("overlay/" + key, value)
    try:
        out = OverlayConfig.load(st)
    except (TypeError, ValueError) as e:
        raise ExportError(f"Valor no válido en {path}: {e}")
    bad = sorted(k for k, v in changes.items() if getattr(out, k) != v)
    if bad:
        raise ExportError("Valores no válidos en la configuración: " + ", ".join(bad))
    return out


def run(args) -> int:
    say = lambda m: print(m, file=sys.stderr, flush=True)
    video, out = Path(args.video).expanduser().resolve(), Path(args.output).expanduser().resolve()
    meta = out.with_suffix(".export.json")
    record: Optional[dict] = None                      # los metadatos; None = no escribirlos (ni siquiera ha empezado)
    cancel = threading.Event()

    def stop(*_a):
        cancel.set()

    previous = {s: signal.signal(s, stop) for s in (signal.SIGINT, signal.SIGTERM)} if threading.current_thread() is threading.main_thread() else {}
    try:
        _qt()
        settings = QSettings()
        for kind in (bootstrap.STRETCH, bootstrap.TEMPO):
            bootstrap.select(kind, settings.value(f"engine/{kind}"))
        sv = bootstrap.services()
        if not video.is_file():
            raise ExportError(f"No existe el vídeo: {video}")
        source = Path(args.analysis).expanduser().resolve() if args.analysis else Path(sv.repository.location(video)).resolve()
        if not source.is_file():
            raise ExportError(f"No hay análisis en {source}. Créalo con «strumming analyze» (export no analiza).")
        if out.suffix.lower() != ".mp4":
            raise ExportError("La salida tiene que acabar en .mp4")
        if out in (video, source) or (out.exists() and (out.samefile(video) or out.samefile(source))):
            raise ExportError("La salida no puede ser el vídeo ni el análisis de entrada.")
        if out.exists() and not args.force:
            raise ExportError(f"Ya existe {out} (usa --force para sobrescribirlo).")
        record = {"result": "error", "error": None, "strumming": __version__, "commit": bootstrap.commit_id(), "git_dirty": bootstrap.is_dirty(), "video": str(video), "analysis": str(source),
                  "output": str(out), "warnings": []} if args.metadata else None
        try:
            raw = source.read_bytes()                  # una sola lectura: la huella es la de lo que se usa
            if record is not None:
                record["analysis_sha256"] = hashlib.sha256(raw).hexdigest()
            a = Analysis.from_dict(json.loads(raw.decode("utf-8")))
        except (OSError, ValueError, KeyError, TypeError) as e:
            raise ExportError(f"No se puede leer el análisis {source}: {e}")

        info = sv.probe.info(video)
        speed, start = args.speed, args.start
        end = info.duration if args.end is None else min(args.end, info.duration)
        if not 0.1 <= speed <= 4.0:
            raise ExportError("--speed tiene que estar entre 0.1 y 4.0")
        if not 0 <= start < end - 0.05:
            raise ExportError(f"El tramo {start}–{end} s está vacío (el vídeo dura {info.duration:.2f} s).")
        quality = Q.normalize(args.quality or settings.value("quality", Q.DEFAULT))
        saved = settings.value("export_height", None)
        max_height = args.max_height or (int(saved) if saved not in (None, "", "None") else None)

        sv.songs.complete_grid(a, video)
        snap = settings.value("snap_chords", True, type=bool)
        gt = export_plan.open_in_memory(a, snap)
        if record is not None:
            record.update(export_plan.trace(a, gt, snap))
        cfg = OverlayConfig.load(settings)
        cfg.bind(a.overlay)
        with tempfile.TemporaryDirectory() as tmp:
            cfg = _with_changes(cfg, Path(args.config).expanduser(), Path(tmp)) if args.config else cfg
        cfg = export_config(cfg, metro=cfg.enabled and bool(a.grid) and not args.no_metronome,
                            chords=cfg.chord_enabled and bool(a.chords) and not args.no_chords,
                            nxt=False if args.no_next else None, speed_label=False if args.no_speed_label else None,
                            section=False if args.no_section else None)

        times = frame_times(info, speed, start, end)
        sequence = export_plan.export_sequence([(start, end)], info.duration)
        states = [export_plan.overlay_state(a, gt, t, cfg.chord_bars if cfg.chord_bar else 1, sequence) for t in times]
        if not cfg.chord_enabled:
            states = [(p, None) for p, _c in states]
        width, height = output_size(info, max_height)
        warnings = []
        if cfg.chord_enabled and a.chords:
            warnings = composition_warnings(cfg, song_chords(a, gt), width, height, other_boxes(cfg, width, height, a))
        events = None
        if args.click:
            if not a.grid:
                warnings.append("Sin cuadrícula no hay clic del metrónomo.")
            else:
                raw = settings.value("click_default", "")
                try:
                    default = clickmod.ClickSettings.from_dict(json.loads(raw)) if raw else None
                except (TypeError, ValueError):
                    default = None
                click = clickmod.settings_for(a.grid.beats_per_bar, a.grid.subdivisions, a.click, default)
                events = export_plan.click_events(a, gt, click, start, args.end if args.end is None else end)
        for w in warnings:
            say("Aviso: " + w)
        if record is not None:
            record.update(speed=speed, start=start, end=end, width=width, height=height, fps=info.fps, frames=len(times), quality=quality,
                          max_height=max_height, click=bool(args.click), warnings=warnings,
                          overlay={f.name: getattr(cfg, f.name) for f in dataclasses.fields(cfg)})

        last = [-1]

        def progress(f: float, message: str):
            if cancel.is_set():
                raise Cancelled()
            pct = int(f * 100)
            if pct // 5 != last[0]:
                last[0] = pct // 5
                say(f"[{pct:3d}%] {message}")

        g = a.grid
        render_export(sv, video, out, speed=speed, start=start, end=None if args.end is None else end, max_height=max_height, cfg=cfg, states=states,
                      beats=g.beats_per_bar if g else 4, subs=g.subdivisions if g else 1, click=events,
                      speed_info=SpeedInfo(speed) if cfg.speed_enabled else None, quality=quality, progress=progress, cancel=cancel)
        if record is not None:
            record.update(result="ok", duration=sv.probe.info(out).duration)
        print(out)
        return 0
    except (Cancelled, KeyboardInterrupt):
        say("Exportación interrumpida.")
        if record is not None:
            record["error"] = "interrumpida"
        return 130
    except Exception as e:                              # sin interfaz: cualquier fallo acaba en un mensaje y código 1
        say(f"Error: {e}")
        if record is not None:
            record["error"] = str(e)
        return 1
    finally:
        for s, handler in previous.items():
            signal.signal(s, handler)
        if record is not None:
            try:
                meta.parent.mkdir(parents=True, exist_ok=True)
                meta.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            except OSError as e:
                say(f"No se han podido escribir los metadatos: {e}")
