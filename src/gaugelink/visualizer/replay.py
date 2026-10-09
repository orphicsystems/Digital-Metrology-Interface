"""Playback and selection state for the read-only visualizer.

This clock is illustrative. It changes only the view index and window; it never
changes retained events, timestamps, or analysis.
"""
from __future__ import annotations

import math
from typing import Any

MIN_WINDOW = 12


def initial_playback(event_count: int, *, visible_limit: int = 240) -> dict[str, Any]:
    if event_count < 0 or visible_limit < MIN_WINDOW:
        raise ValueError("Invalid playback bounds")
    return {"index": 0, "playing": False, "windowSize": min(visible_limit, event_count),
            "eventCount": event_count, "visibleLimit": event_count,
            "displayLimit": visible_limit}


def visible_bounds(playback: dict[str, Any]) -> tuple[int, int]:
    count = playback["eventCount"]
    window = playback["windowSize"]
    if count <= window:
        return 0, count
    half = window // 2
    start = max(0, playback["index"] - half)
    end = min(count, start + window)
    return max(0, end - window), end


def select(playback: dict[str, Any], index: int) -> dict[str, Any]:
    if playback["eventCount"] == 0:
        return {**playback, "index": 0, "playing": False}
    return {**playback, "index": min(max(0, index), playback["eventCount"] - 1)}


def advance(playback: dict[str, Any]) -> dict[str, Any]:
    """Move one illustrative step. Reaching the end stops playback."""
    if playback["eventCount"] == 0 or playback["index"] >= playback["eventCount"] - 1:
        return {**playback, "playing": False}
    index = playback["index"] + 1
    return {**playback, "index": index,
            "playing": index < playback["eventCount"] - 1}


def toggle_play(playback: dict[str, Any]) -> dict[str, Any]:
    if playback["eventCount"] == 0:
        return {**playback, "playing": False}
    if playback["playing"]:
        return {**playback, "playing": False}
    if playback["index"] >= playback["eventCount"] - 1:
        return {**playback, "playing": False}
    return {**playback, "playing": True}


def zoom(playback: dict[str, Any], direction: str) -> dict[str, Any]:
    size = playback["windowSize"]
    limit = playback["visibleLimit"]
    if direction == "in":
        size = min(limit, max(MIN_WINDOW, math.floor(size / 1.6)))
    elif direction == "out":
        size = min(limit, math.ceil(size * 1.6))
    else:
        raise ValueError("Zoom direction must be in or out")
    return {**playback, "windowSize": size}


def reset_zoom(playback: dict[str, Any]) -> dict[str, Any]:
    """Restore the display window to the full event range. Records stay unchanged."""
    return {**playback, "windowSize": playback["eventCount"]}


def project_selection(model: dict[str, Any], playback: dict[str, Any]) -> dict[str, Any]:
    """Return the synchronized view state without mutating the source model."""
    events = model["events"]
    start, end = visible_bounds(playback)
    event = events[playback["index"]] if events else None
    analysis = model.get("analysis")
    linked_ids = set(analysis["sourceEventIds"]) if analysis else set()
    diagnostic_ids = {row["relatedEventId"] for row in model.get("diagnostics", [])}
    selected_id = None if event is None else event["id"]
    from .graph import review_impact, selection_reveal
    graph = model.get("graph")
    return {
        "selectedEventId": selected_id,
        "selectedIndex": None if event is None else playback["index"],
        "playing": playback["playing"],
        "trace": {"start": start, "end": end, "eventIds": [row["id"] for row in events[start:end]]},
        "pipelineStageIds": [] if event is None else list(event["path"]),
        "evidenceEventId": selected_id,
        "analysisLink": (None if analysis is None else selected_id in linked_ids),
        "diagnosticEventId": selected_id if selected_id in diagnostic_ids else None,
        "graphReveal": selection_reveal(graph, selected_id, analysis),
        "reviewImpact": review_impact(graph) if graph else review_impact({}),
        "agentExecution": "NOT_RECORDED",
        "sourceMutated": False,
    }
