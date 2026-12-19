"""Las tomas del modo «Pulso» en disco: una carpeta con, por cada toma, su audio (`Toma … .flac`, mono y sin pérdida) y su análisis
(`Toma … .pulso.json`). Implementa `TakeStore`.

Mientras se toca el audio se escribe en una carpeta provisional del sistema (siempre se puede escribir en ella); al guardar se copia a la carpeta
elegida junto con el análisis, de modo que si esa carpeta falla la toma no se pierde y se puede probar con otra."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

import numpy as np
import soundfile as sf

from ..application.errors import TakeSaveError
from ..application.ports import StoredTake

AUDIO_SUFFIX = ".flac"
ANALYSIS_SUFFIX = ".pulso.json"
SF_DATALESS = 0x40000000      # indicador de macOS: el archivo existe pero su contenido no está descargado (iCloud Drive)


def is_dataless(path: Path) -> bool:
    """¿El archivo está «solo en la nube»?"""
    try:
        st = os.stat(path)
    except OSError:
        return False
    return bool(getattr(st, "st_flags", 0) & SF_DATALESS) or (st.st_size > 0 and st.st_blocks == 0)


class FlacReader:
    """El audio de una toma para leerlo a trozos (sin cargar los minutos enteros en memoria)."""

    def __init__(self, path: str):
        self._file: Optional[sf.SoundFile] = sf.SoundFile(path)
        self.sample_rate, self.frames = int(self._file.samplerate), int(self._file.frames)

    def read(self, start: int, count: int) -> np.ndarray:
        out = np.zeros(count, np.float32)
        f = self._file
        if f is None or count <= 0 or start >= self.frames:
            return out
        a = max(0, start)
        f.seek(a)
        got = f.read(min(count - (a - start), self.frames - a), dtype="float32", always_2d=True)
        if len(got):
            out[a - start: a - start + len(got)] = got[:, 0]
        return out

    def close(self) -> None:
        f, self._file = self._file, None
        if f is not None:
            f.close()


class FlacWriter:
    """El audio de una toma que se va escribiendo: FLAC mono de 16 bits (sin pérdida respecto a lo que entra por la tarjeta a esa resolución)."""

    def __init__(self, folder: Path, sample_rate: int):
        self.folder = folder
        self.path = folder / f"toma{AUDIO_SUFFIX}"
        self._file: Optional[sf.SoundFile] = sf.SoundFile(str(self.path), mode="w", samplerate=int(sample_rate), channels=1, format="FLAC", subtype="PCM_16")

    def write(self, block: np.ndarray) -> None:
        if self._file is None:
            raise ValueError("El archivo de audio ya está cerrado.")
        self._file.write(np.asarray(block, dtype=np.float32))

    def close(self) -> None:
        f, self._file = self._file, None
        if f is not None:
            f.close()


class TakeFiles:
    """`TakeStore` sobre el disco. `temp_root` (las pruebas) cambia dónde va el audio provisional."""

    def __init__(self, temp_root: Optional[str] = None):
        self.temp_root = temp_root

    # ------------------------------------------------------------------ mientras se toca
    def begin(self, sample_rate: int) -> FlacWriter:
        folder = Path(tempfile.mkdtemp(prefix="strumming-toma-", dir=self.temp_root))
        try:
            return FlacWriter(folder, sample_rate)
        except Exception:
            shutil.rmtree(folder, ignore_errors=True)
            raise

    def discard(self, writer: Optional[FlacWriter]) -> None:
        if writer is None:
            return
        try:
            writer.close()
        finally:
            shutil.rmtree(writer.folder, ignore_errors=True)

    # ------------------------------------------------------------------ al parar
    def save(self, name: str, writer: Optional[FlacWriter], analysis: dict, folder: str) -> str:
        target = Path(folder).expanduser()
        try:
            target.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            raise TakeSaveError(f"No se puede usar la carpeta «{target}»: {e.strerror or e}.") from e
        base = self._free_name(target, name)
        audio, json_path = target / f"{base}{AUDIO_SUFFIX}", target / f"{base}{ANALYSIS_SUFFIX}"
        parts = [Path(f"{audio}.part"), Path(f"{json_path}.part")]
        try:
            data = dict(analysis)
            if writer is not None:
                writer.close()
                shutil.copyfile(writer.path, parts[0])
                data["audio"] = audio.name
            else:
                data["audio"] = ""
            parts[1].write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            if writer is not None:
                os.replace(parts[0], audio)
            os.replace(parts[1], json_path)
        except OSError as e:
            for p in (*parts, audio if writer is not None and not json_path.exists() else None):
                if p is not None:
                    try:
                        p.unlink()
                    except OSError:
                        pass
            raise TakeSaveError(f"No se ha podido guardar la toma en «{target}»: {e.strerror or e}.") from e
        if writer is not None:
            shutil.rmtree(writer.folder, ignore_errors=True)
        return str(json_path)

    @staticmethod
    def _free_name(folder: Path, name: str) -> str:
        """`name`, o `name (2)`, `name (3)`… si ya hay una toma con ese nombre (dos en el mismo minuto)."""
        def taken(n: str) -> bool:
            return any((folder / f"{n}{s}").exists() for s in (AUDIO_SUFFIX, ANALYSIS_SUFFIX))

        n, i = name, 1
        while taken(n):
            i += 1
            n = f"{name} ({i})"
        return n

    # ------------------------------------------------------------------ la carpeta es la lista
    def scan(self, folder: str) -> list:
        base = Path(folder).expanduser()
        try:
            names = sorted(p for p in base.iterdir() if p.name.endswith(ANALYSIS_SUFFIX) and not p.name.startswith("."))
        except OSError:
            return []
        return [s for s in (self.read(str(p)) for p in names) if s is not None]

    def read(self, path: str) -> Optional[StoredTake]:
        p = Path(path)
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(data, dict):
            return None
        name = Path(str(data.get("audio") or "")).name                          # solo el nombre: el audio vive junto al análisis
        audio = p.parent / name if name else None
        if audio is None:
            return StoredTake(str(p), data, "", "missing")
        state = "missing" if not audio.exists() else ("cloud" if is_dataless(audio) else "ok")
        return StoredTake(str(p), data, str(audio), state)

    def open_audio(self, path: str) -> FlacReader:
        try:
            return FlacReader(path)
        except (RuntimeError, sf.LibsndfileError) as e:                         # soundfile no usa OSError para un archivo estropeado
            raise OSError(str(e)) from e

    def delete_audio(self, path: str) -> None:
        stored = self.read(path)
        if stored is None:
            return
        if stored.audio:
            try:
                os.remove(stored.audio)
            except FileNotFoundError:
                pass
        data = dict(stored.analysis, audio="")
        tmp = Path(f"{path}.part")
        tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        os.replace(tmp, path)

    def delete(self, path: str) -> None:
        stored = self.read(path)
        for f in ((stored.audio,) if stored is not None and stored.audio else ()) + (path,):
            try:
                os.remove(f)
            except FileNotFoundError:
                pass

    def request_download(self, path: str) -> None:
        stored = self.read(path)
        for f in (path, stored.audio if stored is not None else ""):
            if f:
                try:
                    subprocess.Popen(["brctl", "download", f], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except OSError:
                    pass                                                        # sin «brctl», leerlo lo descargará igualmente
