"""Clic (metrónomo sonoro): ajustes por hueco, disparos, almacén y mezcla en el vídeo exportado."""
import subprocess

import numpy as np
import soundfile as sf

from strumming.domain import click as ck
from strumming.adapters import json_store as store
from strumming.domain.merge import merge_keep_manual
from support import export_video
from strumming.domain.models import Analysis, Grid


# ---------- ajustes ----------
def test_default_clicks_on_beats_and_silences_subdivisions():
    s = ck.ClickSettings.default(4, 2)
    assert s.per_bar == 8 and len(s.cells) == 8
    assert [c.sound for c in s.cells] == ["clic", "silencio"] * 4
    assert s.at(0, 0).volume == 80 and s.at(0, 1).volume == 45
    assert s.cell(9) == s.cell(1)                                   # se repite en cada compás


def test_fitting_keeps_what_still_exists_by_musical_place():
    s = ck.ClickSettings.default(4, 2)
    s.at(1, 0).sound, s.at(1, 0).volume = "cencerro", 100          # acento en el pulso 2
    s.at(2, 1).sound, s.at(2, 1).volume = "madera", 30              # la «y» del 3
    f = s.fitted(4, 4)                                              # corcheas -> semicorcheas
    assert f.per_bar == 16 and f.at(1, 0).sound == "cencerro"
    assert f.at(2, 2).sound == "madera" and f.at(2, 2).volume == 30  # la «y» sigue siendo la «y»
    assert f.at(2, 1).sound == "silencio" and f.at(2, 1).volume == 45  # lo nuevo: valores por defecto
    assert f.fitted(4, 2) == s                                      # y de vuelta no se pierde nada
    g = s.fitted(3, 2)                                              # menos pulsos: se pierde el 4.º, el resto se conserva
    assert g.beats == 3 and g.at(1, 0).sound == "cencerro" and g.at(2, 1).sound == "madera"
    h = s.fitted(6, 2)                                              # más pulsos: los nuevos, por defecto
    assert h.at(1, 0).sound == "cencerro" and h.at(5, 0).sound == "clic" and h.at(5, 1).sound == "silencio"


def test_serialization_and_damaged_data():
    s = ck.ClickSettings.default(3, 2); s.at(0, 0).sound = "pitido"
    assert ck.ClickSettings.from_dict(s.to_dict()) == s
    d = s.to_dict(); d["cells"][1]["sound"] = "trompeta"; d["cells"][2]["volume"] = 900
    r = ck.ClickSettings.from_dict(d)
    assert r.cells[1].sound == "clic" and r.cells[2].volume == 100        # sonido desconocido y volumen fuera de rango
    d = s.to_dict(); d["cells"] = d["cells"][:2]
    assert len(ck.ClickSettings.from_dict(d).cells) == 6                  # fichero recortado: se completa
    assert ck.ClickSettings.from_dict({"beats": 4}) is None and ck.ClickSettings.from_dict("x") is None


def test_effective_uses_song_then_global_then_factory_and_fits_the_grid():
    song, glob = ck.ClickSettings.default(4, 2), ck.ClickSettings.default(4, 2)
    song.at(0, 0).sound, glob.at(0, 0).sound = "madera", "pitido"
    assert ck.effective(song, glob, 4, 2).at(0, 0).sound == "madera"
    assert ck.effective(None, glob, 4, 2).at(0, 0).sound == "pitido"
    assert ck.effective(None, None, 4, 2).at(0, 0).sound == "clic"
    assert ck.effective(None, glob, 3, 4).per_bar == 12                    # adaptado a la cuadrícula de la canción


# ---------- disparos ----------
def grid_times(step=0.25, n=40, first=0.0):
    return -4, np.array([first + (k) * step for k in range(-4, n)])


def test_events_follow_cells_and_skip_silence_and_before_the_start():
    kmin, kt = grid_times()
    s = ck.ClickSettings.default(4, 2)
    s.at(0, 0).sound = "cencerro"                                           # acento en el 1
    ev = ck.click_events(kt, kmin, s, anchored=True, song_start=0.0, t0=0.0, t1=2.0)
    assert [round(t, 2) for t, *_ in ev] == [0.0, 0.5, 1.0, 1.5]            # solo pulsos (subdivisiones en silencio)
    assert [e[1] for e in ev] == ["cencerro", "clic", "clic", "clic"]
    s.at(0, 1).sound = "madera"
    ev = ck.click_events(kt, kmin, s, anchored=True, song_start=0.0, t0=0.0, t1=1.0)
    assert [round(t, 2) for t, *_ in ev] == [0.0, 0.25, 0.5]                # 0,75 es la subdivisión del pulso 2 (silencio)
    ev = ck.click_events(kt, kmin, s, anchored=True, song_start=1.0, t0=0.0, t1=3.0)
    assert min(t for t, *_ in ev) >= 1.0                                    # nada antes del inicio de la canción
    ev = ck.click_events(kt, kmin, s, anchored=True, song_start=-10, t0=-5, t1=0.4)
    assert min(t for t, *_ in ev) >= 0.0                                    # con la cuadrícula anclada, nada antes del primer pulso


def test_zero_volume_does_not_fire():
    kmin, kt = grid_times()
    s = ck.ClickSettings.default(4, 2)
    for i in range(0, 8, 2):
        s.cells[i].volume = 0
    assert ck.click_events(kt, kmin, s, t0=0.0, t1=3.0) == []


def test_click_track_follows_the_image_at_any_speed():
    ev = [(1.0, "clic", 100), (2.0, "clic", 50)]
    for speed in (1.0, 0.5):
        y = ck.click_track(ev, speed=speed, t0=0.5, span=3.0)
        assert abs(len(y) / ck.SR - 3.0 / speed) < 0.01
        for t, _n, vol in ev:
            i = int(round((t - 0.5) / speed * ck.SR))
            assert np.abs(y[i:i + 600]).max() > 0.9 * 0.9 * vol / 100 - 0.05
        mid = int((1.5 - 0.5) / speed * ck.SR)
        assert np.abs(y[mid - 300:mid + 300]).max() < 1e-6                  # entre disparos, silencio


def test_sounds_are_distinct_and_silence_is_empty():
    x = {n: ck.synth(n) for n in ck.SOUNDS}
    assert len(x["silencio"]) == 0
    assert all(len(x[n]) > 0 and abs(np.abs(x[n]).max() - 0.9) < 1e-3 for n in ck.SOUNDS if n != "silencio")
    names = [n for n in ck.SOUNDS if n != "silencio"]
    assert len({len(x[n]) for n in names}) == len(names)                    # cuatro duraciones distintas = cuatro timbres


# ---------- almacén ----------
def test_settings_are_saved_with_the_song_and_old_files_still_open(tmp_path):
    v = tmp_path / "v.mp4"; v.write_bytes(b"x")
    a = Analysis(str(v), 10.0, 30.0, [], grid=Grid(120.0, 4, 0.0, 2))
    assert store.load(v) is None
    store.save(a, v)
    assert store.load(v).click is None                                      # sin ajustes: usa la preferencia global
    a.click = ck.ClickSettings.default(4, 2); a.click.at(2, 0).sound = "cencerro"
    store.save(a, v)
    assert store.load(v).click == a.click
    import json
    d = json.loads(store.sidecar_path(v).read_text()); d.pop("click"); store.sidecar_path(v).write_text(json.dumps(d))
    assert store.load(v).click is None                                      # fichero antiguo sin el bloque


def test_reanalysis_keeps_the_click(tmp_path):
    a = Analysis("v", 10.0, 30.0, []); a.click = ck.ClickSettings.default(4, 2); a.click.at(0, 0).sound = "madera"
    new = Analysis("v", 10.0, 30.0, [])
    assert merge_keep_manual(new, a).click.at(0, 0).sound == "madera"


# ---------- exportación ----------
def audio_of(path, tmp_path, name="x.wav"):
    wav = tmp_path / name
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", "44100", str(wav)], check=True)
    y, sr = sf.read(wav)
    return y, sr


def hf_energy(y, sr, t, win=0.04):
    """Energía por encima de 3 kHz (el tono de la prueba es de 440 Hz) alrededor de t: aparece con el clic de 1,5 kHz / madera."""
    i = int(t * sr)
    seg = y[max(0, i - int(0.01 * sr)): i + int(win * sr)]
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    f = np.fft.rfftfreq(len(seg), 1 / sr)
    return float(spec[(f > 900) & (f < 3500)].sum())


def test_export_mixes_the_click_following_the_image(tone_video, tmp_path):
    ev = [(1.0, "clic", 100), (2.0, "clic", 100)]
    for speed in (1.0, 0.5):
        out = export_video(tone_video, tmp_path / f"c{speed}.mp4", speed=speed, click=ev)
        y, sr = audio_of(out, tmp_path, f"c{speed}.wav")
        for t in (1.0, 2.0):
            assert hf_energy(y, sr, t / speed) > 20 * hf_energy(y, sr, t / speed + 0.5 / speed * 0.6)   # el clic cae en el instante de la imagen
    plain = export_video(tone_video, tmp_path / "p.mp4", speed=1.0)
    yp, srp = audio_of(plain, tmp_path, "p.wav")
    assert hf_energy(yp, srp, 1.0) < 1.0                                      # sin clic, el audio es solo el tono


def test_export_click_with_a_trimmed_range_and_volume(tone_video, tmp_path):
    ev = [(1.5, "clic", 100), (2.5, "clic", 25)]
    out = export_video(tone_video, tmp_path / "r.mp4", speed=1.0, start=1.0, end=3.0, click=ev)
    y, sr = audio_of(out, tmp_path, "r.wav")
    a, b = hf_energy(y, sr, 0.5), hf_energy(y, sr, 1.5)                      # el tramo empieza en 1,0 s
    assert a > 2.5 * b > 0                                                    # el segundo suena a un cuarto del volumen


def test_export_click_without_original_audio(tone_video, tmp_path):
    silent = tmp_path / "mudo.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(tone_video), "-an", "-c:v", "copy", str(silent)], check=True)
    from support import probe_info
    assert not probe_info(silent).has_audio
    out = export_video(silent, tmp_path / "s.mp4", speed=1.0, click=[(1.0, "madera", 100)])
    assert probe_info(out).has_audio
    y, sr = audio_of(out, tmp_path, "s.wav")
    assert hf_energy(y, sr, 1.0) > 20 * hf_energy(y, sr, 2.5)
