"""Compatibility imports for optional views hosted by the existing Desktop."""
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QWidget

from frontend.desktop.recordings_panel import RecordingsPanel as _RecordingsPanel, prepare_webengine, smoke_recordings
from frontend.desktop.simulation_page import SceneLayout, SimulationPage
from .fleet_replay import open_replay


class RecordingsPanel(_RecordingsPanel):
    def __init__(self):
        super().__init__(replay=open_replay)


class WrappingRow(QWidget):
    """Keep two groups side by side only when their minimum widths fit."""

    def __init__(self):
        super().__init__()
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(0, 0, 0, 0)
        # A hidden page in QStackedWidget must not impose the combined width
        # of both groups on the other pages or on the navigation rail.
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)

    def _fit(self):
        row = self.row
        margins = row.contentsMargins()
        needed = margins.left() + margins.right() + row.spacing()
        needed += sum(row.itemAt(i).minimumSize().width() for i in range(row.count()))
        direction = row.Direction.TopToBottom if self.width() < needed else row.Direction.LeftToRight
        if row.direction() != direction:
            row.setDirection(direction)
            self.updateGeometry()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()

    def event(self, event):
        result = super().event(event)
        if event.type() == QEvent.Type.LayoutRequest and hasattr(self, "row"):
            self._fit()
        return result


__all__ = ["WrappingRow", "RecordingsPanel", "SceneLayout", "SimulationPage", "prepare_webengine", "smoke_recordings"]
