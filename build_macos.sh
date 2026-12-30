#!/bin/bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_ROOT"

DEFAULT_PYTHON_BIN="/opt/homebrew/opt/python@3.14/bin/python3.14"
if [ ! -x "$DEFAULT_PYTHON_BIN" ]; then
    DEFAULT_PYTHON_BIN="/usr/local/opt/python@3.14/bin/python3.14"
fi
PYTHON_BIN="${PYTHON_BIN:-$DEFAULT_PYTHON_BIN}"
TARGET_ARCH="${TARGET_ARCH:-$(uname -m)}"
BUILD_VENV="$PROJECT_ROOT/.venv-build"
BUILD_PYTHON="$BUILD_VENV/bin/python"
export PYINSTALLER_CONFIG_DIR="$PROJECT_ROOT/.pyinstaller-cache"
export PIP_CACHE_DIR="$PROJECT_ROOT/.pip-cache"

if [ ! -x "$PYTHON_BIN" ]; then
    echo "Python with Tkinter not found at: $PYTHON_BIN" >&2
    echo "Set PYTHON_BIN to a Python 3.14 interpreter that includes Tkinter." >&2
    exit 1
fi

case "$TARGET_ARCH" in
    arm64|x86_64|universal2) ;;
    *)
        echo "Unsupported TARGET_ARCH: $TARGET_ARCH (use arm64, x86_64, or universal2)." >&2
        exit 1
        ;;
esac

if [ ! -x "$BUILD_PYTHON" ]; then
    "$PYTHON_BIN" -m venv "$BUILD_VENV"
fi
"$BUILD_PYTHON" -m pip install -r requirements-build.txt
mkdir -p "$PYINSTALLER_CONFIG_DIR" "$PIP_CACHE_DIR"
rm -rf build dist

PYINSTALLER_ARGS=(
    --specpath build
    --clean
    --noconfirm
    --windowed
    --name "航空英语学习工具"
    --osx-bundle-identifier "com.liwei.aviationenglish"
    --target-architecture "$TARGET_ARCH"
    --add-data "$PROJECT_ROOT/data/aviation_terms.json:data"
    --add-data "$PROJECT_ROOT/data/translations.json:data"
)

# Carry the current vocabulary into the app as a first-run seed when it exists.
if [ -f "data/records.json" ]; then
    PYINSTALLER_ARGS+=(--add-data "$PROJECT_ROOT/data/records.json:data")
fi

"$BUILD_PYTHON" -m PyInstaller "${PYINSTALLER_ARGS[@]}" main.py

ARCHIVE="dist/航空英语学习工具-macOS-${TARGET_ARCH}.zip"
rm -f "$ARCHIVE"
ditto -c -k --sequesterRsrc --keepParent "dist/航空英语学习工具.app" "$ARCHIVE"

echo "App: $PROJECT_ROOT/dist/航空英语学习工具.app"
echo "Archive: $PROJECT_ROOT/$ARCHIVE"
