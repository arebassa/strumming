"""Control de las secciones de la canción en la ventana: guardar el bucle como sección, navegar, editar y mostrarlas.

Las reglas (redondeo a compases, solapes, vecinas, recorte al cambiar la cuadrícula) están en `domain/sections.py`; aquí solo se
conectan con la ventana, la línea de tiempo y los diálogos. Los diálogos (`_ask_name`, `_ask_bars`, `_warn`) se pueden sustituir en
las pruebas."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QObject
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QLabel, QMessageBox, QSpinBox, QVBoxLayout)

from ...domain import sections as S
from ...domain.sections import Section
from .sections_panel import section_color
from .widgets import hbox


class SectionsController(QObject):
    def __init__(self, win):
        super().__init__(win)
        self.win, self.panel = win, win.sections_panel
        p = self.panel
        p.saveRequested.connect(self.save_loop)
        p.clicked.connect(self.choose); p.activated.connect(self.practice)
        p.prevRequested.connect(lambda: self.step(-1)); p.nextRequested.connect(lambda: self.step(1))
        p.renameRequested.connect(self.rename); p.adjustRequested.connect(self.adjust); p.deleteRequested.connect(self.delete)
        self._current: Optional[Section] = None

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
        w = self.win
        if not w.analysis:
            self.panel.set_save_state(False, "")
            return
        loop = w.timeline.loop
        if not self.edges():
            self.panel.set_save_state(False, "Las secciones necesitan una cuadrícula (compases): calcúlala en el modo Rasgueos.")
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
        if loop:
            w.timeline.loop = (self.start_of(s), self.end_of(s))
            w.timeline.update(); w._update_repeat_ui(); w.practice.loop_changed()
            if w.practice.active:
                w.practice.restart_ramp()                    # una sección nueva: la subida vuelve a su primer escalón
        w.seek_orig(self.start_of(s))
        w.timeline.resume_follow()

    def choose(self, i: int) -> None:
        """Clic en una sección: ir a su inicio; en la Práctica, hacerla el bucle."""
        secs = self.sections
        if 0 <= i < len(secs):
            self._go(secs[i], loop=self.win.workmode == "practica")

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
        s.first, s.last = first, last
        self._changed(f"ajustar la sección «{s.name}»")

    def delete(self, i: int) -> None:
        secs = self.sections
        if 0 <= i < len(secs):
            s = secs[i]
            self.win.analysis.sections.remove(s)
            self._changed(f"borrar la sección «{s.name}»")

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
