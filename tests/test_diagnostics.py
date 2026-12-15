"""Informe de depuración: lo que recoge, que una sección rota no estropee el resto y la entrada del menú Ayuda (sin pantalla)."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import json

from PySide6.QtWidgets import QApplication

import strumming.bootstrap as bs
from strumming.adapters.gui import diagnostics
from strumming.adapters.gui.main import MainWindow
from strumming.domain.models import DOWN, SONORO, Analysis, Chord, Grid, Strum
from strumming.domain.sections import Section


def window(tmp_path, analysed=True):
    QApplication.instance() or QApplication([])
    w = MainWindow(); w.resize(1000, 800)
    v = tmp_path / "Quan.mp4"; v.write_bytes(b"x"); w.video = v
    if analysed:
        a = Analysis(str(v), 20.0, 30.0, [Strum(1.0 + 0.25 * i, SONORO, DOWN) for i in range(60)], grid=Grid(120.0, 4, 1.0, 2, anchored=True))
        a.chords = [Chord(1.0, "G"), Chord(3.1, "C"), Chord(5.0, None)]
        a.sections = [Section("Intro", 1, 2)]; a.lyrics = "[G]hola"
        w.set_analysis(a, keep_history=True)
    return w


def test_help_menu_has_the_entry(tmp_path):
    w = window(tmp_path)
    assert "Exportar información de depuración…" in w._acts
    w.close()


def test_report_has_every_section_and_the_chord_offsets_against_the_beats(tmp_path):
    w = window(tmp_path)
    rep = diagnostics.collect(w)
    assert {"entorno", "vídeo_abierto", "interfaz", "análisis", "historial", "ajustes", "registro"} <= set(rep)
    assert rep["entorno"]["versión"] and rep["vídeo_abierto"]["bytes"] == 1 and "reproductor" in rep["vídeo_abierto"]
    assert rep["interfaz"]["modo"] == w.workmode and "superposición" in rep["interfaz"]
    assert {"Ahora", "Compases (clic para ir)"} & set(rep["interfaz"]["paneles_visibles"]) or "Ahora" in rep["interfaz"]["paneles_visibles"]
    ch = rep["análisis"]["acordes_respecto_a_los_pulsos"]
    assert [c["nombre"] for c in ch] == ["G", "C", None]
    assert abs(ch[1]["desvío_al_pulso_ms"] - 100) < 1 and ch[1]["compás"] == 2           # 3,1 s: 0,1 s después del pulso de 3,0 s
    assert ch[0]["desvío_al_pulso_ms"] == 0 and isinstance(ch[0]["mover_izq"], bool)
    assert rep["análisis"]["datos"]["lyrics"] == "[G]hola"
    w.close()


def test_a_failing_section_is_reported_without_breaking_the_rest(tmp_path, monkeypatch):
    w = window(tmp_path)
    monkeypatch.setattr(diagnostics, "_history", lambda win: 1 / 0)
    rep = diagnostics.collect(w)
    assert "ZeroDivisionError" in rep["historial"]["error al recoger"] and rep["entorno"]["versión"]
    w.close()


def test_no_video_and_no_analysis_still_produce_a_report(tmp_path):
    QApplication.instance() or QApplication([])
    w = MainWindow()
    rep = diagnostics.collect(w)
    assert rep["vídeo_abierto"]["ruta"] is None and rep["análisis"] == {"hay_análisis": False}
    w.close()


def test_log_records_status_messages_player_errors_and_exceptions(tmp_path):
    w = window(tmp_path, analysed=False)
    w.status.setText("mensaje de prueba")
    w._player_error(None, "no se pudo")
    diagnostics.LOG.add("excepción", "Traceback…")
    texts = " | ".join(e["texto"] for e in diagnostics.LOG.as_list())
    assert "mensaje de prueba" in texts and "no se pudo" in texts and "Traceback" in texts
    assert all({"t", "hora", "tipo", "texto"} <= set(e) for e in diagnostics.LOG.as_list())
    for i in range(diagnostics.EventLog.MAX + 50):
        diagnostics.LOG.add("x", str(i))
    assert len(diagnostics.LOG.as_list()) == diagnostics.EventLog.MAX            # solo se guardan los últimos
    w.close()


def test_saving_writes_valid_json(tmp_path):
    w = window(tmp_path)
    out = bs.services().diagnostic_report.save(tmp_path / "sub" / "info.json", diagnostics.render(diagnostics.collect(w)))
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["formato"] == 1 and data["generado"] and data["análisis"]["hay_análisis"] and not (tmp_path / "sub" / "info.json.part").exists()
    w.close()


def test_nudging_and_marking_chords_leave_a_trace_in_the_log(tmp_path):
    w = window(tmp_path)
    w._nudge_chord(1, -1)                                          # C a 3,1 s: ‹ lo deja en su pulso
    w.orig_pos = lambda: 7.0; w._mark_chord()
    texts = [e["texto"] for e in diagnostics.LOG.as_list() if e["tipo"] == "acción"]
    assert any("mover acorde 1" in t and "‹" in t and "3.1 →" in t for t in texts)
    assert any("marcar acorde en 7.0" in t and "imán sí" in t for t in texts)
    w.close()
