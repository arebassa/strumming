"""Abrir un vídeo sin análisis (el de un proyecto nuevo, por ejemplo) no deja nada de la canción anterior en pantalla:
ni la letra con sus acordes, ni las secciones, ni el historial de deshacer."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from strumming.domain.models import DOWN, SONORO, Analysis, Grid, Strum
from test_lyrics_export_ui import make


def song_with_everything(tmp_path):
    """Una canción abierta como lo haría `open_video`: con acordes y secciones, la letra con los acordes de «Verso» pegados
    y una edición en el historial."""
    w = make(tmp_path)
    p = w.letra_panel
    p.set_text(""); p.cmb_lyrics_section.setCurrentIndex(1); p.btn_paste_chords.click()
    assert "[" in p.text() and w.analysis.lyrics == p.text()
    w._reset_history()
    w._flip_directions()
    return w


def open_the_next_video(w, tmp_path):
    """El vídeo del proyecto nuevo: aún no tiene análisis guardado."""
    other = tmp_path / "Otra.mp4"; other.write_bytes(b"x")
    w.open_video(other)
    assert w.video == other and w.analysis is None
    return other


def test_the_letra_of_a_video_without_analysis_is_empty_not_the_one_of_the_previous_song(tmp_path):
    w = song_with_everything(tmp_path)
    open_the_next_video(w, tmp_path)
    p = w.letra_panel
    assert p.text() == ""                                              # antes se quedaba la letra con los acordes de la canción anterior
    assert p.cmb_lyrics_section.count() == 0 and not p.btn_paste_chords.isEnabled()
    assert "Analiza" in p.status.text() and "Abre un vídeo" not in p.status.text()      # hay un vídeo abierto: lo que falta es el análisis
    w.close()


def test_the_sections_of_the_previous_song_disappear_from_the_list_and_the_timeline(tmp_path):
    w = song_with_everything(tmp_path)
    assert w.timeline.sections and w.sections_panel.sections_table.topLevelItemCount() == 2
    open_the_next_video(w, tmp_path)
    assert not w.timeline.sections and w.sections_panel.sections_table.topLevelItemCount() == 0
    w.close()


def test_the_history_of_the_previous_song_is_not_kept(tmp_path):
    w = song_with_everything(tmp_path)
    assert w._undo and w.btn_undo_icon.isEnabled()
    open_the_next_video(w, tmp_path)
    assert not w._undo and not w._redo and not w.btn_undo_icon.isEnabled()
    w.close()


def test_analysing_the_new_project_and_undoing_does_not_bring_back_the_previous_song(tmp_path):
    w = song_with_everything(tmp_path)
    other = open_the_next_video(w, tmp_path)
    new = Analysis(str(other), 16.0, 30.0, [Strum(2.0 + i * 0.5, SONORO, DOWN) for i in range(5)], grid=Grid(90.0, 4, 2.0, 2))
    w._analysis_done(new, False)
    assert w.letra_panel.text().startswith("{title: Otra}")             # la letra del proyecto nuevo es la suya
    w.undo()                                                           # lo único hecho es el primer análisis: no hay nada que deshacer
    a = w.analysis
    assert len(a.strums) == 5 and a.chords == [] and a.sections == [] and a.grid.bpm == 90.0      # antes volvían los de la canción anterior
    w.close()
