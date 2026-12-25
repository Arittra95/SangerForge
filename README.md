# SangerForge 1.0.0
Offline Sanger read assembler and contig builder (English / বাংলা).
Initial release of SangerForge with prebuilt downloads for Linux, macOS, and Windows.

| Platform | Download |
|---|---|
| Windows x86_64 | [Download](https://github.com/Arittra95/SangerForge/releases/download/v1.0.0/SangerForge.exe) |
| Linux x86_64 | [Download](https://github.com/Arittra95/SangerForge/releases/download/v1.0.0/SangerForge) |
| macOS Apple Silicon | [Download](https://github.com/Arittra95/SangerForge/releases/download/v1.0.0/SangerForge-mac_M.zip) |
| macOS Intel | [Download](https://github.com/Arittra95/SangerForge/releases/download/v1.0.0/SangerForge-mac_intel.zip) |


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

If the build misbehaves inside `developer` because of other packages, use a clean environment:
`conda create -n sangerforge python=3.12 && conda activate sangerforge`.

**Linux with conda installed:** use `bash packaging/build_clean.sh` instead. It builds with the
system Python, which avoids conda library clashes inside the program.

## Use
1. Choose **paired** or **single** mode and load files (or drag them onto the window), or paste sequence.
2. Press **Assemble contig**.
3. Click flags, check the peaks, override if needed, then copy or save.

**Load example** uses simulated reads, not real data.

## Layout
`sangerforge/core` assembly engine (no GUI code) · `sangerforge/ui` interface ·
`tests` · `tools` (icon, example data, screenshots) · `packaging`

Bundled font: Noto Sans Bengali (SIL Open Font License). Test traces in `tests/data` come from the
Biopython test suite.

## Citation

[![DOI](https://zenodo.org)](https://doi.org)
[![ORCID](https://shields.io)](https://orcid.org)

If you use **SangerForge** in your research, please cite it as:

> Bhattacharjee, A. (2026). *SangerForge: Desktop Sanger Sequence Assembler* (v1.0.1). Zenodo. https://doi.org

### BibTeX
```bibtex
@software{bhattacharjee_2026_sangerforge,
  author       = {Bhattacharjee, Arittra},
  title        = {{SangerForge: Desktop Sanger Sequence Assembler}},
  year         = 2026,
  publisher    = {Zenodo},
  version      = {v1.0.1},
  doi          = {10.5281/zenodo.25623871},
  url          = {https://github.com/Arittra95/SangerForge}
}
```



