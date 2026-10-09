"""Read-only visualizer core and replaceable neutral test shell."""

from .model import SCHEMA, SCENARIOS, retained_model, synthetic_model, validate_model, _event
from .replay import advance, initial_playback, project_selection, select, toggle_play, visible_bounds, zoom
from .shell import COMPONENTS, TOKENS, component_inventory, export, render

__all__ = ["COMPONENTS", "SCHEMA", "SCENARIOS", "TOKENS", "advance", "component_inventory",
           "export", "initial_playback", "project_selection", "render", "retained_model",
           "select", "synthetic_model", "toggle_play", "validate_model", "visible_bounds", "zoom", "_event"]
