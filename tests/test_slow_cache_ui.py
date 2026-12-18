"""La ventana «Caché de ralentización…» (PRD 0016): ver y borrar los vídeos ralentizados de la caché, sin pantalla y con una caché de prueba."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from types import SimpleNamespace

import pytest
from PySide6.QtCore import QItemSelectionModel, QPoint, Qt
from PySide6.QtWidgets import QApplication, QMessageBox

import strumming.application.slow_video as slow_module
from strumming import bootstrap
from strumming.adapters.gui import diagnostics, finder
from strumming.adapters.gui import slow_cache as gui
from strumming.adapters.gui.main import MainWindow
from strumming.adapters.render_origins import JsonRenderOrigins
from strumming.application.slow_video import SlowVideo
from strumming.domain import quality as Q


@pytest.fixture
def cache(tmp_path, monkeypatch):
    """La caché de renderizados de la prueba, no la del usuario."""
    c = tmp_path / "cache"; c.mkdir()
    monkeypatch.setattr(slow_module, "DEFAULT_CACHE", c)
    return c


@pytest.fixture(autouse=True)
def app():
    return QApplication.instance() or QApplication([])


def video_in(folder, name="Toma.mp4", size=100):
    folder.mkdir(parents=True, exist_ok=True)
    v = folder / name; v.write_bytes(b"x" * size)
    return v


def put(video, cache, speed, size=10, quality=None):
    """Deja en la caché un vídeo ralentizado falso que PESA `size` bytes (un archivo hueco: no ocupa disco de verdad)."""
    f = bootstrap.services().slow_video.cache_file(video, speed, cache, quality) if quality else bootstrap.services().slow_video.cache_file(video, speed, cache)
    with open(f, "wb") as fh:
        fh.truncate(size)
    return f


def dialog(cache, root=None, loaded=None, playing=None):
    return gui.SlowCacheDialog(None, bootstrap.services().slow_cache, cache, root, loaded, playing)


def note(video, render, quality=Q.DEFAULT):
    """Anota, como haría Ralentizar al terminar, de qué vídeo salió ese vídeo ralentizado."""
    JsonRenderOrigins().remember(render.parent, render.name, SlowVideo.origin_of(video, quality))


def column(d, c):
    return [d.table.item(r, c).text() for r in range(d.table.rowCount())]


def choose(d, *rows):
    """Elige esas filas enteras (como ⌘+clic sobre cada una)."""
    sm = d.table.selectionModel()
    sm.clearSelection()
    for r in rows:
        sm.select(d.table.model().index(r, 0), QItemSelectionModel.Select | QItemSelectionModel.Rows)


def answer(monkeypatch, reply):
    """Simula la confirmación: anota el texto que se pregunta y contesta `reply`."""
    asked = []
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: (asked.append(a[2]), reply)[1])
    return asked


@pytest.fixture
def three(tmp_path, cache):
    """Tres vídeos ralentizados de dos vídeos."""
    a, b = video_in(tmp_path / "a", "Bossa.mp4"), video_in(tmp_path / "b", "Alegría.mp4")
    return {"b50": put(a, cache, 0.5, 30_000_000), "b80": put(a, cache, 0.8, 20_000_000), "a60": put(b, cache, 0.6, 40_000_000)}


# ---------------------------------------------------------------- la entrada de menú
def test_the_entry_is_in_the_file_menu_just_before_clearing_the_cache_and_is_active_without_a_video(cache):
    w = MainWindow()
    archivo = next(a.menu() for a in w.menuBar().actions() if a.menu() is not None and a.menu().title() == "Archivo")
    texts = [a.text() for a in archivo.actions() if not a.isSeparator()]
    assert texts.index("Caché de ralentización…") + 1 == texts.index("Vaciar la caché de ralentización")
    act = w._acts["Caché de ralentización…"]
    assert w.video is None and act.isEnabled() and act.shortcut().isEmpty()


def test_choosing_the_entry_opens_the_window(cache, monkeypatch):
    w = MainWindow()
    opened = []
    monkeypatch.setattr(gui.SlowCacheDialog, "exec", lambda self: opened.append(self) or 0)
    w._acts["Caché de ralentización…"].trigger()
    assert len(opened) == 1 and opened[0].windowTitle() == "Caché de ralentización"


def test_clearing_the_cache_from_the_menu_works_as_before(three, cache):
    w = MainWindow()
    w._acts["Vaciar la caché de ralentización"].trigger()
    assert list(cache.glob("*.mp4")) == [] and "3 archivos" in w.status.text()


# ---------------------------------------------------------------- qué enseña
def test_it_lists_each_slowed_video_with_its_speed_and_size_and_the_total_below(three, cache):
    d = dialog(cache)
    assert column(d, 1) == ["Alegría", "Bossa", "Bossa"]
    assert column(d, 2) == ["60 %", "80 %", "50 %"]
    assert column(d, 4) == ["40,0 MB", "20,0 MB", "30,0 MB"]
    assert d.total.text() == "3 vídeos ralentizados · 90,0 MB"


def test_the_date_is_when_the_file_was_made(tmp_path, cache):
    f = put(video_in(tmp_path / "a"), cache, 0.5)
    os.utime(f, (1_700_000_000, 1_700_000_000))
    from datetime import datetime
    assert column(dialog(cache), 5) == [datetime.fromtimestamp(1_700_000_000).strftime("%d/%m/%Y %H:%M")]


def test_it_opens_with_the_first_row_chosen_so_delete_is_available_from_the_start(three, cache):
    d = dialog(cache)
    assert [r.video for r in d.selected()] == ["Alegría"]
    assert d.btn_delete.isEnabled() and d.btn_all.isEnabled() and d.btn_finder.isEnabled()


def test_an_empty_cache_says_so_and_there_is_nothing_to_delete(cache):
    d = dialog(cache)
    assert d.table.rowCount() == 0 and d.total.text() == "No hay vídeos ralentizados en la caché."
    assert not d.btn_delete.isEnabled() and not d.btn_all.isEnabled() and not d.btn_finder.isEnabled()


def test_several_rows_can_be_chosen_at_once(three, cache):
    d = dialog(cache)
    choose(d, 0, 2)
    assert [(r.video, r.speed) for r in d.selected()] == [("Alegría", 0.6), ("Bossa", 0.5)]


# ---------------------------------------------------------------- borrar
def test_delete_asks_with_the_size_and_removes_only_the_chosen_one(three, cache, monkeypatch):
    asked = answer(monkeypatch, QMessageBox.Yes)
    d = dialog(cache)
    choose(d, 1)                                                           # Bossa al 80 %
    d.btn_delete.click()
    assert asked == ["¿Borrar este vídeo ralentizado (20,0 MB)? Se puede volver a ralentizar."]
    assert not three["b80"].exists() and three["b50"].exists() and three["a60"].exists()
    assert column(d, 2) == ["60 %", "50 %"] and d.total.text() == "2 vídeos ralentizados · 70,0 MB"
    assert d.status.text() == "Borrado 1 vídeo ralentizado · 20,0 MB liberados."


def test_delete_several_chosen_ones(three, cache, monkeypatch):
    asked = answer(monkeypatch, QMessageBox.Yes)
    d = dialog(cache)
    choose(d, 0, 2)
    d.btn_delete.click()
    assert asked == ["¿Borrar 2 vídeos ralentizados (70,0 MB)? Se pueden volver a ralentizar."]
    assert [p for p, f in three.items() if f.exists()] == ["b80"]
    assert d.status.text() == "Borrados 2 vídeos ralentizados · 70,0 MB liberados."


def test_delete_all_asks_and_empties_the_cache(three, cache, monkeypatch):
    asked = answer(monkeypatch, QMessageBox.Yes)
    d = dialog(cache)
    d.btn_all.click()
    assert asked == ["¿Borrar los 3 vídeos ralentizados (90,0 MB)? Se pueden volver a ralentizar."]
    assert list(cache.glob("*.mp4")) == [] and d.table.rowCount() == 0
    assert d.total.text() == "No hay vídeos ralentizados en la caché." and not d.btn_all.isEnabled() and not d.btn_delete.isEnabled()


def test_saying_no_deletes_nothing(three, cache, monkeypatch):
    answer(monkeypatch, QMessageBox.No)
    d = dialog(cache)
    d.btn_delete.click(); d.btn_all.click()
    assert all(f.exists() for f in three.values()) and d.table.rowCount() == 3 and d.status.text() == ""


def test_the_status_message_of_the_last_deletion_stays_until_the_next_action(three, cache, monkeypatch):
    answer(monkeypatch, QMessageBox.Yes)
    d = dialog(cache)
    d.btn_delete.click()
    first = d.status.text()
    assert first.startswith("Borrado 1 vídeo ralentizado")
    d.refresh()                                                            # releer la lista no borra lo que se acaba de decir
    assert d.status.text() == first


def test_one_that_disappeared_meanwhile_is_reported_without_failing(three, cache, monkeypatch):
    answer(monkeypatch, QMessageBox.Yes)
    d = dialog(cache)
    choose(d, 0)
    three["a60"].unlink()                                                  # alguien lo borró con la ventana abierta
    d.btn_delete.click()
    assert d.status.text() == "No se borró nada: esos vídeos ya no estaban o no se pudieron borrar." and d.table.rowCount() == 2


def test_deleting_is_written_in_the_debug_report(three, cache, monkeypatch):
    answer(monkeypatch, QMessageBox.Yes)
    d = dialog(cache)
    d.btn_all.click()
    acts = [e["texto"] for e in diagnostics.LOG.as_list() if e["tipo"] == "acción"]
    assert any("borrar 3 vídeos ralentizados de la caché (90000000 bytes)" in t for t in acts)


def test_the_stems_cache_of_practice_is_never_touched(three, cache, monkeypatch):
    stems = cache / "stems"; stems.mkdir(); kept = stems / "x_0.5x_0123456789abcdef.mp4"; kept.write_bytes(b"x")
    answer(monkeypatch, QMessageBox.Yes)
    d = dialog(cache)
    d.btn_all.click()
    assert kept.exists() and list(cache.glob("*.mp4")) == []


# ---------------------------------------------------------------- clic derecho y Finder
def test_right_click_offers_delete_and_show_in_finder_and_delete_works(three, cache, monkeypatch):
    answer(monkeypatch, QMessageBox.Yes)
    d = dialog(cache)
    shown = []
    d.open_menu = lambda menu, pos: shown.append(menu)
    choose(d, 1)
    d.table.customContextMenuRequested.emit(QPoint(8, 8))
    assert [a.text() for a in shown[0].actions()] == ["Borrar", "Mostrar en Finder"] and all(a.isEnabled() for a in shown[0].actions())
    shown[0].actions()[0].trigger()
    assert not three["b80"].exists() and three["b50"].exists()


def test_right_click_with_several_chosen_says_how_many(three, cache):
    d = dialog(cache)
    shown = []
    d.open_menu = lambda menu, pos: shown.append([a.text() for a in menu.actions()])
    choose(d, 0, 1, 2)
    d.table.customContextMenuRequested.emit(QPoint(8, 8))
    assert shown == [["Borrar 3 vídeos", "Mostrar en Finder"]]


def test_show_in_finder_reveals_the_chosen_files_in_one_go(three, cache, monkeypatch):
    calls = []
    monkeypatch.setattr(finder.QProcess, "startDetached", lambda prog, args: calls.append((prog, args)))
    d = dialog(cache)
    choose(d, 0, 2)
    d.btn_finder.click()
    assert calls == [("open", ["-R", str(three["a60"]), str(three["b50"])])]


def test_close_closes_the_window(three, cache):
    d = dialog(cache)
    d.show()
    next(b for b in d.findChildren(type(d.btn_delete)) if b.text() == "Cerrar").click()
    assert not d.isVisible()


# ================================================================ fase 2: proyecto, calidad, estado, ruta y obsoletos
@pytest.fixture
def mixed(tmp_path, cache):
    """Cuatro vídeos ralentizados: uno vigente, uno cuyo vídeo se movió, uno cuyo vídeo cambió y uno de antes del registro."""
    root = tmp_path / "Proyectos"
    ok, moved = video_in(root / "Gloria", "Gloria.mp4"), video_in(root / "Ets Nadal", "Ets Nadal.mp4")
    changed, old = video_in(tmp_path / "Movies", "clip.mp4"), video_in(tmp_path / "Movies", "viejo.mp4")
    files = {"ok": put(ok, cache, 0.8, 10_000_000, Q.BALANCED), "gone": put(moved, cache, 0.7, 20_000_000), "changed": put(changed, cache, 0.6, 30_000_000),
             "old": put(old, cache, 0.5, 40_000_000)}
    note(ok, files["ok"], Q.BALANCED); note(moved, files["gone"]); note(changed, files["changed"])
    moved.rename(tmp_path / "Ets Nadal movido.mp4")
    changed.write_bytes(b"x" * 999)
    return SimpleNamespace(root=root, files=files, tmp=tmp_path)


def row_of(d, video, speed=None):
    """La fila de ese vídeo (según su nombre, sin el punto de «abierto»), y de esa velocidad si se dice."""
    name = video.removeprefix("● ")
    return next(i for i, r in enumerate(d.shown) if r.video == name and (speed is None or r.speed == speed))


def test_the_columns_are_project_video_speed_quality_size_date_and_state(mixed, cache):
    d = dialog(cache, mixed.root)
    assert [d.table.horizontalHeaderItem(c).text() for c in range(d.table.columnCount())] == \
        ["Proyecto", "Vídeo", "Velocidad", "Calidad", "Tamaño", "Fecha", "Estado"]


def test_each_row_says_its_project_quality_and_state(mixed, cache):
    d = dialog(cache, mixed.root)
    rows = {d.table.item(r, 1).text(): [d.table.item(r, c).text() for c in (0, 2, 3, 4, 6)] for r in range(d.table.rowCount())}
    assert rows == {"Gloria": ["Gloria", "80 %", "Equilibrado", "10,0 MB", "Vigente"],
                    "Ets Nadal": ["Ets Nadal", "70 %", "Máxima calidad", "20,0 MB", "Obsoleto · su vídeo ya no está"],
                    "clip": ["—", "60 %", "Máxima calidad", "30,0 MB", "Obsoleto · su vídeo ha cambiado"],
                    "viejo": ["—", "50 %", "—", "40,0 MB", "Sin datos"]}


def test_the_state_has_its_own_colour_obsolete_in_amber_unknown_in_grey(mixed, cache):
    d = dialog(cache, mixed.root)
    colour = lambda video: d.table.item(row_of(d, video), 6).foreground().color().name()
    assert colour("Gloria") == "#8fcf9a" and colour("Ets Nadal") == colour("clip") == "#e5a45c" and colour("viejo") == "#8d919b"


def test_the_list_goes_by_project_first_and_those_outside_any_project_last(mixed, cache):
    assert column(dialog(cache, mixed.root), 1) == ["Ets Nadal", "Gloria", "clip", "viejo"]


def test_the_total_counts_the_obsolete_ones_and_what_they_take(mixed, cache):
    assert dialog(cache, mixed.root).total.text() == "4 vídeos ralentizados · 100 MB · 2 obsoletos (50,0 MB)"


def test_the_total_says_nothing_about_obsolete_when_there_are_none(tmp_path, cache):
    v = video_in(tmp_path / "a"); note(v, put(v, cache, 0.5, 10_000_000))
    put(video_in(tmp_path / "b", "Otro.mp4"), cache, 0.5, 10_000_000)
    assert dialog(cache).total.text() == "2 vídeos ralentizados · 20,0 MB"


def test_the_tooltip_of_a_row_gives_the_path_of_its_video_or_says_it_is_unknown(mixed, cache):
    d = dialog(cache, mixed.root)
    assert d.table.item(row_of(d, "Gloria"), 3).toolTip() == str((mixed.root / "Gloria" / "Gloria.mp4").resolve())
    assert d.table.item(row_of(d, "viejo"), 0).toolTip() == "Se hizo antes de que la app anotase de qué vídeo salía."


# ---------------------------------------------------------------- Borrar obsoletos
def test_delete_obsolete_asks_with_the_count_and_size_and_keeps_what_is_valid_or_unknown(mixed, cache, monkeypatch):
    asked = answer(monkeypatch, QMessageBox.Yes)
    d = dialog(cache, mixed.root)
    assert d.btn_old.isEnabled()
    d.btn_old.click()
    assert asked == ["¿Borrar los 2 obsoletos (50,0 MB)? Se pueden volver a ralentizar."]
    f = mixed.files
    assert not f["gone"].exists() and not f["changed"].exists() and f["ok"].exists() and f["old"].exists()
    assert column(d, 1) == ["Gloria", "viejo"] and d.status.text() == "Borrados 2 vídeos ralentizados · 50,0 MB liberados."
    assert not d.btn_old.isEnabled()                                          # ya no queda ninguno
    assert set(JsonRenderOrigins().load(cache)) == {f["ok"].name}              # y el registro olvida los borrados


def test_delete_obsolete_with_just_one_speaks_in_singular(mixed, cache, monkeypatch):
    mixed.files["changed"].unlink()
    asked = answer(monkeypatch, QMessageBox.Yes)
    d = dialog(cache, mixed.root)
    d.btn_old.click()
    assert asked == ["¿Borrar el vídeo ralentizado obsoleto (20,0 MB)? Se puede volver a ralentizar."]


def test_saying_no_to_delete_obsolete_deletes_nothing(mixed, cache, monkeypatch):
    answer(monkeypatch, QMessageBox.No)
    d = dialog(cache, mixed.root)
    d.btn_old.click()
    assert all(f.exists() for f in mixed.files.values())


def test_delete_obsolete_is_disabled_when_nothing_is_obsolete_even_with_unknown_ones(tmp_path, cache):
    put(video_in(tmp_path / "a"), cache, 0.5)                                 # sin datos: no es obsoleto
    d = dialog(cache)
    assert not d.btn_old.isEnabled() and d.btn_all.isEnabled()


def test_unknown_ones_are_not_touched_by_delete_obsolete_even_if_their_video_is_gone(tmp_path, cache, monkeypatch):
    v = video_in(tmp_path / "a"); f = put(v, cache, 0.5)
    v.unlink()
    d = dialog(cache)
    assert not d.btn_old.isEnabled() and f.exists()


# ---------------------------------------------------------------- la ruta bajo la lista
def pick(d, video):
    choose(d, row_of(d, video))


def test_a_video_inside_a_project_shows_the_path_of_the_project(mixed, cache):
    d = dialog(cache, mixed.root); pick(d, "Gloria")
    assert d.path_line.text() == f"Proyecto: <b>{(mixed.root / 'Gloria').resolve()}</b>"


def test_a_video_outside_any_project_shows_the_path_of_its_folder(mixed, cache):
    d = dialog(cache, mixed.root); pick(d, "clip")
    assert d.path_line.text().startswith(f"Carpeta del vídeo: <b>{(mixed.tmp / 'Movies').resolve()}</b>")


def test_an_obsolete_one_says_why_next_to_the_path(mixed, cache):
    d = dialog(cache, mixed.root)
    pick(d, "Ets Nadal")
    assert "ya no existe: el vídeo se movió o se borró" in d.path_line.text() and str((mixed.root / "Ets Nadal").resolve()) in d.path_line.text()
    pick(d, "clip")
    assert "el vídeo ha cambiado" in d.path_line.text()
    pick(d, "Gloria")
    assert "·" not in d.path_line.text()


def test_one_made_before_the_registry_says_its_path_is_unknown(mixed, cache):
    d = dialog(cache, mixed.root); pick(d, "viejo")
    assert d.path_line.text() == "Ruta: desconocida (se hizo antes de que la app anotase de qué vídeo salía)."


def test_a_selection_of_several_paths_says_so_instead_of_showing_one(mixed, cache):
    d = dialog(cache, mixed.root)
    choose(d, row_of(d, "Gloria"), row_of(d, "Ets Nadal"))
    assert d.path_line.text() == "La selección abarca 2 rutas distintas."
    choose(d, row_of(d, "clip"), row_of(d, "viejo"))                          # una conocida y otra desconocida: se enseña la conocida
    assert d.path_line.text().startswith("Carpeta del vídeo:")


def test_with_nothing_chosen_the_line_explains_what_to_do(mixed, cache):
    d = dialog(cache, mixed.root)
    d.table.clearSelection()
    assert d.path_line.text().startswith("Elige un vídeo ralentizado") and not d.btn_delete.isEnabled()


def test_the_path_is_shown_from_the_start_because_the_first_row_is_chosen(mixed, cache):
    d = dialog(cache, mixed.root)
    assert d.path_line.text().startswith("Proyecto: <b>") and "Ets Nadal" in d.path_line.text()


def test_a_path_with_special_characters_is_shown_as_text_not_as_markup(tmp_path, cache):
    root = tmp_path / "Proyectos"
    v = video_in(root / "Rock & <Roll>", "Rock.mp4"); note(v, put(v, cache, 0.5))
    d = dialog(cache, root)
    assert "Rock &amp; &lt;Roll&gt;" in d.path_line.text() and "<Roll>" not in d.path_line.text()


def test_the_window_opened_from_the_menu_knows_the_projects_folder(cache, monkeypatch):
    w = MainWindow()
    opened = []
    monkeypatch.setattr(gui.SlowCacheDialog, "exec", lambda self: opened.append(self) or 0)
    w._acts["Caché de ralentización…"].trigger()
    assert opened[0].projects_root == bootstrap.projects_root()


# ================================================================ fase 3: el vídeo abierto y lo que suena
@pytest.fixture
def opened(tmp_path, cache):
    """Un vídeo abierto en un proyecto con tres vídeos ralentizados (uno de antes del registro), y otro vídeo con el suyo."""
    root = tmp_path / "Proyectos"
    mine, other = video_in(root / "Quan somrius", "Quan somrius.mov"), video_in(root / "Alfa", "Alfa.mp4")
    files = {"p60": put(mine, cache, 0.6, 10_000_000), "p75": put(mine, cache, 0.75, 20_000_000), "p60f": put(mine, cache, 0.6, 30_000_000, Q.FAST),
             "other": put(other, cache, 0.5, 40_000_000)}
    note(other, files["other"]); note(mine, files["p75"])                      # «p60» y «p60f» son de antes del registro
    return SimpleNamespace(root=root, mine=mine, files=files)


def test_the_renders_of_the_open_video_come_first_marked_with_a_dot_and_a_different_background(opened, cache):
    d = dialog(cache, opened.root, opened.mine)
    assert column(d, 1) == ["● Quan somrius", "● Quan somrius", "● Quan somrius", "Alfa"]
    bg = lambda r: d.table.item(r, 1).background().color().name()
    assert [bg(r) for r in range(3)] == ["#1d2a40"] * 3 and d.table.item(3, 1).background().style() == Qt.NoBrush


def test_the_old_renders_of_the_open_video_are_valid_and_say_their_quality(opened, cache):
    d = dialog(cache, opened.root, opened.mine)
    rows = {(r.speed, r.quality): [d.table.item(i, c).text() for c in (0, 3, 6)] for i, r in enumerate(d.shown) if r.of_loaded}
    assert rows == {(0.75, Q.MAX): ["Quan somrius", "Máxima calidad", "Vigente"], (0.6, Q.MAX): ["Quan somrius", "Máxima calidad", "Vigente"],
                    (0.6, Q.FAST): ["Quan somrius", "Rápido", "Vigente"]}


def test_without_an_open_video_nothing_is_marked_and_the_old_ones_stay_unknown(opened, cache):
    d = dialog(cache, opened.root)
    assert not any(t.startswith("●") for t in column(d, 1)) and column(d, 6).count("Sin datos") == 2


def test_the_one_that_plays_says_so(opened, cache):
    d = dialog(cache, opened.root, opened.mine, playing=opened.files["p75"])
    assert [t for t in column(d, 6) if "suena ahora" in t] == ["Vigente · suena ahora"]
    assert "suena ahora" in d.table.item(row_of(d, "● Quan somrius", 0.75), 6).text()


def test_nothing_says_it_plays_when_the_original_is_loaded(opened, cache):
    d = dialog(cache, opened.root, opened.mine, playing=opened.mine)
    assert not any("suena ahora" in t for t in column(d, 6))


def test_the_one_that_plays_is_found_even_if_its_path_is_spelled_differently(opened, cache, tmp_path):
    link = tmp_path / "enlace-a-la-cache"; link.symlink_to(cache)
    d = dialog(cache, opened.root, opened.mine, playing=link / opened.files["p75"].name)
    assert sum("suena ahora" in t for t in column(d, 6)) == 1


def test_it_opens_on_the_first_render_of_the_open_video_so_its_path_is_shown(opened, cache):
    d = dialog(cache, opened.root, opened.mine)
    assert d.selected()[0].of_loaded and f"Proyecto: <b>{(opened.root / 'Quan somrius').resolve()}</b>" == d.path_line.text()


def test_the_tooltip_of_the_open_videos_rows_says_so(opened, cache):
    d = dialog(cache, opened.root, opened.mine)
    assert "Del vídeo que tienes abierto." in d.table.item(0, 1).toolTip() and "Del vídeo" not in d.table.item(3, 1).toolTip()


def test_deleting_the_one_that_plays_is_allowed(opened, cache, monkeypatch):
    answer(monkeypatch, QMessageBox.Yes)
    d = dialog(cache, opened.root, opened.mine, playing=opened.files["p75"])
    choose(d, row_of(d, "● Quan somrius", 0.75))
    d.btn_delete.click()
    assert not opened.files["p75"].exists() and len(list(cache.glob("*.mp4"))) == 3
    assert not any("suena ahora" in t for t in column(d, 6))


def test_the_window_opened_from_the_menu_gets_the_open_video_and_the_file_in_the_player(opened, cache, monkeypatch):
    from PySide6.QtCore import QUrl
    w = MainWindow()
    seen = []
    monkeypatch.setattr(gui.SlowCacheDialog, "exec", lambda self: seen.append((self.loaded, self.playing)) or 0)
    w._acts["Caché de ralentización…"].trigger()
    assert seen == [(None, None)]                                              # sin vídeo ni archivo cargado
    w.video = opened.mine
    w.player.setSource(QUrl.fromLocalFile(str(opened.files["p75"])))
    w._acts["Caché de ralentización…"].trigger()
    assert seen[1] == (opened.mine, opened.files["p75"])


def test_when_only_some_could_be_deleted_the_message_says_how_many_were_not(three, cache, monkeypatch):
    answer(monkeypatch, QMessageBox.Yes)
    d = dialog(cache)
    choose(d, 0, 1)
    three["b80"].unlink()                                                      # uno de los dos desaparece antes de borrar
    d.btn_delete.click()
    assert d.status.text() == "Borrado 1 vídeo ralentizado · 40,0 MB liberados. 1 más ya no estaba o no se pudo borrar."
