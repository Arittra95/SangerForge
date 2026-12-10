"""Application entry point. `--smoke-test` runs the example and exits (used after builds)."""
import sys

from PySide6.QtGui import QFont, QFontDatabase, QIcon
from PySide6.QtWidgets import QApplication

from . import __app_name__, __version__
from .ui.main_window import ASSETS, MainWindow


def create_app(argv):
    app = QApplication.instance() or QApplication(argv)
    app.setApplicationName(__app_name__)
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")      # same look on all three systems
    app.setWindowIcon(QIcon(str(ASSETS / "icon.png")))
    families = []
    for font in sorted((ASSETS / "fonts").glob("*.ttf")):
        families += QFontDatabase.applicationFontFamilies(QFontDatabase.addApplicationFont(str(font)))
    if families:                # system font for Latin, bundled font for Bangla
        base = app.font()
        base.setFamilies([base.family(), families[0]])
        app.setFont(base)
    return app


def main():
    app = create_app(sys.argv)
    window = MainWindow()
    if "--smoke-test" in sys.argv:
        window.load_example()
        window.run()
        return 0 if window.result and window.result.sequence else 1
    if window.store.value("geometry"):
        window.show()
    else:
        window.showMaximized()      # first run
    return app.exec()
