"""Los tres iconos del modo de los bucles (Libre, Pulsos, Compases; ver «Modo de los bucles» en CONTEXT.md), en la fila del zoom bajo la línea
de tiempo y a la vista en cualquier modo de la ventana (Mayús+arrastrar vale en todos). Van detrás de una raya vertical que los junta, con «Marcar
bucle» y la papelera, en una misma sección de la fila, aparte de los botones del zoom. Sin texto: el nombre y lo que hace cada modo salen al pasar
el ratón (y en el menú Reproducción ▸ «Modo de los bucles»).

Es una vista: no sabe qué es un bucle ni de dónde sale la cuadrícula. La ventana (`sections.py`) le dice qué modo se aplica y si hay cuadrícula con
`show_state(...)`, y recibe `modeChosen`. Sin cuadrícula, Pulsos y Compases se apagan y se ve elegido Libre, que es lo que se aplica."""
from __future__ import annotations

from PySide6.QtCore import QSize, Signal
from PySide6.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QWidget

from ...domain import loop_modes as M
from .widgets import icon_button

ICONS = {M.FREE: "loop_free", M.BEATS: "loop_beats", M.BARS: "loop_bars"}      # una línea con dos asas, una fila de puntos y rayas de compás


class LoopModePanel(QWidget):
    modeChosen = Signal(str)             # el usuario eligió un modo (uno de `loop_modes.MODES`)

    def __init__(self):
        super().__init__()
        self.separator = QFrame(); self.separator.setObjectName("vsep"); self.separator.setFixedHeight(22)      # la raya del tema, la de la barra de reproducción
        self._group = QButtonGroup(self); self._group.setExclusive(True)
        self.buttons = {}
        lay = QHBoxLayout(self); lay.setContentsMargins(6, 0, 0, 0); lay.setSpacing(2)
        lay.addWidget(self.separator); lay.addSpacing(6)
        for i, m in enumerate(M.MODES):
            b = icon_button(ICONS[m], M.TIPS[m], checkable=True)
            b.setIconSize(QSize(20, 20)); b.setFixedSize(28, 28)                      # como los demás iconos de la fila
            b.setAccessibleName(f"Modo de los bucles: {M.LABELS[m]}")
            self._group.addButton(b, i); lay.addWidget(b); self.buttons[m] = b
        self.buttons[M.DEFAULT].setChecked(True)
        self._group.idClicked.connect(lambda i: self.modeChosen.emit(M.MODES[i]))

    def show_state(self, mode: str, has_grid: bool) -> None:
        """`mode`: el que de verdad se aplica. Sin cuadrícula (`has_grid` falso) solo Libre se puede elegir."""
        self.buttons[mode].setChecked(True)
        for m, b in self.buttons.items():
            usable = has_grid or m == M.FREE
            b.setEnabled(usable)
            b.setToolTip(M.TIPS[m] if usable else M.NO_GRID_TIP)
