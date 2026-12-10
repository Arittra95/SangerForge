#!/usr/bin/env bash
# Linux: build with the system Python in a private environment, so that nothing from
# conda ends up inside the program. No need to activate or deactivate anything.
set -euo pipefail
cd "$(dirname "$0")/.."
unset LD_LIBRARY_PATH PYTHONPATH PYTHONHOME
VENV="$HOME/.cache/sangerforge-build"

if ! /usr/bin/python3 -c "import ensurepip" 2>/dev/null; then
  echo "First run:  sudo apt install python3-venv"
  exit 1
fi
rm -rf "$VENV" build dist
/usr/bin/python3 -m venv "$VENV"
"$VENV/bin/python" -m pip install -q -r requirements-dev.txt
"$VENV/bin/python" -m pytest -q
"$VENV/bin/python" -m PyInstaller --noconfirm --clean --log-level WARN packaging/sangerforge.spec
QT_QPA_PLATFORM=offscreen dist/SangerForge --smoke-test
echo
echo "Build OK - your program is: $(pwd)/dist/SangerForge"
