"""Control de las secciones de la canción en la ventana: guardar el bucle como sección, marcar un bucle con dos clics, navegar, editar y mostrarlas.

Las reglas (redondeo a compases, solapes, vecinas, recorte al cambiar la cuadrícula) están en `domain/sections.py`; aquí solo se
conectan con la ventana, la línea de tiempo y los diálogos. Los diálogos (`_ask_name`, `_ask_bars`, `_warn`) se pueden sustituir en
las pruebas."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QObject
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QLabel, QMenu, QMessageBox, QSpinBox, QVBoxLayout)

from ...domain import sections as S
from ...domain.sections import Section
from .sections_panel import section_color
from .widgets import hbox

NEEDS_GRID = "Las secciones necesitan una cuadrícula (compases): calcúlala en el modo Rasgueos."
NO_VIDEO = "Abre un vídeo primero."
MIN_FREE_LOOP_S = 0.15           # como Mayús+arrastrar: un bucle más corto que esto no se crea
# lo que dicen el botón «Marcar bucle», la papelera y la franja vacía según el momento
START_TIP = "Marcar el inicio del bucle, en el compás más cercano (B)"
END_TIP = "Marcar el final del bucle y guardarlo como sección (B)"
FREE_START_TIP = "Marcar el inicio del bucle (B). Sin cuadrícula (compases) el bucle es libre y no se guarda"
FREE_END_TIP = "Marcar el final del bucle (B)"
NOTHING_TO_DELETE_TIP = "Nada que borrar: elige un bucle en la franja de la línea de tiempo"
FREE_STRIP_HINT = "Sin cuadrícula (compases) el bucle es libre y no se guarda: márcalo con el botón «Marcar bucle» de abajo o con la tecla B"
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
        self._current: Optional[Section] = None
        self.chosen: Optional[Section] = None      # la sección elegida (borde amarillo en la franja): la que borra la papelera
        self._mark: Optional[float] = None         # instante en que se marcó el inicio de un bucle con «Marcar bucle» (None: no hay ninguno a medias)

    # ------------------------------------------------------------------ datos
    @property
    def sections(self) -> list[Section]:
        a = self.win.analysis
        return S.ordered(a.sections) if a else []

    def _gt(self):
        return self.win.timeline.gt

    def edges(self) -> dict:
        return self._gt().bar_edges()

    def start_of(self, s: Section) -> float:
        return self.edges().get(s.first, 0.0)

    def end_of(self, s: Section) -> float:
        e = self.edges()
        return e.get(s.last + 1, e.get(s.last, 0.0))

    def section_at(self, t: float) -> Optional[Section]:
        pos = self._gt().position_at(t)
        return S.section_at(self.win.analysis.sections, pos.bar if pos is not None and pos.bar >= 1 else None) if self.win.analysis else None

    def name_at(self, t: float) -> Optional[str]:
        s = self.section_at(t)
        return s.name if s else None

    # ------------------------------------------------------------------ pantalla
    def refresh(self) -> None:
        """Vuelve a pintar la lista, la franja de la línea de tiempo y el estado del botón de guardar."""
        w = self.win
        secs = self.sections
        edges = self.edges()
        w.timeline.set_sections([(edges.get(s.first, 0.0), edges.get(s.last + 1, edges.get(s.last, 0.0)), s.name, slot)
                                 for s, slot in zip(secs, S.color_slots(secs)) if s.first in edges])
        self._current = None
        self.panel.set_sections(secs)
        if self.chosen not in secs:                      # borrada, o deshecha su creación
            self.chosen = None
        self._show_chosen()
        if self._mark is not None:                       # un cambio de cuadrícula mueve el borde de compás donde se ve el inicio marcado
            r = S.bars_between_marks(self._mark, self._mark, edges) if self.has_grid() else None
            w.timeline.set_pending(edges[r[0]] if r else self._mark)         # (sin cuadrícula, donde se marcó)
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
        if not w.analysis:
            self.panel.set_save_state(False, "")
            return
        loop = w.timeline.loop
        if not self.edges():
            self.panel.set_save_state(False, NEEDS_GRID)
        elif not loop:
            self.panel.set_save_state(False, "Marca un bucle (Mayús+arrastrar en la línea de tiempo) para guardarlo como sección.")
        else:
            r = S.round_loop(loop, self.edges())
            if r is None:
                self.panel.set_save_state(False, "El bucle no cubre ningún compás completo.")
                return
            clash = S.overlapping(w.analysis.sections, *r)
            text = f"El bucle se guardaría como {S.describe(Section('', *r))}."
            if clash:
                text += f" Se cruza con «{clash.name}» ({S.describe(clash)})."
            self.panel.set_save_state(True, text)

    # ------------------------------------------------------------------ crear
    def save_loop(self) -> None:
        w = self.win
        loop = w.timeline.loop
        if not (w.analysis and loop and self.edges()):
            return
        r = S.round_loop(loop, self.edges())
        if r is None:
            return
        clash = S.overlapping(w.analysis.sections, *r)
        if clash:
            self._warn("No se puede guardar", f"Los {S.describe(Section('', *r))} se cruzan con «{clash.name}» ({S.describe(clash)}).\n"
                       "Ajusta el bucle o borra o ajusta esa sección.")
            return
        name = self._ask_name(S.suggested_names(w.analysis.sections), "", "Nueva sección", S.describe(Section("", *r)) + f"  ({r[1] - r[0] + 1} compases)")
        if not name:
            return
        w.analysis.sections.append(Section(name, *r))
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
        if not (0 <= i < len(secs)) or n < 1:
            return
        s = secs[i]
        r = self._ask_bars(s, n)
        if r is None or r == (s.first, s.last):
            return
        first, last = r
        clash = S.overlapping(self.win.analysis.sections, first, last, ignore=s)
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
        elif self.win.timeline.loop:                         # un bucle libre (Mayús+arrastrar, o marcado sin cuadrícula): no hay nada guardado que borrar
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

    # ------------------------------------------------------------------ marcar un bucle con dos clics (PRD 0017)
    def has_grid(self) -> bool:
        """¿Hay compases? Las secciones los necesitan, y un análisis donde guardarse."""
        return bool(self.win.analysis) and len(self.edges()) >= 2

    def can_mark(self) -> tuple[bool, str]:
        """Con un vídeo abierto se puede marcar: con cuadrícula el bucle es una sección y sin ella (o sin análisis) es un bucle libre."""
        if not self.win.video:
            return False, NO_VIDEO
        return True, ""

    def mark(self) -> None:
        """«Marcar bucle»: el primer clic marca el inicio, en el compás más cercano a la línea de reproducción; el segundo marca el final y
        guarda el bucle como una sección con nombre automático, que queda elegida y se repite."""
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
        self._mark = t
        if self.has_grid():
            edges = self.edges()
            first = S.bars_between_marks(t, t, edges)[0]
            w.timeline.set_pending(edges[first])
            w.status.setText(f"Bucle: empieza en el compás {first}. Marca el final.")
        else:                                                # sin cuadrícula el bucle es libre: el inicio queda donde se marcó
            w.timeline.set_pending(t)
            w.status.setText(f"Bucle libre: empieza en {w._fmt(t)}. Marca el final.")

    def _finish_mark(self, t1: float) -> None:
        w = self.win
        t0, self._mark = self._mark, None
        w.timeline.set_pending(None)
        r = S.bars_between_marks(t0, t1, self.edges()) if self.has_grid() else None
        if r is None:
            self._make_free_loop(t0, t1)
            return
        clash = S.overlapping(w.analysis.sections, *r)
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

    def _make_free_loop(self, t0: float, t1: float) -> None:
        """Sin cuadrícula no hay compases a los que redondear ni sección donde guardar: el bucle queda libre, entre las dos marcas, y se repite."""
        w = self.win
        a, b = sorted((t0, t1))
        if b - a < MIN_FREE_LOOP_S:
            w.status.setText("No se creó el bucle: las dos marcas están en el mismo instante.")
            return
        w.timeline.loop = (a, b)
        w.timeline.update(); w._update_repeat_ui(); w.practice.loop_changed()
        if w.practice.active:
            w.practice.restart_ramp()                        # un bucle nuevo: la subida vuelve a su primer escalón
        self.update_save_state()
        w.seek_orig(a)
        w.timeline.resume_follow()
        w.status.setText(f"Bucle libre de {w._fmt(a)} a {w._fmt(b)}. Sin cuadrícula (compases) no se guarda como sección.")

    def cancel_mark(self) -> None:
        """Descarta el inicio marcado, si lo hay: otro bucle, otro modo o vídeo, o la papelera."""
        if self._mark is None:
            return
        self._mark = None
        self.win.timeline.set_pending(None)
        self._sync_buttons()

    def mark_state(self) -> dict:
        """Lo que enseñan los botones de los bucles: si se puede marcar (y qué dice su tooltip: el motivo si no se puede), si el siguiente clic marca el final,
        y qué haría la papelera (descartar el inicio marcado, borrar la sección elegida o quitar un bucle libre)."""
        ok, why = self.can_mark()
        pending = self._mark is not None
        grid = self.has_grid()
        if not ok:
            tip = why
        elif pending:
            tip = END_TIP if grid else FREE_END_TIP
        else:
            tip = START_TIP if grid else FREE_START_TIP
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
        ok, _ = self.can_mark()
        w.timeline.set_strip_hint(None if ok and self.has_grid() else (FREE_STRIP_HINT if ok else NO_VIDEO_STRIP_HINT))     # None: el texto de siempre

    # ------------------------------------------------------------------ menú de la franja (clic derecho)
    def build_menu(self, i: int) -> Optional[QMenu]:
        secs = self.sections
        if not (0 <= i < len(secs)):
            return None
        s = secs[i]
        m = QMenu(self.win)
        m.addAction("Renombrar…").triggered.connect(lambda *_: self.rename(self.sections.index(s)))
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
