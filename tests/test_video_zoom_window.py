"""El zoom del vídeo en la ventana: se conserva al cambiar la velocidad, se quita al abrir otro vídeo y no se guarda."""
import json
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from strumming.domain.video_zoom import WHOLE, Zoom

from test_menus_layout import make_window

ZONE = Zoom(0.25, 0.5, 0.25)


def test_the_zoom_stays_while_the_speed_changes_and_goes_when_another_video_opens(tmp_path):
    w = make_window(tmp_path)
    assert w.vv.zoom == WHOLE
    w.vv.set_zoom(ZONE)
    w._load_speed(w.video, 0.5)                                   # el mismo vídeo a otra velocidad (otro archivo ralentizado)
    w._load_speed(w.video, 1.0)
    w.set_media(w.video, 1500)
    assert w.vv.zoom == ZONE
    other = tmp_path / "otro.mp4"; other.write_bytes(b"x")
    w.open_video(other)
    assert w.vv.zoom == WHOLE
    w.close()


def test_opening_the_same_video_again_also_starts_without_zoom(tmp_path):
    w = make_window(tmp_path)
    w.vv.set_zoom(ZONE)
    w.open_video(w.video)                                         # «Nuevo» sobre el mismo vídeo: empieza de cero
    assert w.vv.zoom == WHOLE
    w.close()


def test_the_zoom_is_not_saved_in_the_analysis_nor_in_the_history(tmp_path):
    w = make_window(tmp_path)
    saved = lambda: json.dumps(w.analysis.to_dict(), default=str, sort_keys=True)
    before = (len(w.history.undo_stack), len(w.history.redo_stack), saved())
    w.vv.set_zoom(ZONE)
    w.vv.set_zoom(ZONE.zoom_in())
    w.vv.reset_zoom()
    assert (len(w.history.undo_stack), len(w.history.redo_stack), saved()) == before
    assert '"zoom"' not in before[2].lower()                       # ni como campo del archivo del análisis
    w.close()
