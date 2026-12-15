#!/bin/bash
# Genera dist/Strumming.app (autocontenida salvo ffmpeg y rubberband, que se instalan con Homebrew).
#   packaging/build_app.sh             construye la app
#   packaging/build_app.sh --install   la construye y la copia a /Applications
#
# Se compila con un entorno aparte, FUERA de ~/Documents (BUILD_VENV): allí iCloud/el sistema hacen muy lenta la primera lectura
# de cada fichero y PyInstaller lee miles. Se crea solo la primera vez.
set -euo pipefail
cd "$(dirname "$0")/.."
BUILD_VENV="${BUILD_VENV:-$HOME/Library/Caches/strumming-build/venv}"
if [ ! -x "$BUILD_VENV/bin/python" ]; then
    /opt/homebrew/bin/python3.12 -m venv "$BUILD_VENV" 2>/dev/null || python3 -m venv "$BUILD_VENV"
    "$BUILD_VENV/bin/python" -m pip install PySide6 opencv-python numpy scipy librosa soundfile pyinstaller
fi
PY="$BUILD_VENV/bin/python"
WORK="${TMPDIR:-/tmp}/strumming-pyi"

OUT="$HOME/Library/Caches/strumming-build/out"          # también fuera de Documents: allí iCloud añade atributos que rompen la firma

$PY packaging/make_icon.py packaging/build
rm -rf "$OUT" "$WORK"; mkdir -p "$OUT"
$PY -m PyInstaller --noconfirm --clean --distpath "$OUT" --workpath "$WORK" packaging/Strumming.spec
codesign --force --deep --sign - "$OUT/Strumming.app"        # firma ad-hoc: suficiente para ejecutarla en este Mac
codesign --verify --deep --strict "$OUT/Strumming.app"
rm -rf dist/Strumming.app dist/Strumming; mkdir -p dist
ditto --norsrc --noextattr "$OUT/Strumming.app" dist/Strumming.app
echo "Hecho: $(pwd)/dist/Strumming.app"

if [ "${1:-}" = "--install" ]; then
    rm -rf /Applications/Strumming.app
    ditto --norsrc --noextattr "$OUT/Strumming.app" /Applications/Strumming.app
    echo "Instalada en /Applications/Strumming.app"
fi
