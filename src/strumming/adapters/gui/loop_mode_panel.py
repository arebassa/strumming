"""«Bucles: Libre | Pulsos | Compases»: el selector del modo de los bucles (ver «Modo de los bucles» en CONTEXT.md), en la fila del zoom bajo la línea
de tiempo, a la vista en cualquier modo de la ventana (Mayús+arrastrar vale en todos).

Es una vista: no sabe qué es un bucle ni de dónde sale la cuadrícula. La ventana (`sections.py`) le dice qué modo se aplica y si hay cuadrícula con
`show_state(...)`, y recibe `modeChosen`. Sin cuadrícula, Pulsos y Compases se apagan y se ve elegido Libre, que es lo que se aplica."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from ...domain import loop_modes as M
from .widgets import segmented

LABEL_TIP = ("Cómo se colocan los bucles nuevos (el de «Marcar bucle», el de Mayús+arrastrar y «Guardar el bucle como sección…»): "
             "libres, pegados a los pulsos o pegados a los compases.")


class LoopModePanel(QWidget):
    modeChosen = Signal(str)             # el usuario eligió un modo (uno de `loop_modes.MODES`)

    def __init__(self):
        super().__init__()
        self.label = QLabel("Bucles:"); self.label.setToolTip(LABEL_TIP)
        self._group, buttons, row = segmented([M.LABELS[m] for m in M.MODES], compact=True, stretch=False)
        self.buttons = dict(zip(M.MODES, buttons))
        lay = QHBoxLayout(self); lay.setContentsMargins(10, 0, 10, 0); lay.setSpacing(6)
        lay.addWidget(self.label); lay.addLayout(row)
        for m, b in self.buttons.items():
            b.setToolTip(M.TIPS[m]); b.setAccessibleName(f"Modo de los bucles: {M.LABELS[m]}")
        self._group.idClicked.connect(lambda i: self.modeChosen.emit(M.MODES[i]))

    def show_state(self, mode: str, has_grid: bool) -> None:
        """`mode`: el que de verdad se aplica. Sin cuadrícula (`has_grid` falso) solo Libre se puede elegir."""
        self.buttons[mode].setChecked(True)
        for m, b in self.buttons.items():
            usable = has_grid or m == M.FREE
            b.setEnabled(usable)
            b.setToolTip(M.TIPS[m] if usable else M.NO_GRID_TIP)
