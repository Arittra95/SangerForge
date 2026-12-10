import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings

from sangerforge.app import create_app
from sangerforge.ui.main_window import MainWindow


def test_gap_moves_both_traces_to_the_same_place(tmp_path):
    app = create_app([])
    window = MainWindow(QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat))
    window.resize(1360, 940)
    window.show()
    window.load_example()
    window.run()
    app.processEvents()
    columns = window.result.columns
    gap = next(i for i, c in enumerate(columns) if c.flag == "gap")
    window.select(window.result.flagged()[-1])      # scroll somewhere else first
    window.select(gap)
    view = window.views["reverse"]
    assert columns[gap].ri is None and view.selected is None
    left, right = view.read.peaks[columns[gap - 1].ri], view.read.peaks[columns[gap + 1].ri]
    assert left < view.gap < right
    on_screen = view.gap * view.scale - view.horizontalScrollBar().value()
    assert abs(on_screen - view.viewport().width() / 2) <= 2
    window.close()


def test_step2_button_is_never_clipped(tmp_path):
    app = create_app([])
    window = MainWindow(QSettings(str(tmp_path / "s.ini"), QSettings.IniFormat))
    window.show()
    window.splitter.setSizes([300, 10, 200, 100, 250])      # try to crush step 2
    app.processEvents()
    button = window.run_button
    assert button.mapTo(window.step2, button.rect().bottomLeft()).y() <= window.step2.height()
    window.close()
