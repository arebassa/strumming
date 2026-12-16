import json
import pytest
from support import analyze
from strumming.domain.merge import merge_keep_manual
from strumming.domain.grid import estimate_grid
from strumming.adapters import json_store as store


def test_analyze_classifies_sonoro_fantasma_and_direction(strum_video):
    video, truth = strum_video
    a = analyze(video)
    ok = bad_kind = bad_dir = 0
    for tt, d, k in truth:
        near = min(a.strums, key=lambda s: abs(s.time - tt))
        if abs(near.time - tt) > 0.12:
            continue
        ok += 1
        bad_kind += near.kind != k
        bad_dir += near.direction != d
    assert ok >= 0.85 * len(truth), (ok, len(truth))
    assert bad_kind <= 0.15 * ok, (bad_kind, ok)
    assert bad_dir <= 0.15 * ok, (bad_dir, ok)
    assert any(s.kind == "fantasma" for s in a.strums)


def test_grid_from_analysis(strum_video):
    video, _ = strum_video
    a = analyze(video)
    g = estimate_grid(a.strums)
    assert g is not None and abs(g.bpm - 120) < 5  # strokes cada 0,25 s -> 8avos a 120


def test_no_audio_raises(tmp_path):
    import subprocess
    v = tmp_path / "mute.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=160x120:rate=30:duration=1",
                    "-pix_fmt", "yuv420p", str(v)], check=True)
    with pytest.raises(ValueError, match="audio"):
        analyze(v)


def test_store_roundtrip_and_merge(strum_video, tmp_path):
    import shutil
    video, _ = strum_video
    v = tmp_path / "clip.mp4"
    shutil.copy(video, v)
    a = analyze(v)
    g = estimate_grid(a.strums)
    a.grid = g
    a.strums[0].manual = True
    path = store.save(a)
    assert path.name == "clip.strum.json"
    b = store.load(v)
    assert b.to_dict() == a.to_dict()
    json.loads(path.read_text())  # legible
    again = analyze(v)
    merged = merge_keep_manual(again, b)
    assert any(s.manual for s in merged.strums) and merged.grid == g


def test_region_without_hand_gives_audio_only_and_warning(strum_video):
    """Una región sin mano no debe producir «rasgueos» de ruido."""
    video, truth = strum_video
    a = analyze(video, roi=(0, 0, 150, 100))   # esquina estática, la mano pasa por x=250..390
    assert a.warning and "mano" in a.warning
    assert all(s.kind == "sonoro" and s.direction is None for s in a.strums)
    good = analyze(video)
    assert good.warning is None
    assert len(a.strums) < len(good.strums)    # sin los fantasmas inventados


def test_warning_survives_roundtrip_and_save_makes_no_bak_file(strum_video, tmp_path):
    import shutil
    v = tmp_path / "c.mp4"
    shutil.copy(strum_video[0], v)
    a = analyze(v, roi=(0, 0, 150, 100))
    store.save(a)
    assert store.load(v).warning == a.warning
    good = analyze(v)
    store.save(good)                            # sobrescribe: la versión anterior va a «Versiones anteriores», no a un .bak
    assert not store.sidecar_path(v).with_name(store.sidecar_path(v).name + ".bak").exists()
    assert json.loads(store.list_backups(v)[0].read_text())["warning"] == a.warning


def test_small_box_on_hand_is_a_seed_not_a_limit(strum_video):
    """Un cuadro pequeño sobre la mano (que sale de él en cada rasgueo) debe seguir
    la mano por todo su recorrido, como la región automática."""
    from strumming.adapters.opencv_hand import seed_roi
    video, _ = strum_video
    seed = (265, 140, 110, 80)                      # trozo de la mano; ella sube y baja ±90 px
    full = seed_roi(video, seed)
    assert full[3] > 2 * seed[3]                    # se extendió a todo el recorrido vertical
    a, auto = analyze(video, roi=seed), analyze(video)
    assert a.warning is None
    assert abs(len(a.strums) - len(auto.strums)) <= 0.1 * len(auto.strums)
    assert sum(s.direction is not None for s in a.strums) >= 0.9 * len(a.strums)
