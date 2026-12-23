"""Barra de menús de la aplicación."""
from __future__ import annotations

from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import QApplication

from ... import bootstrap
from ...domain import loop_modes as LM
from ...domain import quality as Q
from . import slow_cache
from .modes import SHORTCUT_NUMBER, WORK_MODES


def build_menu(win) -> None:
    """Barra de menús de la ventana principal; las acciones quedan en `win._acts` por nombre."""
    mb = win.menuBar()

    def add(menu, text, slot, shortcut=None, checkable=False, role=None):
        act = QAction(text, win)
        win._acts[text] = act
        if shortcut is not None:
            act.setShortcut(shortcut if not isinstance(shortcut, str) else QKeySequence(shortcut))
        act.setCheckable(checkable)
        # Rol explícito ANTES de añadirla al menú. Por defecto ninguno: Qt, si no, lo adivina por el texto, y «Quitar el bucle»
        # (contiene «quit») se enlazaba al «Salir» nativo de macOS, de modo que ⌘Q ejecutaba esa acción en vez de salir.
        act.setMenuRole(QAction.NoRole if role is None else role)
        act.triggered.connect(slot)
        menu.addAction(act)
        return act

    def link(act, btn):
        """Acción de menú marcable ↔ botón de la barra: siempre muestran lo mismo."""
        act.setChecked(btn.isChecked())
        act.toggled.connect(btn.setChecked)
        btn.toggled.connect(act.setChecked)

    m = mb.addMenu("Archivo")
    add(m, "Nuevo…", win.projects.new_project, QKeySequence.New)
    add(m, "Abrir…", win.open_dialog, QKeySequence.Open)
    win.menu_recent = m.addMenu("Abrir reciente")
    win._fill_recent()
    m.addSeparator()
    add(m, "Exportar vídeo con la superposición…", win.export_dialog, "Ctrl+E")
    m.setToolTipsVisible(True)
    add(m, "Exportar letra…", lambda *_: win.lyrics_export.open())
    m.aboutToShow.connect(win.lyrics_export.refresh_action)
    m.addSeparator()
    add(m, "Versiones anteriores…", win.projects.open_versions)
    add(m, "Exportar paquete…", win.projects.export_package)
    add(m, "Importar proyecto…", win.projects.import_package)
    m.aboutToShow.connect(win.projects.refresh_actions)
    m.addSeparator()
    add(m, "Caché de ralentización…", lambda *_: slow_cache.open_dialog(win))
    add(m, "Vaciar la caché de ralentización", win.clear_cache_clicked)
    mq = m.addMenu("Calidad de procesado")
    mq.setToolTipsVisible(True)
    qgrp = QActionGroup(win); qgrp.setExclusive(True)
    win.quality_actions = {}
    for lv in Q.LEVELS:
        act = add(mq, Q.LABELS[lv], lambda *_, k=lv: win._set_quality(k), checkable=True)
        act.setToolTip(Q.TIPS[lv]); qgrp.addAction(act); win.quality_actions[lv] = act
    win.quality_actions[win.quality].setChecked(True)
    win.engine_actions = {}
    for kind, title in ((bootstrap.STRETCH, "Motor de estirado del audio"), (bootstrap.TEMPO, "Método de tempo")):
        me = m.addMenu(title); me.setToolTipsVisible(True)
        egrp = QActionGroup(win); egrp.setExclusive(True)
        for eng in bootstrap.choices(kind):
            act = add(me, eng.label, lambda *_, k=kind, n=eng.name: win._set_engine(k, n), checkable=True)
            act.setToolTip(eng.tip); egrp.addAction(act); win.engine_actions[(kind, eng.name)] = act
        win.engine_actions[(kind, bootstrap.selected(kind))].setChecked(True)
    m.addSeparator()
    add(m, "Preferencias…", win.projects.open_settings, QKeySequence.Preferences, role=QAction.PreferencesRole)     # Cmd+, ; en macOS va al menú de la app
    m.addSeparator()
    add(m, "Cerrar ventana", win.close, "Ctrl+W")
    # en macOS va al menú de la aplicación, con su ⌘Q de siempre; cierra las ventanas (y sus tareas) antes de salir
    add(m, "Salir de Strumming", lambda *_: win.quit_app(), "Ctrl+Q", role=QAction.QuitRole)

    m = mb.addMenu("Edición")
    win.act_undo = add(m, "Deshacer", win.undo, QKeySequence.Undo)
    win.act_redo = add(m, "Rehacer", win.redo, QKeySequence.Redo)
    m.addSeparator()
    win.mode_only = {"marcar": [], "marcar+nombrar": [], "nombrar": [], "recortar": [], "practica": []}      # elementos que solo valen en ciertos modos
    win.mode_only["marcar"].append(add(m, "Marcar cambio de acorde", win._key_mark, "C"))
    win.mode_only["marcar+nombrar"] += [
        add(m, "Insertar cambio de acorde aquí", win._insert_chord_here),
        add(m, "Borrar el cambio de acorde elegido", win._delete_selected_chord)]
    m.addSeparator()
    win.mode_only["nombrar"] += [
        add(m, "Nombrar: ir al siguiente sin asignar", win._goto_unnamed, "Ctrl+U")]
    m.addSeparator()
    win.mode_only["recortar"] += [add(m, "Dividir el vídeo aquí", win.cutter.split, "Ctrl+B")]
    act_del = add(m, "Eliminar el segmento o quitar la división", win.cutter.delete_key, "Delete")
    act_del.setShortcuts([QKeySequence("Delete"), QKeySequence("Backspace")])           # en el Mac, la tecla «borrar» es Retroceso
    win.mode_only["recortar"].append(act_del)
    win.mode_only["recortar"].append(add(m, "Guardar el segmento como vídeo…", win.cutter.save_segment))
    win.mode_only["recortar"].append(add(m, "Quitar todos los cortes", win.cutter.discard))
    m.addSeparator()
    add(m, "La canción empieza aquí", win._set_first, "I")
    add(m, "Inicio automático de la canción", win._unanchor)
    add(m, "Invertir direcciones ↑↓", win._flip_directions)

    m = mb.addMenu("Modo")
    grp = QActionGroup(win); grp.setExclusive(True)
    win.mode_actions = {}
    for key, label in WORK_MODES:
        act = add(m, label, lambda *_, k=key: win.set_workmode(k), f"Ctrl+{SHORTCUT_NUMBER[key]}", checkable=True)
        grp.addAction(act); win.mode_actions[key] = act

    m = mb.addMenu("Visualización")
    link(add(m, "Metrónomo visual", lambda *_: None, checkable=True), win.chk_overlay)
    link(add(m, "Acordes sobre el vídeo", lambda *_: None, checkable=True), win.chk_chords_hud)
    link(add(m, "Avisar del acorde siguiente", lambda *_: None, checkable=True), win.chk_next)
    add(m, "Ajustes de la superposición…", win.open_overlay_settings)
    add(m, "Ajustes de la tonalidad…", win.open_key_settings)
    m.addSeparator()
    link(add(m, "Vista cuantizada de los rasgueos", lambda *_: None, checkable=True), win.chk_quant)
    win.act_inspector = add(m, "Mostrar el panel de opciones", win._set_inspector, "Ctrl+Alt+P", checkable=True)
    win.act_inspector.setChecked(win.inspector.isVisibleTo(win) if False else win.btn_panel.isChecked())
    win.act_timeline = add(m, "Mostrar la línea de tiempo", win._set_timeline, "Ctrl+Alt+T", checkable=True)
    win.act_timeline.setChecked(win.btn_timeline.isChecked())
    tl = win.timeline
    a_in = add(m, "Acercar la línea de tiempo", lambda *_: tl.zoom_by(1 / 1.5))
    a_in.setShortcuts([QKeySequence("Ctrl+="), QKeySequence("Ctrl++")])
    add(m, "Alejar la línea de tiempo", lambda *_: tl.zoom_by(1.5), "Ctrl+-")
    add(m, "Ver todo el vídeo en la línea de tiempo", lambda *_: tl.zoom_fit(), "Ctrl+0")
    win.act_zoom_loop = add(m, "Ajustar la línea de tiempo al bucle", lambda *_: tl.zoom_to_loop())
    win.act_zoom_loop.setEnabled(False)
    tl.loopSet.connect(lambda on: (win.act_zoom_loop.setEnabled(on), win.zoom_row.btn_loop.setEnabled(on)))
    win.zoom_row.btn_loop.setEnabled(False)
    m.addSeparator()
    vv = win.vv                                                            # zoom del vídeo (el de la línea de tiempo es otro: ⌘+, ⌘−, ⌘0)
    hint = "Arrastra sobre el vídeo para elegir la zona del zoom (Esc cancela)."
    before = {"text": ""}

    def pick_zone(*_):
        if not vv.has_picture:
            win.status.setText("Abre un vídeo primero.")
            return
        vv.set_picking(not vv.picking)

    def picking_changed(on):
        if on:
            before["text"] = win.status.text()
            win.status.setText(hint)
        elif win.status.text() == hint:                                    # la pista se quita al terminar, si no la ha cambiado otro mensaje
            win.status.setText(before["text"])
    add(m, "Elegir la zona del zoom", pick_zone)
    vv.pickingChanged.connect(picking_changed)
    v_in = add(m, "Acercar el vídeo", lambda *_: vv.zoom_in())
    v_in.setShortcuts([QKeySequence("+"), QKeySequence("="), QKeySequence("Shift++")])    # el «+» del teclado inglés lleva ⇧
    add(m, "Alejar el vídeo", lambda *_: vv.zoom_out(), "-")
    add(m, "Ver el vídeo entero", lambda *_: vv.reset_zoom(), "0")

    def sync_video_zoom(*_):
        z = vv.zoom
        win._acts["Acercar el vídeo"].setEnabled(z.can_zoom_in)
        win._acts["Alejar el vídeo"].setEnabled(z.can_zoom_out)
        win._acts["Ver el vídeo entero"].setEnabled(z.can_zoom_out)
    vv.zoomChanged.connect(sync_video_zoom)
    sync_video_zoom()
    m.addSeparator()
    add(m, "Pantalla completa", lambda *_: win.showNormal() if win.isFullScreen() else win.showFullScreen(), "Ctrl+Meta+F")

    m = mb.addMenu("Reproducción")
    add(m, "Reproducir / Pausa", win.toggle_play, "Space")
    add(m, "Ir al principio", lambda *_: win._start_key(), "Home")
    add(m, "Rasgueo anterior", lambda *_: win.step_strum(-1), "Left")
    add(m, "Rasgueo siguiente", lambda *_: win.step_strum(1), "Right")
    m.addSeparator()
    win.mode_only["practica"].append(add(m, "Marcar el inicio o el final del bucle", win.sections.mark, "B"))
    add(m, "Quitar el bucle", win._clear_loop, "L")
    add(m, "Sección anterior", lambda *_: win.sections.step(-1), "[")
    add(m, "Sección siguiente", lambda *_: win.sections.step(1), "]")
    ml = m.addMenu("Modo de los bucles")                                  # lo mismo que los tres iconos del modo bajo la línea de tiempo
    ml.setToolTipsVisible(True)
    lgrp = QActionGroup(win); lgrp.setExclusive(True)
    win.loop_mode_actions = {}
    for mode in LM.MODES:
        act = add(ml, LM.LABELS[mode], lambda *_, k=mode: win.sections.set_mode(k), checkable=True)
        act.setToolTip(LM.TIPS[mode]); lgrp.addAction(act); win.loop_mode_actions[mode] = act
    m.addSeparator()
    for secs, mods in ((0.5, "Alt+Shift"), (1.0, "Alt"), (5.0, "Shift")):
        lab = f"{secs:g}".replace(".", ",")
        add(m, f"Retroceder {lab} s", lambda *_, d=-secs: win._skip_key(d), f"{mods}+Left")
        add(m, f"Avanzar {lab} s", lambda *_, d=secs: win._skip_key(d), f"{mods}+Right")
    m.addSeparator()
    link(add(m, "Silenciar", lambda *_: None, checkable=True), win.chk_mute)
    m.addSeparator()
    link(add(m, "Clic (metrónomo sonoro)", lambda *_: None, checkable=True), win.chk_metro)
    add(m, "Ajustes del clic…", win.open_click_settings)

    m = mb.addMenu("Ventana")
    add(m, "Minimizar", win.showMinimized, "Ctrl+M")
    add(m, "Zoom", lambda *_: win.showNormal() if win.isMaximized() else win.showMaximized())

    m = mb.addMenu("Ayuda")
    add(m, "Atajos de teclado…", win._show_shortcuts, "Ctrl+/")
    add(m, "Acerca de Strumming", win._show_about)
    m.addSeparator()
    add(m, "Exportar información de depuración…", win.diagnostics.open)
    win._update_history_buttons()
