"""Render the window off-screen in several states."""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QSettings

from sangerforge.app import create_app
from sangerforge.ui.main_window import MainWindow

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
app = create_app(sys.argv)
store = QSettings(tempfile.mktemp(), QSettings.IniFormat)
w = MainWindow(store)
w.resize(1360, 940)
w.show()


def shot(name):
    for _ in range(4):
        app.processEvents()
    w.grab().save(str(out / f"{name}.png"))


w.load_example()
w.run()
app.processEvents()
w.select(next(i for i in w.result.flagged() if w.result.columns[i].flag == "disagreement"))
shot("dark_paired")
w.toggle_theme()
w.lang.setCurrentIndex(1)
shot("light_bangla")
w.toggle_theme()
w.lang.setCurrentIndex(0)
w.single.setChecked(True)
w.load_example()
w.run()
shot("dark_single")
w.resize(1100, 680)
shot("small")
