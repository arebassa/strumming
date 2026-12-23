"""Exportar con la capa: duración, audio con el tono intacto, capa visible, recorte y cancelación."""
import subprocess
import threading

import cv2
import numpy as np
import pytest
import soundfile as sf

from strumming.domain.timecodes import target_size
from strumming.application.errors import Cancelled
from support import export_video, probe_info

W, H = 320, 240        # tamaño de tone_video


def red_box_from(frame_idx):
    """Capa con un cuadrado rojo opaco arriba a la izquierda desde el fotograma dado."""
    box = np.zeros((H, W, 4), np.uint8)
    box[10:60, 10:110] = (0, 0, 255, 255)          # BGRA: rojo opaco
    data = box.tobytes()
    return lambda i, t: data if i >= frame_idx else None


def frames_of(path):
    cap = cv2.VideoCapture(str(path)); out = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        out.append(f)
    return out


def is_red(frame):
    b, g, r = frame[30, 60].astype(int)
    return r > 150 and g < 90 and b < 90


def dominant_freq(path, tmp_path):
    wav = tmp_path / "x.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(path), "-vn", "-ac", "1", str(wav)], check=True)
    y, sr = sf.read(wav)
    spec = np.abs(np.fft.rfft(y[: sr * 3]))
    return np.fft.rfftfreq(len(y[: sr * 3]), 1 / sr)[spec.argmax()], len(y) / sr


def test_slowed_export_burns_overlay_keeps_pitch_and_duration(tone_video, tmp_path):
    out = export_video(tone_video, tmp_path / "o.mp4", speed=0.5, render=red_box_from(120))   # 120/30 = 4 s de salida
    info = probe_info(out)
    assert abs(info.duration - 8.0) < 0.25 and info.has_audio
    fr = frames_of(out)
    assert not is_red(fr[30]) and is_red(fr[150])            # la capa aparece cuando toca, y antes no
    freq, adur = dominant_freq(out, tmp_path)
    assert abs(freq - 440) < 6 and abs(adur - 8.0) < 0.3     # el tono se conserva al ralentizar


def test_export_at_original_speed_and_trim_and_scale(tone_video, tmp_path):
    out = export_video(tone_video, tmp_path / "t.mp4", speed=1.0, start=1.0, end=3.0, max_height=120,
                       render=lambda i, t: None)
    info = probe_info(out)
    assert abs(info.duration - 2.0) < 0.25 and info.height == 120 and info.width == 160
    assert abs(dominant_freq(out, tmp_path)[0] - 440) < 6
    assert target_size(probe_info(tone_video), None) == (320, 240) and target_size(probe_info(tone_video), 1080) == (320, 240)


def test_render_receives_original_time_at_any_speed(tone_video, tmp_path):
    seen = []
    export_video(tone_video, tmp_path / "s.mp4", speed=0.5, start=1.0, end=2.0,
                 render=lambda i, t: seen.append((i, round(t, 3))))
    assert seen[0] == (0, 1.0)
    assert abs(seen[30][1] - 1.5) < 0.02                      # 30 fotogramas de salida a 0,5× = 0,5 s del original
    assert abs(seen[-1][1] - 2.0) < 0.1


def test_cancel_leaves_no_file_and_bad_trim_is_rejected(tone_video, tmp_path):
    ev = threading.Event()
    def render(i, t):
        if i == 5:
            ev.set()
        return None
    with pytest.raises(Cancelled):
        export_video(tone_video, tmp_path / "c.mp4", speed=1.0, render=render, cancel=ev)
    assert not list(tmp_path.glob("c*.mp4"))                  # ni el definitivo ni el temporal
    with pytest.raises(ValueError):
        export_video(tone_video, tmp_path / "e.mp4", start=3.99, end=4.0)
    with pytest.raises(ValueError):
        export_video(tone_video, tmp_path / "e.mp4", speed=9.0)


# ---------------- interfaz ----------------
os_env = __import__("os").environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from strumming.domain.models import Analysis, Chord, DOWN, Grid, SONORO, Strum, UP  # noqa: E402
from strumming.adapters.gui.exporter import ExportDialog, render_overlay_frame  # noqa: E402
from strumming.adapters.gui.main import MainWindow  # noqa: E402
from strumming.adapters.gui.overlay import ChordInfo, OverlayConfig  # noqa: E402


def wait_idle(app, w, t=60):
    import time
    t0 = time.time()
    while time.time() - t0 < t and w._worker is not None:
        app.processEvents(); time.sleep(0.02)
    return w._worker is None


def window_with_overlays(tone_video, tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(QMessageBox, "exec", lambda self: 0)
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: 0)
    w = MainWindow()
    w.video = tone_video
    sts = [Strum(0.2 + 0.25 * i, SONORO, DOWN if i % 2 == 0 else UP) for i in range(14)]
    w.set_analysis(Analysis(str(tone_video), 4.0, 30.0, sts, grid=Grid(120.0, 4, 0.2, 2),
                            chords=[Chord(0.2, "Am"), Chord(2.0, "G")]))
    w._save = lambda *a, **k: None
    return app, w


def test_render_overlay_frame_draws_with_the_screen_code():
    QApplication.instance() or QApplication([])
    cfg = OverlayConfig()
    from strumming.domain.grid import BeatPosition
    pos = BeatPosition(bar=3, beat=1, sub=0, k=8, since=0.02, phase=0.1)
    raw = render_overlay_frame((640, 360), cfg, pos, 4, 2, ChordInfo(label="Am", since=0.05, changed=True))
    assert raw is not None and len(raw) == 640 * 360 * 4
    a = np.frombuffer(raw, np.uint8).reshape(360, 640, 4)
    assert a[..., 3].max() > 0 and (a[..., 3] == 0).mean() > 0.7           # mayormente transparente, con cajas dibujadas
    assert render_overlay_frame((640, 360), cfg, None, 4, 2, None) is None  # nada que dibujar
    off = OverlayConfig(enabled=False, chord_enabled=False)
    assert render_overlay_frame((640, 360), off, pos, 4, 2, ChordInfo(label="Am", since=0)) is None


def test_full_export_from_the_window(tone_video, tmp_path, monkeypatch):
    app, w = window_with_overlays(tone_video, tmp_path, monkeypatch)
    with_ov, without = tmp_path / "con.mp4", tmp_path / "sin.mp4"
    w.start_export(with_ov, 0.5, 0.0, None, None, True, True)
    assert w._worker is not None and w.tasks.active          # la exportación se ve en el overlay del vídeo
    assert wait_idle(app, w) and with_ov.exists()
    w.start_export(without, 0.5, 0.0, None, None, False, False)
    assert wait_idle(app, w) and without.exists()
    assert not w.tasks.active
    info = probe_info(with_ov)
    assert abs(info.duration - 8.0) < 0.25 and info.has_audio
    a, b = frames_of(with_ov), frames_of(without)
    assert len(a) == len(b)
    top = lambda f: f[0:120, :].astype(int)                                 # zona de la capa (arriba)
    changed = lambda x, y: int((np.abs(x - y).max(axis=2) > 40).sum())     # píxeles que difieren claramente
    assert changed(top(a[30]), top(b[30])) > 300 and changed(top(a[5]), top(b[5])) == 0   # antes del inicio, nada                                                     # hay metrónomo y acorde dibujados
    assert changed(a[30][180:, :].astype(int), b[30][180:, :].astype(int)) < 0.06 * 60 * 320   # y el resto del vídeo no cambió
    assert np.abs(top(b[10]) - top(b[20])).mean() < 8                       # sin capa, la imagen original no tiene HUD
    # el acorde cambia de Am a G a los 2,0 s del original = 4,0 s de salida: la capa de ese fotograma difiere de la de antes
    assert changed(top(a[30]), top(a[135])) > 50
    assert abs(dominant_freq(with_ov, tmp_path)[0] - 440) < 6


def test_export_only_metronome_or_only_chords_and_trim(tone_video, tmp_path, monkeypatch):
    app, w = window_with_overlays(tone_video, tmp_path, monkeypatch)
    paths = {}
    for name, m, c in (("metro", True, False), ("chords", False, True), ("none", False, False)):
        paths[name] = tmp_path / f"{name}.mp4"
        w.start_export(paths[name], 1.0, 1.0, 3.0, None, m, c)
        assert wait_idle(app, w)
    assert abs(probe_info(paths["metro"]).duration - 2.0) < 0.25               # recorte de 1 a 3 s a velocidad normal
    f = {k: frames_of(v)[15].astype(int) for k, v in paths.items()}
    box_left, box_right = (slice(0, 110), slice(0, 160)), (slice(0, 110), slice(160, 320))   # metrónomo arriba-izq., acordes arriba-dcha.
    diff = lambda k, sl: int((np.abs(f[k][sl] - f["none"][sl]).max(axis=2) > 40).sum())
    assert diff("metro", box_left) > 100 and diff("metro", box_right) < 20
    assert diff("chords", box_right) > 100 and diff("chords", box_left) < 20


def test_cancel_export_from_the_window_leaves_no_file(tone_video, tmp_path, monkeypatch):
    app, w = window_with_overlays(tone_video, tmp_path, monkeypatch)
    out = tmp_path / "c.mp4"
    w.start_export(out, 0.5, 0.0, None, None, True, True)
    w._cancel_export()
    assert wait_idle(app, w)
    assert not list(tmp_path.glob("c*.mp4")) and "cancelada" in w.status.text()


def test_export_dialog_options_and_opening_other_video_cancels(tone_video, tmp_path, monkeypatch):
    app, w = window_with_overlays(tone_video, tmp_path, monkeypatch)
    from PySide6.QtCore import QSettings
    dlg = ExportDialog(tone_video, 60, (1.0, 3.0), w.overlay_cfg, True, True, QSettings())
    assert not dlg.next_chord
    dlg.chk_chords.setChecked(False); assert not dlg.chk_next.isEnabled(); dlg.chk_chords.setChecked(True)
    dlg.chk_next.setChecked(True); assert dlg.next_chord
    dlg.chk_next.setChecked(False)
    assert dlg.speed == 0.6 and dlg.start == 0.0 and dlg.end is None and dlg.metro and dlg.chords
    dlg.r_loop.setChecked(True)
    assert (dlg.start, dlg.end) == (1.0, 3.0) and "0:03,3" in dlg.lbl_summary.text()    # 2 s a 60 % = 3,3 s
    dlg2 = ExportDialog(tone_video, 100, None, w.overlay_cfg, False, False, QSettings())
    assert not dlg2.r_loop.isEnabled() and not dlg2.chk_metro.isEnabled() and not dlg2.chk_chords.isEnabled()
    # abrir otro vídeo con una exportación en curso (y aceptar descartarla) la cancela
    out = tmp_path / "x.mp4"
    w.start_export(out, 0.5, 0.0, None, None, True, True)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    other = tmp_path / "otro.mp4"; other.write_bytes(open(tone_video, "rb").read())
    w.open_video(other)
    assert wait_idle(app, w) and not out.exists()


def test_export_can_include_next_chord_independently_of_screen_setting(tone_video, tmp_path, monkeypatch):
    app, w = window_with_overlays(tone_video, tmp_path, monkeypatch)
    w.analysis.chords = [Chord(0.2, "Am"), Chord(1.0, "G"), Chord(2.0, "C")]
    assert not w.overlay_cfg.chord_next
    a, b = tmp_path / "con.mp4", tmp_path / "sin.mp4"
    w.start_export(a, 1.0, 0.0, 1.5, None, False, True, True)          # el G (en 1,0 s) queda dentro de lo exportado
    assert wait_idle(app, w)
    w.start_export(b, 1.0, 0.0, 1.5, None, False, True, False)
    assert wait_idle(app, w)
    assert not w.overlay_cfg.chord_next                      # la exportación no toca el ajuste de pantalla
    fa, fb = frames_of(a)[15].astype(int), frames_of(b)[15].astype(int)
    assert int((np.abs(fa - fb).max(axis=2) > 40).sum()) > 100   # con «siguiente» hay más cosas dibujadas


# ---------------- selector de tramo ----------------
from strumming.domain.timecodes import bar_range_span, format_time, parse_time, span_label  # noqa: E402

SPANS = {0: (0.0, 2.0), 1: (2.0, 4.0), 2: (4.0, 6.0), 4: (8.0, 10.0)}    # el compás 4 (índice 3) no tiene rasgueos


def test_parse_and_format_time():
    assert parse_time("18,8") == 18.8 and parse_time("18.8") == 18.8 and parse_time(" 0:18,8 ") == 18.8
    assert parse_time("1:05") == 65.0 and parse_time("1:02:03") == 3723.0
    for bad in ("", "abc", "1:75", "-3", "1:2:3:4", "nan", "1::2"):
        assert parse_time(bad) is None, bad
    assert format_time(18.8) == "0:18,8" and format_time(65.0) == "1:05,0" and format_time(-1) == "0:00,0"
    assert parse_time(format_time(83.4)) == pytest.approx(83.4, abs=0.05)


def test_a_span_is_written_for_a_file_name_without_colons_or_commas():
    assert span_label(18.83, 65.3) == "0.18_8-1.05_3" and span_label(0, 2.5) == "0.00_0-0.02_5"


def test_bar_range_span_numbers_from_one_and_skips_bars_without_strums():
    assert bar_range_span(SPANS, 2, 3) == (2.0, 6.0)
    assert bar_range_span(SPANS, 3, 2) == (2.0, 6.0)                 # al revés también vale
    assert bar_range_span(SPANS, 1, 1) == (0.0, 2.0)
    assert bar_range_span(SPANS, 3, 5) == (4.0, 10.0)                # el 4 no tiene rasgueos: se salta
    assert bar_range_span(SPANS, 4, 4) is None
    assert bar_range_span({}, 1, 2) is None


def make_dialog(tone_video, loop=None, current=0.0, spans=SPANS):
    from PySide6.QtCore import QSettings
    QApplication.instance() or QApplication([])
    return ExportDialog(tone_video, 100, loop, OverlayConfig(), True, True, QSettings(), spans=spans, current=current)


def typed(le, text):
    """Escribe en un campo como lo haría una persona (setText desde código no emite textEdited)."""
    le.clear(); QTest.keyClicks(le, text)


def test_dialog_range_modes(tone_video):
    d = make_dialog(tone_video, loop=(2.5, 5.0))                    # el bucle cubre los compases 2 y 3
    assert (d.bar_from.value(), d.bar_to.value()) == (2, 3)
    assert d.r_all.isChecked() and (d.start, d.end) == (0.0, None) and d.label == ""
    d.r_bars.setChecked(True)
    assert (d.start, d.end) == (2.0, 4.0) and d.label == "compases 2-3" and d.btn_ok.isEnabled()
    d.bar_to.setValue(1)                                             # no deja el rango al revés
    assert d.bar_from.value() == d.bar_to.value() == 1 and (d.start, d.end) == (0.0, 2.0) and d.label == "compases 1"
    typed(d.t_from, "0:01,5"); typed(d.t_to, "3")                  # escribir en las marcas cambia solo a ese modo
    assert d.r_time.isChecked() and (d.start, d.end) == (1.5, 3.0) and "0:01,5" in d.lbl_summary.text()
    assert d.label == "0.01_5-0.03_0"                                # el nombre propuesto del archivo lleva el tramo
    typed(d.t_to, "1"); assert not d.btn_ok.isEnabled() and not d.valid     # fin anterior al inicio
    typed(d.t_to, "hola"); assert not d.btn_ok.isEnabled()
    typed(d.t_from, "99"); typed(d.t_to, "120"); assert not d.btn_ok.isEnabled()   # fuera del vídeo (dura 4 s)
    typed(d.t_from, "1"); typed(d.t_to, "120"); assert d.end == pytest.approx(probe_info(tone_video).duration)   # se recorta al final
    assert d.btn_ok.isEnabled()
    d.r_loop.setChecked(True); assert (d.start, d.end) == (2.5, 5.0)


def test_dialog_defaults_without_loop_and_without_grid(tone_video):
    d = make_dialog(tone_video, loop=None, current=4.5)             # sin bucle: el compás actual y desde la posición actual
    assert (d.bar_from.value(), d.bar_to.value()) == (3, 3)
    assert d.t_from.text() == "0:04,5"
    assert not d.r_loop.isEnabled()
    d2 = make_dialog(tone_video, spans={})
    assert not d2.r_bars.isEnabled() and not d2.bar_from.isEnabled()
    d2.r_bars.setChecked(True)
    assert d2.start == 0.0 and d2.end is None                       # sin cuadrícula no puede quedarse en un estado roto


def test_export_range_of_bars_gives_right_duration(tone_video, tmp_path, monkeypatch):
    app, w = window_with_overlays(tone_video, tmp_path, monkeypatch)
    d = make_dialog(tone_video)
    d.r_bars.setChecked(True); d.bar_from.setValue(2); d.bar_to.setValue(3)
    out = tmp_path / "b.mp4"
    w.start_export(out, 1.0, d.start, d.end, None, True, True)
    assert wait_idle(app, w)
    assert (d.start, d.end) == (2.0, 4.0)                                   # 2–6 s recortado a los 4 s que dura el vídeo
    assert abs(probe_info(out).duration - 2.0) < 0.3


def test_export_from_the_window_mixes_the_click_with_the_song_settings(tone_video, tmp_path, monkeypatch):
    """Extremo a extremo: ajustes del clic de la canción -> exportación a 0,5x -> picos de clic en el instante de la imagen."""
    from strumming.domain import click as ck
    app, w = window_with_overlays(tone_video, tmp_path, monkeypatch)
    s = ck.ClickSettings.default(w.analysis.grid.beats_per_bar, w.analysis.grid.subdivisions)
    for c in s.cells:
        c.sound = "madera" if c.sound != "silencio" else c.sound
    w._click_edited(s)
    with_c, without = tmp_path / "con_clic.mp4", tmp_path / "sin_clic.mp4"
    w.start_export(with_c, 0.5, 0.0, None, None, False, False, None, True)
    assert wait_idle(app, w) and with_c.exists()
    w.start_export(without, 0.5, 0.0, None, None, False, False, None, False)
    assert wait_idle(app, w) and without.exists()

    def hf(path, name):
        wav = tmp_path / name
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", "44100", str(wav)], check=True)
        y, sr = sf.read(wav)
        spec = np.abs(np.fft.rfft(y * 1.0))
        f = np.fft.rfftfreq(len(y), 1 / sr)
        return float(spec[(f > 1500) & (f < 3500)].sum())
    assert hf(with_c, "a.wav") > 20 * (hf(without, "b.wav") + 1.0)             # con clic hay energía de madera; sin él, solo el tono
    assert abs(probe_info(with_c).duration - 8.0) < 0.25


def test_export_from_the_window_draws_the_speed_label_when_the_box_is_checked(tone_video, tmp_path, monkeypatch):
    app, w = window_with_overlays(tone_video, tmp_path, monkeypatch)
    with_s, without = tmp_path / "con_vel.mp4", tmp_path / "sin_vel.mp4"
    w.start_export(with_s, 0.5, 0.0, None, None, False, False, None, False, True)
    assert wait_idle(app, w) and with_s.exists()
    w.start_export(without, 0.5, 0.0, None, None, False, False, None, False, False)
    assert wait_idle(app, w) and without.exists()
    a, b = frames_of(with_s)[40].astype(int), frames_of(without)[40].astype(int)
    corner = (slice(150, 240), slice(180, 320))                              # abajo a la derecha (vídeo de 320×240)
    changed = lambda x, y: int((np.abs(x - y).max(axis=2) > 40).sum())
    assert changed(a[corner], b[corner]) > 150                               # con la casilla, aparece «50 %»
    assert changed(a[0:120, :], b[0:120, :]) == 0                            # y no toca lo demás


def test_dialog_summary_is_one_line_and_follows_speed_and_range(tone_video):
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication, QLabel
    QApplication.instance() or QApplication([])
    d = ExportDialog(tone_video, 100, (1.0, 3.0), OverlayConfig(), True, True, QSettings())
    d.r_loop.setChecked(True)
    assert "0:02,0" in d.lbl_summary.text() and "0:01,0 – 0:03,0" in d.lbl_summary.text()
    d.spin_speed.setValue(50)
    assert "0:04,0" in d.lbl_summary.text()                              # 2 s a la mitad de velocidad = 4 s
    d.r_time.setChecked(True); d.t_to.setText("0:00,5"); d.t_to.textEdited.emit("0:00,5")
    assert "Revisa" in d.lbl_summary.text() and not d.btn_ok.isEnabled()
    assert not any("Rubber Band" in l.text() for l in d.findChildren(QLabel))   # sin el párrafo de relleno


def test_export_several_pieces_and_a_ramp_from_the_window(tone_video, tmp_path, monkeypatch):
    from strumming.domain.practice import StairPlan
    app, w = window_with_overlays(tone_video, tmp_path, monkeypatch)
    out = tmp_path / "varias.mp4"
    w.exporter.start_pieces(out, [(0.0, 1.0, "A"), (2.0, 3.0, "B")], None, 1.0, None, True, True)
    assert wait_idle(app, w) and out.exists()
    assert abs(probe_info(out).duration - 2.0) < 0.25 and probe_info(out).has_audio          # 1 s + 1 s seguidos
    ramp = tmp_path / "subida.mp4"
    w.exporter.start_pieces(ramp, [(0.0, 1.0, "A"), (2.0, 3.0, "B")], StairPlan(50, 100, 50, 1), 1.0, None, True, True)
    assert wait_idle(app, w) and ramp.exists()
    assert abs(probe_info(ramp).duration - 2 * (2.0 + 1.0)) < 0.35                          # cada tramo a 50 % y a 100 %
