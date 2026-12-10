# PyInstaller recipe, used on all three systems:  python -m PyInstaller packaging/sangerforge.spec
import subprocess
import sys
from pathlib import Path

root = Path(SPECPATH).parent
mac = sys.platform == "darwin"

a = Analysis(
    [str(root / "run.py")],
    pathex=[str(root)],
    datas=[(str(root / "sangerforge" / "assets"), "sangerforge/assets")],
    hiddenimports=["Bio.SeqIO.AbiIO"],
    excludes=["tkinter", "matplotlib", "scipy", "pandas", "torch", "IPython", "PIL",
              "PyQt5", "PyQt6", "PySide2"],
)

def use_environment_libs(binaries):
    """Linux + conda: pack the same shared libraries that Python itself loads.

    PyInstaller can otherwise pick up a system copy of e.g. libexpat, and the program
    then stops at start-up with an "undefined symbol" error.
    """
    prefix = Path(sys.base_prefix).resolve()
    wanted = {}
    for _, source, kind in binaries:
        if kind != "EXTENSION" or "lib-dynload" not in source:   # standard library only
            continue
        output = subprocess.run(["ldd", source], capture_output=True, text=True).stdout
        for line in output.splitlines():
            name, arrow, rest = line.strip().partition(" => ")
            path = rest.rsplit(" (", 1)[0]
            if arrow and path.startswith("/") and Path(path).resolve().is_relative_to(prefix):
                wanted[name] = str(Path(path).resolve())
    for name, path in sorted(wanted.items()):
        print(f"SangerForge: packing {name} from {path}")
    kept = [entry for entry in binaries if entry[0] not in wanted]
    return kept + [(name, path, "BINARY") for name, path in wanted.items()]


if sys.platform.startswith("linux") and Path(sys.base_prefix, "conda-meta").is_dir():
    a.binaries = use_environment_libs(a.binaries)

pyz = PYZ(a.pure)
icon = str(root / "sangerforge" / "assets" / ("icon.icns" if mac else "icon.ico"))

if mac:   # a .app bundle (folder style starts much faster than one file on macOS)
    exe = EXE(pyz, a.scripts, exclude_binaries=True, name="SangerForge", console=False, icon=icon)
    coll = COLLECT(exe, a.binaries, a.datas, name="SangerForge")
    app = BUNDLE(coll, name="SangerForge.app", icon=icon, version="1.0.0",
                 bundle_identifier="bd.gov.nib.sangerforge")
else:     # one single file on Windows and Linux
    exe = EXE(pyz, a.scripts, a.binaries, a.datas, name="SangerForge", console=False, icon=icon)
