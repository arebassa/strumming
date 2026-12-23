"""Superposición sobre el vídeo (metrónomo y acordes): configuración, dibujo y ventana de ajustes."""
from __future__ import annotations

from dataclasses import dataclass, fields, replace
from typing import Optional

from ...domain.chord_reading import ChordInfo  # noqa: F401  (se reexporta: antes vivía aquí)
from ...domain.chord_template import DEFAULT as DEFAULT_TEMPLATE, DEFAULTS as TEMPLATE_DEFAULTS, ELEMENT_TAGS, split_legacy, unknown_tags, unpaired_brackets
from ...domain.overlay_overrides import BLOCKS, PER_SONG, differences, flatten
from .chord_overlay import (SUBDIVISION_MODES, boxes as chord_boxes, layout as chord_layout, paint_chord_overlay, paint_guides,  # noqa: F401
                            song_of)
from ...domain.video_zoom import WHOLE, Zoom, rubber_rect
from PySide6.QtCore import QPointF, QRectF, QSettings, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QFont, QFontMetricsF, QGuiApplication, QImage, QPainter, QPainterPath, QPen, QTransform
from PySide6.QtMultimediaWidgets import QGraphicsVideoItem
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QColorDialog, QDialog, QFormLayout, QGraphicsItem, QGraphicsRectItem, QGraphicsScene,
                               QComboBox, QGraphicsView, QGridLayout, QHBoxLayout, QLabel, QPushButton, QPlainTextEdit, QSizePolicy, QSlider,
                               QTabWidget, QToolTip, QVBoxLayout, QWidget, QFrame)

ANCHORS = ["top-left", "top-center", "top-right",
           "middle-left", "middle-center", "middle-right",
           "bottom-left", "bottom-center", "bottom-right"]
ANCHOR_ARROWS = ["↖", "↑", "↗", "←", "•", "→", "↙", "↓", "↘"]
SUB_NAMES = {1: [""], 2: ["", "y"], 3: ["", "y", "a"], 4: ["", "e", "y", "a"]}
TOOLBAR_MODES = {"always": "Siempre visible", "hover": "Al mover el ratón", "never": "Oculta"}
FLASH_S = 0.18


@dataclass
class OverlayConfig:
    enabled: bool = True
    anchor: str = "top-left"
    size: int = 100            # % (100 = texto de ~5 % del alto del vídeo)
    opacity: int = 90          # %
    margin: int = 3            # % del alto del vídeo
    metro_x: float = -1.0      # posición libre del metrónomo (0–1 del espacio disponible); -1 = la que dice `anchor`
    metro_y: float = -1.0
    chord_x: float = -1.0      # ídem para los acordes
    chord_y: float = -1.0
    show_bar: bool = True
    show_beat: bool = True
    show_sub: bool = False
    show_dots: bool = False
    flash: bool = True
    background: bool = True
    text_color: str = "#ffffff"
    flash_color: str = "#2d7dff"
    accent_color: str = "#ffb000"   # primer pulso del compás
    toolbar: str = "hover"          # barra de botones: always | hover | never
    chord_enabled: bool = True      # acordes sobre el vídeo
    chord_anchor: str = "top-right"
    chord_flash: bool = True        # destello en cada cambio de acorde
    chord_next: bool = False        # mostrar el acorde siguiente y los pulsos que faltan
    chord_bar: bool = False         # mostrar todos los acordes del compás (el actual destacado) en vez de solo el actual
    chord_template: str = DEFAULT_TEMPLATE      # el texto del acorde actual, con {etiquetas}: la primera línea va grande y las demás pequeñas
    chord_show_current: bool = True # el acorde actual
    chord_beats: bool = False       # los pulsos que faltan
    chord_next_template: str = TEMPLATE_DEFAULTS["next"]
    chord_beats_template: str = TEMPLATE_DEFAULTS["beats"]
    chord_template_original: str = ""           # la plantilla única de antes, si no se pudo repartir sola
    chord_next_side: str = "right"  # dónde va el siguiente: right | left | up | down
    chord_beats_with: str = "next"  # a qué acorde van pegados los pulsos: next | current
    chord_arrow: bool = True        # flecha del actual al siguiente
    chord_next_scale: int = 80      # % del tamaño del acorde actual
    chord_beats_scale: int = 60
    chord_row_size: int = 100       # % (la fila del compás)
    chord_row_x: float = -1.0       # centro de la fila cuando va suelta (0–1 del vídeo)
    chord_row_y: float = -1.0
    chord_row_joined: bool = True   # unida al grupo (debajo, o encima si no cabe)
    chord_bars: int = 1             # compases visibles en la fila: el que suena y los que vienen (1–4)
    chord_subdivisions: str = "changes"         # marcas de subdivisión en la línea: none | all | changes
    chord_beat_mark: bool = True    # subrayado del pulso que suena
    chord_color: str = "#b05cff"
    # aspecto propio de los acordes (el del metrónomo son size, opacity, margin, background y text_color)
    chord_size: int = 100
    chord_opacity: int = 90
    chord_margin: int = 3
    chord_background: bool = True
    chord_text_color: str = "#ffffff"
    # etiqueta de velocidad (tercer elemento): se ve si la velocidad no es 100 %, o siempre con `speed_always`
    speed_enabled: bool = True
    speed_anchor: str = "bottom-right"
    speed_x: float = -1.0
    speed_y: float = -1.0
    speed_always: bool = False      # mostrarla también a velocidad normal (100 %)
    speed_pending: bool = True      # avisar de la velocidad pedida que aún no se ha aplicado («100 % → 60 %»; solo en pantalla)
    speed_color: str = "#f0a020"    # color cuando la velocidad no es 100 %
    speed_size: int = 100
    speed_opacity: int = 90
    speed_margin: int = 3
    speed_background: bool = True
    speed_text_color: str = "#ffffff"
    # nombre de la sección (cuarto elemento): se ve mientras suena una sección, aunque el metrónomo esté oculto
    show_section: bool = True
    section_anchor: str = "top-center"
    section_x: float = -1.0
    section_y: float = -1.0
    section_size: int = 100
    section_opacity: int = 90
    section_margin: int = 3
    section_background: bool = True
    section_text_color: str = "#ffffff"

    LOOK = ("size", "opacity", "margin", "background", "text_color")

    def look(self, which: str, name: str):
        """Ajuste de aspecto de «metro», «chord», «speed» o «section» (tamaño, opacidad, margen, fondo o color del texto)."""
        return getattr(self, PREFIX[which] + name)

    base = None                      # con una canción abierta: los valores globales de lo que puede ser propio de ella (no es un campo)

    @property
    def bound(self) -> bool:
        return self.base is not None

    def bind(self, overrides: Optional[dict]) -> None:
        """Pasa a ser lo efectivo para esta canción (global + sus diferencias); con None, vuelve a lo global."""
        if self.base is not None:
            for f, v in self.base.items():
                setattr(self, f, v)
            self.base = None
        if overrides is None:
            return
        self.base = {f: getattr(self, f) for f in PER_SONG}
        for f, v in flatten(overrides).items():
            if type(v) is type(self.base[f]) or isinstance(self.base[f], float) and isinstance(v, int):
                setattr(self, f, v)

    def overrides(self) -> dict:
        return differences({f: getattr(self, f) for f in PER_SONG}, self.base) if self.base is not None else {}

    def own_blocks(self) -> tuple:
        """Los bloques que esta canción tiene distintos de lo global."""
        return tuple(b for b, names in BLOCKS.items() if self.base is not None and any(getattr(self, f) != self.base[f] for f in names))

    def restore_block(self, block: str) -> None:
        for f in BLOCKS[block]:
            if self.base is not None:
                setattr(self, f, self.base[f])

    def make_default(self) -> None:
        """Lo de esta canción pasa a ser lo global."""
        if self.base is not None:
            self.base = {f: getattr(self, f) for f in PER_SONG}

    def save(self, st: Optional[QSettings] = None):
        """Guarda la configuración global (lo propio de la canción abierta no entra: se guarda con ella)."""
        st = st or QSettings()
        for f in fields(self):
            value = self.base[f.name] if self.base is not None and f.name in self.base else getattr(self, f.name)
            st.setValue("overlay/" + f.name, value)

    @classmethod
    def load(cls, st: Optional[QSettings] = None) -> "OverlayConfig":
        st = st or QSettings()
        c = cls()
        for f in fields(cls):
            d = getattr(c, f.name)
            key = "overlay/" + f.name
            if f.name.startswith("chord_") and f.name[6:] in cls.LOOK and not st.contains(key):
                d = getattr(c, f.name[6:])                    # ajustes antiguos: los acordes heredan el aspecto que tenían
            v = st.value(key, d, type=type(d))
            if f.name in ("anchor", "chord_anchor", "speed_anchor", "section_anchor") and v not in ANCHORS:
                v = d
            setattr(c, f.name, v)
        if c.toolbar not in TOOLBAR_MODES:
            c.toolbar = "hover"
        c.size = min(max(c.size, 30), 400); c.opacity = min(max(c.opacity, 10), 100)
        c.margin = min(max(c.margin, 0), 15)
        c.chord_size = min(max(c.chord_size, 30), 400); c.chord_opacity = min(max(c.chord_opacity, 10), 100)
        c.chord_margin = min(max(c.chord_margin, 0), 15)
        c.chord_row_size = min(max(c.chord_row_size, 30), 400)
        c.chord_bars = min(max(c.chord_bars, 1), 4)
        c.chord_next_scale = min(max(c.chord_next_scale, 30), 200); c.chord_beats_scale = min(max(c.chord_beats_scale, 30), 200)
        if c.chord_next_side not in SIDES:
            c.chord_next_side = "right"
        if c.chord_beats_with not in BEATS_WITH:
            c.chord_beats_with = "next"
        if c.chord_subdivisions not in SUBDIVISION_MODES:
            c.chord_subdivisions = "changes"
        for n in ("chord_row_x", "chord_row_y"):
            v = getattr(c, n)
            setattr(c, n, v if 0.0 <= v <= 1.0 else -1.0)
        if not st.contains("overlay/chord_beats") and st.contains("overlay/chord_next"):        # antes era un solo interruptor
            c.chord_beats = c.chord_next
        if st.contains("overlay/chord_template") and not st.contains("overlay/chord_next_template"):    # y una sola plantilla
            current, nxt, beats, mixed = split_legacy(c.chord_template)
            if mixed:
                c.chord_template_original = c.chord_template
            c.chord_template, c.chord_next_template, c.chord_beats_template = current, nxt, beats
        c.speed_size = min(max(c.speed_size, 30), 400); c.speed_opacity = min(max(c.speed_opacity, 10), 100)
        c.speed_margin = min(max(c.speed_margin, 0), 15)
        c.section_size = min(max(c.section_size, 30), 400); c.section_opacity = min(max(c.section_opacity, 10), 100)
        c.section_margin = min(max(c.section_margin, 0), 15)
        for n in ("metro_x", "metro_y", "chord_x", "chord_y", "speed_x", "speed_y", "section_x", "section_y"):
            v = getattr(c, n)
            setattr(c, n, v if 0.0 <= v <= 1.0 else -1.0)
        for a, b in (("metro_x", "metro_y"), ("chord_x", "chord_y"), ("speed_x", "speed_y"), ("section_x", "section_y")):      # o las dos coordenadas, o ninguna
            if getattr(c, a) < 0 or getattr(c, b) < 0:
                setattr(c, a, -1.0); setattr(c, b, -1.0)
        return c


PREFIX = {"metro": "", "chord": "chord_", "speed": "speed_", "section": "section_"}           # prefijo de los campos de aspecto de cada elemento
POS_FIELDS = {"metro": ("metro_x", "metro_y", "anchor"), "chord": ("chord_x", "chord_y", "chord_anchor"),
              "speed": ("speed_x", "speed_y", "speed_anchor"), "section": ("section_x", "section_y", "section_anchor")}


def anchor_xy(anchor: str) -> tuple[float, float]:
    return ({"left": 0.0, "center": 0.5, "right": 1.0}[anchor.split("-")[1]],
            {"top": 0.0, "middle": 0.5, "bottom": 1.0}[anchor.split("-")[0]])


def element_xy(cfg: OverlayConfig, which: str) -> tuple[float, float]:
    """Posición (0–1, 0–1) de «metro», «chord», «speed» o «section»: la libre si se ha arrastrado, o la de su ancla."""
    fx, fy, fa = POS_FIELDS[which]
    x, y = getattr(cfg, fx), getattr(cfg, fy)
    if x >= 0 and y >= 0:
        return x, y
    return anchor_xy(getattr(cfg, fa))


def place_box(video: QRectF, cfg: OverlayConfig, which: str, w: float, h: float) -> QRectF:
    m = video.height() * cfg.look(which, "margin") / 100
    ax, ay = element_xy(cfg, which)
    return QRectF(video.x() + m + ax * max(0.0, video.width() - 2 * m - w),
                  video.y() + m + ay * max(0.0, video.height() - 2 * m - h), w, h)


def xy_from_topleft(video: QRectF, cfg: OverlayConfig, which: str, w: float, h: float, x: float,
                    y: float) -> tuple[float, float]:
    """Inversa de `place_box`: de la esquina superior izquierda del recuadro a (0–1, 0–1), limitado al vídeo."""
    m = video.height() * cfg.look(which, "margin") / 100
    fw, fh = video.width() - 2 * m - w, video.height() - 2 * m - h
    ax = (x - video.x() - m) / fw if fw > 1 else 0.0
    ay = (y - video.y() - m) / fh if fh > 1 else 0.0
    return min(max(ax, 0.0), 1.0), min(max(ay, 0.0), 1.0)


def overlay_text(cfg: OverlayConfig, pos, subs: int) -> str:
    parts = []
    if cfg.show_bar:
        parts.append(f"Compás {pos.bar}" if pos.bar >= 1 else "Compás –")
    if cfg.show_beat:
        sub = SUB_NAMES.get(subs, [""] * subs)[pos.sub] if cfg.show_sub else ""
        parts.append(f"Pulso {pos.beat}" + (f" {sub}" if sub else ""))
    elif cfg.show_sub and pos.sub:
        parts.append(SUB_NAMES.get(subs, [""] * subs)[pos.sub])
    return "  ·  ".join(parts)


def paint_section_overlay(p: QPainter, video: QRectF, cfg: OverlayConfig, pos) -> Optional[QRectF]:
    """Rótulo con el nombre de la sección que suena (si la hay)."""
    name = getattr(pos, "section", None) if pos is not None else None
    if not cfg.show_section or not name:
        return None
    op = cfg.section_opacity / 100
    fs = max(8.0, video.height() * 0.05 * cfg.section_size / 100)
    font = QFont("Helvetica Neue"); font.setBold(True); font.setPixelSize(int(fs))
    fm = QFontMetricsF(font)
    pad = fs * 0.45
    w, h = fm.horizontalAdvance(name) + 2 * pad, fm.height() + 2 * pad
    box = place_box(video, cfg, "section", w, h)
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    if cfg.section_background:
        p.setPen(Qt.NoPen)
        p.setBrush(_col("#000000", 0.55 * op))
        p.drawRoundedRect(box, fs * 0.4, fs * 0.4)
    p.setFont(font); p.setPen(QPen(_col(cfg.section_text_color, op)))
    p.drawText(box, Qt.AlignCenter, name)
    p.restore()
    return box


def _col(hexstr: str, alpha: float) -> QColor:
    c = QColor(hexstr)
    c.setAlphaF(max(0.0, min(1.0, alpha)))
    return c


def paint_overlay(p: QPainter, video: QRectF, cfg: OverlayConfig, pos, beats: int, subs: int) -> Optional[QRectF]:
    """Dibuja el HUD dentro del rectángulo `video`; devuelve el rectángulo ocupado."""
    if not cfg.enabled or pos is None:
        return None
    text = overlay_text(cfg, pos, subs)
    if not text and not cfg.show_dots:
        return None
    fs = max(8.0, video.height() * 0.05 * cfg.size / 100)
    font = QFont("Helvetica Neue"); font.setBold(True); font.setPixelSize(int(fs))
    fm = QFontMetricsF(font)
    pad = fs * 0.45
    dot = fs * 0.55
    gap = dot * 0.5
    tw = fm.horizontalAdvance(text) if text else 0.0
    dots_w = beats * dot + (beats - 1) * gap if cfg.show_dots else 0.0
    w = max(tw, dots_w) + 2 * pad
    h = 2 * pad + (fm.height() if text else 0.0) + (dot + (pad * 0.6 if text else 0.0) if cfg.show_dots else 0.0)
    box = place_box(video, cfg, "metro", w, h)
    op = cfg.opacity / 100
    accent = pos.beat == 1
    on_beat = pos.sub == 0 and cfg.flash
    k = max(0.0, 1.0 - pos.since / FLASH_S) if on_beat else 0.0
    flash = cfg.accent_color if accent else cfg.flash_color
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    if cfg.background:
        p.setPen(Qt.NoPen)
        p.setBrush(_col("#000000", 0.55 * op))
        p.drawRoundedRect(box, fs * 0.4, fs * 0.4)
    if k > 0:
        p.setPen(Qt.NoPen)
        p.setBrush(_col(flash, 0.85 * k * op))
        p.drawRoundedRect(box, fs * 0.4, fs * 0.4)
    y = box.y() + pad
    if text:
        p.setFont(font)
        p.setPen(QPen(_col(cfg.accent_color if (accent and pos.sub == 0) else cfg.text_color, op)))
        p.drawText(QRectF(box.x(), y, box.width(), fm.height()), Qt.AlignCenter, text)
        y += fm.height() + pad * 0.6
    if cfg.show_dots:
        x = box.x() + (box.width() - dots_w) / 2
        for b in range(1, beats + 1):
            cur = b == pos.beat
            col = cfg.accent_color if b == 1 else cfg.text_color
            p.setPen(QPen(_col(col, op), max(1.0, dot * 0.12)))
            p.setBrush(_col(col, op) if cur else Qt.NoBrush)
            p.drawEllipse(QRectF(x, y, dot, dot))
            x += dot + gap
    p.restore()
    return box


@dataclass
class SpeedInfo:
    value: float                         # velocidad con la que suena ahora (1,0 = normal)
    pending: Optional[float] = None      # velocidad pedida y aún sin aplicar (solo en pantalla), o None
    note: Optional[str] = None           # texto extra junto a la velocidad (p. ej. «escalón 2/5»)


def speed_pct(v: float) -> str:
    return f"{round(v * 100)} %"


def speed_text(cfg: OverlayConfig, info: Optional[SpeedInfo]) -> Optional[str]:
    """Texto de la etiqueta de velocidad, o None si no hay que dibujarla (velocidad normal sin «mostrar siempre» ni aviso)."""
    if info is None:
        return None
    pend = info.pending if (cfg.speed_pending and info.pending is not None) else None
    if abs(info.value - 1.0) < 1e-6 and not cfg.speed_always and pend is None and not info.note:
        return None
    return speed_pct(info.value) + (f"  →  {speed_pct(pend)}" if pend is not None else "") + (f"  ·  {info.note}" if info.note else "")


def paint_speed_overlay(p: QPainter, video: QRectF, cfg: OverlayConfig, info: Optional[SpeedInfo]) -> Optional[QRectF]:
    """Etiqueta con la velocidad (p. ej. «60 %»), en color si no es la normal."""
    if not cfg.speed_enabled:
        return None
    text = speed_text(cfg, info)
    if text is None:
        return None
    op = cfg.speed_opacity / 100
    fs = max(8.0, video.height() * 0.05 * cfg.speed_size / 100)
    font = QFont("Helvetica Neue"); font.setBold(True); font.setPixelSize(int(fs))
    fm = QFontMetricsF(font)
    pad = fs * 0.45
    w, h = fm.horizontalAdvance(text) + 2 * pad, fm.height() + 2 * pad
    box = place_box(video, cfg, "speed", w, h)
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    slow = abs(info.value - 1.0) > 1e-6
    col = cfg.speed_color if slow else cfg.speed_text_color
    if cfg.speed_background:
        p.setPen(QPen(_col(col, 0.9 * op), max(1.0, fs * 0.05)) if slow else Qt.NoPen)
        p.setBrush(_col("#000000", 0.55 * op))
        p.drawRoundedRect(box, fs * 0.4, fs * 0.4)
    p.setFont(font); p.setPen(QPen(_col(col, op)))
    p.drawText(box, Qt.AlignCenter, text)
    p.restore()
    return box


from ...domain.grid import BeatPosition  # noqa: E402


def next_flags(cfg, nxt) -> dict:
    """La casilla «Acorde siguiente» de exportar manda en el siguiente y en sus pulsos; si no se ha cambiado, cada uno como está en los ajustes."""
    if nxt is None or nxt == (cfg.chord_next or cfg.chord_beats):
        return {}
    return {"chord_next": nxt, "chord_beats": nxt}


def export_config(cfg: "OverlayConfig", *, metro: bool, chords: bool, nxt=None, speed_label=None, section=None) -> "OverlayConfig":
    """La configuración con la que se exporta: la de pantalla con las casillas del diálogo (None = como esté)."""
    return replace(cfg, enabled=metro, chord_enabled=chords, **next_flags(cfg, nxt),
                   speed_enabled=cfg.speed_enabled if speed_label is None else speed_label,
                   show_section=cfg.show_section if section is None else section)


def other_boxes(cfg: OverlayConfig, width: float, height: float, analysis) -> dict:
    """El sitio que pueden llegar a ocupar el metrónomo, la velocidad y la sección, para avisar de solapes: {nombre: Rect}."""
    from ...domain.overlay_layout import Rect
    video = QRectF(0, 0, width, height)
    scratch = QImage(2, 2, QImage.Format_ARGB32)
    p = QPainter(scratch)
    try:
        pos = BeatPosition(bar=188, beat=8, sub=1, k=0, since=99.0, phase=0.0)
        names = [s.name for s in (analysis.sections if analysis else [])]
        boxes = {"metro": paint_overlay(p, video, cfg, pos, analysis.grid.beats_per_bar if analysis and analysis.grid else 4,
                                        analysis.grid.subdivisions if analysis and analysis.grid else 2) if analysis and analysis.grid else None,
                 "speed": paint_speed_overlay(p, video, cfg, SpeedInfo(0.6)),
                 "section": paint_section_overlay(p, video, cfg, replace(pos, section=max(names, key=len))) if names else None}
    finally:
        p.end()
    return {k: Rect(b.x(), b.y(), b.width(), b.height()) for k, b in boxes.items() if b is not None}
from ...domain.chord_row import Row, RowItem  # noqa: E402
from ...domain.overlay_layout import BEATS_WITH, SIDES  # noqa: E402

_SAMPLE_POS = BeatPosition(bar=1, beat=1, sub=0, k=0, since=99.0, phase=0.0)
_SAMPLE_CHORD = ChordInfo(                       # con todo lo que una plantilla puede pedir, y una fila con un cambio dentro de un pulso
    label="Am", since=99.0, degree="vi", next_label="F", next_degree="IV", next_in="2 pulsos", next_beats="2",
    row=Row(4, (RowItem("Am", "vi", 0.0, 2.5, 0, False, True), RowItem("F", "IV", 2.5, 4.0, 2, True, False)), 0, ((0.25, 0.5, 0.75),) * 4))


class OverlayBar(QWidget):
    """Botonera sobre el vídeo: solo ajustes de lo que se dibuja encima (interruptores por elemento y ajustes), más «la canción empieza aquí» en Rasgueos."""
    markStart = Signal()
    flagToggled = Signal(str, bool)      # (campo de la configuración, activado)
    openSettings = Signal()
    pickToggled = Signal(bool)           # la lupa (elegir la zona del zoom) se ha pulsado o soltado
    zoomIn = Signal()
    zoomOut = Signal()
    zoomAll = Signal()

    TOGGLES = (("metro", "enabled", "Metrónomo visual"), ("note", "chord_enabled", "Acordes"),
               ("slow", "speed_enabled", "Velocidad"), ("tag", "show_section", "Sección de la canción"))

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet("OverlayBar{background:rgba(0,0,0,150);border-radius:8px;}"
                           "QPushButton{background:rgba(255,255,255,24);border:1px solid rgba(255,255,255,60);border-radius:6px;padding:0;}"
                           "QPushButton:hover{background:rgba(255,255,255,80);}"
                           "QPushButton:disabled{background:rgba(255,255,255,10);border-color:rgba(255,255,255,28);}"
                           "QPushButton:checked{background:rgba(91,141,239,190);border-color:rgba(255,255,255,120);}")
        lay = QHBoxLayout(self); lay.setContentsMargins(6, 4, 6, 4); lay.setSpacing(4)
        self.btn_mark = self._button(lay, "flag", "La canción empieza en este instante (tecla I; también doble clic sobre el vídeo)", False)
        self.btn_mark.clicked.connect(lambda: self.markStart.emit())
        self.toggles: dict = {}
        for kind, flag, tip in self.TOGGLES:
            b = self._button(lay, kind, f"{tip}: mostrar / ocultar sobre el vídeo", True)
            b.clicked.connect(lambda on, flag=flag: self.flagToggled.emit(flag, bool(on)))
            self.toggles[flag] = b
        self.btn_settings = self._button(lay, "gear", "Ajustes de la superposición…", False)
        self.btn_settings.clicked.connect(lambda: self.openSettings.emit())
        # zoom del vídeo, tras una raya: lupa (elegir la zona) · alejar · acercar · ver todo
        self.zoom_sep = QFrame(self); self.zoom_sep.setFixedSize(1, 18)
        self.zoom_sep.setStyleSheet("background:rgba(255,255,255,70);border:none;")
        lay.addSpacing(2); lay.addWidget(self.zoom_sep); lay.addSpacing(2)
        self.btn_pick = self._button(lay, "lupa", "Elegir la zona del zoom: arrastra sobre el vídeo (o mantén ⇧ y arrastra)", True)
        self.btn_pick.toggled.connect(lambda on: self.pickToggled.emit(bool(on)))
        self.btn_out = self._button(lay, "minus", "Alejar el vídeo", False)
        self.btn_out.clicked.connect(lambda: self.zoomOut.emit())
        self.btn_in = self._button(lay, "plus", "Acercar el vídeo", False)
        self.btn_in.clicked.connect(lambda: self.zoomIn.emit())
        self.btn_all = self._button(lay, "zoom_all", "Ver el vídeo entero", False)
        self.btn_all.clicked.connect(lambda: self.zoomAll.emit())
        self.btn_mark.hide()
        self.sync_zoom(WHOLE)
        self.adjustSize()

    @staticmethod
    def _button(lay, kind: str, tip: str, checkable: bool) -> QPushButton:
        from . import icons
        b = QPushButton(); b.setIcon(icons.icon(kind, "#ffffff", 20)); b.setIconSize(QSize(20, 20)); b.setFixedSize(32, 30)
        b.setToolTip(tip); b.setFocusPolicy(Qt.NoFocus); b.setCheckable(checkable)
        lay.addWidget(b)
        return b

    def sync(self, cfg) -> None:
        """Deja los interruptores como están en la configuración."""
        for flag, b in self.toggles.items():
            b.blockSignals(True); b.setChecked(bool(getattr(cfg, flag))); b.blockSignals(False)

    def set_mark_visible(self, on: bool) -> None:
        self.btn_mark.setVisible(on)
        self.adjustSize()

    def sync_zoom(self, zoom: Zoom) -> None:
        """Acercar, alejar y «ver todo» valen solo donde hay algo que hacer."""
        self.btn_in.setEnabled(zoom.can_zoom_in)
        self.btn_out.setEnabled(zoom.can_zoom_out)
        self.btn_all.setEnabled(zoom.can_zoom_out)

    def set_picking(self, on: bool) -> None:
        """La lupa se ve pulsada mientras espera el arrastre (sin avisar: ya lo sabe quien la cambió)."""
        self.btn_pick.blockSignals(True); self.btn_pick.setChecked(on); self.btn_pick.blockSignals(False)


class VideoView(QGraphicsView):
    """Vídeo con el metrónomo visual encima (un widget de vídeo nativo no admite dibujar sobre él)."""
    doubleClicked = Signal()
    clicked = Signal()
    resized = Signal()               # el área del vídeo ha cambiado de tamaño (el progreso de las tareas largas se recoloca)
    overlayMoved = Signal()          # se acaba de arrastrar el metrónomo o los acordes (ya está en `cfg`)
    zoomChanged = Signal()           # la zona del zoom ha cambiado (también al quitarla)
    pickingChanged = Signal(bool)    # la lupa (esperar un arrastre para elegir la zona) se ha armado o desarmado
    GRAB = 10                        # px de margen alrededor del recuadro para cogerlo
    WHEEL_STEP = 0.1                 # una muesca de la rueda mueve la zona del zoom este tanto de lo que se ve
    PAN_START = 4                    # px que hay que mover el ratón para que pulsar sobre el vídeo ampliado deje de ser un clic y mueva la zona
    drag_moves_zone = True           # ¿mueve la zona un arrastre a secas? (la ventana lo apaga en «Marcar acordes»: ahí pulsar marca un acorde al instante y la zona se mueve con ⌥)

    def __init__(self, cfg: OverlayConfig, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.pos_info = None          # BeatPosition | None
        self.chord_info: Optional[ChordInfo] = None
        self.speed_info: Optional[SpeedInfo] = None
        self.beats, self.subs = 4, 2
        self._boxes: dict = {}        # «metro» / «chord» / «chordrow» / «speed» → recuadro dibujado (coordenadas del viewport)
        self._chord_shown: Optional[ChordInfo] = None
        self.song_hint = lambda: None                  # lo de la canción para dar tamaño a un ejemplo
        self._drag = None             # (qué, desplazamiento del ratón dentro del recuadro, punto inicial)
        self._moved = False
        self._hover = False
        self._zoom: Zoom = WHOLE      # la zona del vídeo que se ve (el vídeo entero, si no hay zoom)
        self._pick: Optional[list] = None   # [punto pulsado, punto actual] (viewport) mientras se elige una zona (con Mayús o con la lupa)
        self._picking = False         # lupa armada: el siguiente arrastre (sin Mayús) elige la zona
        self._pan: Optional[tuple] = None   # (punto pulsado, zona entonces) mientras se puede estar moviendo la zona arrastrando (un clic, hasta que el ratón se mueve)
        self._pan_moved = False
        self.guides = lambda: False                # ¿se está configurando? (contornos del sitio reservado)
        self.ghost_allowed = lambda key: True      # ¿tiene sentido enseñar el ejemplo tenue de este elemento? (lo decide la ventana)
        self.setScene(QGraphicsScene(self))
        self.video_item = QGraphicsVideoItem()
        # El zoom se aplica al elemento de vídeo (ampliado y desplazado), dentro de un marco que recorta: así lo que queda fuera de la zona
        # no se ve y el rectángulo del vídeo en pantalla (`video_rect()`) sigue siendo el de siempre para la superposición y la botonera.
        self._area = QGraphicsRectItem()
        self._area.setPen(Qt.NoPen); self._area.setBrush(Qt.NoBrush)
        self._area.setFlag(QGraphicsItem.ItemClipsChildrenToShape, True)
        self.scene().addItem(self._area)
        self.video_item.setParentItem(self._area)
        self.setBackgroundBrush(Qt.black)
        self.setFrameShape(QGraphicsView.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setAcceptDrops(False); self.viewport().setAcceptDrops(False)   # el arrastre lo gestiona la ventana
        self.setMinimumHeight(300)
        self.video_item.nativeSizeChanged.connect(self._native_size)
        self.bar = OverlayBar(self.viewport()); self.bar.sync(cfg)
        self.bar.zoomIn.connect(self.zoom_in); self.bar.zoomOut.connect(self.zoom_out); self.bar.zoomAll.connect(self.reset_zoom)
        self.bar.pickToggled.connect(self._bar_pick)
        self.zoomChanged.connect(lambda: self.bar.sync_zoom(self._zoom))
        self.pickingChanged.connect(self.bar.set_picking)
        self.setMouseTracking(True); self.viewport().setMouseTracking(True)
        self._hide_timer = QTimer(self); self._hide_timer.setSingleShot(True); self._hide_timer.setInterval(2500)
        self._hide_timer.timeout.connect(self._maybe_hide_bar)
        self.refresh_bar()

    def _native_size(self, size):
        if size.isValid() and not size.isEmpty():
            self.video_item.setSize(size)
            self.scene().setSceneRect(self.video_item.boundingRect())
            self._area.setRect(self.scene().sceneRect())
            self._fit()
            self._apply_zoom()
            self.refresh_bar()

    def _fit(self):
        if not self.video_item.size().isEmpty():
            self.fitInView(self.scene().sceneRect(), Qt.KeepAspectRatio)

    # ---------- zoom del vídeo ----------
    @property
    def zoom(self) -> Zoom:
        return self._zoom

    def set_zoom(self, zoom: Zoom) -> None:
        if zoom == self._zoom:
            return
        self._zoom = zoom
        self._apply_zoom()
        self.zoomChanged.emit()

    def reset_zoom(self) -> None:
        self.set_zoom(WHOLE)

    def zoom_in(self) -> None:
        self.set_zoom(self._zoom.zoom_in())

    def zoom_out(self) -> None:
        self.set_zoom(self._zoom.zoom_out())

    @property
    def has_picture(self) -> bool:
        """¿Hay un vídeo con tamaño sobre el que elegir una zona?"""
        return not self.scene().sceneRect().isEmpty()

    @property
    def picking(self) -> bool:
        return self._picking

    def set_picking(self, on: bool) -> None:
        """Arma o desarma la lupa: armada, el siguiente arrastre (sin Mayús) elige la zona del zoom. Sin vídeo no se arma."""
        on = bool(on) and self.has_picture
        if on == self._picking:
            return
        self._picking = on
        self.viewport().setCursor(Qt.CrossCursor if on else Qt.ArrowCursor)
        self._refresh_cursor()
        self.pickingChanged.emit(on)

    @property
    def _zoomed(self) -> bool:
        return self.has_picture and not self._zoom.is_whole

    def _alt_moves(self, mods) -> bool:
        """⌥ + arrastrar mueve la zona en cualquier modo; solo cuando hay zoom (sin él no hay nada que mover y ⌥ no cambia nada)."""
        return self._zoomed and bool(mods & Qt.AltModifier)

    def _moves_zone(self, mods) -> bool:
        """¿Un arrastre con estos modificadores mueve la zona? Con zoom: a secas, si la ventana lo permite en este modo, y con ⌥ siempre."""
        return self._zoomed and (self.drag_moves_zone or bool(mods & Qt.AltModifier))

    def _cursor_at(self, pt: QPointF, mods):
        """La mano abierta dice «aquí se puede coger algo»: un recuadro de la superposición o, con zoom, la propia imagen."""
        if self._picking:
            return Qt.CrossCursor
        return Qt.OpenHandCursor if self._grab_at(pt) is not None or self._moves_zone(mods) else Qt.ArrowCursor

    def _refresh_cursor(self) -> None:
        """Pone el cursor que toca cuando cambia el zoom o la lupa aunque el ratón no se mueva (solo si está encima y no hay un arrastre en curso)."""
        if self._pan is None and self._drag is None and self._pick is None and self.viewport().underMouse():
            pt = QPointF(self.viewport().mapFromGlobal(QCursor.pos()))
            self.viewport().setCursor(self._cursor_at(pt, QGuiApplication.keyboardModifiers()))

    def _pan_to(self, pt: QPointF) -> None:
        """La imagen sigue al ratón: la zona se mueve lo contrario de lo que se ha movido el ratón desde que se pulsó (siempre medido desde ahí:
        pasarse del borde y volver deja la imagen donde el ratón la dejó)."""
        origin, start = self._pan
        if self._zoom.f != start.f:                                    # cambió el aumento a mitad de arrastre (con una tecla): se deja de arrastrar
            self._pan = None
            return
        d = pt - origin
        if not self._pan_moved:
            if d.manhattanLength() < self.PAN_START:                   # un clic con algún temblor no es un arrastre
                return
            self._pan_moved = True
            self.viewport().setCursor(Qt.ClosedHandCursor)
        v = self.video_rect()
        if v.width() > 0 and v.height() > 0:
            self.set_zoom(start.pan(-d.x() / v.width() * start.f, -d.y() / v.height() * start.f))     # d son fracciones de lo que se ve; la zona, del vídeo entero

    def _bar_pick(self, on: bool) -> None:
        self.set_picking(on)
        if self._picking != on:                                      # sin vídeo la lupa no se arma: el botón vuelve a soltarse
            self.bar.set_picking(self._picking)

    def cancel_picking(self) -> bool:
        """Esc: suelta la zona que se estaba dibujando y desarma la lupa. True si había algo que cancelar."""
        busy = self._pick is not None or self._picking
        self.cancel_pick()
        self.set_picking(False)
        return busy

    def wheelEvent(self, e):
        """Con zoom, la rueda y los dos dedos del trackpad mueven la zona (el contenido sigue a los dedos), sin salir del vídeo; sin zoom no hacen nada."""
        v = self.video_rect()
        if self._zoom.is_whole or v.width() <= 0 or v.height() <= 0:
            super().wheelEvent(e)
            return
        px, ang = e.pixelDelta(), e.angleDelta()
        if not px.isNull():                                           # trackpad: los píxeles que han recorrido los dedos
            dx, dy = px.x() / v.width(), px.y() / v.height()
        else:                                                         # rueda: 120 por muesca
            dx, dy = ang.x() / 120 * self.WHEEL_STEP, ang.y() / 120 * self.WHEEL_STEP
        f = self._zoom.f
        self.set_zoom(self._zoom.pan(-dx * f, -dy * f))               # dx, dy son fracciones de lo que se ve; la zona se mueve en fracciones del vídeo
        e.accept()

    def _apply_zoom(self) -> None:
        """Coloca el elemento de vídeo para que la zona llene el marco: la imagen se amplía y se desplaza; el marco la recorta."""
        z = self._zoom
        self.setRenderHint(QPainter.SmoothPixmapTransform, not z.is_whole)       # ampliada, la imagen se suaviza (sin zoom, como siempre)
        size = self.video_item.size()
        if not size.isEmpty():
            t = QTransform()
            t.scale(z.factor, z.factor)
            t.translate(-z.x * size.width(), -z.y * size.height())
            self.video_item.setTransform(t)
        self.viewport().update()
        self._refresh_cursor()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()
        self._place_bar()
        self.resized.emit()

    def _place_bar(self):
        self.bar.adjustSize()
        r = self.video_rect() if not self.video_item.size().isEmpty() else QRectF(self.viewport().rect())
        self.bar.move(int(r.center().x() - self.bar.width() / 2), int(r.bottom() - self.bar.height() - 10))

    def refresh_bar(self):
        """Muestra u oculta la botonera según el ajuste."""
        mode = self.cfg.toolbar
        self.bar.sync(self.cfg)
        self._place_bar()
        if self.scene().sceneRect().isEmpty():                 # sin vídeo no hay nada que controlar
            self.bar.hide()
        elif mode == "always":
            self.bar.show(); self.bar.raise_()
        elif mode == "never":
            self.bar.hide()
        elif not self._hide_timer.isActive():
            self.bar.hide()

    def _grab_at(self, pt: QPointF) -> Optional[str]:
        for which in ("section", "speed", "chordrow", "chord", "metro"):          # el último en dibujarse queda encima
            b = self._boxes.get(which)
            if b is not None and b.adjusted(-self.GRAB, -self.GRAB, self.GRAB, self.GRAB).contains(pt):
                return which
        return None

    def _drag_to(self, pt: QPointF):
        which, off, origin, start = self._drag
        if not self._moved:
            if (pt - origin).manhattanLength() < 4:        # un clic sin arrastrar no cambia nada
                return
            self._moved = True
        if which in ("chord", "chordrow"):
            v = self.video_rect()
            at = start + pt - origin - v.topLeft()
            x, y = min(max(at.x() / v.width(), 0.0), 1.0), min(max(at.y() / v.height(), 0.0), 1.0)
            if which == "chord":
                self.cfg.chord_x, self.cfg.chord_y = x, y
            else:
                self.cfg.chord_row_x, self.cfg.chord_row_y, self.cfg.chord_row_joined = x, y, False
            self.viewport().update()
            return
        b = self._boxes[which]
        x, y = xy_from_topleft(self.video_rect(), self.cfg, which, b.width(), b.height(), pt.x() - off.x(), pt.y() - off.y())
        fx, fy, _fa = POS_FIELDS[which]
        setattr(self.cfg, fx, x); setattr(self.cfg, fy, y)
        self.viewport().update()

    def enterEvent(self, e):
        super().enterEvent(e)
        self._hover = True; self.viewport().update()

    def mouseMoveEvent(self, e):
        pt = e.position()
        if self._pick is not None:                         # eligiendo una zona: el rectángulo sigue al ratón
            self._pick[1] = QPointF(pt)
            self.viewport().update(); e.accept()
            return
        if self._pan is not None and not e.buttons() & Qt.LeftButton:
            self._pan = None                               # se perdió el soltar (otra aplicación, un diálogo…): ya no se arrastra
        if self._pan is not None:                          # moviendo la zona: la imagen sigue al ratón
            self._pan_to(pt); e.accept()
            return
        if self._drag is not None:
            self._drag_to(pt); e.accept()
            return
        self.viewport().setCursor(self._cursor_at(pt, e.modifiers()))
        super().mouseMoveEvent(e)
        if self.cfg.toolbar == "hover" and not self.scene().sceneRect().isEmpty():
            self._place_bar(); self.bar.show(); self.bar.raise_()
            self._hide_timer.start()

    def leaveEvent(self, e):
        super().leaveEvent(e)
        self._hover = False; self.viewport().update()
        if self.cfg.toolbar == "hover" and not self.bar.underMouse():
            self._hide_timer.start(600)

    def _maybe_hide_bar(self):
        if self.cfg.toolbar == "hover":
            if self.bar.underMouse():
                self._hide_timer.start()
            else:
                self.bar.hide()

    def mouseDoubleClickEvent(self, e):
        if (e.button() == Qt.LeftButton and not e.modifiers() & Qt.ShiftModifier and not self._alt_moves(e.modifiers())
                and self._grab_at(e.position()) is None):
            self.doubleClicked.emit()
        e.accept()

    def set_position(self, pos, beats: int, subs: int):
        self.pos_info, self.beats, self.subs = pos, beats, subs
        self.viewport().update()

    def set_chord(self, info: Optional[ChordInfo]):
        self.chord_info = info
        self.viewport().update()

    def set_speed(self, info: Optional[SpeedInfo]):
        self.speed_info = info
        self.viewport().update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.has_picture and (e.modifiers() & Qt.ShiftModifier or self._picking):
            self._pick = [QPointF(e.position()), QPointF(e.position())]       # Mayús + arrastrar (o con la lupa armada): elegir la zona del zoom (gana al recuadro)
            self.viewport().update(); e.accept()
            return
        left = e.button() == Qt.LeftButton
        alt = left and self._alt_moves(e.modifiers())                          # ⌥ + arrastrar mueve la zona (gana al recuadro, como Mayús), no es un clic
        which = self._grab_at(e.position()) if left and not alt else None
        if which is None and left and self._moves_zone(e.modifiers()):        # arrastrar mueve la zona; sin moverse, esto sigue siendo un clic
            self._pan = (QPointF(e.position()), self._zoom)
            self._pan_moved = False
            if alt:
                e.accept()
                return
        if which is not None:                              # coger el recuadro: no cuenta como clic sobre el vídeo
            b = self._boxes[which]
            start = None
            if which in ("chord", "chordrow"):
                v = self.video_rect()
                lay = chord_layout(self.cfg, song_of(self._chord_shown), v.width(), v.height())
                row = lay.rects["row"]
                point = QPointF(*lay.anchor) if which == "chord" else QPointF(row.cx, row.y + lay.row.first / 2)        # la primera fila
                start = v.topLeft() + point                 # lo que se arrastra: el punto de referencia, o el centro de la fila
            self._drag = (which, e.position() - b.topLeft(), QPointF(e.position()), start)
            self._moved = False
            self.viewport().setCursor(Qt.ClosedHandCursor)
            e.accept()
            return
        super().mousePressEvent(e)
        if e.button() == Qt.LeftButton:
            self.clicked.emit()

    def mouseReleaseEvent(self, e):
        if self._pick is not None and e.button() == Qt.LeftButton:
            self._pick[1] = QPointF(e.position())
            self._finish_pick(); e.accept()
            return
        if self._pan is not None and e.button() == Qt.LeftButton:
            self._pan_to(e.position())
            self._pan = None
            self.viewport().setCursor(self._cursor_at(e.position(), e.modifiers()))
            e.accept()
            return
        if self._drag is not None and e.button() == Qt.LeftButton:
            self._drag_to(e.position())
            self._drag = None
            self.viewport().setCursor(Qt.OpenHandCursor)
            if self._moved:
                self.overlayMoved.emit()
            e.accept()
            return
        super().mouseReleaseEvent(e)

    def video_rect(self) -> QRectF:
        """Dónde se ve el vídeo en el viewport (con zoom, la zona lo llena): la superposición y la botonera se colocan sobre él."""
        r = self.mapFromScene(self.scene().sceneRect()).boundingRect()
        return QRectF(r)

    def pick_rect(self) -> Optional[QRectF]:
        """El rectángulo (con la forma del vídeo y dentro de él) que se está dibujando para elegir la zona; None si no se está eligiendo."""
        if self._pick is None:
            return None
        v = self.video_rect()
        a, b = self._pick
        return QRectF(*rubber_rect((v.left(), v.top(), v.width(), v.height()), (a.x(), a.y()), (b.x(), b.y())))

    def cancel_pick(self) -> None:
        if self._pick is not None:
            self._pick = None
            self.viewport().update()

    def _finish_pick(self) -> None:
        """Suelta el ratón: lo dibujado pasa a ser la zona (compuesta con el zoom que ya había); si es demasiado pequeña, no cambia nada."""
        r, v = self.pick_rect(), self.video_rect()
        self._pick = None
        if r is not None and v.width() > 0 and v.height() > 0:
            z = self._zoom.pick((r.left() - v.left()) / v.width(), (r.top() - v.top()) / v.height(), r.width() / v.width())
            if z is not None:
                self.set_zoom(z)
                self.set_picking(False)                                  # la lupa vale para una elección; un clic o un temblor no la gasta
        self.viewport().update()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self.cancel_picking():          # Esc suelta la zona que se estaba eligiendo y desarma la lupa
            e.accept()
            return
        super().keyPressEvent(e)

    def drawForeground(self, painter, rect):
        painter.resetTransform()
        if self.scene().sceneRect().isEmpty():               # sin vídeo (aún no hay tamaño real) no hay dónde dibujar: los recuadros se apilarían en el centro
            self._boxes = {}
            return
        vr = self.video_rect()
        setting_up = self.guides() or bool(self._drag and self._drag[0] in ("chord", "chordrow"))
        info, example = self.chord_info, False
        if setting_up and (info is None or ((self.cfg.chord_next or self.cfg.chord_beats) and not info.next_label)):
            # aquí no hay con qué ver todo lo que se configura: datos de ejemplo, con el sitio que pide la canción de verdad
            info, example = replace(_SAMPLE_CHORD, song=info.song if info else self.song_hint()), True
        self._chord_shown = info
        boxes = {"metro": paint_overlay(painter, vr, self.cfg, self.pos_info, self.beats, self.subs),
                 "chord": paint_chord_overlay(painter, vr, self.cfg, info),
                 "speed": paint_speed_overlay(painter, vr, self.cfg, self.speed_info),
                 "section": paint_section_overlay(painter, vr, self.cfg, self.pos_info)}
        if (self._hover or self._drag) and any(b is None for b in boxes.values()):
            # con el ratón encima, lo que ahora no se dibuja (p. ej. antes del inicio) se enseña tenue para poder colocarlo
            ghost = replace(self.cfg, opacity=40, flash=False, chord_flash=False, speed_opacity=40, speed_pending=False, section_opacity=40,
                            speed_always=True)
            if boxes["metro"] is None and self.ghost_allowed("metro"):
                boxes["metro"] = paint_overlay(painter, vr, ghost, _SAMPLE_POS, self.beats, self.subs)
            if boxes["chord"] is None and self.ghost_allowed("chord"):
                self._chord_shown = info = _SAMPLE_CHORD
                boxes["chord"] = paint_chord_overlay(painter, vr, ghost, info)
            if boxes["speed"] is None and self.ghost_allowed("speed"):
                boxes["speed"] = paint_speed_overlay(painter, vr, ghost, SpeedInfo(0.6))
            if boxes["section"] is None and self.ghost_allowed("section"):
                boxes["section"] = paint_section_overlay(painter, vr, ghost, replace(_SAMPLE_POS, section="Estribillo"))
        boxes.pop("chord")
        boxes.update(chord_boxes(vr, self.cfg, self._chord_shown))
        if setting_up and self._chord_shown is not None and self.cfg.chord_enabled:
            paint_guides(painter, vr, self.cfg, self._chord_shown, example)
        self._boxes = {k: v for k, v in boxes.items() if v is not None}
        pr = self.pick_rect()
        if pr is not None and pr.width() > 0:
            self._paint_pick(painter, vr, pr)

    @staticmethod
    def _paint_pick(painter, vr: QRectF, pr: QRectF) -> None:
        """La zona que se está eligiendo: lo que queda fuera se oscurece y el borde se ve sobre cualquier imagen."""
        painter.save()
        dim = QPainterPath(); dim.setFillRule(Qt.OddEvenFill); dim.addRect(vr); dim.addRect(pr)
        painter.fillPath(dim, QColor(0, 0, 0, 110))
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(0, 0, 0, 120), 3)); painter.drawRect(pr)
        painter.setPen(QPen(QColor(255, 255, 255, 235), 1.5)); painter.drawRect(pr)
        painter.restore()


EXAMPLES = (("Nombre", DEFAULT_TEMPLATE), ("Nombre y grado", "{current}\n{grade}"),
            ("Solo el grado", "{grade}"))         # plantillas de un clic para el acorde actual
TEMPLATES = (("chord_template", "current", "Texto del acorde actual"), ("chord_next_template", "next", "Texto del siguiente"),
             ("chord_beats_template", "beats", "Texto de los pulsos"))
TEMPLATE_HELP = ("Etiquetas: {current} y {grade} en el actual; {next} y {next_grade} en el siguiente; {in} («2 pulsos») y {beats} («2») en los pulsos. "
                 "Cada línea es una línea del elemento: la primera va grande y las demás pequeñas. "
                 "Lo que va entre [corchetes] solo se escribe si todas sus etiquetas tienen valor. Un corchete de verdad: \\[ o \\].")

ANCHOR_NAMES = ["Arriba a la izquierda", "Arriba al centro", "Arriba a la derecha", "Centro a la izquierda", "Centro",
                "Centro a la derecha", "Abajo a la izquierda", "Abajo al centro", "Abajo a la derecha"]


@dataclass(frozen=True)
class Element:
    """Lo que se dibuja sobre el vídeo y se ajusta igual: visible, posición, destello y qué detalles muestra."""
    key: str
    title: str
    enabled: str                 # campo de OverlayConfig: ¿se muestra?
    anchor: str                  # campo: esquina o centro
    x: str                       # campo: posición libre (arrastrada); -1 = usar la esquina
    y: str
    flash: str                   # campo: ¿destello? ("" = este elemento no tiene destello)
    flash_text: str
    flash_color: str             # campo: color del destello
    details: tuple               # ((campo, texto), …) qué se ve
    prefix: str = ""             # prefijo de sus campos de aspecto: tamaño, opacidad, margen, fondo y color del texto
    extra_colors: tuple = ()     # ((campo, texto), …)
    templates: tuple = ()        # (campo, elemento, título) de sus textos con {etiquetas}
    size_name: str = "Tamaño"


ELEMENTS = (
    Element("metro", "Metrónomo", "enabled", "anchor", "metro_x", "metro_y", "flash", "Destello en cada pulso", "flash_color",
            (("show_bar", "Número de compás"), ("show_beat", "Pulso"), ("show_sub", "Subdivisión (y, e, a)"),
             ("show_dots", "Puntos de pulso")), extra_colors=(("accent_color", "Primer pulso"),)),
    Element("chords", "Acordes", "chord_enabled", "chord_anchor", "chord_x", "chord_y", "chord_flash",
            "Destello en cada cambio", "chord_color",
            (("chord_show_current", "Acorde actual"), ("chord_next", "Acorde siguiente"), ("chord_beats", "Pulsos restantes"),
             ("chord_arrow", "Flecha del actual al siguiente"), ("chord_bar", "Fila del compás"), ("chord_beat_mark", "Subrayar el pulso actual en la fila")),
            prefix="chord_", templates=TEMPLATES, size_name="Tamaño del grupo"),
    Element("speed", "Velocidad", "speed_enabled", "speed_anchor", "speed_x", "speed_y", "", "", "",
            (("speed_always", "Mostrar también a velocidad normal (100 %)"),
             ("speed_pending", "Avisar de la velocidad pendiente de aplicar")),
            prefix="speed_", extra_colors=(("speed_color", "Color si no es 100 %"),)),
    Element("section", "Sección", "show_section", "section_anchor", "section_x", "section_y", "", "", "", (), prefix="section_"),
)


class OverlayDialog(QDialog):
    """Ajustes de la superposición (metrónomo y acordes dibujados sobre el vídeo); los cambios se ven al instante.

    El metrónomo y los acordes tienen los mismos ajustes (mostrar, posición, aspecto, destello y detalles) y se muestran
    de la misma manera, uno al lado del otro; cada uno con su propio aspecto. Solo la botonera es común."""

    def __init__(self, view: VideoView, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Superposición")
        self.view, self.cfg = view, view.cfg
        self.groups: dict[str, QButtonGroup] = {}       # esquina elegida de cada elemento
        self.free_hint: dict[str, QLabel] = {}
        self.chk: dict[str, QCheckBox] = {}             # todas las casillas de la configuración, por campo
        self.colors: dict[str, QPushButton] = {}
        self.sliders: dict[str, QSlider] = {}           # tamaño, opacidad y margen de cada elemento, por campo
        self.lbl: dict[str, QLabel] = {}
        self.templates: dict[str, QPlainTextEdit] = {}  # el texto con {etiquetas} de cada elemento que lo tiene, por campo
        self.examples = self.template_help = self.template_warning = None
        self.combos: dict[str, QComboBox] = {}          # listas de opciones, por campo
        self.own: dict[str, QLabel] = {}                # «propio de esta canción · restablecer», por bloque
        self.warnings = lambda: []                      # avisos de composición y «Ajustar al vídeo»: los pone la ventana
        self.fit = None
        self.chk_enabled = None                         # «mostrar el metrónomo» (campo enabled)

        def checkbox(field, text):
            c = QCheckBox(text); c.toggled.connect(self._changed)
            return c

        def color_button(field):
            b = QPushButton(); b.setFixedSize(44, 24); b.setToolTip("Cambiar el color")
            b.clicked.connect(lambda _=False, n=field: self._pick(n))
            self.colors[field] = b
            return b

        def caption(text):
            l = QLabel(text.upper()); l.setStyleSheet("color:#8d919b;font-size:11px;font-weight:600;letter-spacing:1px;border-bottom:1px solid #383a42;padding-bottom:5px;")
            l.setContentsMargins(0, 0, 0, 0); l.setIndent(0)
            return l

        SCREEN_CSS = ("QFrame#screen { background:#121316; border:2px solid #3a3d45; border-radius:8px; }"
                      "QFrame#screen QPushButton { background:transparent; border:1px dashed #30333a; border-radius:4px; color:#50545e; }"
                      "QFrame#screen QPushButton:hover { border-color:#3b78f0; color:#ffffff; }"
                      "QFrame#screen QPushButton:checked { background:#3b78f0; border:1px solid #3b78f0; color:#ffffff; }")

        def card(el: Element) -> QFrame:
            """Una página: a la izquierda una pantalla en miniatura donde se elige la posición; a la derecha un formulario de dos columnas
            (texto | control, el control junto a su texto)."""
            f = QFrame(); f.setObjectName("section")
            page = QHBoxLayout(f); page.setContentsMargins(14, 12, 14, 14); page.setSpacing(20)
            # -- posición: una pantalla en miniatura; cada zona es un botón
            left = QVBoxLayout(); left.setSpacing(8)
            left.addWidget(caption("Posición en el vídeo"))
            screen = QFrame(); screen.setObjectName("screen"); screen.setFixedSize(200, 116); screen.setStyleSheet(SCREEN_CSS)
            grid = QGridLayout(screen); grid.setContentsMargins(6, 6, 6, 6); grid.setSpacing(3)
            group = QButtonGroup(self); group.setExclusive(True)
            for i, (name, arrow, text) in enumerate(zip(ANCHORS, ANCHOR_ARROWS, ANCHOR_NAMES)):
                b = QPushButton(arrow); b.setCheckable(True); b.setToolTip(text); b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
                b.setProperty("anchor", name); group.addButton(b); grid.addWidget(b, i // 3, i % 3)
            group.buttonClicked.connect(lambda *_a, k=el.key: self._anchor_clicked(k))
            self.groups[el.key] = group
            hint = QLabel(); hint.setWordWrap(True); hint.setObjectName("hint"); hint.setFixedWidth(200)
            self.free_hint[el.key] = hint
            left.addWidget(screen); left.addWidget(hint); left.addStretch(1)
            # -- formulario
            form = QGridLayout(); form.setHorizontalSpacing(14); form.setVerticalSpacing(10); form.setColumnMinimumWidth(0, 170)
            row = [0]

            def block(text):
                t = caption(text); t.setContentsMargins(0, 10, 0, 0) if row[0] else None
                form.addWidget(t, row[0], 0, 1, 2); row[0] += 1

            def pair(first, control):                       # el texto (o casilla) en la columna 0 y su control justo al lado
                form.addWidget(first if isinstance(first, QWidget) else QLabel(first), row[0], 0); form.addWidget(control, row[0], 1, Qt.AlignLeft); row[0] += 1

            def wide(w):
                form.addWidget(w, row[0], 0, 1, 2); row[0] += 1

            show = checkbox(el.enabled, f"Mostrar {el.title.lower()}")
            if el.enabled == "enabled":
                self.chk_enabled = show
            else:
                self.chk[el.enabled] = show
            wide(show)
            block("Aspecto")
            names = [("size", el.size_name, 30, 400), ("opacity", "Opacidad", 10, 100), ("margin", "Margen", 0, 15)]
            if el.key == "chords":
                names.insert(1, ("row_size", "Tamaño de la fila", 30, 400))
            for name, text, lo, hi in names:
                field = el.prefix + name
                sl = self._slider(lo, hi); sl.valueChanged.connect(self._changed); sl.setFixedWidth(130)
                lb = QLabel(); lb.setMinimumWidth(40)
                self.sliders[field], self.lbl[field] = sl, lb
                box = QWidget(); h = QHBoxLayout(box); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(8); h.addWidget(sl); h.addWidget(lb)
                pair(text, box)
            bgc = checkbox(el.prefix + "background", "Fondo oscuro"); self.chk[el.prefix + "background"] = bgc
            pair(bgc, color_button(el.prefix + "text_color"))
            if el.flash:
                block("Destello")
                c = checkbox(el.flash, el.flash_text); self.chk[el.flash] = c
                pair(c, color_button(el.flash_color))
            if el.details or el.extra_colors:
                block("Qué se ve")
            for field, text in el.details:
                c = checkbox(field, text); self.chk[field] = c; wide(c)
            for field, text in el.extra_colors:
                pair(text, color_button(field))

            def combo(field, text, options):
                cb = QComboBox()
                for value, label in options:
                    cb.addItem(label, value)
                cb.currentIndexChanged.connect(self._changed); self.combos[field] = cb
                pair(text, cb)

            if el.key == "chords":
                block("Colocación")
                combo("chord_next_side", "El siguiente va", (("right", "a la derecha"), ("left", "a la izquierda"), ("up", "arriba"), ("down", "abajo")))
                combo("chord_beats_with", "Los pulsos van con", (("next", "el siguiente"), ("current", "el actual")))
                joined = checkbox("chord_row_joined", "Fila unida al grupo"); self.chk["chord_row_joined"] = joined; wide(joined)
                combo("chord_subdivisions", "Subdivisiones en la fila", tuple(SUBDIVISION_MODES.items()))
                combo("chord_bars", "Número de compases visibles", tuple((n, str(n)) for n in range(1, 5)))
                self.btn_advanced = QLabel('<a href="#" style="color:#7fb0ff">Avanzados: proporciones…</a>'); wide(self.btn_advanced)
                advanced = QWidget(); av = QFormLayout(advanced); av.setContentsMargins(0, 0, 0, 0)
                for field, text in (("chord_next_scale", "Siguiente respecto al actual"), ("chord_beats_scale", "Pulsos respecto al actual")):
                    sl = self._slider(30, 200); sl.valueChanged.connect(self._changed); sl.setFixedWidth(130)
                    lb = QLabel(); lb.setMinimumWidth(40); self.sliders[field], self.lbl[field] = sl, lb
                    box = QWidget(); h = QHBoxLayout(box); h.setContentsMargins(0, 0, 0, 0); h.addWidget(sl); h.addWidget(lb)
                    av.addRow(text, box)
                back = QLabel('<a href="#" style="color:#7fb0ff">Restablecer proporciones</a>')
                back.linkActivated.connect(lambda _h: self._reset_proportions()); av.addRow(back)
                advanced.setVisible(False); wide(advanced); self.advanced = advanced
                self.btn_advanced.linkActivated.connect(lambda _h: advanced.setVisible(advanced.isHidden()))
            if el.templates:
                block("Qué se escribe")
                for field, _element, title in el.templates:
                    wide(QLabel(title))
                    box = QPlainTextEdit(); box.setFixedHeight(48); box.setTabChangesFocus(True)
                    box.setPlaceholderText(TEMPLATE_DEFAULTS[_element])
                    box.setToolTip({"current": "Por ejemplo: {current}[ ({grade})]", "next": "Por ejemplo: {next}[ {next_grade}]",
                                    "beats": "Por ejemplo: en {in}"}[_element])
                    box.setStyleSheet("QPlainTextEdit{background:#17181b;color:#e3e5ea;border:1px solid #3a3c44;border-radius:5px;padding:4px 8px;}")
                    box.textChanged.connect(self._changed); self.templates[field] = box; wide(box)
                self.template_help = QLabel(TEMPLATE_HELP); self.template_help.setObjectName("hint"); self.template_help.setWordWrap(True); wide(self.template_help)
                self.template_warning = QLabel(); self.template_warning.setWordWrap(True); self.template_warning.setStyleSheet("color:#e5894a;")
                self.template_warning.setVisible(False); wide(self.template_warning)
                links = " · ".join(f'<a href="{i}" style="color:#7fb0ff">{name}</a>' for i, (name, _text) in enumerate(EXAMPLES))     # enlaces, no botones: sin cajas con borde
                self.examples = QLabel("Ejemplos: " + links); self.examples.setWordWrap(True); self.examples.setTextFormat(Qt.RichText)
                self.examples.linkActivated.connect(lambda href: self.templates["chord_template"].setPlainText(EXAMPLES[int(href)][1]))
                self.examples.linkHovered.connect(lambda href: QToolTip.showText(QCursor.pos(), EXAMPLES[int(href)][1].replace("\n", "  ⏎  ")) if href else QToolTip.hideText())
                wide(self.examples)
                self.original_template = QLabel(); self.original_template.setWordWrap(True); self.original_template.setObjectName("hint")
                self.original_template.setTextInteractionFlags(Qt.TextSelectableByMouse); wide(self.original_template)
            if el.key == "chords":
                block("Esta canción")
                for key, title in (("group", "Posición y distribución del grupo"), ("row", "Posición de la fila y compases"), ("sizes", "Tamaños")):
                    lb = QLabel(); lb.setTextFormat(Qt.RichText); lb.setWordWrap(True); lb.linkActivated.connect(lambda _h, k=key: self._restore(k))
                    lb.setProperty("title", title); self.own[key] = lb; wide(lb)
                self.btn_default = QLabel('<a href="#" style="color:#7fb0ff">Usar como predeterminada</a>')
                self.btn_default.setWordWrap(True); self.btn_default.linkActivated.connect(lambda _h: self._make_default()); wide(self.btn_default)
                self.lbl_warnings = QLabel(); self.lbl_warnings.setWordWrap(True); self.lbl_warnings.setStyleSheet("color:#e5894a;"); wide(self.lbl_warnings)
                self.btn_fit = QLabel('<a href="#" style="color:#7fb0ff">Ajustar al vídeo</a>')
                self.btn_fit.linkActivated.connect(lambda _h: self._fit_now()); wide(self.btn_fit); self.btn_fit.setVisible(False)
            form.setRowStretch(row[0], 1)
            page.addLayout(left); page.addLayout(form); page.addStretch(1)
            return f

        cards = QTabWidget(); self.tabs = cards                 # una pestaña por elemento, todas con los mismos ajustes
        for el in ELEMENTS:
            cards.addTab(card(el), el.title)

        self.size, self.opacity, self.margin = self.sliders["size"], self.sliders["opacity"], self.sliders["margin"]
        self.cmb_bar = QComboBox()
        for k, v_ in TOOLBAR_MODES.items():
            self.cmb_bar.addItem(v_, k)
        self.cmb_bar.currentIndexChanged.connect(self._changed)
        br = QHBoxLayout(); br.addWidget(QLabel("Botonera sobre el vídeo:")); br.addWidget(self.cmb_bar); br.addStretch(1)

        lay = QVBoxLayout(self); lay.setContentsMargins(16, 14, 16, 12); lay.setSpacing(12)
        lay.addWidget(cards); lay.addLayout(br)
        row = QHBoxLayout()
        self.btn_reset = QPushButton("Restablecer"); self.btn_reset.clicked.connect(self._reset)
        self.btn_close = QPushButton("Cerrar"); self.btn_close.clicked.connect(self.accept)
        row.addWidget(self.btn_reset); row.addStretch(); row.addWidget(self.btn_close)
        lay.addLayout(row)

        self._clicked_anchor = None
        self._load_into_widgets()

    def detach_pages(self):
        """Saca los contenidos para mostrarlos en la ventana «Ajustes»: ([(clave, título, página)], selector de botonera, botón «Restablecer»). Deja este diálogo vacío."""
        pages = []
        for el in ELEMENTS:
            title = self.tabs.tabText(0); w = self.tabs.widget(0); self.tabs.removeTab(0)
            w.layout().setContentsMargins(0, 0, 0, 0)            # el contenido empieza en el mismo borde que el título de la página
            pages.append((el.key, title, w))
        self.hide()
        return pages, self.cmb_bar, self.btn_reset

    @staticmethod
    def _slider(lo, hi):
        s = QSlider(Qt.Horizontal); s.setRange(lo, hi); s.setMinimumWidth(160)
        return s

    def _paint_color_buttons(self):
        for n, b in self.colors.items():
            b.setStyleSheet(f"background:{getattr(self.cfg, n)}; border:1px solid #555; border-radius:5px;")

    def _bool_widgets(self):
        """Casillas por campo de la configuración (incluye «mostrar el metrónomo», que es el campo `enabled`)."""
        return {"enabled": self.chk_enabled, **self.chk}

    def _load_into_widgets(self):
        c = self.cfg
        widgets = [*self.sliders.values(), *self._bool_widgets().values(), *self.templates.values(), *self.combos.values(), self.cmb_bar,
                   *[b for g in self.groups.values() for b in g.buttons()]]
        for w in widgets:
            w.blockSignals(True)
        for n, w in self._bool_widgets().items():
            w.setChecked(getattr(c, n))
        for n, w in self.templates.items():
            if w.toPlainText() != getattr(c, n):                      # no se toca lo que se está escribiendo si ya es lo mismo (se perdería el cursor)
                w.setPlainText(getattr(c, n))
        self.cmb_bar.setCurrentIndex(self.cmb_bar.findData(c.toolbar))
        for n, w in self.combos.items():
            w.setCurrentIndex(w.findData(getattr(c, n)))
        for el in ELEMENTS:
            free = getattr(c, el.x) >= 0
            self._show_anchor(el, free)
        for field, sl in self.sliders.items():
            sl.setValue(getattr(c, field))
        for w in widgets:
            w.blockSignals(False)
        self._labels(); self._paint_color_buttons(); self._warn_about_template(); self.refresh_song_state()

    def refresh_song_state(self):
        """Qué es propio de la canción abierta, los avisos de composición y la plantilla antigua que no se pudo repartir."""
        c = self.cfg
        own = c.own_blocks()
        for key, lb in self.own.items():
            title = lb.property("title")
            lb.setText(f'{title}: propio de esta canción · <a href="#" style="color:#7fb0ff">restablecer</a>' if key in own else f"{title}: como la predeterminada")
            lb.setVisible(c.bound)
        self.btn_default.setVisible(bool(own))
        messages = list(self.warnings())
        if c.chord_arrow and c.chord_next and any(a in c.chord_next_template for a in "→←↑↓"):
            messages.append("La plantilla del siguiente ya tiene una flecha: con «Flecha del actual al siguiente» se verán dos.")
        self.lbl_warnings.setText("\n".join(messages)); self.lbl_warnings.setVisible(bool(messages))
        self.btn_fit.setVisible(self.fit is not None and bool(self.fit(dry=True)))
        original = c.chord_template_original
        self.original_template.setText(f"Tu plantilla anterior mezclaba actual y siguiente, así que no se ha repartido sola. Era:\n{original}" if original else "")
        self.original_template.setVisible(bool(original))

    def _apply(self):
        """Tras cambiar `cfg` por código: guarda, avisa a la ventana (que guarda lo propio de la canción) y repinta."""
        self.cfg.save()
        self.view.overlayMoved.emit()
        self._load_into_widgets()
        self.view.viewport().update(); self.view.refresh_bar()

    def _restore(self, block: str):
        self.cfg.restore_block(block)
        self._apply()

    def _make_default(self):
        self.cfg.make_default()
        self._apply()

    def _reset_proportions(self):
        d = OverlayConfig()
        self.cfg.chord_next_scale, self.cfg.chord_beats_scale = d.chord_next_scale, d.chord_beats_scale
        self._apply()

    def _fit_now(self):
        if self.fit is not None:
            for field, value in self.fit().items():
                setattr(self.cfg, field, value)
            self._apply()

    def _warn_about_template(self):
        """Avisa de lo que no se entiende en el texto del cuadro, etiquetas que no existen y corchetes sin pareja (una errata se vería tal cual sobre el vídeo)."""
        if self.template_warning is None:
            return
        texts = [w.toPlainText() for w in self.templates.values()]
        bad = [x for field, element, _t in TEMPLATES if field in self.templates for x in unknown_tags(self.templates[field].toPlainText(), ELEMENT_TAGS[element])]
        warnings = []
        if bad:
            warnings.append("No existe: " + ", ".join("{" + x + "}" for x in bad) + " (en esa plantilla). Las de otro elemento quedan vacías; las demás se escriben tal cual.")
        if any(unpaired_brackets(text) for text in texts):
            warnings.append("A un corchete le falta su pareja: se escribirá tal cual (un corchete de verdad se escribe \\[ o \\]).")
        self.template_warning.setText("\n".join(warnings))
        self.template_warning.setVisible(bool(warnings))

    def _show_anchor(self, el: Element, free: bool):
        """Marca la esquina del elemento (o ninguna si está en posición libre) y dice cuál es el caso."""
        g = self.groups[el.key]
        g.setExclusive(False)                       # un grupo exclusivo no deja desmarcar el botón activo por código
        for b in g.buttons():
            b.setChecked(not free and b.property("anchor") == getattr(self.cfg, el.anchor))
        g.setExclusive(True)
        self.free_hint[el.key].setText("Posición libre: la has arrastrado sobre el vídeo." if free
                                       else "También puedes arrastrarlo sobre el vídeo.")

    def _labels(self):
        for field, sl in self.sliders.items():
            self.lbl[field].setText(f"{sl.value()} %")

    def _anchor_clicked(self, key):
        self._clicked_anchor = key
        try:
            self._changed()
        finally:
            self._clicked_anchor = None

    def _changed(self, *_):
        c = self.cfg
        for n, w in self._bool_widgets().items():
            setattr(c, n, w.isChecked())
        for el in ELEMENTS:                                   # elegir una esquina descarta la posición arrastrada
            b = self.groups[el.key].checkedButton()
            if b is not None and self._clicked_anchor == el.key:
                setattr(c, el.anchor, b.property("anchor")); setattr(c, el.x, -1.0); setattr(c, el.y, -1.0)
            self._show_anchor(el, getattr(c, el.x) >= 0)
        c.toolbar = self.cmb_bar.currentData() or c.toolbar
        for field, sl in self.sliders.items():
            setattr(c, field, sl.value())
        for field, w in self.templates.items():
            setattr(c, field, w.toPlainText())
        for field, w in self.combos.items():
            setattr(c, field, w.currentData())
        self._labels(); self._warn_about_template()
        c.save()
        self.view.overlayMoved.emit(); self.refresh_song_state()
        self.view.viewport().update(); self.view.refresh_bar()

    def _pick(self, name):
        col = QColorDialog.getColor(QColor(getattr(self.cfg, name)), self, "Color")
        if col.isValid():
            setattr(self.cfg, name, col.name())
            self._paint_color_buttons()
            self.cfg.save()
            self.view.viewport().update()

    def _reset(self):
        """Todo de fábrica: la configuración global y lo propio de la canción abierta."""
        new = OverlayConfig()
        for f in fields(new):
            setattr(self.cfg, f.name, getattr(new, f.name))
        if self.cfg.bound:
            self.cfg.make_default()
        self._apply()
