#!/usr/bin/env bash
# Build on Linux or macOS. Activate your Python environment first.
set -euo pipefail
cd "$(dirname "$0")/.."
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m PyInstaller --noconfirm --clean packaging/sangerforge.spec
if [[ "$(uname)" == "Darwin" ]]; then
  dist/SangerForge.app/Contents/MacOS/SangerForge --smoke-test
else
  QT_QPA_PLATFORM=offscreen dist/SangerForge --smoke-test
fi
echo "Build OK - see the dist/ folder"
