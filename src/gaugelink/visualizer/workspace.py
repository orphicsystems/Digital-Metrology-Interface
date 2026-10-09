"""Presentation-independent instrument workspace: journeys, compare, and export.

This module does not acquire, reconnect, transmit, apply correction, or create a
second evidence ledger. A failed retained source stays failed; synthetic fixtures
are never substituted for it.
"""
from __future__ import annotations

from typing import Any

from .graph import default_graph_focus, review_impact
from .model import SCHEMA, SCENARIOS, synthetic_model, validate_model
from .replay import initial_playback, project_selection

WORKSPACE_SCHEMA = "gaugelink.visualizer-workspace.v1"
COMPARE_SCHEMA = "gaugelink.visualizer-compare.v1"
EXPORT_SCHEMA = "gaugelink.visualizer-export.v1"
JOURNEYS = ("inspect", "compare", "diagnose", "export")
EXPORT_SCOPES = ("selected-event", "current-source")
LIVE_UNSUPPORTED = "LIVE · unsupported in this inspection shell"
FIGMA_SHELL = {
    "status": "ESTABLISHED",
    "authorizedFile": "vpN4lHkZGumNajkwex7H8V",
    "authorizedNode": "2:68",
    "workspaceNode": "8:15",
    "designVersion": "instrument-console-v1",
}

JOURNEY_GOALS = {
    "inspect": "Open a source, read separated health fields, inspect a reading, and trace its retained dependency neighborhood",
    "compare": "Compare two sources or correction profiles without computing accuracy, and name results that need review if the calibration reference differs",
    "diagnose": "Investigate a fault or recovery without granting authority",
    "export": "Export projection identifiers with an explicit scope",
}

COMPARE_FIELDS = (
    ("source.mode", "Source mode"),
    ("source.kind", "Inspection kind"),
    ("summary.status", "Run status"),
    ("summary.events", "Event count"),
    ("health.transport", "Transport"),
    ("health.dataQuality", "Data quality"),
    ("health.analysis", "Analysis validity"),
    ("health.physicalQualification", "Physical qualification"),
    ("health.calibration", "Calibration reference"),
    ("analysis.value", "Declared result"),
    ("analysis.unit", "Result unit"),
    ("analysis.uncertainty", "Uncertainty"),
    ("analysis.audit", "Arithmetic audit"),
    ("profile.instrument", "Instrument"),
    ("profile.configurationId", "Configuration"),
    ("calibration.status", "Profile applicability"),
    ("calibration.validatedRange", "Validated range"),
    ("calibration.reasons", "Applicability reasons"),
)


def source_kind(model: dict[str, Any]) -> str:
    mode = model.get("source", {}).get("mode")
    if mode == "retained":
        return "REPLAY"
    if mode == "synthetic":
        return "SIMULATION"
    return "UNKNOWN"


def source_mode_label(model: dict[str, Any]) -> str:
    kind = source_kind(model)
    if kind == "REPLAY":
        return "REPLAY · retained run · not live"
    if kind == "SIMULATION":
        return "SIMULATION · not live"
    return "UNKNOWN · not live"


def _lookup(model: dict[str, Any], path: str) -> Any:
    if path.startswith("calibration."):
        current: Any = (model.get("profile") or {}).get("calibrationApplicability") or {}
        path = path.split(".", 1)[1]
    else:
        current = model
    for key in path.split("."):
        if current is None:
            return None
        if type(current) is not dict:
            return None
        current = current.get(key)
    if path.endswith("kind") and current is None:
        return source_kind(model)
    return current


def catalog_entry(model: dict[str, Any]) -> dict[str, Any]:
    source = model["source"]
    return {
        "id": source["runId"],
        "title": source.get("scenario") or source.get("runId"),
        "kind": source_kind(model),
        "mode": source["mode"],
        "live": False,
        "liveSupported": False,
        "liveLabel": LIVE_UNSUPPORTED,
        "label": source_mode_label(model),
        "status": model["summary"]["status"],
        "events": model["summary"]["events"],
        "health": model["health"],
        "unavailable": False,
        "unavailableReason": None,
        "substituted": False,
    }


def failed_entry(source_id: str, reason: str) -> dict[str, Any]:
    return {
        "id": source_id,
        "title": source_id,
        "kind": "REPLAY",
        "mode": "retained",
        "live": False,
        "liveSupported": False,
        "liveLabel": LIVE_UNSUPPORTED,
        "label": "REPLAY · retained run · unavailable",
        "status": "UNAVAILABLE",
        "events": 0,
        "health": None,
        "unavailable": True,
        "unavailableReason": reason,
        "substituted": False,
    }


def indicated_applicability(model: dict[str, Any], event: dict[str, Any] | None) -> dict[str, Any]:
    """Overlay the selected indication on the declared profile range. No new fit."""
    base = dict((model.get("profile") or {}).get("calibrationApplicability") or {})
    bounds = base.get("validatedRange")
    if event is None or type(event.get("value")) is not float or type(bounds) is not list or len(bounds) != 2:
        base["indicatedInRange"] = None
        return base
    in_range = bounds[0] <= event["value"] <= bounds[1]
    reasons = list(base.get("reasons") or [])
    status = base.get("status")
    if not in_range:
        status = "REFUSED"
        if not any("outside" in str(item).lower() for item in reasons):
            reasons.append("Indicated force is outside the validated range")
    base["indicatedInRange"] = in_range
    base["status"] = status
    base["reasons"] = reasons
    return base


def primary_measurement(model: dict[str, Any], event: dict[str, Any] | None) -> dict[str, Any]:
    profile = model.get("profile") or {}
    analysis = model.get("analysis")
    if event is None:
        return {
            "empty": True, "quantity": profile.get("quantity"), "unit": profile.get("unit"),
            "token": None, "parsedValue": None, "uncertainty": None,
            "uncertaintyKnown": False, "status": "NO_DATA",
        }
    uncertainty = None if analysis is None else analysis.get("uncertainty")
    return {
        "empty": False,
        "quantity": profile.get("quantity"),
        "unit": event.get("unit") or profile.get("unit"),
        "token": event.get("originalToken"),
        "parsedValue": event.get("value") if type(event.get("value")) is float else None,
        "uncertainty": uncertainty,
        "uncertaintyKnown": uncertainty is not None,
        "status": event.get("status"),
    }


def compare_sources(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    """Side-by-side declared fields. No merged series and no accuracy delta."""
    validate_model(left)
    validate_model(right)
    rows = []
    for path, label in COMPARE_FIELDS:
        left_value = _lookup(left, path)
        right_value = _lookup(right, path)
        if path == "source.kind":
            left_value, right_value = source_kind(left), source_kind(right)
        rows.append({
            "id": path, "label": label, "left": left_value, "right": right_value,
            "same": left_value == right_value,
        })
    left_ref = (left.get("profile") or {}).get("calibrationRef")
    right_ref = (right.get("profile") or {}).get("calibrationRef")
    left_status = ((left.get("profile") or {}).get("calibrationApplicability") or {}).get("status")
    right_status = ((right.get("profile") or {}).get("calibrationApplicability") or {}).get("status")
    return {
        "schema": COMPARE_SCHEMA,
        "computedAccuracy": False,
        "merged": False,
        "substituted": False,
        "calibrationChanged": left_ref != right_ref or left_status != right_status,
        "leftNeedsReview": review_impact(left.get("graph") or {})["needsReview"],
        "rightNeedsReview": review_impact(right.get("graph") or {})["needsReview"],
        "leftSourceId": left["source"]["runId"],
        "rightSourceId": right["source"]["runId"],
        "fields": rows,
    }


def evidence_export(model: dict[str, Any], view: dict[str, Any], *,
                    scope: str = "selected-event") -> dict[str, Any]:
    if scope not in EXPORT_SCOPES:
        raise ValueError("Export scope must be selected-event or current-source")
    validate_model(model)
    analysis = model.get("analysis")
    event = None
    if view.get("selectedIndex") is not None:
        event = model["events"][view["selectedIndex"]]
    payload = {
        "schema": EXPORT_SCHEMA,
        "scope": scope,
        "newEvidenceLedger": False,
        "sourceMutated": False,
        "authority": model["authority"],
        "source": {
            "mode": model["source"]["mode"],
            "kind": source_kind(model),
            "live": False,
            "runId": model["source"]["runId"],
            "manifestId": model["source"].get("manifestId"),
            "scenario": model["source"].get("scenario"),
            "label": source_mode_label(model),
        },
        "identifiers": {
            "runId": model["source"]["runId"],
            "manifestId": model["source"].get("manifestId"),
            "selectedEventId": view.get("selectedEventId"),
            "analysisId": None if analysis is None else analysis.get("id"),
            "configurationId": (model.get("profile") or {}).get("configurationId"),
            "sampleRef": (model.get("profile") or {}).get("sampleRef"),
            "procedureRef": (model.get("profile") or {}).get("procedureRef"),
            "selectedNodeId": (view.get("graphReveal") or {}).get("selectedNodeId"),
            "relatedNodeIds": list((view.get("graphReveal") or {}).get("relatedNodeIds") or []),
            "needsReviewIds": [row["id"] for row in (view.get("reviewImpact") or {}).get("needsReview") or []],
        },
        "graph": {
            "relationKind": "provenance",
            "recomputed": False,
            "reviewRequired": bool((model.get("graph") or {}).get("reviewRequired")),
            "ncpArtifactGraph": (model.get("graph") or {}).get("ncpArtifactGraph"),
        },
        "profile": {
            "instrument": (model.get("profile") or {}).get("instrument"),
            "configurationId": (model.get("profile") or {}).get("configurationId"),
            "channelId": (model.get("profile") or {}).get("channelId"),
            "quantity": (model.get("profile") or {}).get("quantity"),
            "unit": (model.get("profile") or {}).get("unit"),
            "calibrationRef": (model.get("profile") or {}).get("calibrationRef"),
            "calibrationApplicability": (model.get("profile") or {}).get("calibrationApplicability"),
        },
        "analysisRecord": None if analysis is None else {
            "id": analysis.get("id"), "value": analysis.get("value"),
            "unit": analysis.get("unit"),
            "sourceEventIds": list(analysis.get("sourceEventIds") or []),
            "transformation": analysis.get("transformation"),
            "algorithmVersion": analysis.get("algorithmVersion"),
            "uncertainty": analysis.get("uncertainty"),
            "audit": analysis.get("audit"),
            "executionReceiptId": None,
            "executionClaim": "NOT_CLAIMED",
        },
        "health": model["health"],
        "note": "Projection export. Not a new evidence store or analysis execution.",
    }
    def evidence_row(row: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": row["id"], "sequenceIndex": row.get("index"),
            "status": row["status"], "validationStatus": row["status"],
            "originalToken": row.get("originalToken"),
            "originalTokenSource": row.get("originalTokenSource"),
            "parsedValue": row.get("value"), "unit": row.get("unit"),
            "displayPrecisionDigits": row.get("displayPrecisionDigits"),
            "instrumentResolution": row.get("instrumentResolution"),
            "byteCount": row.get("byteCount"), "rawHex": row.get("rawHex"),
            "rawText": row.get("rawText"), "recordedTick": row.get("recordedTick"),
            "recordedTime": row.get("recordedTime"),
            "timestampOrigin": row.get("timestampOrigin"),
            "sensorTime": row.get("acquisitionTime"),
            "sourceLink": row.get("sourceLink"),
            "qualityFlags": list(row.get("qualityFlags") or []),
            "failureReason": row.get("error"),
            "analysisResultIds": list(row.get("analysisResultIds") or []),
            "processingPath": list(row.get("path") or []),
        }
    if scope == "selected-event":
        payload["event"] = None if event is None else evidence_row(event)
    else:
        payload["eventIds"] = [row["id"] for row in model["events"]]
        payload["eventCount"] = len(model["events"])
        payload["events"] = [evidence_row(row) for row in model["events"]]
    return payload


def initial_session(workspace: dict[str, Any]) -> dict[str, Any]:
    selected = workspace["selectedSourceId"]
    playback: dict[str, Any] = {}
    for source_id, model in workspace["models"].items():
        playback[source_id] = initial_playback(len(model["events"]),
                                               visible_limit=model["rendering"]["visibleWindow"])
    return {
        "sourceId": selected,
        "compareSourceId": None,
        "journey": "inspect",
        "exportScope": "selected-event",
        "graphFocus": default_graph_focus(workspace["models"].get(selected)),
        "playbackBySource": playback,
        "stageId": None,
        "graphNodeId": None,
        "inspector": None,
        "loadError": None,
    }


def switch_source(session: dict[str, Any], workspace: dict[str, Any], source_id: str) -> dict[str, Any]:
    fresh_playback = {
        key: initial_playback(len(model["events"]),
                              visible_limit=model["rendering"]["visibleWindow"])
        for key, model in workspace["models"].items()
    }
    failed = {row["id"]: row for row in workspace.get("failedSources", [])}
    if source_id in failed:
        return {**session, "sourceId": source_id, "graphFocus": "selection",
                "stageId": None, "graphNodeId": None, "inspector": None,
                "playbackBySource": fresh_playback,
                "loadError": failed[source_id]["unavailableReason"]}
    if source_id not in workspace["models"]:
        raise ValueError("Unknown workspace source")
    return {**session, "sourceId": source_id, "playbackBySource": fresh_playback,
            "loadError": None,
            "stageId": None, "graphNodeId": None, "inspector": None,
            "graphFocus": default_graph_focus(workspace["models"][source_id])}


def switch_journey(session: dict[str, Any], journey: str) -> dict[str, Any]:
    if journey not in JOURNEYS:
        raise ValueError("Unknown workspace journey")
    return {**session, "journey": journey}


def project_workspace(workspace: dict[str, Any], session: dict[str, Any]) -> dict[str, Any]:
    """Synchronized workspace view. Selection is preserved when the journey changes."""
    source_id = session["sourceId"]
    if session.get("loadError"):
        return {
            "journey": session["journey"],
            "sourceId": source_id,
            "unavailable": True,
            "reason": session["loadError"],
            "substituted": False,
            "selectedEventId": None,
            "sourceMutated": False,
            "stageId": None,
            "graphNodeId": None,
            "inspector": None,
        }
    model = workspace["models"][source_id]
    playback = session["playbackBySource"][source_id]
    view = project_selection(model, playback)
    event = None if view["selectedIndex"] is None else model["events"][view["selectedIndex"]]
    compare = None
    compare_id = session.get("compareSourceId")
    if session["journey"] == "compare" and compare_id and compare_id in workspace["models"]:
        compare = compare_sources(model, workspace["models"][compare_id])
    return {
        "journey": session["journey"],
        "sourceId": source_id,
        "unavailable": False,
        "substituted": False,
        "kind": source_kind(model),
        "modeLabel": source_mode_label(model),
        "liveLabel": LIVE_UNSUPPORTED,
        "primary": primary_measurement(model, event),
        "calibrationApplicability": indicated_applicability(model, event),
        "graphFocus": session.get("graphFocus") or "selection",
        "stageId": session.get("stageId"),
        "graphNodeId": session.get("graphNodeId"),
        "inspector": session.get("inspector"),
        "compare": compare,
        "export": evidence_export(model, view, scope=session.get("exportScope") or "selected-event"),
        **view,
    }


def build_workspace(models: list[dict[str, Any]], *, selected_id: str | None = None,
                    failed: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    if not models and not failed:
        raise ValueError("A workspace requires at least one source or an explicit failure")
    catalog = []
    by_id: dict[str, dict[str, Any]] = {}
    for model in models:
        if model.get("schema") != SCHEMA:
            raise ValueError("Workspace sources must be visualizer projections")
        validate_model(model)
        entry = catalog_entry(model)
        source_id = entry["id"]
        if source_id in by_id:
            raise ValueError("Workspace source identifiers must be unique")
        by_id[source_id] = model
        catalog.append(entry)
    failed_rows = list(failed or [])
    for row in failed_rows:
        if row.get("substituted") is not False:
            raise ValueError("A failed source cannot be marked as substituted")
        catalog.append(row)
    selected = selected_id or (catalog[0]["id"] if catalog else None)
    if selected not in by_id and selected not in {row["id"] for row in failed_rows}:
        raise ValueError("Selected workspace source is not in the catalog")
    workspace = {
        "schema": WORKSPACE_SCHEMA,
        "journeys": [{"id": key, "label": key.capitalize(), "goal": JOURNEY_GOALS[key]} for key in JOURNEYS],
        "catalog": catalog,
        "models": by_id,
        "failedSources": failed_rows,
        "selectedSourceId": selected,
        "liveSupported": False,
        "acquisitionAvailable": False,
        "figma": dict(FIGMA_SHELL),
    }
    return validate_workspace(workspace)


def synthetic_workspace() -> dict[str, Any]:
    return build_workspace([synthetic_model(name) for name in SCENARIOS],
                           selected_id="synthetic-normal-v1")


def validate_workspace(workspace: dict[str, Any]) -> dict[str, Any]:
    if type(workspace) is not dict or workspace.get("schema") != WORKSPACE_SCHEMA:
        raise ValueError("Unsupported visualizer workspace")
    if workspace.get("liveSupported") is not False or workspace.get("acquisitionAvailable") is not False:
        raise ValueError("Workspace cannot enable live capture or acquisition")
    models = workspace.get("models")
    if type(models) is not dict:
        raise ValueError("Workspace models must be a dictionary")
    for model in models.values():
        validate_model(model)
        if model.get("source", {}).get("live") is not False:
            raise ValueError("Workspace sources cannot be labelled live")
    for row in workspace.get("failedSources", []):
        if row.get("substituted") is not False:
            raise ValueError("Failed workspace sources cannot substitute another model")
    figma = workspace.get("figma") or {}
    if any(figma.get(key) != value for key, value in FIGMA_SHELL.items()):
        raise ValueError("Workspace Figma binding must match the authorized instrument console")
    return workspace
