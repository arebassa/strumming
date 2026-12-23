"""El dibujo de los acordes sobre el vídeo (PRD 0021): grupo (actual, siguiente, pulsos) y fila del compás.

Primero se mide el sitio de cada elemento con todo lo que puede llegar a escribir en la canción y se coloca (`layout`); después se pinta dentro de ese
sitio lo de cada instante, así que nada se mueve durante la reproducción ni en la exportación. La pantalla y el vídeo exportado usan este mismo código."""
from __future__ import annotations

from typing import NamedTuple, Optional

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen, QPolygonF

from ...domain import overlay_layout as geo
from ...domain.chord_reading import ChordInfo, SongChords
from ...domain.chord_template import render, render_one
from ...domain.overlay_layout import Rect

FLASH_S = 0.40                  # destello del acorde actual, en segundos del vídeo original
FUTURE = 0.55                   # los compases que vienen, atenuados
CELLS_NONE, CELLS_ALL, CELLS_CHANGES = "none", "all", "changes"
SUBDIVISION_MODES = {CELLS_NONE: "Ninguna", CELLS_ALL: "Todas", CELLS_CHANGES: "Solo en pulsos con cambios"}
_MARK = "\x01"                  # envuelve el nombre para saber dónde ha quedado dentro del texto de la plantilla
_GREYS = ("#9a9aa6", "#62636d")


def _col(hexstr: str, alpha: float) -> QColor:
    c = QColor(hexstr)
    c.setAlphaF(max(0.0, min(1.0, alpha)))
    return c


def _font(px: float) -> QFont:
    f = QFont("Helvetica Neue"); f.setBold(True); f.setPixelSize(max(8, int(px)))
    return f


# ───────────────────────── el texto de cada elemento

def _element_lines(cfg, which: str, name: Optional[str], grade: Optional[str], beats: tuple = (None, None)) -> list[str]:
    """Las líneas de un elemento, con el nombre marcado; [] si no tiene nada que escribir."""
    if which == "beats":
        text_in, n = beats
        if text_in is None:
            return []
        lines = render(cfg.chord_beats_template, {"in": text_in, "beats": n})
        return lines if lines != [""] else [text_in]
    if name is None:
        return []
    marked = f"{_MARK}{name}{_MARK}"
    if which == "current":
        return render(cfg.chord_template, {"current": marked, "grade": grade})
    lines = render(cfg.chord_next_template, {"next": marked, "next_grade": grade})
    return lines if lines != [""] else [marked]


class _Line(NamedTuple):
    text: str
    px: float
    before: float           # de la izquierda del texto al centro de lo que manda (el nombre)
    after: float            # de ese centro a la derecha
    height: float


class _Block(NamedTuple):
    lines: tuple
    name: int               # la línea del nombre: su centro es el centro del hueco


def _block(lines: list[str], big: float, small: float) -> Optional[_Block]:
    if not lines:
        return None
    out, name_at = [], next((i for i, s in enumerate(lines) if _MARK in s), 0)
    for i, raw in enumerate(lines):
        px = big if i == 0 else small
        fm = QFontMetricsF(_font(px))
        text = raw.replace(_MARK, "")
        width = fm.horizontalAdvance(text)
        parts = raw.split(_MARK)
        if i == name_at and len(parts) >= 3:
            centre = fm.horizontalAdvance(parts[0]) + fm.horizontalAdvance(parts[1]) / 2
        else:
            centre = width / 2
        out.append(_Line(text, px, centre, width - centre, fm.height()))
    return _Block(tuple(out), name_at)


def _extent(b: _Block) -> tuple[float, float]:
    """(medio ancho, medio alto) alrededor del centro del nombre."""
    half_w = max(max(l.before, l.after) for l in b.lines)
    above = sum(l.height for l in b.lines[:b.name])
    below = sum(l.height for l in b.lines[b.name + 1:])
    return half_w, b.lines[b.name].height / 2 + max(above, below)


def _fs(cfg, vh: float, size: int) -> float:
    return max(8.0, vh * 0.05 * size / 100)


def _fonts(cfg, vh: float, which: str) -> tuple[float, float]:
    fs = _fs(cfg, vh, cfg.chord_size)
    big, small = fs * 1.3, fs * 0.62
    k = {"current": 1.0, "next": cfg.chord_next_scale / 100, "beats": cfg.chord_beats_scale / 100}[which]
    return big * k, small * k


def _contents(cfg, song: SongChords, which: str) -> list[tuple[list[str], Optional[int]]]:
    """Todo lo que el elemento puede llegar a escribir, con el compás donde pasa."""
    if which == "beats":
        return [(_element_lines(cfg, which, None, None, b), None) for b in song.beats]
    source = song.currents if which == "current" else song.nexts
    return [(_element_lines(cfg, which, n, d), bar) for n, d, bar in source]


def _hole(cfg, song: SongChords, vh: float, which: str) -> tuple[float, float, Optional[tuple]]:
    """(ancho, alto, causa del ancho) del sitio reservado; la causa es (texto, compás)."""
    big, small = _fonts(cfg, vh, which)
    pad = _fs(cfg, vh, cfg.chord_size) * 0.45
    half_w = half_h = 0.0
    cause = None
    for lines, bar in _contents(cfg, song, which):
        b = _block(lines, big, small)
        if b is None:
            continue
        w, h = _extent(b)
        if w > half_w:
            half_w, cause = w, (" ".join(l.text for l in b.lines), bar)
        half_h = max(half_h, h)
    if not half_w:
        return 0.0, 0.0, None
    return 2 * half_w + pad * 1.6, 2 * half_h + pad * 0.7, cause


# ───────────────────────── la fila

class _RowMetrics(NamedTuple):
    px: float
    cell: float
    pad: float
    names: float            # alto de la zona de los nombres
    thin: float             # grosor de un tramo de la línea; el activo, el doble
    w: float
    h: float                # alto del conjunto (todas las filas)
    cause: Optional[tuple]  # (texto, compás, pulso) de la casilla más ancha
    first: float            # alto con una sola fila
    step: float             # de una fila a la siguiente


def _label(cfg, name: str, grade: Optional[str], late: bool) -> str:
    return ("›" if late else "") + render_one(cfg.chord_template, {"current": name, "grade": grade})


def _row_metrics(cfg, song: SongChords, vh: float) -> _RowMetrics:
    fs = _fs(cfg, vh, cfg.chord_row_size)
    px = fs * 0.95
    fm = QFontMetricsF(_font(px))
    inner, pad = fs * 0.22, fs * 0.4
    cell, cause = fs * 1.7, None
    for bar, beat, items in song.cells:
        labels = [_label(cfg, n, d, late) for n, d, late in items]
        width = sum(fm.horizontalAdvance(s) + 2 * inner for s in labels) + inner
        if width > cell:
            cell, cause = width, (" ".join(labels), bar, beat)
    names = fm.height() + inner
    thin = max(2.0, fs * 0.09)
    first = pad + names + thin * 7 + pad * 0.5
    step = names + thin * 7 + pad
    return _RowMetrics(px, cell, pad, names, thin, song.bar_beats * cell + 2 * pad, first + (cfg.chord_bars - 1) * step, cause, first, step)


# ───────────────────────── colocar

class Layout(NamedTuple):
    rects: dict                     # "current", "next", "beats" (huecos del grupo) y "row", respecto a la esquina del vídeo
    anchor: tuple                   # el punto de referencia, en píxeles
    causes: dict                    # elemento → lo que marca su ancho
    row: _RowMetrics


_KEY = ("chord_template", "chord_next_template", "chord_beats_template", "chord_size", "chord_row_size", "chord_next_scale", "chord_beats_scale",
        "chord_next_side", "chord_beats_with", "chord_x", "chord_y", "chord_anchor", "chord_margin", "chord_row_x", "chord_row_y", "chord_row_joined", "chord_bars")
_CACHE: dict = {}


def layout(cfg, song: SongChords, width: float, height: float) -> Layout:
    key = (tuple(getattr(cfg, f) for f in _KEY), song, round(width, 2), round(height, 2))
    got = _CACHE.get(key)
    if got is not None:
        return got
    from .overlay import anchor_xy
    fs = _fs(cfg, height, cfg.chord_size)
    margin = height * cfg.chord_margin / 100
    holes = {k: _hole(cfg, song, height, k) for k in ("current", "next", "beats")}
    rects = geo.group(holes["current"][:2], holes["next"][:2], holes["beats"][:2], cfg.chord_next_side, cfg.chord_beats_with,
                      fs * 0.65, fs * 0.08)
    point = (cfg.chord_x, cfg.chord_y) if cfg.chord_x >= 0 and cfg.chord_y >= 0 else None
    rects, anchor = geo.place_group(rects, width, height, margin, point, anchor_xy(cfg.chord_anchor))
    row = _row_metrics(cfg, song, height)
    free = None
    if not cfg.chord_row_joined and cfg.chord_row_x >= 0 and cfg.chord_row_y >= 0:
        free = (cfg.chord_row_x, cfg.chord_row_y)
    rects["row"] = geo.place_row((row.w, row.h), geo.union(rects.values()), width, height, margin, fs * 0.5, free, row.first)
    causes = {k: v[2] for k, v in holes.items()}
    causes["row"] = row.cause
    out = Layout(rects, anchor, causes, row)
    if len(_CACHE) > 64:
        _CACHE.clear()
    _CACHE[key] = out
    return out


def song_of(info: ChordInfo) -> SongChords:
    """Lo de la canción; para una información suelta (un ejemplo), lo que ella misma dice."""
    if info.song is not None:
        return info.song
    cells = []
    if info.row is not None:
        for c in range(info.row.beats):
            items = tuple((i.label, i.degree, i.late) for i in info.row.items if i.cell == c)
            if items:
                cells.append((None, c + 1, items))
    nexts = ((info.next_label, info.next_degree, None),) if info.next_label else ()
    beats = ((info.next_in, info.next_beats),) if info.next_in else ()
    return SongChords(((info.label, info.degree, None),), nexts, beats, tuple(cells), info.row.beats if info.row else 4)


def shown(cfg) -> tuple:
    """Los elementos activos."""
    flags = {"current": cfg.chord_show_current, "next": cfg.chord_next, "beats": cfg.chord_beats, "row": cfg.chord_bar}
    return tuple(k for k, on in flags.items() if on and cfg.chord_enabled)


def _place(video: QRectF, r: Rect) -> QRectF:
    return QRectF(video.x() + r.x, video.y() + r.y, r.w, r.h)


def boxes(video: QRectF, cfg, info: Optional[ChordInfo]) -> dict:
    """Lo que se puede coger con el ratón: {"chord": el grupo, "chordrow": la fila}."""
    if info is None or not cfg.chord_enabled:
        return {}
    lay = layout(cfg, song_of(info), video.width(), video.height())
    on = shown(cfg)
    out = {}
    g = geo.union([lay.rects[k] for k in ("current", "next", "beats") if k in on])
    if g.w:
        out["chord"] = _place(video, g)
    if "row" in on and lay.rects["row"].w:
        out["chordrow"] = _place(video, lay.rects["row"])
    return out


# ───────────────────────── pintar

def _background(p: QPainter, cfg, rect: QRectF, radius: float, op: float) -> None:
    if cfg.chord_background:
        p.setPen(Qt.NoPen); p.setBrush(_col("#000000", 0.55 * op))
        p.drawRoundedRect(rect, radius, radius)


def _draw_block(p: QPainter, cfg, rect: QRectF, b: _Block, op: float) -> None:
    centre = rect.center()
    name = b.lines[b.name]
    y = centre.y() - name.height / 2 - sum(l.height for l in b.lines[:b.name])
    p.setPen(QPen(_col(cfg.chord_text_color, op)))
    for l in b.lines:
        p.setFont(_font(l.px))
        fm = QFontMetricsF(p.font())
        p.drawText(QPointF(centre.x() - l.before, y + fm.ascent()), l.text)
        y += l.height


def _draw_arrow(p: QPainter, cfg, a: Rect, b: Rect, video: QRectF, fs: float, op: float) -> None:
    """Del actual (`a`) al siguiente (`b`), centrada en el hueco que queda entre los dos."""
    side = cfg.chord_next_side
    size = fs * 0.22
    if side in ("right", "left"):
        d = (1.0, 0.0) if side == "right" else (-1.0, 0.0)
        edge = (a.right if side == "right" else a.x)
        cx, cy = edge + d[0] * fs * 0.325, a.cy
    else:
        d = (0.0, 1.0) if side == "down" else (0.0, -1.0)
        edge = (a.bottom if side == "down" else a.y)
        cx, cy = a.cx, edge + d[1] * fs * 0.325
    cx, cy = cx + video.x(), cy + video.y()
    tip = QPointF(cx + d[0] * size, cy + d[1] * size)
    left = QPointF(cx - d[0] * size - d[1] * size, cy - d[1] * size + d[0] * size)
    right = QPointF(cx - d[0] * size + d[1] * size, cy - d[1] * size - d[0] * size)
    p.setPen(QPen(_col("#000000", 0.6 * op), max(1.0, fs * 0.05))); p.setBrush(_col(cfg.chord_text_color, op))
    p.drawPolygon(QPolygonF([tip, left, right]))


def _draw_row(p: QPainter, cfg, video: QRectF, lay: Layout, info: ChordInfo, op: float) -> None:
    """El compás que suena y, debajo y atenuados, los que vienen; las casillas de todos, alineadas."""
    m = lay.row
    box = _place(video, lay.rects["row"])
    _background(p, cfg, box, m.pad, op)
    for i, row in enumerate((info.row, *info.upcoming)[:cfg.chord_bars]):
        y = box.y() + m.pad + i * m.step
        if i:
            p.setPen(Qt.NoPen); p.setBrush(_col(cfg.chord_text_color, 0.3 * op))
            p.drawRect(QRectF(box.x() + m.pad, y - m.pad * 0.55, box.width() - 2 * m.pad, max(1.0, m.thin * 0.4)))
        if row is not None:
            _draw_bar(p, cfg, video, m, row, box.x() + m.pad, y, op * (FUTURE if i else 1.0), playing=i == 0)


def _draw_bar(p: QPainter, cfg, video: QRectF, m: _RowMetrics, row, x0: float, y0: float, op: float, playing: bool) -> None:
    fm = QFontMetricsF(_font(m.px))
    p.setFont(_font(m.px))
    inner = _fs(cfg, video.height(), cfg.chord_row_size) * 0.22
    first, last = row.audible or (0, row.beats)                          # de un compás cortado por un bucle solo se ve lo que suena
    for c in range(first, last):
        items = [i for i in row.items if i.cell == c]
        if not items:
            p.setPen(QPen(_col(cfg.chord_text_color, 0.45 * op)))
            p.drawText(QRectF(x0 + c * m.cell, y0, m.cell, m.names), Qt.AlignCenter, "·")
            continue
        labels = [_label(cfg, i.label, i.degree, i.late) for i in items]
        widths = [fm.horizontalAdvance(s) + 2 * inner for s in labels]
        x = x0 + c * m.cell + (m.cell - sum(widths)) / 2
        for item, text, w in zip(items, labels, widths):
            r = QRectF(x, y0, w, m.names)
            if item.active:
                p.setPen(Qt.NoPen); p.setBrush(_col(cfg.chord_color, 0.9 * op))
                p.drawRoundedRect(r, inner * 1.5, inner * 1.5)
            p.setPen(QPen(_col(cfg.chord_text_color, op * (1.0 if item.active else 0.6))))
            p.drawText(r, Qt.AlignCenter, text)
            x += w
    t = m.thin
    mid = y0 + m.names + t * 3
    p.setPen(Qt.NoPen)
    for n, item in enumerate(row.items):                                  # la línea de duración: el activo, de su color y más grueso
        a, b = x0 + item.start * m.cell, x0 + item.end * m.cell
        th = 2 * t if item.active else t
        p.setBrush(_col(cfg.chord_color if item.active else _GREYS[n % 2], op))
        p.drawRect(QRectF(a + t * 0.5, mid - th / 2, max(1.0, b - a - t), th))
    p.setBrush(_col(cfg.chord_text_color, 0.8 * op))
    for c in range(first, last + 1):                                      # marcas de pulso
        p.drawRect(QRectF(x0 + c * m.cell - t * 0.4, mid - t * 2.5, t * 0.8, t * 5))
    mode = cfg.chord_subdivisions
    beats = range(first, last) if mode == CELLS_ALL else (row.changing if mode == CELLS_CHANGES else ())
    p.setBrush(_col(cfg.chord_text_color, 0.65 * op))
    for c in beats:                                                       # y de subdivisión, más pequeñas
        for f in row.ticks[c]:
            p.drawRect(QRectF(x0 + (c + f) * m.cell - t * 0.3, mid - t * 1.3, t * 0.6, t * 2.6))
    if playing and cfg.chord_beat_mark:
        p.setBrush(_col(cfg.chord_text_color, op))
        p.drawRect(QRectF(x0 + row.beat * m.cell + t, mid + t * 3, m.cell - 2 * t, t))


def paint_chord_overlay(p: QPainter, video: QRectF, cfg, info: Optional[ChordInfo]) -> Optional[QRectF]:
    """Dibuja los acordes del instante; devuelve el recuadro del grupo (o el de la fila), None si no se dibuja nada."""
    if not cfg.chord_enabled or info is None:
        return None
    lay = layout(cfg, song_of(info), video.width(), video.height())
    op = cfg.chord_opacity / 100
    fs = _fs(cfg, video.height(), cfg.chord_size)
    radius = fs * 0.4
    on = shown(cfg)
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    contents = {"current": _element_lines(cfg, "current", info.label, info.degree),
                "next": _element_lines(cfg, "next", info.next_label, info.next_degree),
                "beats": _element_lines(cfg, "beats", None, None, (info.next_in, info.next_beats))}
    drawn = []
    for which, lines in contents.items():
        block = _block(lines, *_fonts(cfg, video.height(), which)) if which in on else None
        if block is None:
            continue
        rect = _place(video, lay.rects[which])
        _background(p, cfg, rect, radius, op)
        if which == "current" and cfg.chord_flash and info.changed:
            k = max(0.0, 1.0 - info.since / FLASH_S)
            if k > 0:
                p.setPen(Qt.NoPen); p.setBrush(_col(cfg.chord_color, 0.85 * k * op))
                p.drawRoundedRect(rect, radius, radius)
        _draw_block(p, cfg, rect, block, op)
        drawn.append(lay.rects[which])
    if cfg.chord_arrow and "next" in on and contents["next"]:
        _draw_arrow(p, cfg, lay.rects["current"], lay.rects["next"], video, fs, op)
    if "row" in on and info.row is not None:
        _draw_row(p, cfg, video, lay, info, op)
        if not drawn:
            drawn.append(lay.rects["row"])
    p.restore()
    return _place(video, geo.union(drawn)) if drawn else None


# ───────────────────────── configurar: contornos y avisos

def paint_guides(p: QPainter, video: QRectF, cfg, info: ChordInfo, example: bool = False) -> None:
    """El sitio reservado de cada elemento activo y el punto de referencia. Solo al configurar: nunca en el vídeo exportado ni practicando."""
    lay = layout(cfg, song_of(info), video.width(), video.height())
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setBrush(Qt.NoBrush)
    for which in shown(cfg):
        r = lay.rects[which]
        if not r.w:
            continue
        for colour, width in (("#000000", 3.0), ("#ffffff", 1.0)):
            p.setPen(QPen(QColor(colour), width, Qt.DashLine))
            p.drawRect(_place(video, r))
    c = QPointF(video.x() + lay.anchor[0], video.y() + lay.anchor[1])
    for colour, width in (("#000000", 4.0), ("#ffd24a", 2.0)):
        p.setPen(QPen(QColor(colour), width))
        p.drawLine(c + QPointF(-9, 0), c + QPointF(9, 0)); p.drawLine(c + QPointF(0, -9), c + QPointF(0, 9))
    if example:
        p.setFont(_font(14)); box = QRectF(video.x() + 8, video.y() + 8, 90, 24)
        p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0, 190)); p.drawRoundedRect(box, 6, 6)
        p.setPen(QPen(QColor("#ffd24a"))); p.drawText(box, Qt.AlignCenter, "Ejemplo")
    p.restore()


NAMES = {"group": "El grupo de acordes", "current": "El acorde actual", "next": "El acorde siguiente", "beats": "Los pulsos restantes",
         "row": "La fila del compás", "metro": "el metrónomo", "speed": "la velocidad", "section": "la sección"}


def _because(lay: Layout, keys) -> str:
    """Qué contenido marca el ancho, de entre esos elementos: el más ancho."""
    best = max((k for k in keys if lay.causes.get(k)), key=lambda k: lay.rects[k].w, default=None)
    if best is None:
        return ""
    cause = lay.causes[best]
    where = ""
    if len(cause) > 1 and cause[1] is not None:
        where = f" del compás {cause[1]}" + (f", pulso {cause[2]}" if len(cause) > 2 else "")
    return f" Lo que marca el tamaño es «{cause[0]}»{where}."


def too_big(cfg, song: SongChords, width: float, height: float) -> list[tuple[str, str]]:
    """[(«group» o «row», mensaje)] de lo que no cabe en el vídeo se ponga donde se ponga."""
    lay = layout(cfg, song, width, height)
    margin = height * cfg.chord_margin / 100
    on = shown(cfg)
    out = []
    groups = (("group", [k for k in ("current", "next", "beats") if k in on]), ("row", ["row"] if "row" in on else []))
    for name, keys in groups:
        if not keys:
            continue
        over_w, over_h = geo.overflow(geo.union([lay.rects[k] for k in keys]), width, height, margin)
        parts = [f"un {max(1, round(v * 100))} % el {d} disponible" for v, d in ((over_w, "ancho"), (over_h, "alto")) if v > 0.001]
        if parts:
            out.append((name, f"{NAMES[name]} supera {' y '.join(parts)}." + _because(lay, keys)))
    return out


def composition_warnings(cfg, song: SongChords, width: float, height: float, others: Optional[dict] = None) -> list[str]:
    """Lo que no cabe y lo que se pisa entre elementos independientes. `others` = {«metro»|«speed»|«section»: Rect} de los demás activos."""
    lay = layout(cfg, song, width, height)
    on = shown(cfg)
    out = [message for _k, message in too_big(cfg, song, width, height)]
    mine = {}
    g = geo.union([lay.rects[k] for k in ("current", "next", "beats") if k in on])
    if g.w:
        mine["group"] = g
    if "row" in on and lay.rects["row"].w:
        mine["row"] = lay.rects["row"]
    names = list(mine.items())
    pairs = [(a, b) for i, a in enumerate(names) for b in names[i + 1:]] + [(a, b) for a in names for b in (others or {}).items()]
    for (ka, ra), (kb, rb) in pairs:
        if geo.overlaps(ra, rb):
            out.append(f"{NAMES[ka]} se solapa con {NAMES[kb][0].lower() + NAMES[kb][1:]}.")
    return out


def fit_to_video(cfg, song: SongChords, width: float, height: float) -> dict:
    """«Ajustar al vídeo»: los tamaños (grupo y/o fila) más grandes que caben, sin tocar las proporciones. {campo: valor} de lo que cambia."""
    from dataclasses import replace
    out = {}
    for name, field in (("group", "chord_size"), ("row", "chord_row_size")):
        if name not in [k for k, _m in too_big(cfg, song, width, height)]:
            continue
        lo, hi = 30, getattr(cfg, field)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if name in [k for k, _m in too_big(replace(cfg, **{field: mid}), song, width, height)]:
                hi = mid - 1
            else:
                lo = mid
        out[field] = lo
    return out
