"""Los botones de los bucles de la Práctica: «Marcar bucle» y la papelera, la tecla B y su sitio en la fila del zoom (PRD 0017)."""
from PySide6.QtWidgets import QApplication

from strumming.adapters.gui import icons, shortcuts
from strumming.adapters.gui.main import MainWindow
from strumming.domain.models import Section
from tests.test_sections_ui import bars, secs, win  # noqa: F401  (`win` es un fixture)

MARK = "Marcar el inicio o el final del bucle"


def test_the_buttons_live_in_the_zoom_row_and_only_show_in_practice(win):
    w = win
    p = w.bucle_panel
    assert w.zoom_row.isAncestorOf(p) and not p.isVisibleTo(w)
    w.set_workmode("practica")
    assert p.isVisibleTo(w) and not w.recorte_panel.isVisibleTo(w)              # una herramienta por modo
    w.set_workmode("ver")
    assert not p.isVisibleTo(w)
    w.set_workmode("practica"); w._set_timeline(False)
    assert not p.isVisibleTo(w)                                                 # con la línea de tiempo oculta, tampoco
    w._set_timeline(True)
    assert p.isVisibleTo(w)


def test_the_mark_button_follows_the_two_clicks_and_the_trash_follows_what_is_chosen(win):
    w = win
    w.set_workmode("practica")
    p = w.bucle_panel
    e, n = bars(w)
    w.orig_pos = lambda: e[3] + 0.2
    assert p.btn_mark.isEnabled() and "inicio" in p.btn_mark.toolTip() and not p.btn_delete.isEnabled()
    start_icon = p.btn_mark.icon().pixmap(20, 20).toImage()
    p.btn_mark.click()                                                          # primer clic: el inicio
    assert w.timeline.pending == e[3] and "final" in p.btn_mark.toolTip() and p.btn_mark.accessibleName() == "Marcar el final del bucle"
    assert p.btn_mark.icon().pixmap(20, 20).toImage() != start_icon             # el icono pasa a ser el del final
    assert p.btn_delete.isEnabled() and "Descartar" in p.btn_delete.toolTip()   # la papelera puede descartar lo marcado a medias
    w.orig_pos = lambda: e[5] - 0.1
    p.btn_mark.click()                                                          # segundo clic: el final
    assert secs(w) == [("Bucle 1", 3, 4)] and "inicio" in p.btn_mark.toolTip()
    assert p.btn_mark.icon().pixmap(20, 20).toImage() == start_icon             # y vuelve al del inicio
    assert p.btn_delete.isEnabled() and "«Bucle 1»" in p.btn_delete.toolTip()   # y la nueva queda elegida
    p.btn_delete.click()
    assert secs(w) == [] and not p.btn_delete.isEnabled() and w.timeline.loop is None


def test_the_trash_discards_a_half_marked_loop_without_deleting_anything(win):
    w = win
    w.set_workmode("practica")
    e, n = bars(w)
    w.analysis.sections = [Section("Verso", 1, 2)]
    w.sections.refresh()
    w.orig_pos = lambda: e[4]
    w.bucle_panel.btn_mark.click()
    w.bucle_panel.btn_delete.click()
    assert w.timeline.pending is None and secs(w) == [("Verso", 1, 2)] and "inicio" in w.bucle_panel.btn_mark.toolTip()
    assert not w.bucle_panel.btn_delete.isEnabled()                             # no hay nada elegido: la papelera se apaga


def test_choosing_a_block_in_the_strip_turns_the_trash_on(win):
    w = win
    w.set_workmode("practica")
    w.analysis.sections = [Section("Verso", 1, 2), Section("Coro", 4, 5)]
    w.sections.refresh()
    assert not w.bucle_panel.btn_delete.isEnabled()
    w.timeline.sectionClicked.emit(1)
    assert w.bucle_panel.btn_delete.isEnabled() and "«Coro»" in w.bucle_panel.btn_delete.toolTip()
    w.timeline.sectionClicked.emit(-1)                                          # un hueco quita la elección
    assert not w.bucle_panel.btn_delete.isEnabled()
    w.timeline.sectionClicked.emit(0)
    w.bucle_panel.btn_delete.click()
    assert secs(w) == [("Coro", 4, 5)]


def test_without_a_video_the_buttons_are_off_and_without_a_grid_the_mark_button_says_it_marks_where_the_cursor_is(win):
    QApplication.instance() or QApplication([])
    fresh = MainWindow()                                                        # sin vídeo
    assert not fresh.bucle_panel.btn_mark.isEnabled() and not fresh.bucle_panel.btn_delete.isEnabled()
    assert "Abre un vídeo" in fresh.bucle_panel.btn_mark.toolTip()
    fresh.close()
    w = win
    w.set_workmode("practica")
    assert w.bucle_panel.btn_mark.isEnabled() and "compás más cercano" in w.bucle_panel.btn_mark.toolTip()
    w.analysis.grid = None
    w.timeline.grid = None
    w.timeline.refresh(); w._update_pattern()
    tip = w.bucle_panel.btn_mark.toolTip()
    assert w.bucle_panel.btn_mark.isEnabled() and "compás" not in tip and "donde está la línea de reproducción" in tip     # sin cuadrícula se puede marcar: en segundos


def test_the_b_key_and_the_menu_entry_work_only_in_practice(win):
    w = win
    e, n = bars(w)
    act = w._acts[MARK]
    assert act.shortcut().toString() == "B" and not act.isEnabled()             # fuera de la Práctica, apagada
    w.set_workmode("practica")
    assert act.isEnabled()
    w.orig_pos = lambda: e[3]
    act.trigger()
    assert w.timeline.pending == e[3]
    w.set_workmode("ver")
    assert not act.isEnabled() and w.timeline.pending is None                   # al salir de la Práctica el inicio marcado se descarta
    rows = {name: keys for _menu, entries in shortcuts.collect(w.menuBar()) for name, keys in entries}
    assert rows[MARK] == ["B"]                                                  # y la ayuda de atajos la enseña


def test_the_new_icons_draw_in_every_state():
    QApplication.instance() or QApplication([])
    for kind in ("loop_in", "loop_out"):
        assert kind in icons.KINDS
        ic = icons.icon(kind, "#f0a020")
        assert not ic.isNull() and not ic.pixmap(20, 20).isNull()
