"""Adaptadores de los puertos `ProjectFiles` y `Archive`: copiar/mover/medir en disco y `.zip`."""
from __future__ import annotations

import shutil
import zipfile
from pathlib import Path


class DiskProjectFiles:
    def exists(self, path):
        return Path(path).exists()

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
    def pack(self, dest, entries):
        dest = Path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_name(dest.name + ".part")
        try:
            with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED) as z:
                for path, name in entries:
                    z.write(path, name)
            part.replace(dest)
        finally:
            part.unlink(missing_ok=True)
        return dest

    def names(self, src):
        with zipfile.ZipFile(src) as z:
            return [n for n in z.namelist() if not n.endswith("/")]

    def unpack(self, src, folder):
        folder = Path(folder).resolve()
        folder.mkdir(parents=True, exist_ok=False)
        with zipfile.ZipFile(src) as z:
            for info in z.infolist():
                target = (folder / info.filename).resolve()
                if folder != target and folder not in target.parents:       # nada fuera de la carpeta del proyecto
                    raise ValueError(f"nombre no válido en el paquete: {info.filename}")
            z.extractall(folder)
