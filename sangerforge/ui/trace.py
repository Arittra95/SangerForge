"""Chromatogram viewer drawn with QPainter."""
from bisect import bisect_left

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QAbstractScrollArea

from .theme import FLAG, THEMES


class TraceView(QAbstractScrollArea):
    baseClicked = Signal(int)   # index into the displayed read

    def __init__(self):
        super().__init__()
        self.read, self.kept, self.selected, self.gap = None, None, None, None
        self.title, self.empty, self.theme = "", "", "dark"
        self.scale = 1.4
        self.setMinimumHeight(96)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

    def set_read(self, read, kept=None):
        self.read, self.kept, self.selected, self.gap = read, kept, None, None
        self._height = 1
        if read is not None and read.has_trace:
            values = sorted(v for channel in read.traces.values() for v in channel)
            self._height = max(values[int(len(values) * 0.995)], 1) if values else 1
        self._update_range()
        self.horizontalScrollBar().setValue(0)
        self.viewport().update()

    def select(self, index, between=None):
        """Highlight base `index`. If this read has no base there (a gap), pass the
        indices of the bases on both sides as `between` to mark the empty spot."""
        self.selected, self.gap = index, None
        if self.read is not None and self.read.has_trace:
            peaks = self.read.peaks
            if index is None and between is not None:
                self.gap = (peaks[between[0]] + peaks[between[1]]) / 2
            sample = self.gap if index is None else peaks[index]
            if sample is not None:
                x = sample * self.scale
                self.horizontalScrollBar().setValue(int(x - self.viewport().width() / 2))
        self.viewport().update()

    def _update_range(self):
        width = 0
        if self.read is not None and self.read.has_trace:
            width = int(len(self.read.traces["A"]) * self.scale)
        bar = self.horizontalScrollBar()
        bar.setPageStep(self.viewport().width())
        bar.setRange(0, max(width - self.viewport().width(), 0))

    def resizeEvent(self, event):
        self._update_range()

    def scrollContentsBy(self, dx, dy):
        self.viewport().update()

    def wheelEvent(self, event):
        delta = event.angleDelta().y() or event.angleDelta().x()
        bar = self.horizontalScrollBar()
        if event.modifiers() & Qt.ControlModifier:
            centre = (bar.value() + event.position().x()) / self.scale
            self.scale = min(max(self.scale * (1.15 if delta > 0 else 1 / 1.15), 0.4), 8.0)
            self._update_range()
            bar.setValue(int(centre * self.scale - event.position().x()))
            self.viewport().update()
        else:
            bar.setValue(bar.value() - delta)

    def mousePressEvent(self, event):
        if self.read is None or not self.read.has_trace:
            return
        sample = (self.horizontalScrollBar().value() + event.position().x()) / self.scale
        peaks = self.read.peaks
        i = bisect_left(peaks, sample)
        near = [j for j in (i - 1, i) if 0 <= j < len(peaks)]
        self.baseClicked.emit(min(near, key=lambda j: abs(peaks[j] - sample)))

    def paintEvent(self, event):
        colours = THEMES[self.theme]
        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.viewport().width(), self.viewport().height()
        p.fillRect(0, 0, w, h, QColor(colours["field"]))
        read = self.read
        if read is None or not read.has_trace:
            p.setPen(QColor(colours["muted"]))
            p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter | Qt.TextWordWrap, self.empty)
            return
        offset, s = self.horizontalScrollBar().value(), self.scale
        first, last = int(offset / s), int((offset + w) / s) + 2
        peaks = read.peaks
        lo, hi = bisect_left(peaks, first), bisect_left(peaks, last)
        top, bottom = 36, h - 4
        if self.kept:                       # shade the trimmed ends
            start, end = self.kept
            shade = QColor(colours["trimmed"])
            if start > 0:
                p.fillRect(QRectF(-offset, 0, (peaks[start] - 5) * s, h), shade)
            if end < len(peaks):
                x = (peaks[end - 1] + 5) * s - offset
                p.fillRect(QRectF(x, 0, max(w - x, 0), h), shade)
        if self.selected is not None:
            x = peaks[self.selected] * s - offset
            p.fillRect(QRectF(x - 8, 14, 16, h - 14), QColor(colours["sel"]))
        if self.gap is not None:
            x = self.gap * s - offset
            p.fillRect(QRectF(x - 3, 14, 6, h - 14), QColor(colours["sel"]))
            p.setPen(QPen(QColor(FLAG["gap"]), 2, Qt.DashLine))
            p.drawLine(QPointF(x, 32), QPointF(x, h))
        for base in "ACGT":
            values = read.traces[base][first:last]
            if not values:
                continue
            path = QPainterPath()
            for i, v in enumerate(values):
                point = QPointF((first + i) * s - offset, bottom - min(v / self._height, 1.0) * (bottom - top))
                path.lineTo(point) if i else path.moveTo(point)
            p.setPen(QPen(QColor(colours["base_" + base.lower()]), 1.3))
            p.drawPath(path)
        font = p.font()
        font.setBold(True)
        p.setFont(font)
        for i in range(max(lo - 1, 0), min(hi + 1, len(peaks))):
            base = read.seq[i]
            x = peaks[i] * s - offset
            p.setPen(QColor(colours.get("base_" + base.lower(), colours["muted"])))
            p.drawText(QRectF(x - 8, 17, 16, 16), Qt.AlignCenter, base)
        if self.gap is not None:                 # the missing base, drawn as a dash
            x = self.gap * s - offset
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(FLAG["gap"]))
            p.drawRoundedRect(QRectF(x - 7, 17, 14, 16), 3, 3)
            p.setPen(QColor("white"))
            p.drawText(QRectF(x - 7, 17, 14, 16), Qt.AlignCenter, "–")
        p.setPen(QColor(colours["muted"]))
        p.drawText(QRectF(8, 1, w - 16, 15), Qt.AlignLeft, self.title)
