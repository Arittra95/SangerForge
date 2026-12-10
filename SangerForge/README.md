# SangerForge 1.0.0
Offline Sanger read assembler and contig builder (English / বাংলা).

## Run from source
```bash
conda activate /home/beast/miniconda3/envs/developer
pip install -r requirements-dev.txt      # needs Python 3.10 or newer
python run.py
```
On Ubuntu, install `sudo apt install libxcb-cursor0` before running or building (without it the window does not open, and a binary built there will lack it).

## Build the standalone program
| System | Command (on that system) | Result |
|---|---|---|
| Linux | `./packaging/build.sh` | `dist/SangerForge` |
| macOS | `./packaging/build.sh` | `dist/SangerForge.app` |
| Windows | `packaging\build_windows.bat` | `dist\SangerForge.exe` |

PyInstaller cannot cross-compile. To build all of them without owning a Mac or a Windows PC,
push this folder to GitHub, open **Actions > build > Run workflow**, and download the artifacts.

A Linux binary runs on systems with the same or a newer glibc than the build machine, so release
the one built by GitHub Actions (Ubuntu 22.04). The programs are not code-signed: Windows shows
SmartScreen (More info > Run anyway); on macOS, open it once, then allow it under
System Settings > Privacy & Security > Open Anyway.

If the build misbehaves inside `developer` because of other packages, use a clean environment:
`conda create -n sangerforge python=3.12 && conda activate sangerforge`.

**Linux with conda installed:** use `bash packaging/build_clean.sh` instead. It builds with the
system Python, which avoids conda library clashes inside the program.

## Use
1. Choose paired or single mode and load files (or drag them onto the window), or paste sequence.
2. Press **Assemble contig**.
3. Click flags, check the peaks, override if needed, then copy or save.

**Load example** uses simulated reads, not real data.

## Layout
`sangerforge/core` assembly engine (no GUI code) · `sangerforge/ui` interface ·
`tests` · `tools` (icon, example data, screenshots) · `packaging`

Bundled font: Noto Sans Bengali (SIL Open Font License). Test traces in `tests/data` come from the
Biopython test suite.
