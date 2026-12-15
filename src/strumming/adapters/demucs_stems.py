"""Adaptador `StemSeparator` y `StemInstaller` con Demucs (modelo `htdemucs_6s`: voz, guitarra, piano, bajo, batería y otros).

PyTorch pesa ~600 MB, así que NO va dentro de la app: se instala bajo demanda en un entorno propio
(`~/Library/Application Support/Strumming/stems-env`) y la separación se ejecuta con el intérprete de ese entorno, en un proceso
aparte. Los stems con sonido quedan en `~/Library/Caches/strumming/stems/<clave>/` (24 bits). Ver ADR 0004."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Callable, Optional

import numpy as np
import soundfile as sf

from ..application.errors import Cancelled
from ..domain.practice import SILENCE_DB, StemSet

MODEL = "htdemucs_6s"
ENV_DIR = Path.home() / "Library" / "Application Support" / "Strumming" / "stems-env"
CACHE_DIR = Path.home() / "Library" / "Caches" / "strumming" / "stems"
PACKAGES = ["demucs", "torch", "torchaudio", "soundfile"]
_PCT = re.compile(r"(\d{1,3})%\|")


def stems_python() -> Path:
    """Intérprete del entorno de la separación (se puede forzar con STRUMMING_STEMS_PYTHON, p. ej. para probar)."""
    env = os.environ.get("STRUMMING_STEMS_PYTHON")
    return Path(env) if env else ENV_DIR / "bin" / "python"


def _level_db(path: Path) -> float:
    total, n = 0.0, 0
    with sf.SoundFile(str(path)) as f:
        for block in f.blocks(blocksize=1 << 18, dtype="float32"):
            total += float(np.sum(block.astype(np.float64) ** 2))
            n += block.size
    return 20 * np.log10(np.sqrt(total / max(n, 1)) + 1e-9)


def _stream(cmd: list, on_text: Callable[[str], None], cancel: Optional[threading.Event], env=None) -> tuple[int, str]:
    """Ejecuta `cmd` entregando su salida (stderr y stdout juntos, también las líneas con «\\r») a `on_text`."""
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    tail = ""
    try:
        buf = b""
        while True:
            if cancel is not None and cancel.is_set():
                proc.kill(); proc.wait()
                raise Cancelled()
            chunk = proc.stdout.read1(512) if hasattr(proc.stdout, "read1") else proc.stdout.read(512)
            if not chunk:
                break
            buf += chunk
            parts = re.split(rb"[\r\n]", buf)
            buf = parts.pop()
            for line in parts:
                text = line.decode("utf-8", "replace")
                tail = (tail + "\n" + text)[-1500:]
                on_text(text)
    finally:
        if proc.poll() is None:
            proc.kill()
    return proc.wait(), tail


class DemucsStems:
    """Cumple `StemSeparator` y `StemInstaller` (comparten entorno e instalación)."""

    def __init__(self, cache_dir: Optional[Path] = None):
        self.cache_dir = Path(cache_dir) if cache_dir else CACHE_DIR
        self._ok: Optional[bool] = None

    # ------------------------------------------------------------------ instalación
    def installed(self) -> bool:
        if self._ok:
            return True
        py = stems_python()
        if not py.exists():
            return False
        ok = subprocess.run([str(py), "-c", "import demucs, torch, soundfile"], capture_output=True).returncode == 0
        self._ok = ok or None
        return ok

    available = installed

    def size_hint(self) -> str:
        return "unos 700 MB (PyTorch y el modelo de separación)"

    def install(self, progress: Callable[[str, float], None], cancel: Optional[threading.Event] = None) -> None:
        uv = shutil.which("uv") or next((p for p in ("/opt/homebrew/bin/uv", "/usr/local/bin/uv") if Path(p).exists()), None)
        ENV_DIR.parent.mkdir(parents=True, exist_ok=True)
        progress("Creando el entorno…", 0.02)
        if uv:
            steps = [([uv, "venv", "-q", "--python", "3.12", str(ENV_DIR)], "Creando el entorno…", 0.05),
                     ([uv, "pip", "install", "-q", "--python", str(ENV_DIR / "bin" / "python"), *PACKAGES],
                      "Descargando PyTorch y Demucs (puede tardar unos minutos)…", 0.8)]
        else:
            py3 = shutil.which("python3") or "python3"
            steps = [([py3, "-m", "venv", str(ENV_DIR)], "Creando el entorno…", 0.05),
                     ([str(ENV_DIR / "bin" / "python"), "-m", "pip", "install", "-q", *PACKAGES],
                      "Descargando PyTorch y Demucs (puede tardar unos minutos)…", 0.8)]
        steps.append(([str(ENV_DIR / "bin" / "python"), "-c",
                       f"from demucs.pretrained import get_model; get_model('{MODEL}')"], "Descargando el modelo de separación…", 0.97))
        for cmd, msg, frac in steps:
            progress(msg, frac)
            rc, tail = _stream(cmd, lambda t: None, cancel)
            if rc != 0:
                raise RuntimeError("No se pudo instalar la separación de stems:\n" + tail[-600:])
        self._ok = None
        if not self.installed():
            raise RuntimeError("La instalación terminó pero Demucs no se puede importar.")
        progress("Listo", 1.0)

    # ------------------------------------------------------------------ separación
    def key(self, video: Path) -> str:
        st = Path(video).stat()
        raw = f"{Path(video).resolve()}|{st.st_size}|{int(st.st_mtime)}|{MODEL}"
        return hashlib.sha1(raw.encode()).hexdigest()[:16]

    def folder(self, video: Path) -> Path:
        return self.cache_dir / f"{Path(video).stem}_{self.key(video)}"

    def cached(self, video: Path) -> Optional[StemSet]:
        meta = self.folder(video) / "stems.json"
        try:
            d = json.loads(meta.read_text())
            tracks = {n: self.folder(video) / f"{n}.wav" for n in d["levels"]}
            if d.get("model") == MODEL and all(p.exists() for p in tracks.values()):
                return StemSet(self.folder(video), tracks, {n: float(v) for n, v in d["levels"].items()}, MODEL)
        except (OSError, ValueError, KeyError):
            pass
        return None

    def separate(self, video: Path, wav: Path, progress: Callable[[str, float], None],
                 cancel: Optional[threading.Event] = None) -> StemSet:
        py = stems_python()
        folder = self.folder(video)
        work = folder.with_name(folder.name + ".tmp")
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True, exist_ok=True)
        try:
            err = ""
            for device in ("mps", "cpu"):
                progress("Separando el audio en stems…", 0.02)

                def on_text(t: str, device=device):
                    m = _PCT.search(t)
                    if m:
                        progress(f"Separando el audio en stems ({device})…", min(0.95, int(m.group(1)) / 100 * 0.93 + 0.02))

                rc, tail = _stream([str(py), "-m", "demucs", "-n", MODEL, "-d", device, "--int24", "-o", str(work), str(wav)],
                                   on_text, cancel)
                if rc == 0:
                    break
                err = tail
            else:
                raise RuntimeError("Demucs no pudo separar el audio:\n" + err[-600:])
            out = next(work.glob(f"{MODEL}/*"), None)
            if out is None:
                raise RuntimeError("Demucs no produjo ningún stem.")
            progress("Midiendo los stems…", 0.97)
            levels = {}
            if folder.exists():
                shutil.rmtree(folder)
            folder.mkdir(parents=True)
            for f in sorted(out.glob("*.wav")):
                db = _level_db(f)
                if db > SILENCE_DB:                       # los stems vacíos no se guardan (ocuparían decenas de MB sin servir)
                    shutil.move(str(f), str(folder / f.name))
                    levels[f.stem] = db
            (folder / "stems.json").write_text(json.dumps({"model": MODEL, "levels": levels}, indent=1))
        finally:
            shutil.rmtree(work, ignore_errors=True)
        progress("Listo", 1.0)
        got = self.cached(video)
        assert got is not None
        return got
