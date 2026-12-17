"""Adaptadores de los puertos `ProjectFiles` y `Archive`: copiar/mover/medir en disco y `.zip`."""
from __future__ import annotations

import os
import shutil
import zipfile
from pathlib import Path

from ..application.errors import Cancelled

CHUNK = 1 << 20          # se copia por trozos de 1 MB para poder avisar del avance y cancelar


class DiskProjectFiles:
    def exists(self, path):
        return Path(path).exists()

    def same_file(self, a, b):
        try:
            return os.path.samefile(a, b)
        except OSError:
            return False

    def size(self, path):
        p = Path(path)
        if p.is_dir():
            return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
        return p.stat().st_size if p.exists() else 0

    def free_bytes(self, path):
        p = Path(path)
        while not p.exists() and p != p.parent:             # el destino puede no existir aún: se mide su primer padre que sí
            p = p.parent
        return shutil.disk_usage(p).free

    def make_dir(self, path):
        Path(path).mkdir(parents=True, exist_ok=False)

    def copy(self, src, dst):
        Path(dst).parent.mkdir(parents=True, exist_ok=True)
        part = Path(dst).with_name(Path(dst).name + ".part")
        shutil.copy2(src, part)
        part.replace(dst)

    def move(self, src, dst):
        Path(dst).parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))

    def remove_tree(self, path):
        p = Path(path)
        if p.is_dir():
            shutil.rmtree(p)
        elif p.exists():
            p.unlink()

    def list_files(self, folder):
        p = Path(folder)
        return sorted(f for f in p.iterdir() if f.is_file()) if p.is_dir() else []


class ZipArchive:
    def pack(self, dest, entries, progress=None, cancel=None):
        dest = Path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_name(dest.name + ".part")
        total = max(sum(Path(p).stat().st_size for p, _ in entries), 1)
        done = 0
        try:
            with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED) as z:
                for path, name in entries:
                    info = zipfile.ZipInfo.from_file(path, name); info.compress_type = zipfile.ZIP_DEFLATED
                    with open(path, "rb") as src, z.open(info, "w", force_zip64=True) as dst:
                        while chunk := src.read(CHUNK):
                            if cancel is not None and cancel.is_set():
                                raise Cancelled()
                            dst.write(chunk); done += len(chunk)
                            if progress is not None:
                                progress(min(done / total, 1.0))
            part.replace(dest)
        finally:
            part.unlink(missing_ok=True)
        return dest

    def names(self, src):
        with zipfile.ZipFile(src) as z:
            return [n for n in z.namelist() if not n.endswith("/")]

    def unpack(self, src, folder, progress=None, cancel=None):
        folder = Path(folder).resolve()
        folder.mkdir(parents=True, exist_ok=False)
        with zipfile.ZipFile(src) as z:
            infos = z.infolist()
            for info in infos:
                target = (folder / info.filename).resolve()
                if folder != target and folder not in target.parents:       # nada fuera de la carpeta del proyecto
                    raise ValueError(f"nombre no válido en el paquete: {info.filename}")
            total = max(sum(i.file_size for i in infos), 1)
            done = 0
            for info in infos:
                target = folder / info.filename
                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with z.open(info) as s, open(target, "wb") as d:
                    while chunk := s.read(CHUNK):
                        if cancel is not None and cancel.is_set():
                            raise Cancelled()
                        d.write(chunk); done += len(chunk)
                        if progress is not None:
                            progress(min(done / total, 1.0))
