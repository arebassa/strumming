"""Informe de depuración: recoge el estado de la app (versión, vídeo, reproductor, pantalla, análisis, historial, ajustes y un registro de
lo ocurrido) en un archivo que el usuario puede adjuntar al contar un problema. Ayuda → «Exportar información de depuración…»."""
from __future__ import annotations

import dataclasses
import json
import os
import platform
import shutil
import sys
import threading
import time
import traceback
from collections import deque
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QProcess, QSettings, QtMsgType, qInstallMessageHandler, qVersion
from PySide6.QtWidgets import QApplication, QFileDialog, QLabel

from ... import __version__, bootstrap
from . import icloud


class EventLog:
    """Los últimos sucesos (avisos de Qt, errores de Python, mensajes de estado, eventos del reproductor), con su hora."""
    MAX = 500

    def __init__(self):
        self.items: deque = deque(maxlen=self.MAX)
        self.t0 = time.time()

    def add(self, kind: str, text: str) -> None:
        self.items.append({"t": round(time.time() - self.t0, 3), "hora": datetime.now().strftime("%H:%M:%S"), "tipo": kind, "texto": str(text)})

    def as_list(self) -> list:
        return list(self.items)


LOG = EventLog()                  # uno por proceso: los avisos de Qt y los errores no pertenecen a una ventana
_installed = False


def install_hooks() -> None:
    """Empieza a registrar los avisos de Qt y las excepciones sin capturar (sigue escribiéndolos donde ya iban). Se llama una vez."""
    global _installed
    if _installed:
        return
    _installed = True
    names = {QtMsgType.QtDebugMsg: "qt-debug", QtMsgType.QtInfoMsg: "qt-info", QtMsgType.QtWarningMsg: "qt-aviso",
             QtMsgType.QtCriticalMsg: "qt-error", QtMsgType.QtFatalMsg: "qt-fatal"}

    def qt_handler(kind, ctx, msg):
        LOG.add(names.get(kind, "qt"), f"{ctx.category}: {msg}" if getattr(ctx, "category", None) else msg)
        print(msg, file=sys.stderr)
    qInstallMessageHandler(qt_handler)

    prev = sys.excepthook

    def hook(tp, val, tb):
        LOG.add("excepción", "".join(traceback.format_exception(tp, val, tb)))
        prev(tp, val, tb)
    sys.excepthook = hook
    prev_thread = threading.excepthook

    def thook(args):
        LOG.add("excepción (hilo)", "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)))
        prev_thread(args)
    threading.excepthook = thook


class LoggedLabel(QLabel):
    """La línea de estado, que además deja constancia de cada mensaje en el registro."""

    def setText(self, text):
        if text and text != self.text():
            LOG.add("estado", text)
        super().setText(text)


def _safe(fn):
    """Cada sección del informe se recoge por separado: si una falla, lo dice y el resto sale igual."""
    try:
        return fn()
    except Exception:
        return {"error al recoger": traceback.format_exc()}


def _environment() -> dict:
    return {"versión": __version__, "python": sys.version, "sistema": platform.platform(), "máquina": platform.machine(),
            "Qt": qVersion(), "PySide6": __import__("PySide6").__version__,
            "empaquetada": bool(getattr(sys, "frozen", False)), "ejecutable": sys.executable, "argv": sys.argv, "cwd": os.getcwd(),
            "PATH": os.environ.get("PATH", ""), "idioma": os.environ.get("LANG", ""),
            "herramientas": {t: shutil.which(t) for t in ("ffmpeg", "ffprobe", "rubberband", "brctl")},
            "pantallas": [{"nombre": s.name(), "tamaño": [s.size().width(), s.size().height()], "escala": s.devicePixelRatio()}
                          for s in QApplication.screens()]}


def _video(win) -> dict:
    v = win.video
    out = {"ruta": str(v) if v else None}
    if v:
        out["existe"] = Path(v).exists()
        try:
            st = os.stat(v)
            out.update({"bytes": st.st_size, "bloques_en_disco": st.st_blocks, "flags": hex(getattr(st, "st_flags", 0)),
                        "solo_en_icloud": icloud.is_dataless(Path(v))})
        except OSError as e:
            out["error al leer el archivo"] = str(e)
    if v and hasattr(win, "projects"):
        from ... import bootstrap
        svc = bootstrap.services()
        out["proyecto"] = {"carpeta_de_proyectos": str(win.projects.root()), "está_en_un_proyecto": svc.projects.in_project(Path(v), win.projects.root()),
                           "carpeta_de_versiones": str(svc.versions.folder(Path(v))), "versiones": len(svc.repository.backups(Path(v)))}
    p = win.player
    out["reproductor"] = {"estado_medio": p.mediaStatus().name, "reproduciendo": p.playbackState().name, "error": p.error().name,
                          "texto_error": p.errorString(), "duración_ms": p.duration(), "posición_ms": p.position(),
                          "velocidad": p.playbackRate(), "origen": p.source().toString(), "tiene_vídeo": p.hasVideo(),
                          "tiene_audio": p.hasAudio(), "pistas_vídeo": len(p.videoTracks()), "pistas_audio": len(p.audioTracks())}
    return out


def _ui(win) -> dict:
    tl, vv = win.timeline, win.vv
    return {"modo": win.workmode, "ventana": [win.width(), win.height()], "estado": win.status.text(),
            "ocupado": win._worker is not None, "velocidad_%": win.speed.value(), "velocidad_aplicada": win.media_speed,
            "imán": win.chk_snap.isChecked(), "clic": win.chk_metro.isChecked(), "calidad": str(win.quality),
            "paneles_visibles": {str(f.property("titulo") or type(f).__name__): f.isVisibleTo(win) for f in getattr(win, "_panels", {})},
            "línea_de_tiempo": {"inicio": tl.start, "ventana_s": tl.view.window, "sigue": tl.view.follow, "bucle": tl.loop,
                                "acorde_seleccionado": tl.sel_chord, "edita_acordes": tl.edit_chords, "duración": tl.duration},
            "vídeo": {"rect_escena": [vv.scene().sceneRect().width(), vv.scene().sceneRect().height()],
                      "tamaño_elemento": [vv.video_item.size().width(), vv.video_item.size().height()],
                      "tamaño_nativo": [vv.video_item.nativeSize().width(), vv.video_item.nativeSize().height()],
                      "recuadros": {k: [round(r.x()), round(r.y()), round(r.width()), round(r.height())] for k, r in vv._boxes.items()},
                      "zoom": {"x": vv.zoom.x, "y": vv.zoom.y, "lado": vv.zoom.f, "aumento": round(vv.zoom.factor, 3), "lupa_armada": vv.picking},
                      "botonera_visible": vv.bar.isVisibleTo(vv)},
            "superposición": dataclasses.asdict(win.overlay_cfg) if dataclasses.is_dataclass(win.overlay_cfg) else str(win.overlay_cfg)}


def _analysis(win) -> dict:
    a = win.analysis
    if a is None:
        return {"hay_análisis": False}
    from ...domain import chords as cl
    from ...domain import song_key
    gt = win.timeline.gt
    bt = gt.beat_times()
    chords = []
    cs = cl.sorted_chords(a.chords)
    for i, c in enumerate(cs):
        row = {"i": i, "tiempo": round(c.time, 4), "nombre": c.name}
        if bt is not None and len(bt):
            near = min(bt, key=lambda x: abs(x - c.time))
            p = gt.position_at(c.time)
            row.update({"compás": p.bar if p else None, "pulso": p.beat if p else None, "desvío_al_pulso_ms": round((c.time - near) * 1000, 1)})
            for name, d in (("izq", -1), ("der", 1)):
                row[f"mover_{name}"] = cl.shift_by_beats(cs, i, d, False, bt, a.duration) is not None
        chords.append(row)
    return {"hay_análisis": True, "datos": a.to_dict(), "pulsos": None if bt is None else {"cantidad": len(bt), "primeros": [round(float(x), 4) for x in bt[:12]]},
            "tonalidad": _key(a, song_key), "acordes_respecto_a_los_pulsos": chords}


def _key(a, song_key) -> dict:
    """La tonalidad con la que se calculan los grados: la vigente, de dónde sale, la fijada, lo que propone la app y los grados de cada acorde."""
    key, proposal = song_key.effective_key(a), song_key.proposal(a)
    return {"vigente": key.label() if key else None, "origen": song_key.origin(a), "fijada": a.key.label() if a.key else None,
            "propuesta": proposal.key.label() if proposal else None, "también_encajan": [k.label() for k in proposal.also_fit] if proposal else [],
            "grados": [list(pair) for pair in song_key.chord_grades(a)]}


def _cuts(win) -> dict:
    c = win.cutter.cuts
    return {"modo": win.workmode, "hay_segmentos": c is not None, "pendientes": bool(c and c.pending),
            "segmentos": [{"inicio": round(s.start, 3), "fin": round(s.end, 3), "eliminado": s.removed} for s in c.segments] if c else [],
            "reproduciendo": win.player.playbackState().name, "posición_s": round(win.orig_pos(), 3)}


def _history(win) -> dict:
    h = win.history
    return {"deshacer": [e[0] for e in h.undo_stack], "rehacer": [e[0] for e in h.redo_stack]}


def _settings(win) -> dict:
    s = win.settings if hasattr(win, "settings") else QSettings()
    return {k: str(s.value(k)) for k in sorted(s.allKeys())}


def collect(win) -> dict:
    return {"entorno": _safe(_environment), "vídeo_abierto": _safe(lambda: _video(win)), "interfaz": _safe(lambda: _ui(win)),
            "análisis": _safe(lambda: _analysis(win)), "recorte": _safe(lambda: _cuts(win)), "tarea_larga": _safe(win.tasks.info), "historial": _safe(lambda: _history(win)),
            "ajustes": _safe(lambda: _settings(win)), "registro": LOG.as_list()}


FORMAT = 1


def render(sections: dict) -> str:
    """El JSON legible del informe; lo que no sea serializable se escribe como texto."""
    body = {"formato": FORMAT, "generado": datetime.now().isoformat(timespec="seconds"), **sections}
    return json.dumps(body, ensure_ascii=False, indent=1, default=str)


class DiagnosticsController:
    """Ayuda → «Exportar información de depuración…»."""

    def __init__(self, win):
        self.win = win
        win.player.mediaStatusChanged.connect(lambda s: LOG.add("reproductor", f"estado del medio: {s.name}"))
        win.player.errorOccurred.connect(lambda e, m: LOG.add("reproductor", f"ERROR {e.name}: {m}"))
        win.player.durationChanged.connect(lambda d: LOG.add("reproductor", f"duración: {d} ms"))
        LOG.add("app", f"Strumming {__version__} iniciada")

    def default_path(self) -> Path:
        return Path.home() / "Desktop" / f"Strumming-depuración-{datetime.now():%Y%m%d-%H%M%S}.json"

    def sections(self) -> dict:
        return collect(self.win)

    def open(self) -> None:
        w = self.win
        path, _ = QFileDialog.getSaveFileName(w, "Exportar información de depuración", str(self.default_path()), "Informe (*.json)")
        if not path:
            return
        out = bootstrap.services().diagnostic_report.save(Path(path if path.lower().endswith(".json") else path + ".json"), render(self.sections()))
        w.status.setText(f"Informe guardado en {out.name} (incluye rutas, datos de la canción y la letra: revísalo antes de compartirlo)")
        QProcess.startDetached("open", ["-R", str(out)])             # lo muestra en el Finder
