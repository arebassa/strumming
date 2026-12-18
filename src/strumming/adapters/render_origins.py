"""Adaptador del puerto `RenderOrigins`: el registro de origen de la caché de ralentización, en un único JSON junto a los vídeos ralentizados.

Ver «Vídeo ralentizado» y «Obsoleto» en CONTEXT.md. Una entrada por nombre de archivo con la ruta, el tamaño y la fecha del vídeo del que salió y la
calidad. Un registro que falta o no se puede leer equivale a no saber nada («sin datos»): nunca impide listar ni borrar."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from ..domain.slow_cache import Origin

FILE = "origenes.json"
VERSION = 1


class JsonRenderOrigins:
    def load(self, cache) -> dict[str, Origin]:
        try:
            items = json.loads((Path(cache) / FILE).read_text(encoding="utf-8"))["origenes"]
            if not isinstance(items, dict):
                return {}
        except (OSError, ValueError, KeyError, TypeError):
            return {}
        out = {}
        for name, o in items.items():
            try:
                out[str(name)] = Origin(str(o["video"]), int(o["size"]), int(o["mtime"]), str(o["quality"]))
            except (KeyError, TypeError, ValueError):
                continue                                    # una entrada rota no estropea las demás
        return out

    def remember(self, cache, name, origin) -> None:
        cache = Path(cache)
        entries = self._alive(cache, self.load(cache))
        entries[name] = origin
        self._write(cache, entries)

    def forget(self, cache, names: Iterable[str]) -> None:
        cache = Path(cache)
        before = self.load(cache)
        gone = set(names)
        entries = self._alive(cache, {n: o for n, o in before.items() if n not in gone})
        if entries != before:
            self._write(cache, entries)

    @staticmethod
    def _alive(cache: Path, entries: dict[str, Origin]) -> dict[str, Origin]:
        """Solo las entradas de archivos que siguen en la caché (el registro no acumula restos de lo ya borrado)."""
        return {n: o for n, o in entries.items() if (cache / n).exists()}

    @staticmethod
    def _write(cache: Path, entries: dict[str, Origin]) -> None:
        data = {"version": VERSION, "origenes": {n: {"video": o.video, "size": o.size, "mtime": o.mtime, "quality": o.quality}
                                                 for n, o in sorted(entries.items())}}
        path = cache / FILE
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)                                   # nunca queda a medias
