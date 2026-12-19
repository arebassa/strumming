# -*- mode: python ; coding: utf-8 -*-
# PyInstaller: genera dist/Strumming.app (ver packaging/build_app.sh).
import os
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
import re
VERSION = re.search(r'__version__ = "([^"]+)"', open(os.path.join(ROOT, "src", "strumming", "__init__.py")).read()).group(1)

hidden = collect_submodules("librosa") + collect_submodules("scipy.signal") + collect_submodules("scipy.ndimage") + ["soundfile", "sounddevice", "_sounddevice_data"]
datas = collect_data_files("librosa") + collect_data_files("soundfile")
# el modo «Pulso» abre la tarjeta de audio con PortAudio (`sounddevice`), que lleva su biblioteca nativa en `_sounddevice_data`: solo la de macOS
# (el paquete trae también las de Windows, que aquí no pintan nada)
portaudio = [(src, dest) for src, dest in collect_dynamic_libs("_sounddevice_data") if src.endswith(".dylib")]

a = Analysis(
    [os.path.join(SPECPATH, "strumming_app.py")],
    pathex=[os.path.join(ROOT, "src")],
    binaries=portaudio,
    datas=datas,
    hiddenimports=hidden,
    excludes=["tkinter", "matplotlib", "IPython", "pytest", "PyQt5", "PyQt6", "PySide2", "sklearn", "torch", "dask", "pandas",
              "jax", "tensorflow", "cupy", "sphinx", "numpydoc", "docutils", "PIL",
              "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.Qt3DCore", "PySide6.QtQuick", "PySide6.QtQml"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Strumming", console=False, target_arch=None)
coll = COLLECT(exe, a.binaries, a.datas, name="Strumming")
app = BUNDLE(
    coll,
    name="Strumming.app",
    icon=os.path.join(SPECPATH, "build", "Strumming.icns"),
    bundle_identifier="es.strumming.app",
    version=VERSION,
    info_plist={
        "CFBundleName": "Strumming",
        "CFBundleDisplayName": "Strumming",
        "CFBundleShortVersionString": VERSION,
        "NSHighResolutionCapable": True,
        "LSMinimumSystemVersion": "12.0",
        "LSApplicationCategoryType": "public.app-category.music",
        "NSHumanReadableCopyright": "Strumming",
        # el modo «Pulso» oye la guitarra por la entrada de la tarjeta de audio: macOS pide este permiso al abrirla
        "NSMicrophoneUsageDescription": "Strumming oye tu guitarra, conectada a la tarjeta de audio, para enseñarte dónde cae cada rasgueo respecto al pulso.",
        # «Abrir con» desde el Finder y arrastrar un vídeo sobre el icono
        "CFBundleDocumentTypes": [{
            "CFBundleTypeName": "Vídeo",
            "CFBundleTypeRole": "Viewer",
            "LSHandlerRank": "Alternate",
            "LSItemContentTypes": ["public.movie", "public.mpeg-4", "com.apple.quicktime-movie"],
        }],
    },
)
