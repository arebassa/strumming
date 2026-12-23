"""Control de las secciones de la canción en la ventana: guardar el bucle como sección, marcar un bucle con dos clics, navegar, editar y mostrarlas.

Las reglas (redondeo a compases, solapes, vecinas, recorte al cambiar la cuadrícula) están en `domain/sections.py` y las del modo de los
bucles (libre, pulsos o compases) en `domain/loop_modes.py`; aquí solo se conectan con la ventana, la línea de tiempo y los diálogos. Los diálogos (`_ask_name`, `_ask_bars`, `_warn`) se pueden sustituir en
las pruebas."""
from __future__ import annotations

from dataclasses import replace
from typing import Optional

from PySide6.QtCore import QObject
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QLabel, QMenu, QMessageBox, QSpinBox, QVBoxLayout)

from ...domain import loop_modes as M
from ...domain import sections as S
from ...domain.models import Analysis
from ...domain.sections import Section
from .sections_panel import section_color
from .widgets import hbox

NO_VIDEO = "Abre un vídeo primero."
NOT_LOADED = "El vídeo aún no se ha cargado: espera un momento y vuelve a marcar el bucle."
MIN_LOOP_S = 0.15                # en modo Libre, como Mayús+arrastrar: un bucle más corto que esto no se crea
# lo que dicen el botón «Marcar bucle», la papelera y la franja vacía según el momento
START_TIPS = {M.FREE: "Marcar el inicio del bucle, donde está la línea de reproducción (B)",
              M.BEATS: "Marcar el inicio del bucle, en el pulso más cercano (B)",
              M.BARS: "Marcar el inicio del bucle, en el compás más cercano (B)"}
END_TIP = "Marcar el final del bucle y guardarlo (B)"
NOTHING_TO_DELETE_TIP = "Nada que borrar: elige un bucle en la franja de la línea de tiempo"
NO_VIDEO_STRIP_HINT = "Abre un vídeo para marcar bucles"


class SectionsController(QObject):
    def __init__(self, win):
        super().__init__(win)
        self.win, self.panel = win, win.sections_panel
        p = self.panel
        p.saveRequested.connect(self.save_loop)
        p.clicked.connect(self.choose); p.activated.connect(self.practice)
        p.prevRequested.connect(lambda: self.step(-1)); p.nextRequested.connect(lambda: self.step(1))
        p.renameRequested.connect(self.rename); p.adjustRequested.connect(self.adjust); p.deleteRequested.connect(self.delete)
        win.bucle_panel.markRequested.connect(self.mark); win.bucle_panel.deleteRequested.connect(self.delete_chosen)
        win.loop_mode_panel.modeChosen.connect(self.set_mode)
        self.choice = M.parse(win.settings.value("loop_mode", M.DEFAULT))     # el modo de los bucles que eligió la persona: se recuerda entre vídeos y sesiones
        self._current: Optional[Section] = None
        self.chosen: Optional[Section] = None      # la sección elegida (borde amarillo en la franja): la que borra la papelera
        self._resize: Optional[dict] = None        # el arrastre de un borde en la franja, mientras dura
        self._mark: Optional[float] = None         # instante en que se marcó el inicio de un bucle con «Marcar bucle» (None: no hay ninguno a medias)

    # ------------------------------------------------------------------ datos
    @property
    def sections(self) -> list[Section]:
        """Todas las secciones por el instante en que empiezan: las de compases (que necesitan la cuadrícula para saber dónde) y las de segundos."""
        a = self.win.analysis
        if not a:
            return []
        edges = self.edges()
        return S.in_order(a.sections, lambda s: self.span_of(s, edges)[0])

    def _gt(self):
        return self.win.timeline.gt

    def edges(self) -> dict:
        return self._gt().bar_edges()

    def span_of(self, s: Section, edges: Optional[dict] = None) -> tuple[float, float]:
        """Dónde empieza y acaba una sección, en segundos. Una de compases sin cuadrícula (o fuera de ella) no tiene sitio: (0, 0)."""
        if s.timed:
            return s.start, s.end
        e = self.edges() if edges is None else edges
        return e.get(s.first, 0.0), e.get(s.last + 1, e.get(s.last, 0.0))

    def start_of(self, s: Section) -> float:
        return self.span_of(s)[0]

    def end_of(self, s: Section) -> float:
        return self.span_of(s)[1]

    def section_at(self, t: float) -> Optional[Section]:
        a = self.win.analysis
        if not a:
            return None
        s = S.section_at_time(a.sections, t)             # una en segundos es más concreta que los compases que la rodean
        if s is not None:
            return s
        pos = self._gt().position_at(t)
        return S.section_at(a.sections, pos.bar if pos is not None and pos.bar >= 1 else None)

    def clash_bars(self, first: int, last: int, ignore: Optional[Section] = None) -> Optional[Section]:
        """La sección con la que chocarían esos compases: una de compases que comparte alguno o una en segundos que cae dentro de ellos."""
        a = self.win.analysis
        found = S.overlapping(a.sections, first, last, ignore)
        if found is not None:
            return found
        e = self.edges()
        if first not in e:
            return None
        t1 = e.get(last + 1, e.get(last))
        return S.overlapping_span([s for s in a.sections if s.timed], e[first], t1, self.span_of, ignore) if t1 is not None else None

    def clash_time(self, t0: float, t1: float, ignore: Optional[Section] = None) -> Optional[Section]:
        """La sección con la que chocaría un tramo en segundos (las de compases cuentan donde la cuadrícula las pone)."""
        return S.overlapping_span(self.sections, t0, t1, self.span_of, ignore)

    def name_at(self, t: float) -> Optional[str]:
        s = self.section_at(t)
        return s.name if s else None

    # ------------------------------------------------------------------ pantalla
    def refresh(self) -> None:
        """Vuelve a pintar la lista, la franja de la línea de tiempo y el estado del botón de guardar."""
        w = self.win
        secs = self.sections
        edges = self.edges()
        w.timeline.set_sections([(*self.span_of(s, edges), s.name, slot) for s, slot in zip(secs, S.color_slots(secs))])   # una sin sitio queda sin ancho: no se dibuja
        self._current = None
        self.panel.set_sections(secs)
        if self.chosen not in secs:                      # borrada, o deshecha su creación
            self.chosen = None
        self._show_chosen()
        if self._mark is not None:                       # un cambio de cuadrícula mueve el compás o el pulso donde se ve el inicio marcado
            w.timeline.set_pending(self._mark_start(self._mark)[0])
        self.highlight(w.orig_pos(), force=True)
        self.update_save_state()

    def highlight(self, t: float, force: bool = False) -> None:
        cur = self.section_at(t) if self.win.analysis else None
        if cur is self._current and not force:
            return
        self._current = cur
        self.panel.mark_current(cur)
        self.win.timeline.set_current_section(self.sections.index(cur) if cur in self.sections else -1)

    def update_save_state(self) -> None:
        """El bucle cambió: se ponen al día el botón de guardarlo como sección y los botones de los bucles."""
        self._update_save_panel()
        self._sync_buttons()

    def _update_save_panel(self) -> None:
        w = self.win
        loop = w.timeline.loop
        if not w.video:
            self.panel.set_save_state(False, "")
        elif not loop:
            self.panel.set_save_state(False, "Marca un bucle (Mayús+arrastrar en la línea de tiempo) para guardarlo como sección.")
        elif self.mode != M.BARS:                        # Libre, Pulsos o sin compases: se guarda entre sus dos instantes
            span = Section.in_seconds("", *self.place(*loop))
            clash = self.clash_time(span.start, span.end)
            text = f"El bucle se guardaría de {S.describe(span).replace('–', ' a ')} ({self._seconds_note()})."
            if clash:
                text += f" Se cruza con «{clash.name}» ({S.describe(clash)})."
            self.panel.set_save_state(True, text)
        else:
            r = S.round_loop(loop, self.edges())
            if r is None:
                self.panel.set_save_state(False, "El bucle no cubre ningún compás completo.")
                return
            clash = self.clash_bars(*r)
            text = f"El bucle se guardaría como {S.describe(Section('', *r))}."
            if clash:
                text += f" Se cruza con «{clash.name}» ({S.describe(clash)})."
            self.panel.set_save_state(True, text)

    # ------------------------------------------------------------------ crear
    def save_loop(self) -> None:
        w = self.win
        loop = w.timeline.loop
        if not (w.video and loop):
            return
        if self.mode == M.BARS:
            r = S.round_loop(loop, self.edges())
            if r is None:
                return
            new, info = Section("", *r), S.describe(Section("", *r)) + f"  ({r[1] - r[0] + 1} compases)"
            clash = self.clash_bars(*r)
        else:                                            # Libre, Pulsos o sin compases: entre los dos instantes del bucle
            if w.duration <= 0:
                return
            new = Section.in_seconds("", *self.place(*loop))
            info = S.describe(new) + f"  ({self._seconds_note()})"
            clash = self.clash_time(new.start, new.end)
        if clash:
            self._warn("No se puede guardar", f"El tramo {S.describe(new)} se cruza con «{clash.name}» ({S.describe(clash)}).\n"
                       "Ajusta el bucle o borra o ajusta esa sección.")
            return
        name = self._ask_name(S.suggested_names(w.analysis.sections if w.analysis else []), "", "Nueva sección", info)
        if not name:
            return
        self._ensure_analysis()
        new.name = name
        w.analysis.sections.append(new)
        w.timeline.loop = None
        w.timeline.update(); w._update_repeat_ui(); w.practice.loop_changed()
        self._changed(f"crear la sección «{name}»")

    def _changed(self, label: str) -> None:
        self.refresh()
        self.win.lyrics.refresh()                 # el panel «Letra» ofrece las secciones; si no se avisa, no se entera de las nuevas
        self.win._save(label)

    # ------------------------------------------------------------------ navegar
    def _go(self, s: Section, loop: bool) -> None:
        w = self.win
        self.cancel_mark()                                   # ir a otra sección es cambiar de bucle: el inicio a medias se descarta
        self.chosen = s
        if loop:
            w.timeline.loop = (self.start_of(s), self.end_of(s))
            w.timeline.update(); w._update_repeat_ui(); w.practice.loop_changed()
            if w.practice.active:
                w.practice.restart_ramp()                    # una sección nueva: la subida vuelve a su primer escalón
        w.seek_orig(self.start_of(s))
        w.timeline.resume_follow()
        self._show_chosen()

    def choose(self, i: int) -> None:
        """Clic en una sección (de la lista o de la franja): la elige e ir a su inicio; en la Práctica, hacerla el bucle."""
        secs = self.sections
        if 0 <= i < len(secs):
            self._go(secs[i], loop=self.win.workmode == "practica")

    def strip_clicked(self, i: int) -> None:
        """Clic en la franja de la línea de tiempo: un bloque se elige como en la lista; un hueco quita la elección."""
        if i < 0:
            if self.win.workmode == "practica" and self.win.timeline.loop:
                self.win._clear_loop()                       # en la Práctica el bucle es lo elegido: un clic en la franja vacía lo quita
            self.chosen = None
            self._show_chosen()
        else:
            self.choose(i)

    def _show_chosen(self) -> None:
        secs = self.sections
        self.win.timeline.set_chosen_section(secs.index(self.chosen) if self.chosen in secs else -1)
        self._sync_buttons()                                 # lo elegido decide si la papelera sirve y qué borraría

    def practice(self, i: int) -> None:
        """Doble clic: practicarla en bucle."""
        secs = self.sections
        if 0 <= i < len(secs):
            self._go(secs[i], loop=True)

    def step(self, direction: int) -> None:
        w = self.win
        if not w.analysis or not self.sections:
            return
        t = w.orig_pos()
        target = (S.next_start(self.sections, t, self.start_of) if direction > 0
                  else S.previous_start(self.sections, t, self.start_of))
        if target is not None:
            self._go(target, loop=w.workmode == "practica" and bool(w.timeline.loop))

    # ------------------------------------------------------------------ editar
    def rename(self, i: int) -> None:
        secs = self.sections
        if not (0 <= i < len(secs)):
            return
        s = secs[i]
        name = self._ask_name(S.suggested_names(secs), s.name, "Renombrar la sección", S.describe(s))
        if name and name != s.name:
            old, s.name = s.name, name
            self._changed(f"renombrar la sección «{old}»")

    def adjust(self, i: int) -> None:
        secs = self.sections
        n = self._gt().bar_count()
        if not (0 <= i < len(secs)):
            return
        s = secs[i]
        if s.timed:
            self.win.status.setText(f"«{s.name}» va en segundos, no en compases: para cambiarla, arrastra los bordes de su bloque en la franja.")
            return
        if n < 1:
            return
        r = self._ask_bars(s, n)
        if r is None or r == (s.first, s.last):
            return
        first, last = r
        clash = self.clash_bars(first, last, ignore=s)
        if clash:
            self._warn("No se puede ajustar", f"Los {S.describe(Section('', first, last))} se cruzan con «{clash.name}» ({S.describe(clash)}).")
            return
        was_loop = self._is_loop(s)
        s.first, s.last = first, last
        if was_loop:                                         # la que se está repitiendo cambia de compases: el bucle la sigue
            w = self.win
            w.timeline.loop = (self.start_of(s), self.end_of(s))
            w.timeline.update(); w._update_repeat_ui(); w.practice.loop_changed()
        self._changed(f"ajustar la sección «{s.name}»")

    def delete(self, i: int) -> None:
        secs = self.sections
        if 0 <= i < len(secs):
            s = secs[i]
            was_loop = self._is_loop(s)
            self.win.analysis.sections.remove(s)
            if was_loop:
                self.win._clear_loop()                       # sin sección no hay nada que repetir
            self._changed(f"borrar la sección «{s.name}»")

    def _is_loop(self, s: Section) -> bool:
        """¿Es esta sección lo que se está repitiendo ahora?"""
        loop = self.win.timeline.loop
        return bool(loop) and abs(loop[0] - self.start_of(s)) < 1e-3 and abs(loop[1] - self.end_of(s)) < 1e-3

    def delete_chosen(self) -> None:
        """La papelera: descarta el inicio de un bucle a medio marcar si lo hay; si no, borra la sección elegida (⌘Z la recupera)."""
        if self._mark is not None:
            self.cancel_mark()
            self.win.status.setText("Inicio del bucle descartado.")
            return
        secs = self.sections
        if self.chosen in secs:
            self.delete(secs.index(self.chosen))
        elif self.win.timeline.loop:                         # un bucle temporal (Mayús+arrastrar): no hay nada guardado que borrar
            self.win._clear_loop()
            self.win.status.setText("Bucle quitado.")

    def release_chosen_loop(self) -> None:
        """Se va a quitar el bucle: si lo que se repetía era la sección elegida, deja de estar elegida."""
        if self.chosen is not None and self._is_loop(self.chosen):
            self.chosen = None
            self._show_chosen()

    def loop_replaced(self) -> None:
        """Otro bucle a mano (Mayús+arrastrar): el inicio marcado a medias se descarta y ninguna sección sigue elegida (lo elegido es el bucle nuevo)."""
        self.cancel_mark()
        self.chosen = None
        self._show_chosen()

    # ------------------------------------------------------------------ alargar o acortar arrastrando un borde
    def _playing(self) -> bool:
        w = self.win
        return w.practice.playing if w.practice.active else w.player.playbackState() == QMediaPlayer.PlayingState

    def begin_resize(self, i: int, side: int) -> None:
        w = self.win
        secs = self.sections
        if not (0 <= i < len(secs)):
            return
        s = secs[i]
        others = [self.span_of(o) for o in secs if o is not s]
        self._resize = {"section": s, "index": i, "side": side, "new": replace(s), "was_loop": self._is_loop(s), "at": w.orig_pos(),
                        "limits": M.resize_limits(self.span_of(s), others, w.duration),
                        "preview": not self._playing()}                  # en pausa, el vídeo enseña por dónde va el borde

    def drag_resize(self, t: float) -> None:
        r = self._resize
        if r is None:
            return
        s, side = r["section"], r["side"]
        if s.timed:
            mode = self.mode
            points = self._beats() if mode == M.BEATS else list(self.edges().values()) if mode == M.BARS else []
            start, end = M.resize_seconds(s.start, s.end, side, t, mode, points, r["limits"], MIN_LOOP_S)
            r["new"] = replace(s, start=start, end=end)
        else:
            first, last = M.resize_bars(s.first, s.last, side, t, self.edges(), r["limits"])
            r["new"] = replace(s, first=first, last=last)
        span = self.span_of(r["new"])
        tl = self.win.timeline
        blocks = list(tl.sections)
        blocks[r["index"]] = (*span, *blocks[r["index"]][2:])
        tl.set_sections(blocks)
        self.win.status.setText(f"«{s.name}»: {S.describe(r['new'])}")
        if r["preview"]:
            self.win.seek_orig(span[side])

    def end_resize(self) -> None:
        r, self._resize = self._resize, None
        if r is None:
            return
        w = self.win
        s, new = r["section"], r["new"]
        changed = new != s
        if changed:
            s.first, s.last, s.start, s.end = new.first, new.last, new.start, new.end
        at = r["at"]
        if changed and r["was_loop"]:                        # la que se está repitiendo: el bucle adopta los extremos nuevos
            a, b = self.span_of(s)
            w.timeline.loop = (a, b)
            w.timeline.update(); w._update_repeat_ui(); w.practice.loop_changed()
            now = w.orig_pos() if not r["preview"] else at
            if not a <= now < b:
                at = a
                if not r["preview"]:
                    w.seek_orig(a)
        if r["preview"]:
            w.seek_orig(at)
        if changed:
            self._changed(f"ajustar la sección «{s.name}»")
        else:
            self.refresh()

    # ------------------------------------------------------------------ el modo de los bucles (PRD 0017, fase 5)
    def has_grid(self) -> bool:
        """¿Hay compases? Las secciones los necesitan, y un análisis donde guardarse."""
        return bool(self.win.analysis) and len(self.edges()) >= 2

    @property
    def mode(self) -> str:
        """El modo de los bucles que de verdad se aplica: el que se eligió, y Libre si el vídeo no tiene cuadrícula."""
        return M.effective(self.choice, self.has_grid())

    def set_mode(self, mode: str) -> None:
        """Elige el modo de los bucles (desde el selector o el menú) y lo recuerda para todos los vídeos. Solo manda sobre los bucles nuevos:
        lo que ya está guardado no cambia, y un inicio marcado a medias se queda donde se marcó (cambia dónde se ve)."""
        self.choice = M.parse(mode)
        self.win.settings.setValue("loop_mode", self.choice)
        if self._mark is not None:
            self.win.timeline.set_pending(self._mark_start(self._mark)[0])
        self.update_save_state()                         # el texto de guardar el bucle, el botón de marcar y el selector dicen lo del modo nuevo

    def sync_mode_views(self) -> None:
        """El selector y las entradas del menú enseñan el modo que de verdad se aplica; sin cuadrícula solo se puede elegir Libre."""
        w = self.win
        mode, grid = self.mode, self.has_grid()
        w.loop_mode_panel.show_state(mode, grid)
        for m, act in getattr(w, "loop_mode_actions", {}).items():            # (el menú se crea después que este controlador)
            act.setChecked(m == mode)
            act.setEnabled(grid or m == M.FREE)

    def _beats(self) -> list[float]:
        """Los pulsos de la cuadrícula que caen dentro del vídeo (la cuadrícula se extiende un compás más allá de cada extremo)."""
        bt = self._gt().beat_times()
        if bt is None:
            return []
        d = self.win.duration
        return [float(t) for t in bt if t >= 0.0 and (d <= 0 or t <= d)]

    def place(self, a: float, b: float) -> tuple[float, float]:
        """Los extremos, en segundos, de un bucle entre las marcas a y b según el modo (la línea de tiempo lo pide mientras se arrastra con Mayús)."""
        mode = self.mode
        return M.snap_loop(mode, a, b, self.edges() if mode == M.BARS else {}, self._beats() if mode == M.BEATS else [])

    def _seconds_note(self) -> str:
        """Cómo se avisa de que el bucle se guardará en segundos (y por qué)."""
        if not self.has_grid():
            return "sin compases: en segundos"
        return "pegado a los pulsos, en segundos" if self.mode == M.BEATS else "en segundos"

    def _mark_start(self, t: float) -> tuple[float, str]:
        """Dónde queda, según el modo, el inicio de un bucle marcado en `t` (donde se dibuja) y lo que se dice en la barra de estado."""
        w, mode = self.win, self.mode
        if mode == M.BARS:
            edges = self.edges()
            r = S.bars_between_marks(t, t, edges)
            if r:
                return edges[r[0]], f"Bucle: empieza en el compás {r[0]}. Marca el final."
        elif mode == M.BEATS:
            at = M.nearest_beat(t, self._beats())
            if at is not None:
                return at, f"Bucle: empieza en {w._fmt(at)}, en el pulso más cercano. Marca el final."
        return t, f"Bucle: empieza en {w._fmt(t)}. Marca el final."

    # ------------------------------------------------------------------ marcar un bucle con dos clics (PRD 0017)
    def can_mark(self) -> tuple[bool, str]:
        """Con un vídeo abierto se puede marcar: el modo de los bucles decide dónde caen las marcas y cómo se guarda el bucle."""
        if not self.win.video:
            return False, NO_VIDEO
        return True, ""

    def mark(self) -> None:
        """«Marcar bucle»: el primer clic marca el inicio, donde lo deja el modo de los bucles respecto a la línea de reproducción; el segundo marca
        el final y guarda el bucle como una sección con nombre automático, que queda elegida y se repite."""
        ok, why = self.can_mark()
        if not ok:
            self.win.status.setText(why)
            return
        t = self.win.orig_pos()
        if self._mark is None:
            self._begin_mark(t)
        else:
            self._finish_mark(t)
        self._sync_buttons()

    def _begin_mark(self, t: float) -> None:
        w = self.win
        if w.timeline.loop:
            w._clear_loop()                                  # se suelta lo que se repitiera: hay que poder llegar hasta donde acaba el nuevo
        self.chosen = None
        self._show_chosen()
        self._mark = t                                       # el instante exacto: el modo decide dónde se ve el inicio (y puede cambiar mientras tanto)
        at, text = self._mark_start(t)
        w.timeline.set_pending(at)
        w.status.setText(text)

    def _finish_mark(self, t1: float) -> None:
        w = self.win
        t0, self._mark = self._mark, None
        w.timeline.set_pending(None)
        r = S.bars_between_marks(t0, t1, self.edges()) if self.mode == M.BARS else None
        if r is None:                                        # Libre, Pulsos o sin compases: el bucle va entre las dos marcas, pegadas o no según el modo
            self._make_loop_in_seconds(*self.place(t0, t1))
            return
        clash = self.clash_bars(*r)
        if clash:
            w.status.setText(f"No se creó el bucle ({S.describe(Section('', *r))}): se cruza con «{clash.name}» ({S.describe(clash)}). "
                             "Bórrala, o marca otros compases.")
            return
        name = S.next_loop_name(w.analysis.sections)
        s = Section(name, *r)
        w.analysis.sections.append(s)
        self._changed(f"crear la sección «{name}»")
        self._go(s, loop=True)                               # queda elegida, se repite y vuelve a su inicio
        w.status.setText(f"«{name}»: {S.describe(s)}. Clic derecho sobre el bloque de la franja para cambiarle el nombre.")

    def _make_loop_in_seconds(self, t0: float, t1: float) -> None:
        """El bucle va entre las dos marcas, en segundos (ya pegadas a los pulsos si el modo es Pulsos), y se guarda como una sección más."""
        w = self.win
        a, b = sorted((t0, t1))
        if b - a < MIN_LOOP_S:
            w.status.setText("No se creó el bucle: las dos marcas están en el mismo instante.")
            return
        if w.duration <= 0:
            w.status.setText(NOT_LOADED)
            return
        clash = self.clash_time(a, b)
        if clash:
            w.status.setText(f"No se creó el bucle ({S.describe(Section.in_seconds('', a, b))}): se cruza con «{clash.name}» ({S.describe(clash)}). "
                             "Bórrala, o marca otro tramo.")
            return
        self._ensure_analysis()
        name = S.next_loop_name(w.analysis.sections)
        s = Section.in_seconds(name, a, b)
        w.analysis.sections.append(s)
        self._changed(f"crear la sección «{name}»")
        self._go(s, loop=True)
        w.status.setText(f"«{name}»: {S.describe(s)}. Clic derecho sobre el bloque de la franja para cambiarle el nombre.")

    def _ensure_analysis(self) -> None:
        """Un vídeo sin analizar no tiene dónde guardar nada: se crea su archivo con solo lo que se guarde (sin rasgueos ni cuadrícula). Analizarlo
        después lo completa sin tocar los bucles."""
        w = self.win
        if w.analysis is None:
            w.analysis = Analysis(str(w.video), w.duration, 0.0)
            w._reset_history()                               # el historial parte de este estado vacío: así se puede deshacer la primera sección

    def cancel_mark(self) -> None:
        """Descarta el inicio marcado, si lo hay: otro bucle, otro modo o vídeo, o la papelera."""
        if self._mark is None:
            return
        self._mark = None
        self.win.timeline.set_pending(None)
        self._sync_buttons()

    def mark_state(self) -> dict:
        """Lo que enseñan los botones de los bucles: si se puede marcar (y qué dice su tooltip: el motivo si no se puede), si el siguiente clic marca el final,
        y qué haría la papelera (descartar el inicio marcado, borrar la sección elegida o quitar un bucle temporal, el de Mayús+arrastrar)."""
        ok, why = self.can_mark()
        pending = self._mark is not None
        if not ok:
            tip = why
        elif pending:
            tip = END_TIP
        else:
            tip = START_TIPS[self.mode]
        chosen = self.chosen if self.chosen in self.sections else None
        if pending:
            can_delete, delete_tip = True, "Descartar el inicio marcado (el bucle no se crea)"
        elif chosen is not None:
            can_delete, delete_tip = True, f"Borrar «{chosen.name}» (⌘Z la recupera)"
        elif self.win.timeline.loop:
            can_delete, delete_tip = True, "Quitar el bucle (L)"
        else:
            can_delete, delete_tip = False, NOTHING_TO_DELETE_TIP
        return {"pending": pending, "can_mark": ok, "tip": tip, "can_delete": can_delete, "delete_tip": delete_tip}

    def _sync_buttons(self) -> None:
        w = self.win
        w.bucle_panel.show_state(**self.mark_state())
        self.sync_mode_views()
        ok, _ = self.can_mark()
        w.timeline.set_strip_hint(None if ok else NO_VIDEO_STRIP_HINT)             # None: el texto de siempre

    # ------------------------------------------------------------------ menú de la franja (clic derecho)
    def build_menu(self, i: int) -> Optional[QMenu]:
        secs = self.sections
        if not (0 <= i < len(secs)):
            return None
        s = secs[i]
        m = QMenu(self.win)
        m.addAction("Renombrar…").triggered.connect(lambda *_: self.rename(self.sections.index(s)))
        if not s.timed:                                      # una en segundos no tiene compases que ajustar
            m.addAction("Ajustar compases…").triggered.connect(lambda *_: self.adjust(self.sections.index(s)))
        m.addAction("Borrar").triggered.connect(lambda *_: self.delete(self.sections.index(s)))
        return m

    def show_menu(self, i: int, pos) -> None:
        """Clic derecho en un bloque de la franja: lo elige (sin ir a él) y abre su menú."""
        m = self.build_menu(i)
        if m is None:
            return
        self.chosen = self.sections[i]
        self._show_chosen()
        self._exec_menu(m, pos)

    # ------------------------------------------------------------------ al cambiar la cuadrícula
    def fit_to_grid(self) -> None:
        """Tras cambiar el tempo o el inicio: las secciones conservan sus compases; si hay menos, se recorta y se avisa."""
        a = self.win.analysis
        n = self._gt().bar_count()
        if not (a and a.sections and n):
            return
        result, clipped, removed = S.fit_to_bars(a.sections, n)
        if not (clipped or removed):
            return
        a.sections = result
        notes = [f"se recortó «{c.name}» hasta el compás {n}" for c in clipped]
        notes += [f"se quitó «{r.name}»: ya no hay {S.describe(r)}" for r in removed]
        self.win.status.setText("Secciones: " + "; ".join(notes) + ".")

    # ------------------------------------------------------------------ diálogos (sustituibles en las pruebas)
    def _warn(self, title: str, text: str) -> None:
        QMessageBox.warning(self.win, title, text)

    def _exec_menu(self, m: QMenu, pos) -> None:
        m.exec(pos)

    def _ask_name(self, suggestions: list[str], text: str, title: str, info: str) -> Optional[str]:
        d = QDialog(self.win); d.setWindowTitle(title)
        v = QVBoxLayout(d)
        v.addWidget(QLabel(info))
        cb = QComboBox(); cb.setEditable(True); cb.addItems(suggestions); cb.setCurrentText(text)
        v.addWidget(cb)
        hint = QLabel("Escribe un nombre o elige uno ya usado (se puede repetir: varios «Estribillo»).")
        hint.setObjectName("hint"); hint.setWordWrap(True); v.addWidget(hint)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); v.addWidget(bb)
        bb.accepted.connect(d.accept); bb.rejected.connect(d.reject)
        if d.exec() == QDialog.Accepted and cb.currentText().strip():
            return cb.currentText().strip()
        return None

    def _ask_bars(self, s: Section, n_bars: int) -> Optional[tuple[int, int]]:
        d = QDialog(self.win); d.setWindowTitle(f"Ajustar «{s.name}»")
        v = QVBoxLayout(d)
        a, b = QSpinBox(), QSpinBox()
        for sp, val in ((a, s.first), (b, s.last)):
            sp.setRange(1, n_bars); sp.setValue(min(val, n_bars))
        a.valueChanged.connect(lambda x: b.setMinimum(x)); b.setMinimum(a.value())
        v.addLayout(hbox(QLabel("Del compás"), a, QLabel("al"), b))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); v.addWidget(bb)
        bb.accepted.connect(d.accept); bb.rejected.connect(d.reject)
        return (a.value(), b.value()) if d.exec() == QDialog.Accepted else None
