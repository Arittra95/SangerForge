@echo off
rem Build on Windows. Activate your Python environment first.
cd /d "%~dp0\.."
python -m pip install -r requirements-dev.txt || exit /b 1
python -m pytest -q || exit /b 1
python -m PyInstaller --noconfirm --clean packaging\sangerforge.spec || exit /b 1
start /wait "" dist\SangerForge.exe --smoke-test
if errorlevel 1 (echo Smoke test FAILED & exit /b 1)
echo Build OK - see dist\SangerForge.exe
