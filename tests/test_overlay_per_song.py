"""Lo propio de cada canción en la ventana (PRD 0021, fase 5): se guarda con ella, se deshace y no se pega a la configuración global."""
import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from strumming import bootstrap  # noqa: E402
from strumming.adapters.gui.overlay import OverlayConfig  # noqa: E402
from strumming.domain.models import Chord  # noqa: E402

from test_modes_chords import make_window  # noqa: E402


def test_moving_the_group_is_saved_with_the_song_and_can_be_undone(tmp_path):
    w = make_window(tmp_path, chords=[Chord(2.0, "Am"), Chord(4.0, "G")])
    w.set_analysis(w.analysis)                                   # como al abrirla: la superposición queda ligada a la canción
    w.overlay_cfg.chord_x, w.overlay_cfg.chord_y = 0.25, 0.75
    w._overlay_changed()
    assert w.analysis.overlay == {"chord": {"x": 0.25, "y": 0.75}}
    saved = json.loads(bootstrap.services().repository.location(w.video).read_text())
    assert saved["overlay"] == w.analysis.overlay
    assert OverlayConfig.load(QSettings()).chord_x == -1.0       # la global no cambia
    w.undo()
    assert w.analysis.overlay == {} and w.overlay_cfg.chord_x == -1.0
    w.redo()
    assert w.overlay_cfg.chord_x == 0.25


def test_the_quick_button_turns_the_next_chord_and_its_beats_on_together(tmp_path):
    w = make_window(tmp_path, chords=[Chord(2.0, "Am")])
    w._set_overlay_flag("chord_next", True)
    assert w.overlay_cfg.chord_next and w.overlay_cfg.chord_beats


def test_the_song_lines_fit_inside_the_settings_page(tmp_path):
    w = make_window(tmp_path, chords=[Chord(2.0, "Am")])
    w.analysis.overlay = {"chord": {"x": 0.3, "size": 150}, "chord_row": {}}
    w.set_analysis(w.analysis)
    w.open_settings_window("chords")
    QApplication.processEvents()
    d = w._overlay_dlg
    d.refresh_song_state()
    QApplication.processEvents()
    page = w._settings_win.stack.currentWidget().widget()
    for label in (*d.own.values(), d.btn_default):
        content = label.parentWidget()
        assert label.geometry().right() <= content.width(), label.text()
        assert label.wordWrap() or label.width() >= label.sizeHint().width(), label.text()      # ni se sale ni se recorta
    assert page is not None
    w._settings_win.close()
