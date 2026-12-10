"""The single application window."""
from pathlib import Path
from urllib.parse import quote

from PySide6.QtCore import QSettings, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QFontDatabase, QIcon, QPixmap, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QComboBox, QFileDialog,
                               QFrame, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QMainWindow,
                               QMessageBox, QPlainTextEdit, QPushButton, QRadioButton, QScrollArea, QSpinBox,
                               QSplitter, QTabBar, QTableWidget, QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget)

from .. import __app_name__, __version__
from ..core import assemble as engine
from ..core import export, reads
from .i18n import Translator
from .theme import FLAG, OVERRIDE, THEMES, override_style, stylesheet
from .trace import TraceView

ASSETS = Path(__file__).resolve().parents[1] / "assets"
FILE_FILTER = "Sequence files (*.ab1 *.abi *.scf *.fasta *.fa *.fas *.seq *.txt);;All files (*)"
BLAST = "https://blast.ncbi.nlm.nih.gov/Blast.cgi?PROGRAM=blastn&PAGE_TYPE=BlastSearch"


class ConsensusBox(QPlainTextEdit):
    clicked = Signal(int)       # index into the consensus sequence

    def __init__(self):
        super().__init__()
        self.setReadOnly(True)
        font = QFontDatabase.systemFont(QFontDatabase.FixedFont)
        font.setPointSize(11)
        self.setFont(font)
        self.setMinimumHeight(40)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        if not self.textCursor().hasSelection():
            self.clicked.emit(self.cursorForPosition(event.position().toPoint()).position())


class MainWindow(QMainWindow):
    def __init__(self, settings: QSettings | None = None):
        super().__init__()
        self.store = settings or QSettings("NIB", __app_name__)
        self.tr_ = Translator(self.store.value("lang", "en"))
        self.theme = self.store.value("theme", "dark")
        self.custom_limit = None
        self.result = None
        self.used = engine.Settings()
        self.selected = None
        self.loaded = {"forward": None, "reverse": None, "single": None}
        self.boxes = {}
        self._texts = []        # (widget, setter, key) for re-translation
        self.status = ("ready", {})
        self.setWindowTitle(__app_name__)
        self.setWindowIcon(QIcon(str(ASSETS / "icon.png")))
        self.setAcceptDrops(True)
        self._build()
        self.resize(1360, 940)
        if self.store.value("geometry"):
            self.restoreGeometry(self.store.value("geometry"))
        self.apply_theme()
        self.retranslate()
        self.set_mode()

    # ---------------------------------------------------------------- layout
    def _t(self, widget, key, setter="setText"):
        self._texts.append((widget, setter, key))
        return widget

    def _button(self, key, slot, name=None):
        button = self._t(QPushButton(), key)
        button.clicked.connect(lambda *_: slot())
        if name:
            button.setObjectName(name)
        return button

    def _label(self, key, name=None):
        label = self._t(QLabel(), key)
        if name:
            label.setObjectName(name)
        return label

    def _pane(self, *rows):
        frame = QFrame(objectName="pane")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(10, 6, 10, 8)
        for row in rows:
            if isinstance(row, list):
                line = QHBoxLayout()
                for item in row:
                    line.addStretch(1) if item is None else line.addWidget(item)
                layout.addLayout(line)
            else:
                layout.addWidget(row)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(frame)
        return area

    def _input_column(self, slot, load_key, label_key):
        column = QWidget()
        layout = QVBoxLayout(column)
        layout.setContentsMargins(0, 0, 0, 0)
        button = self._button(load_key, lambda: self.choose_file(slot))
        box = self._t(QPlainTextEdit(), "placeholder", "setPlaceholderText")
        box.setMinimumHeight(40)
        box.textChanged.connect(lambda: self.text_edited(slot))
        self.boxes[slot] = box
        label = self._label(label_key, "muted")
        for w in (button, label, box):
            layout.addWidget(w)
        return column

    def _build(self):
        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(8, 8, 8, 6)

        logo = QLabel()
        logo.setPixmap(QPixmap(str(ASSETS / "icon.png")).scaled(44, 44, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        title = QLabel(f"{__app_name__} <span style='font-size:13px; font-weight:400'>v{__version__}</span>",
                       objectName="title")
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(title)
        names.addWidget(self._label("subtitle", "muted"))
        header = QHBoxLayout()
        header.addWidget(logo)
        header.addLayout(names)
        header.addStretch(1)
        header.addWidget(self._button("theme", self.toggle_theme))
        self.lang = QComboBox()
        self.lang.addItem("English", "en")
        self.lang.addItem("বাংলা", "bn")
        self.lang.setCurrentIndex(1 if self.tr_.lang == "bn" else 0)
        self.lang.currentIndexChanged.connect(self.change_language)
        header.addWidget(self.lang)
        outer.addLayout(header)

        # step 1
        self.paired = self._t(QRadioButton(), "paired")
        self.single = self._t(QRadioButton(), "single")
        group = QButtonGroup(self)
        group.addButton(self.paired)
        group.addButton(self.single)
        self.paired.setChecked(True)
        self.paired.toggled.connect(lambda *_: self.set_mode())
        self.pair_inputs = QWidget()
        pair_layout = QHBoxLayout(self.pair_inputs)
        pair_layout.setContentsMargins(0, 0, 0, 0)
        pair_layout.addWidget(self._input_column("forward", "load_f", "fwd"))
        pair_layout.addWidget(self._input_column("reverse", "load_r", "rev"))
        self.single_inputs = self._input_column("single", "load_s", "one")
        step1 = self._pane([self._label("step1", "step"), self.paired, self.single, None],
                           self.pair_inputs, self.single_inputs,
                           [None, self._button("example", self.load_example),
                            self._button("clear", self.clear), None])

        # step 2
        self.preset = QComboBox()
        for key in engine.PRESETS:
            self.preset.addItem(key, key)
        self.preset.setCurrentIndex(1)
        self.preset.currentIndexChanged.connect(self.settings_changed)
        gear = self._t(QPushButton("⚙"), "advanced", "setToolTip")
        gear.clicked.connect(self.custom_preset)
        self.ds_only = self._t(QCheckBox(), "ds_only")
        self.ds_only.setChecked(True)
        self.ds_only.toggled.connect(self.settings_changed)
        self.overlap = QSpinBox()
        self.overlap.setRange(5, 1000)
        self.overlap.setValue(20)
        self.overlap.valueChanged.connect(self.settings_changed)
        self.overlap_label = self._label("min_overlap")
        self.step2_label = self._label("step2", "step")
        self.run_button = self._button("assemble", self.run, "primary")
        step2 = self.step2 = self._pane([self.step2_label, self._label("preset"), self.preset, gear, self.ds_only, self.overlap_label,
                            self.overlap, None],
                           self.run_button)

        # step 3
        self.name = QLineEdit("Contig_01")
        self.export_buttons = [self._button("copy", self.copy), self._button("fasta", self.save_fasta),
                               self._button("report", self.save_report), self._button("blast", self.open_blast)]
        self.override_buttons = []
        for base in OVERRIDE:
            button = QPushButton()
            button.clicked.connect(lambda _=False, b=base: self.override(b))
            self.override_buttons.append((button, base))
        self.undo = self._button("undo", lambda: self.override(None))
        self.consensus = ConsensusBox()
        self.consensus.clicked.connect(self.select_sequence_position)
        self.message = QLabel()
        self.message.setWordWrap(True)
        step3 = self._pane([self._label("step3", "step"), self._label("name"), self.name],
                           list(self.export_buttons),
                           [self._label("override", "muted")] + [b for b, _ in self.override_buttons] + [self.undo],
                           self.message, self.consensus)

        # flags
        self.table = QTableWidget(0, 5)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setMinimumHeight(50)
        self.table.cellClicked.connect(lambda row, _: self.select(self.table.item(row, 0).data(Qt.UserRole)))
        flags = self._pane(self._label("flags", "step"), self.table)

        # chromatograms
        self.tabs = QTabBar()
        self.tabs.setExpanding(False)
        self.tabs.currentChanged.connect(lambda *_: self.show_tab())
        self.views = {"forward": TraceView(), "reverse": TraceView(), "single": TraceView()}
        for slot, view in self.views.items():
            view.baseClicked.connect(lambda i, s=slot: self.trace_clicked(s, i))
        chroma = self._pane([self._label("chroma", "step"), self.tabs, None, self._label("zoom_hint", "muted")],
                            *self.views.values())

        self.splitter = QSplitter(Qt.Vertical)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setHandleWidth(9)
        for pane in (step1, step2, step3, flags, chroma):
            pane.setMinimumHeight(60)
            self.splitter.addWidget(pane)
        self.splitter.setSizes([170, 80, 215, 125, 285])
        self.splitter.setStretchFactor(4, 1)
        if self.store.value("splitter"):
            self.splitter.restoreState(self.store.value("splitter"))
        # On short screens the page scrolls instead of crushing the panes.
        self.splitter.setMinimumHeight(860)
        page = QScrollArea()
        page.setWidgetResizable(True)
        page.setWidget(self.splitter)
        outer.addWidget(page, 1)

    # ---------------------------------------------------------------- appearance
    def apply_theme(self):
        QApplication.instance().setStyleSheet(stylesheet(self.theme, (ASSETS / "grip.svg").as_posix()))
        for view in self.views.values():
            view.theme = self.theme
            view.viewport().update()
        for button, base in self.override_buttons:
            button.setStyleSheet(override_style(base, self.theme))
        self.mark_consensus()
        self.fit_step2()

    def fit_step2(self):
        """Never let the Assemble button be cut off, whatever the system font size."""
        content = self.step2.widget()
        content.ensurePolished()
        self.step2.setMinimumHeight(content.sizeHint().height() + 2)

    def toggle_theme(self):
        self.theme = "light" if self.theme == "dark" else "dark"
        self.apply_theme()

    def change_language(self):
        self.tr_.lang = self.lang.currentData()
        self.retranslate()

    def retranslate(self):
        t = self.tr_
        for widget, setter, key in self._texts:
            getattr(widget, setter)(t(key))
        for i in range(self.preset.count()):
            key = self.preset.itemData(i)
            self.preset.setItemText(i, t("custom", value=self.custom_limit) if key == "custom" else t(key))
        for button, base in self.override_buttons:
            button.setText(t("override_b", base=base))
        self.table.setHorizontalHeaderLabels([t(k) for k in ("c_pos", "c_f", "c_r", "c_flag", "c_cons")])
        for slot, key in (("forward", "t_f"), ("reverse", "t_r"), ("single", "t_s")):
            view = self.views[slot]
            view.title, view.empty = t(key), t("no_trace")
            if slot == "reverse" and self.result is not None and "note_not_flipped" not in self.result.notes:
                view.title += f" ({t('oriented')})"
            view.viewport().update()
        self.mode_texts()
        self.fit_step2()
        self.fill_table()
        self.show_status()

    def mode_texts(self):
        single = self.single.isChecked()
        self.step2_label.setText(self.tr_("step2s" if single else "step2"))
        self.run_button.setText(self.tr_("process" if single else "assemble"))
        keys = ["t_s"] if single else ["both", "t_f", "t_r"]
        self.tabs.blockSignals(True)
        current = max(self.tabs.currentIndex(), 0)
        while self.tabs.count():
            self.tabs.removeTab(0)
        for key in keys:
            self.tabs.addTab(self.tr_(key))
        self.tabs.setCurrentIndex(min(current, len(keys) - 1))
        self.tabs.blockSignals(False)
        self.show_tab()

    def show_tab(self):
        if self.single.isChecked():
            visible = {"single"}
        else:
            visible = [{"forward", "reverse"}, {"forward"}, {"reverse"}][max(self.tabs.currentIndex(), 0)]
        for slot, view in self.views.items():
            view.setVisible(slot in visible)

    def say(self, key, **kw):
        self.status = (key, kw)
        self.show_status()

    def show_status(self):
        key, kw = self.status
        text = self.tr_(key, **kw)
        if key == "done" and self.result is not None:
            text = "\n".join([text] + [self.tr_(n) for n in self.result.notes])
        self.message.setText(text)

    def warn(self, key, **kw):
        self.say(key, **kw)
        QMessageBox.warning(self, __app_name__, self.tr_(key, **kw))

    # ---------------------------------------------------------------- input
    def set_mode(self):
        single = self.single.isChecked()
        self.pair_inputs.setVisible(not single)
        self.single_inputs.setVisible(single)
        self.ds_only.setVisible(not single)
        self.overlap.setVisible(not single)
        self.overlap_label.setVisible(not single)
        self.table.setColumnHidden(2, single)
        self.reset_result()
        self.mode_texts()
        for slot in self.views:
            self.views[slot].set_read(self.loaded[slot])

    def set_read(self, slot, read):
        box = self.boxes[slot]
        box.blockSignals(True)
        box.setPlainText(read.seq if read else "")
        box.blockSignals(False)
        self.loaded[slot] = read
        self.reset_result()
        for s, view in self.views.items():
            view.set_read(self.loaded[s])

    def text_edited(self, slot):
        self.loaded[slot] = None        # edited text no longer matches the trace
        self.views[slot].set_read(None)
        self.reset_result()

    def load_path(self, slot, path):
        try:
            read = reads.load(path)
        except reads.ReadError as exc:
            self.warn(exc.key, **exc.kw)
            return
        self.set_read(slot, read)
        if slot != "reverse":
            self.name.setText(read.name + "_contig")

    def choose_file(self, slot):
        path, _ = QFileDialog.getOpenFileName(self, self.tr_({"forward": "load_f", "reverse": "load_r"}.get(slot, "load_s")),
                                              self.store.value("folder", ""), FILE_FILTER)
        if path:
            self.store.setValue("folder", str(Path(path).parent))
            self.load_path(slot, path)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = sorted(u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile())
        if len(paths) == 1:
            slot = "single" if self.single.isChecked() else ("forward" if not self.loaded["forward"] else "reverse")
            self.load_path(slot, paths[0])
        elif len(paths) >= 2:
            self.paired.setChecked(True)
            self.load_path("forward", paths[0])
            self.load_path("reverse", paths[1])

    def load_example(self):
        examples = ASSETS / "examples"
        if self.single.isChecked():
            self.load_path("single", examples / "example_forward.ab1")
        else:
            self.load_path("forward", examples / "example_forward.ab1")
            self.load_path("reverse", examples / "example_reverse.ab1")
        self.name.setText("Example_contig")

    def clear(self):
        for slot in self.loaded:
            self.set_read(slot, None)
        self.name.setText("Contig_01")

    # ---------------------------------------------------------------- assembly
    def current_settings(self):
        key = self.preset.currentData()
        limit = self.custom_limit if key == "custom" else engine.PRESETS[key]
        return engine.Settings(limit, self.overlap.value(), self.ds_only.isChecked())

    def settings_changed(self, *_):
        if self.result is not None:
            self.say("stale")

    def custom_preset(self):
        value, ok = QInputDialog.getDouble(self, __app_name__, self.tr_("error_limit"),
                                           self.current_settings().error_limit, 0.001, 0.5, 3)
        if not ok:
            return
        self.custom_limit = round(value, 3)
        if self.preset.findData("custom") < 0:
            self.preset.addItem("", "custom")
        i = self.preset.findData("custom")
        self.preset.setItemText(i, self.tr_("custom", value=self.custom_limit))
        self.preset.setCurrentIndex(i)
        self.settings_changed()

    def _read_for(self, slot):
        if self.loaded[slot] is not None:
            return self.loaded[slot]
        text = self.boxes[slot].toPlainText()
        return reads.from_text(text, slot) if text.strip() else None

    def run(self):
        settings = self.current_settings()
        try:
            if self.single.isChecked():
                read = self._read_for("single")
                if read is None:
                    return self.warn("need_one")
                result = engine.process_single(read, settings)
            else:
                forward, reverse = self._read_for("forward"), self._read_for("reverse")
                if forward is None or reverse is None:
                    return self.warn("need_both")
                result = engine.assemble(forward, reverse, settings)
        except reads.ReadError as exc:
            self.reset_result()
            return self.warn(exc.key, **exc.kw)
        self.reset_result()
        self.result, self.used = result, settings
        if result.reverse is None:
            self.views["single"].set_read(result.forward, result.forward_trim)
            self.say("done_s", length=len(result.sequence), flags=len(result.flagged()))
        else:
            self.views["forward"].set_read(result.forward, result.forward_trim)
            self.views["reverse"].set_read(result.reverse, result.reverse_trim)
            self.say("done", length=len(result.sequence), overlap=result.overlap,
                     identity=f"{result.identity * 100:.1f}", flags=len(result.flagged()))
        self.retranslate()
        self.show_sequence()
        self.enable_actions()

    def reset_result(self):
        self.result, self.selected = None, None
        if hasattr(self, "consensus"):
            self.consensus.clear()
            self.table.setRowCount(0)
            self.say("ready")
            self.enable_actions()

    def enable_actions(self):
        for button in self.export_buttons:
            button.setEnabled(self.result is not None)
        for button, _ in self.override_buttons:
            button.setEnabled(self.selected is not None)
        self.undo.setEnabled(self.selected is not None and self.result.columns[self.selected].edited)

    # ---------------------------------------------------------------- review
    def show_sequence(self):
        self.consensus.setPlainText(self.result.sequence if self.result else "")
        self.mark_consensus()

    def mark_consensus(self):
        if getattr(self, "result", None) is None or not hasattr(self, "consensus"):
            return
        marks, pos = [], 0
        for i, col in enumerate(self.result.columns):
            if col.cons == "-":
                continue
            if col.flag or col.edited or i == self.selected:
                fmt = QTextCharFormat()
                if i == self.selected:
                    fmt.setBackground(QColor(THEMES[self.theme]["accent"]))
                    fmt.setForeground(QColor("white"))
                else:
                    fmt.setBackground(QColor("#7c4dff" if col.edited else FLAG[col.flag]))
                    fmt.setForeground(QColor("white"))
                if col.edited:
                    fmt.setFontWeight(QFont.Bold)
                mark = QTextEdit.ExtraSelection()
                mark.format = fmt
                mark.cursor = self.consensus.textCursor()
                mark.cursor.setPosition(pos)
                mark.cursor.movePosition(QTextCursor.NextCharacter, QTextCursor.KeepAnchor)
                marks.append(mark)
            pos += 1
        self.consensus.setExtraSelections(marks)

    def fill_table(self):
        self.table.setRowCount(0)
        if self.result is None:
            return
        for i, col in enumerate(self.result.columns):
            if not (col.flag or col.edited):
                continue
            row = self.table.rowCount()
            self.table.insertRow(row)
            flag = self.tr_(col.flag) if col.flag else "✎"
            values = [str(self.result.position(i)), col.fbase, col.rbase, flag,
                      col.cons + ("  ✎" if col.edited else "")]
            for c, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignCenter)
                if c == 0:
                    item.setData(Qt.UserRole, i)
                if c == 3 and col.flag:
                    item.setBackground(QColor(FLAG[col.flag]))
                    item.setForeground(QColor("white"))
                self.table.setItem(row, c, item)
            if i == self.selected:
                self.table.selectRow(row)

    def select(self, index):
        if self.result is None:
            return
        self.selected = index
        col = self.result.columns[index]
        if self.result.reverse is None:
            self.views["single"].select(col.fi)
        else:
            for slot, attr in (("forward", "fi"), ("reverse", "ri")):
                self.views[slot].select(getattr(col, attr), self._neighbours(index, attr))
        self.mark_consensus()
        if col.cons != "-":
            cursor = self.consensus.textCursor()
            cursor.setPosition(self.result.position(index) - 1)
            self.consensus.setTextCursor(cursor)
            self.consensus.ensureCursorVisible()
        self.enable_actions()

    def _neighbours(self, index, attr):
        """Read indices on both sides of a column, or None if the read ends there."""
        columns = self.result.columns
        left = next((getattr(c, attr) for c in reversed(columns[:index]) if getattr(c, attr) is not None), None)
        right = next((getattr(c, attr) for c in columns[index + 1:] if getattr(c, attr) is not None), None)
        return None if left is None or right is None else (left, right)

    def select_sequence_position(self, position):
        if self.result is None:
            return
        kept = [i for i, c in enumerate(self.result.columns) if c.cons != "-"]
        if kept:
            self.select(kept[min(position, len(kept) - 1)])

    def trace_clicked(self, slot, index):
        if self.result is None:
            return
        attr = "ri" if slot == "reverse" else "fi"
        for i, col in enumerate(self.result.columns):
            if getattr(col, attr) == index:
                return self.select(i)

    def override(self, base):
        if self.result is None or self.selected is None:
            return
        self.result.override(self.selected, base)
        self.show_sequence()
        self.fill_table()
        self.enable_actions()

    # ---------------------------------------------------------------- export
    def copy(self):
        QApplication.clipboard().setText(self.result.sequence)
        self.say("copied")

    def _save(self, suffix, text):
        stem = "".join(c if c.isalnum() or c in " ._-" else "_" for c in export.clean_name(self.name.text()))
        start = str(Path(self.store.value("folder", "")) / (stem + suffix))
        path, _ = QFileDialog.getSaveFileName(self, __app_name__, start)
        if not path:
            return
        try:
            Path(path).write_text(text, encoding="utf-8")
        except OSError as exc:
            return self.warn("err_save", detail=str(exc))
        self.say("saved", path=path)

    def save_fasta(self):
        self._save(".fasta", export.to_fasta(self.name.text(), self.result.sequence))

    def save_report(self):
        self._save("_report.txt", export.report(self.name.text(), self.result, self.used))

    def open_blast(self):
        if QMessageBox.question(self, __app_name__, self.tr_("blast_ask")) != QMessageBox.Yes:
            return
        seq = self.result.sequence
        QApplication.clipboard().setText(seq)
        url = BLAST
        if len(seq) <= 1800:    # longer URLs fail on some systems
            url += "&QUERY=" + quote(seq)
        else:
            self.say("blast_paste")
        QDesktopServices.openUrl(QUrl(url))

    def closeEvent(self, event):
        self.store.setValue("lang", self.tr_.lang)
        self.store.setValue("theme", self.theme)
        self.store.setValue("geometry", self.saveGeometry())
        self.store.setValue("splitter", self.splitter.saveState())
        super().closeEvent(event)
