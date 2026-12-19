"""Compatibility imports for optional views hosted by the existing Desktop."""
from frontend.desktop.recordings_panel import RecordingsPanel, prepare_webengine, smoke_recordings
from frontend.desktop.simulation_page import SceneLayout, SimulationPage

__all__ = ["RecordingsPanel", "SceneLayout", "SimulationPage", "prepare_webengine", "smoke_recordings"]
