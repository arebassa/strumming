"""Barra de menús, atajos y panel de opciones por modo (rediseño: variante B)."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from strumming.domain.models import DOWN, SONORO, UP, Analysis, Chord, Grid, Strum
from strumming.adapters.gui.main import WORK_MODES, MainWindow


def make_window(tmp_path):
    QApplication.instance() or QApplication([])
    w = MainWindow(); w.resize(1320, 880)
    v = tmp_path / "v.mp4"; v.write_bytes(b"x"); w.video = v
    sts = [Strum(1.0 + 0.25 * i, SONORO, DOWN if i % 2 == 0 else UP) for i in range(40)]
    w.set_analysis(Analysis(str(v), 16.0, 30.0, sts, grid=Grid(120.0, 4, 1.0, 2), chords=[Chord(1.0, "Am"), Chord(3.0, "G")]))
    w.orig_pos = lambda: 2.13
    w.show()
    return w


def menus(w):
    return {m.title(): m for m in (a.menu() for a in w.menuBar().actions()) if m is not None}


def all_actions(w):
    out = []
    for m in menus(w).values():
        out += [a for a in m.actions() if not a.isSeparator() and a.menu() is None]
        for sub in (a.menu() for a in m.actions() if a.menu() is not None):
            out += [a for a in sub.actions() if not a.isSeparator()]
    return out


def test_menu_bar_has_the_usual_menus_and_items(tmp_path):
    w = make_window(tmp_path)
    ms = menus(w)
    assert list(ms) == ["Archivo", "Edición", "Modo", "Visualización", "Reproducción", "Ventana", "Ayuda"]
    texts = {t: [a.text() for a in m.actions() if not a.isSeparator()] for t, m in ms.items()}
    assert "Abrir…" in texts["Archivo"] and "Exportar vídeo con la superposición…" in texts["Archivo"] and "Abrir reciente" in texts["Archivo"]
    assert "Deshacer" in texts["Edición"][0] and "Rehacer" in texts["Edición"][1]
    assert texts["Modo"] == [label for _k, label in WORK_MODES]
    assert {"Metrónomo visual", "Acordes sobre el vídeo", "Ajustes de la superposición…"} <= set(texts["Visualización"])
    assert {"Reproducir / Pausa", "Quitar el bucle"} <= set(texts["Reproducción"]) and "Minimizar" in texts["Ventana"]
    assert "Atajos de teclado…" in texts["Ayuda"]


def test_every_shortcut_is_unique_and_reaches_its_action(tmp_path):
    w = make_window(tmp_path)
    keys = [a.shortcut().toString() for a in all_actions(w) if not a.shortcut().isEmpty()]
    assert len(keys) == len(set(keys)), [k for k in keys if keys.count(k) > 1]
    assert {"Ctrl+1", "Ctrl+5", "Ctrl+E", "Space", "Left", "Right", "L", "I", "C"} <= set(keys)
    # no queda ningún QShortcut suelto que pueda chocar con los de los menús
    from PySide6.QtGui import QShortcut
    assert not w.findChildren(QShortcut)
    # y pulsar el atajo hace lo que dice el menú
    w.set_workmode("rasgueos")
    act = {a.text(): a for a in all_actions(w)}
    act["Marcar acordes"].trigger()
    assert w.workmode == "marcar" and w.mode_actions["marcar"].isChecked() and w.mode_buttons["marcar"].isChecked()
    n = len(w.analysis.chords)
    act["Marcar cambio de acorde"].trigger()                      # en «Marcar» sí marca…
    assert len(w.analysis.chords) == n + 1
    w.undo()
    assert len(w.analysis.chords) == n
    w.mode_buttons["nombrar"].click()
    assert w.mode_actions["nombrar"].isChecked() and w.workmode == "nombrar"
    # …y los elementos que no valen en el modo actual aparecen desactivados
    assert not act["Marcar cambio de acorde"].isEnabled() and act["Nombrar: ir al siguiente sin asignar"].isEnabled()
    assert act["Insertar cambio de acorde aquí"].isEnabled()
    w.set_workmode("rasgueos")
    assert not act["Insertar cambio de acorde aquí"].isEnabled() and not act["Nombrar: ir al siguiente sin asignar"].isEnabled()


def test_checkable_menu_items_mirror_the_toolbar_buttons(tmp_path):
    w = make_window(tmp_path)
    act = {a.text(): a for a in all_actions(w)}
    for text, btn in (("Metrónomo visual", w.chk_overlay), ("Acordes sobre el vídeo", w.chk_chords_hud),
                      ("Avisar del acorde siguiente", w.chk_next), ("Silenciar", w.chk_mute)):
        a = act[text]
        assert a.isChecked() == btn.isChecked()
        a.trigger()                                              # desde el menú…
        assert btn.isChecked() == a.isChecked()
        btn.click()                                              # …y desde el botón
        assert btn.isChecked() == a.isChecked()
    assert w.overlay_cfg.enabled == w.chk_overlay.isChecked()    # y el cambio llega de verdad a la capa


def test_options_panel_follows_the_mode_and_tramos_only_for_chord_modes(tmp_path):
    w = make_window(tmp_path)
    vis = lambda x: x.isVisibleTo(w)
    for mode, shown, hidden in (
            ("ver", [w.now_chord, w.bars], [w.segs_list, w.speed, w.bpm, w.btn_mark, w.name_edit]),
            ("ralentizar", [w.speed, w.bars, w.btn_apply], [w.segs_list, w.bpm, w.btn_mark]),
            ("rasgueos", [w.bpm, w.btn_analyze, w.btn_flip, w.pattern, w.bars], [w.segs_list, w.speed, w.btn_mark]),
            ("marcar", [w.btn_mark, w.segs_list, w.chk_snap], [w.bpm, w.speed, w.name_edit, w.bars]),
            ("nombrar", [w.name_edit, w.segs_list, w.btn_unnamed], [w.btn_mark, w.bpm, w.speed, w.bars])):
        w.set_workmode(mode)
        assert all(vis(x) for x in shown), (mode, [x for x in shown if not vis(x)])
        assert not any(vis(x) for x in hidden), (mode, [x for x in hidden if vis(x)])
    # todo el panel de opciones se puede ocultar desde el menú Visualización
    act = {a.text(): a for a in all_actions(w)}
    act["Mostrar el panel de opciones"].trigger()
    assert not w.inspector.isVisible()
    act["Mostrar el panel de opciones"].trigger()
    assert w.inspector.isVisible()


def test_inspector_content_never_overflows_horizontally(tmp_path):
    w = make_window(tmp_path)
    for mode, _l in WORK_MODES:
        w.set_workmode(mode)
        QApplication.processEvents()
        content = w.inspector.widget()
        assert content.minimumSizeHint().width() <= w.inspector.viewport().width() + 1, (mode, content.minimumSizeHint().width(),
                                                                                         w.inspector.viewport().width())
    # y el vídeo no cambia de tamaño al cambiar de modo (salvo «Recortar», que no tiene panel lateral y le da todo el ancho al vídeo, y «Pulso»,
    # que ocupa su sitio con otra pantalla)
    sizes = set()
    for mode, _l in WORK_MODES:
        if mode in ("recortar", "pulso"):
            continue
        w.set_workmode(mode); QApplication.processEvents()
        sizes.add((w.vv.width(), w.vv.height()))
    assert len(sizes) == 1


def test_help_dialogs_open(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    w = make_window(tmp_path)
    shown = []
    monkeypatch.setattr(QMessageBox, "about", lambda *a, **k: shown.append(a[2]))
    act = {a.text(): a for a in all_actions(w)}
    act["Atajos de teclado…"].trigger(); act["Acerca de Strumming"].trigger()
    assert "Strumming" in shown[0]
    d = w._shortcuts_dlg
    assert d.isVisible() and d.windowTitle() == "Atajos de teclado"
    w.close()


def _rows(d):
    """{acción: texto de sus teclas} de todo lo que enseña el diálogo de atajos."""
    from PySide6.QtWidgets import QLabel
    out = {}
    for card in d.cards:
        rows = [c for c in card.children() if c.__class__.__name__ == "QWidget"]
        for r in rows:
            labels = [x for x in r.findChildren(QLabel)]
            if labels:
                out[labels[0].text()] = "".join(x.text() for x in labels[1:])
    return out


def test_shortcuts_help_is_generated_from_the_menu_actions(tmp_path):
    from strumming.adapters.gui.shortcuts import keycaps
    from PySide6.QtGui import QKeySequence
    w = make_window(tmp_path)
    w._show_shortcuts()
    rows = _rows(w._shortcuts_dlg)
    acts = {a.text(): a for a in all_actions(w) if not a.shortcut().isEmpty()}
    assert set(acts) <= set(rows)                                          # toda acción con atajo sale en la ayuda…
    for name, a in acts.items():
        assert rows[name] == "".join(keycaps(a.shortcut()))                # …con sus teclas reales
    assert "Acerca de Strumming" not in rows                               # las que no tienen atajo, no
    assert rows["Reproducir / Pausa"] == "Espacio" and rows["Retroceder 5 s"] == "⇧←" and rows["Avanzar 1 s"] == "⌥→"
    assert rows["Retroceder 0,5 s"] == "⌥⇧←"
    assert "Bucle temporal" in rows                                                 # la sección fija del ratón
    d = w._shortcuts_dlg
    d.search.setText("bucle"); assert any("Quitar el bucle" in _rows(d) for _ in [0]) and "Salir de Strumming" not in _rows(d)
    d.search.setText("⌥"); r = _rows(d); assert "Avanzar 1 s" in r and "Reproducir / Pausa" not in r
    d.search.setText("zzz"); assert d.cards == []
    d.search.setText("")
    # un atajo cambiado en la acción se ve en la ayuda y en el tooltip, sin tocar nada más
    act = acts["Quitar el bucle"]; act.setShortcut(QKeySequence("Ctrl+K"))
    w.timeline.loop = (1.0, 2.0); assert "⌘K" in w.btn_repeat.toolTip()
    w._shortcuts_dlg.deleteLater(); w._shortcuts_dlg = None; w._show_shortcuts()
    assert _rows(w._shortcuts_dlg)["Quitar el bucle"] == "⌘K"
    w.close()


def test_tooltips_show_the_shortcut_of_their_action(tmp_path):
    w = make_window(tmp_path)
    tip = lambda b: b.toolTip()
    assert tip(w.btn_play).endswith("(Espacio)") and tip(w.btn_open).endswith("(⌘O)") and tip(w.btn_export).endswith("(⌘E)")
    assert tip(w.btn_mark).endswith("(C)")
    assert tip(w.btn_panel).endswith("(⌥⌘P)") and tip(w.mode_buttons["marcar"]).endswith("(⌘4)")
    assert "(⌘U)" in w.btn_unnamed.toolTip() and "⌘U" not in w.btn_unnamed.text()
    assert tip(w.btn_home).endswith("(Home)") and w.btn_back.toolTip().startswith("Retroceder 1 s")
    assert tip(w.btn_undo_icon).startswith("Nada que deshacer") and tip(w.btn_undo_icon).endswith("(⌘Z)")
    w._select_segment(0, False); w.set_workmode("marcar"); w.orig_pos = lambda: 5.0; w._mark_chord()
    assert tip(w.btn_undo_icon).startswith("Deshacer: ") and tip(w.btn_undo_icon).endswith("(⌘Z)")   # el atajo sobrevive al texto dinámico
    assert tip(w.btn_redo_icon).endswith(")") and tip(w.btn_redo_icon).count("(") == 1
    w.close()


def test_jump_buttons_use_the_chosen_size_and_shortcuts_keep_their_own_sizes(tmp_path):
    w = make_window(tmp_path)
    strip = w.btn_play.parent()
    assert all(b.parent() is strip for b in (w.btn_home, w.btn_back, w.btn_fwd))
    assert w.btn_home.geometry().x() < w.btn_back.geometry().x() < w.btn_play.geometry().x() < w.btn_fwd.geometry().x()
    assert w.transport.JUMPS == (0.25, 0.5, 1.0, 2.0, 5.0, 10.0) and (w.transport.jump_back, w.transport.jump_fwd) == (1.0, 1.0)
    assert w.btn_back.text() == "1 s" and w.btn_fwd.text() == "1 s"
    pos = {"t": 10.0}
    seen = []
    w.orig_pos = lambda: pos["t"]
    w.seek_orig = lambda t: seen.append(round(t, 3))
    w.btn_back.click(); w.btn_fwd.click()
    assert seen == [9.0, 11.0]
    for b in (w.btn_back, w.btn_fwd):
        assert [a.text() for a in b.menu().actions()] == ["0,25 s", "0,5 s", "1 s", "2 s", "5 s", "10 s"]
    w.btn_back.menu().actions()[4].trigger()                                 # retroceder 5 s…
    w.btn_fwd.menu().actions()[1].trigger()                                  # …y avanzar 0,5 s: cada botón tiene su valor
    assert (w.transport.jump_back, w.transport.jump_fwd) == (5.0, 0.5)
    assert w.btn_back.text() == "5 s" and w.btn_fwd.text() == "0,5 s" and w.btn_back.toolTip() == "Retroceder 5 s" and w.btn_fwd.toolTip() == "Avanzar 0,5 s"
    assert [a.isChecked() for a in w.btn_back.menu().actions()] == [False, False, False, False, True, False]
    assert [a.isChecked() for a in w.btn_fwd.menu().actions()] == [False, True, False, False, False, False]
    seen.clear(); w.btn_back.click(); w.btn_fwd.click()
    assert seen == [5.0, 10.5]
    assert float(w.settings.value("jump_back")) == 5.0 and float(w.settings.value("jump_fwd")) == 0.5     # se recuerdan
    act = {a.text(): a for a in all_actions(w)}
    seen.clear(); act["Avanzar 1 s"].trigger(); act["Retroceder 0,5 s"].trigger()   # los atajos de teclado conservan sus tamaños
    assert seen == [11.0, 9.5]
    pos["t"] = 14.0; seen.clear(); w.btn_back.click()
    assert seen == [9.0]
    pos["t"] = 2.0; seen.clear(); w.btn_back.click()
    assert seen == [0.0]                                                    # no baja de 0
    pos["t"] = w.duration - 0.2; seen.clear(); w.btn_fwd.click()
    assert seen == [w.duration]                                             # ni pasa del final
    w.close()


def test_go_to_start_goes_to_the_loop_start_if_any_else_to_the_beginning(tmp_path):
    w = make_window(tmp_path)
    seen = []
    w.seek_orig = lambda t: seen.append(t)
    w.btn_home.click(); assert seen == [0.0]
    w.timeline.loop = (4.0, 8.0); w.btn_home.click(); assert seen[-1] == 4.0
    act = {a.text(): a for a in all_actions(w)}
    act["Ir al principio"].trigger(); assert seen[-1] == 4.0 and act["Ir al principio"].shortcut().toString() == "Home"
    w.close()


def test_skip_shortcuts_do_not_fire_while_typing_but_the_buttons_do(tmp_path, monkeypatch):
    w = make_window(tmp_path)
    w.set_workmode("nombrar")
    focus = {"w": w.name_edit}
    monkeypatch.setattr(QApplication, "focusWidget", staticmethod(lambda: focus["w"]))   # no depende del foco real del sistema
    seen = []
    w.seek_orig = lambda t: seen.append(t)
    act = {a.text(): a for a in all_actions(w)}
    for name in ("Avanzar 1 s", "Retroceder 5 s", "Avanzar 0,5 s"):
        act[name].trigger()                                             # el atajo, con el foco en el cuadro de texto
    assert seen == []
    w.btn_fwd.click()                                                   # el botón sí: no depende del foco
    assert len(seen) == 1
    focus["w"] = w.vv; act["Avanzar 1 s"].trigger()                     # fuera del texto, el atajo vuelve a actuar
    assert len(seen) == 2
    w.close()


def test_skip_shortcuts_are_unique_and_do_not_clash_with_strum_arrows(tmp_path):
    w = make_window(tmp_path)
    seqs = [a.shortcut().toString() for a in all_actions(w) if not a.shortcut().isEmpty()]
    assert len(seqs) == len(set(seqs))
    keys = {a.text(): a.shortcut().toString() for a in all_actions(w)}
    assert keys["Rasgueo anterior"] == "Left" and keys["Retroceder 1 s"] == "Alt+Left" and keys["Retroceder 5 s"] == "Shift+Left"
    w.close()


def test_transport_strip_holds_play_loop_click_and_volume(tmp_path):
    """Reproducción, bucle y volumen viven juntos bajo el vídeo; el clic y sus ajustes, en la barra superior junto a la superposición; «Quitar bucle» solo está activo si hay bucle."""
    w = make_window(tmp_path)
    strip = w.btn_play.parent()
    assert strip.objectName() == "strip"
    assert all(x.parent() is strip for x in (w.lbl_time, w.pos_slider, w.btn_repeat, w.vol, w.chk_mute))
    top = w.btn_open.parent()
    assert w.chk_metro.parent() is top and w.btn_settings.parent() is top and w.chk_metro.parent() is not strip
    assert w.chk_next.geometry().x() < w.chk_metro.geometry().x() < w.btn_settings.geometry().x() < w.btn_panel.geometry().x()
    assert w.btn_open.geometry().x() < w.btn_export.geometry().x() < w.btn_undo_icon.geometry().x()    # exportar, junto a abrir
    assert not hasattr(w, "btn_click_cfg") and not hasattr(w, "btn_overlay")                 # un solo botón de ajustes
    assert w._repeat_mode() == "off" and w.btn_repeat.isEnabled()
    w.timeline.loop = (1.0, 2.0)
    assert w._repeat_mode() == "loop" and w.btn_repeat.toolTip().endswith("(L)")
    w.btn_repeat.click()
    assert w.timeline.loop is None and w._repeat_mode() == "off"
    # la barra superior ya no lleva reproducción ni posición
    bar = w.btn_open.parent()
    assert bar.objectName() == "topbar" and w.btn_play.parent() is not bar and w.pos_slider.parent() is not bar
    # el icono de reproducir cambia con el estado
    from PySide6.QtMultimedia import QMediaPlayer
    before = w.btn_play.icon().pixmap(18, 18).toImage()
    w._on_state(QMediaPlayer.PlayingState)
    assert w.btn_play.icon().pixmap(18, 18).toImage() != before


def test_close_and_quit_actions_exist_with_their_shortcuts(tmp_path):
    """⌘W cierra la ventana y ⌘Q sale de la aplicación (la barra de menús nueva había perdido la salida)."""
    w = make_window(tmp_path)
    act = {a.text(): a for a in all_actions(w)}
    assert act["Cerrar ventana"].shortcut().toString() == "Ctrl+W"
    assert act["Salir de Strumming"].shortcut().toString() == "Ctrl+Q"
    assert act["Salir de Strumming"].menuRole() == QAction.QuitRole
    act["Cerrar ventana"].trigger()
    assert not w.isVisible()


def test_speed_has_a_numeric_box_for_fine_adjustment(tmp_path):
    w = make_window(tmp_path)
    w.set_workmode("ralentizar")
    box = w.speed
    assert box.suffix().strip() == "%" and box.singleStep() == 1 and not hasattr(w, "lbl_speed")
    box.setValue(73)
    assert box.value() == 73
    QTest.keyClick(box, Qt.Key_Up)                    # ajuste fino con las flechas: de 1 en 1
    assert box.value() == 74
    labels = [b.text() for b in w.speed_steps]
    assert labels == ["−10", "−5", "+5", "+10"]
    box.setValue(100); w.speed_steps[0].click(); assert box.value() == 90
    w.speed_steps[3].click(); w.speed_steps[3].click(); assert box.value() == 110
    w.speed_steps[1].click(); assert box.value() == 105
    box.setValue(30); w.speed_steps[0].click(); assert box.value() == 25         # no pasa del mínimo
    assert type(w.mode.view()).__name__ == "QListView"   # desplegable dibujado por Qt (tema oscuro)


def test_ver_shows_what_is_happening_now(tmp_path):
    w = make_window(tmp_path)
    w.orig_pos = lambda: 2.13
    w.set_workmode("ver")
    w._update_overlay(2.13)
    assert w.now_chord.text() == "Am" and w.now_next.text().startswith("Siguiente: G") and w.now_bar.text().startswith("Compás")
    w._update_overlay(3.4)
    assert w.now_chord.text() == "G" and w.now_next.text() == ""
    w.set_workmode("rasgueos")
    before = w.now_chord.text(); w._update_overlay(1.2)
    assert w.now_chord.text() == before                         # fuera de Ver no se recalcula


def test_inspector_can_be_collapsed_in_any_mode_and_is_remembered(tmp_path):
    w = make_window(tmp_path)
    for mode in ("ver", "marcar"):
        w.set_workmode(mode)
        assert w.btn_panel.isChecked() and w.inspector.isVisibleTo(w)
        w.btn_panel.click()                                      # plegar desde el botón de la barra
        QApplication.processEvents()
        assert not w.inspector.isVisibleTo(w) and not w.act_inspector.isChecked()
        assert w.vv.width() > 1000                               # el vídeo gana el ancho
        w.act_inspector.trigger()                                # y desplegar desde el menú
        assert w.inspector.isVisibleTo(w) and w.btn_panel.isChecked()
    w.btn_panel.click()
    assert str(w.settings.value("inspector_visible")).lower() == "false"
    w.set_workmode("nombrar")
    assert not w.inspector.isVisibleTo(w)                        # la elección vale para todos los modos
    w.btn_panel.click()                                          # (no dejar el ajuste de prueba)
    w.close()                                                    # y sin dejar el foco en una ventana abierta


def test_only_the_quit_action_has_a_special_macos_role():
    """Qt adivina el rol por el texto: «Quitar el bucle» contiene «quit» y se enlazaba al «Salir» nativo (⌘Q no salía)."""
    from PySide6.QtGui import QAction
    w = MainWindow()
    roles = {t: a.menuRole() for t, a in w._acts.items()}
    assert roles["Salir de Strumming"] == QAction.QuitRole
    assert roles["Preferencias…"] == QAction.PreferencesRole                       # Cmd+, en el menú de la app
    assert sorted(t for t, r in roles.items() if r != QAction.NoRole) == ["Preferencias…", "Salir de Strumming"]
    w.close()


def test_the_side_panel_has_a_fixed_width_that_shows_every_control_whatever_the_video_size(tmp_path):
    w = make_window(tmp_path)
    for width in (1320, 1000, 1500):
        w.resize(width, 880); QApplication.processEvents()
        for mode, _l in WORK_MODES:
            if mode == "recortar":
                continue                                                     # «Recortar» no tiene panel lateral
            w.set_workmode(mode); QApplication.processEvents()
            assert w.inspector.width() == MainWindow.INSPECTOR_W, (mode, width)
            assert w.inspector.widget().minimumSizeHint().width() <= w.inspector.viewport().width() + 1, (mode, width)   # todos los controles caben
    w.split.setSizes([300, 900]); QApplication.processEvents()               # aunque se intente arrastrar el asa del visor
    assert w.inspector.width() == MainWindow.INSPECTOR_W and not w.split.handle(1).isEnabled()
    w.close()


def test_the_side_panel_widens_to_fit_its_widest_section_and_stays_fixed(tmp_path):
    """Con las fuentes de otra pantalla una sección puede necesitar más de 430 px: el panel se ensancha lo justo (no se corta) y es el mismo en todos los modos."""
    w = make_window(tmp_path); QApplication.processEvents()
    assert w.inspector.width() == MainWindow.INSPECTOR_W
    w.grid_panel.setMinimumWidth(520)                                           # (lo que pasaría con letra más grande)
    w._fit_inspector(); QApplication.processEvents()
    assert 520 + 20 <= w.inspector.width() <= MainWindow.INSPECTOR_MAX_W
    widths = set()
    for mode, _l in WORK_MODES:
        if mode == "recortar":
            continue
        w.set_workmode(mode); QApplication.processEvents()
        widths.add(w.inspector.width())
        for f in w._panels:
            assert f.minimumSizeHint().width() <= w.inspector.viewport().width(), (mode, f.property("titulo"))     # ningún control queda cortado
    assert len(widths) == 1                                                     # mismo ancho en todos los modos
    w.close()


def test_rasgueos_panel_fits_with_an_analysis_loaded_even_with_a_16_slot_pattern_and_big_fonts(tmp_path):
    """El patrón dominante de 4 pulsos × 4 subdivisiones en letra de ancho fijo ensanchaba el panel de Rasgueos y lo cortaba (los demás modos no tienen ese contenido)."""
    from PySide6.QtGui import QFont
    from strumming.domain.models import SONORO, DOWN, UP, Analysis, Grid, Strum
    w = make_window(tmp_path)
    w.set_analysis(Analysis("v.mp4", 30.0, 100.0, [Strum(0.5 * i, SONORO, DOWN if i % 2 == 0 else UP) for i in range(1, 60)], grid=Grid(109.4, 4, 0.46, 4)))
    f = QFont("Menlo"); f.setPointSize(18); w.pattern.setFont(f)               # letra mucho más ancha que la de mis pruebas
    w.set_workmode("rasgueos"); QApplication.processEvents()
    assert w.pattern.text().count("\n\n") == 1                                # 16 casillas: dos bloques (medio compás cada uno)
    for fr in w._panels:
        if fr.isVisibleTo(w):
            assert fr.minimumSizeHint().width() <= w.inspector.viewport().width(), fr.property("titulo")
    assert w.inspector.widget().width() == w.inspector.viewport().width()     # el contenido no se sale del panel
    w.close()
