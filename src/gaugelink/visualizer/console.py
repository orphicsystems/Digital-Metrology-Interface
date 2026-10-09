"""Presentation-independent console projection: status, gauge, and stage inspectors.

These helpers do not acquire, reconnect, authorize, or invent a validated range.
Unknown completeness and physical qualification stay unfilled.
"""
from __future__ import annotations

import math
from typing import Any

from .graph import neighborhood
from .model import STAGES
from .workspace import indicated_applicability

STATUS_CODES = {
    "NP": "Not performed. No retained NCP execution receipt is bound.",
    "UNK": "Unknown. Completeness, qualification, or calibration is not established.",
    "NA": "Not applicable or not authorized. A frontend control cannot grant this.",
}

FAULT_DEMO_TITLES = ("malformed", "interrupted")
UNKNOWN_VALUES = {"NOT_ESTABLISHED", "UNKNOWN", "NO_DATA", "UNK", "NP", "NA"}
STAGE_IDS = tuple(key for key, _label, _detail in STAGES)


def _pair(label: str, value: Any) -> tuple[str, Any]:
    return label, value


def status_meters(model: dict[str, Any]) -> list[dict[str, Any]]:
    """Separated health bars. A fill requires a real numerator and denominator."""
    health = model["health"]
    summary = model["summary"]
    events = summary["events"]
    accepted = summary["accepted"]
    transport = health["transport"]
    completeness = health["dataCompleteness"]
    physical = health["physicalQualification"]
    return [
        {
            "id": "transport",
            "label": "Transport",
            "detail": "Bounded receive · no transmit",
            "value": transport,
            "kind": "state",
            "code": None,
            "numerator": None,
            "denominator": None,
            "fill": None,
            "countNote": None,
            "explanation": ("Receive completed its declared bound. This is a transport "
                            "state, not completeness or physical qualification."
                            if transport == "BOUNDED_STOP" else
                            "Transport is a receive-path state. It is not a measured percentage."),
        },
        {
            "id": "completeness",
            "label": "Data completeness",
            "detail": "Host receipt, not sensor time",
            "value": completeness,
            "kind": "unknown",
            "code": "UNK",
            "numerator": None,
            "denominator": None,
            "fill": None,
            "countNote": (f"{accepted} accepted of {events} retained events"
                          if events else "No retained events"),
            "explanation": (STATUS_CODES["UNK"] +
                            " Accepted-event counts are not a completeness percentage."),
        },
        {
            "id": "physical",
            "label": "Physical qualification",
            "detail": "Software success is not certification",
            "value": physical,
            "kind": "unknown",
            "code": "UNK",
            "numerator": None,
            "denominator": None,
            "fill": None,
            "countNote": None,
            "explanation": (STATUS_CODES["UNK"] +
                            " Physical qualification stays independent of transport health."),
        },
    ]


def status_pills(model: dict[str, Any], event: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Analysis, calibration, and agent-grant pills. Codes are labels, not scores."""
    analysis = model.get("analysis")
    health = model["health"]
    agent = model["agentUse"]
    execution = next((row for row in agent["stages"] if row["id"] == "authorization"),
                     {"state": "NOT_AUTHORIZED"})
    calibration = health["calibration"]
    synthetic = model.get("source", {}).get("mode") == "synthetic"
    if analysis is not None:
        analysis_pill = {
            "id": "analysis", "label": "Analysis", "code": "NP" if synthetic else "REC",
            "value": health["analysis"],
            "detail": ("Fixture declares result; NCP not executed" if synthetic else
                       analysis.get("label") or "Result record is present"),
            "explanation": ("Synthetic fixture result declaration. NCP was not executed." if synthetic else
                            "A result record is available, but no NCP execution receipt is bound. "
                            "This panel does not claim NCP ran."),
        }
    else:
        analysis_pill = {
            "id": "analysis", "label": "Analysis", "code": "NP",
            "value": health["analysis"],
            "detail": "Declared NCP result unavailable in this fixture",
            "explanation": STATUS_CODES["NP"],
        }
    applicability = indicated_applicability(model, event)
    app_status = applicability.get("status")
    code = {"APPLICABLE": "APP", "REFUSED": "REF", "DECLARED": "DECL"}.get(app_status, "UNK")
    reasons = applicability.get("reasons") or []
    detail = ((model.get("profile") or {}).get("calibrationRef")
              or (reasons[0] if reasons else "Applicability not established"))
    calibration_pill = {
        "id": "calibration", "label": "Calibration", "code": code,
        "value": app_status or calibration,
        "detail": detail,
        "explanation": ("Profile identity, applicability, and indicated-range status are inspected separately. "
                        + (" ".join(str(reason) for reason in reasons) if reasons else STATUS_CODES["UNK"])),
    }
    return [
        analysis_pill,
        calibration_pill,
        {
            "id": "agent", "label": "Agent grant", "code": "NA",
            "value": execution.get("state") or "NOT_AUTHORIZED",
            "detail": agent.get("reason") or "Proposal not recorded",
            "explanation": STATUS_CODES["NA"] + " Confidence does not authorize execution.",
        },
    ]


def gauge_state(model: dict[str, Any], event: dict[str, Any] | None) -> dict[str, Any]:
    """Drive the indicator only from a finite value and a declared validated range."""
    profile = model.get("profile") or {}
    applicability = indicated_applicability(model, event)
    bounds = applicability.get("validatedRange")
    has_range = (type(bounds) is list and len(bounds) == 2
                 and all(isinstance(item, (int, float)) and not isinstance(item, bool)
                         and math.isfinite(item) for item in bounds))
    channel = profile.get("channelId")
    quantity = profile.get("quantity") or "force"
    unit = None if event is None else event.get("unit")
    if unit is None:
        unit = profile.get("unit")
    base = {
        "quantity": quantity, "channel": channel, "unit": unit,
        "applicability": applicability.get("status"),
        "rangeApplicable": False,
        "clamped": False, "fabricatedRange": False,
    }
    if event is None:
        return {**base, "state": "empty", "token": None, "display": "—",
                "parsedValue": None, "range": None, "needle": None,
                "reason": "NO DATA"}
    token = event.get("originalToken")
    raw_value = event.get("value")
    value = (raw_value if isinstance(raw_value, (int, float))
             and not isinstance(raw_value, bool) and math.isfinite(raw_value) else None)
    display = token if token is not None else "—"
    if value is None or event["status"] in {"rejected", "interrupted"}:
        state = "invalid" if event["status"] in {"rejected", "interrupted"} else "unknown"
        return {**base, "state": state, "token": token, "display": display,
                "parsedValue": value, "range": list(bounds) if has_range else None,
                "needle": None, "reason": event.get("error") or event["status"]}
    if not has_range:
        return {**base, "state": "no-declared-range", "token": token, "display": display,
                "parsedValue": value, "range": None, "needle": None,
                "reason": "No declared validated range. The needle is not placed."}
    low, high = float(bounds[0]), float(bounds[1])
    if low >= high:
        return {**base, "state": "no-declared-range", "token": token, "display": display,
                "parsedValue": value, "range": [low, high], "needle": None,
                "reason": "Declared range has no span. The needle is not placed."}
    profile_status = (profile.get("calibrationApplicability") or {}).get("status")
    range_is_applicable = (profile_status == "APPLICABLE"
                           or (model.get("source", {}).get("mode") == "synthetic"
                               and profile_status == "DECLARED"))
    if not range_is_applicable:
        return {**base, "state": "range-not-applicable", "token": token, "display": display,
                "parsedValue": value, "range": [low, high], "needle": None,
                "reason": ("Calibration applicability is refused." if applicability.get("status") == "REFUSED"
                           else "Range is not established as applicable. The needle is not placed.")}
    base["rangeApplicable"] = True
    if not (low <= value <= high):
        return {**base, "state": "out-of-range", "token": token, "display": display,
                "parsedValue": value, "range": [low, high], "needle": None,
                "reason": "Indicated force is outside the validated range"}
    return {**base, "state": "ready", "token": token, "display": display,
            "parsedValue": value, "range": [low, high],
            "needle": (value - low) / (high - low), "reason": None}


def _stage_fields(model: dict[str, Any], event: dict[str, Any], stage_id: str
                  ) -> tuple[list[tuple[str, Any]], list[tuple[str, Any]], list[tuple[str, Any]]]:
    profile = model.get("profile") or {}
    analysis = model.get("analysis")
    if stage_id == "instrument":
        return ([_pair("Source mode", model["source"]["mode"]),
                 _pair("Live", model["source"]["live"])],
                [_pair("Instrument", profile.get("instrument"))],
                [_pair("Run", model["source"]["runId"]),
                 _pair("Channel", profile.get("channelId"))])
    if stage_id == "interface":
        return ([_pair("Declared record format", profile.get("declaredRecordFormat")),
                 _pair("Runtime", profile.get("runtimeIdentity"))],
                [_pair("Interface software", profile.get("interfaceSoftware"))],
                [_pair("Configuration", profile.get("configurationId"))])
    if stage_id == "bytes":
        return ([_pair("Raw hex", event.get("rawHex") or "(empty)"),
                 _pair("Timestamp origin", event.get("timestampOrigin"))],
                [_pair("Byte count", event.get("byteCount")),
                 _pair("Raw text", event.get("rawText") or "(empty)")],
                [_pair("Event", event["id"])])
    if stage_id == "decode":
        parsed = event.get("value") if type(event.get("value")) is float else None
        return ([_pair("Raw text", event.get("rawText") or "(empty)")],
                [_pair("Original token", event.get("originalToken")),
                 _pair("Parsed value", parsed),
                 _pair("Display precision digits", event.get("displayPrecisionDigits"))],
                [_pair("Token source", event.get("originalTokenSource"))])
    if stage_id == "validate":
        return ([_pair("Original token", event.get("originalToken")),
                 _pair("Instrument resolution", event.get("instrumentResolution"))],
                [_pair("Status", event["status"]),
                 _pair("Quality flags", ", ".join(event.get("qualityFlags") or []))],
                [_pair("Event", event["id"])])
    if stage_id == "retain":
        return ([_pair("Status", event["status"]),
                 _pair("Recorded time", event.get("recordedTime")),
                 _pair("Sensor time", event.get("acquisitionTime"))],
                [_pair("Retained event", event["id"]),
                 _pair("Source link", event.get("sourceLink"))],
                [_pair("Analysis links", ", ".join(event.get("analysisResultIds") or []) or "None")])
    if stage_id == "analysis":
        if analysis is None:
            return ([_pair("Selected event", event["id"])],
                    [_pair("Result", None)],
                    [_pair("NCP execution", "NOT_RECORDED")])
        return ([_pair("Source event ids", ", ".join(analysis.get("sourceEventIds") or []))],
                [_pair("Result", analysis.get("value")),
                 _pair("Unit", analysis.get("unit")),
                 _pair("Uncertainty", analysis.get("uncertainty")),
                 _pair("Transformation", analysis.get("transformation"))],
                [_pair("Result id", analysis.get("id")),
                 _pair("Algorithm", analysis.get("algorithmVersion")),
                 _pair("Audit", analysis.get("audit")),
                 _pair("Execution receipt", (analysis.get("executionReceipt") or {}).get("id")
                       if isinstance(analysis.get("executionReceipt"), dict) else "NOT_RECORDED")])
    return ([_pair("Selected event", event["id"]),
             _pair("Analysis link", ", ".join(event.get("analysisResultIds") or []) or "None")],
            [_pair("Inspection", "Read-only projection")],
            [_pair("Authority", "read-only")])


def stage_inspection(model: dict[str, Any], event: dict[str, Any] | None,
                     stage_id: str) -> dict[str, Any]:
    """Inspect one declared processing stage from retained fields only."""
    stages = {row["id"]: row for row in model["stages"]}
    if stage_id not in stages:
        raise ValueError("Unknown processing stage")
    meta = stages[stage_id]
    if event is None:
        return {
            "id": stage_id, "label": meta["label"], "detail": meta["detail"],
            "status": "unavailable", "failureReason": None, "onSelectedPath": False,
            "inputs": [], "outputs": [], "identifiers": [],
            "explanation": "No event is selected.",
        }
    path = list(event.get("path") or [])
    on_path = stage_id in path
    analysis = model.get("analysis")
    linked = bool(analysis and event["id"] in set(analysis.get("sourceEventIds") or []))
    status = "skipped"
    failure = None
    explanation = "This stage is not on the selected event’s retained path."
    if stage_id == "bytes" and event["status"] == "interrupted":
        status, failure = "failed", event.get("error") or "Transport interruption"
        explanation = "Bytes were not retained for this interruption."
    elif stage_id == "decode" and event["status"] == "rejected" and event.get("originalToken") is None:
        status, failure = "failed", event.get("error") or "Decode did not produce a token"
        explanation = "The original token is unknown. Display digits are not instrument resolution."
    elif stage_id == "validate" and event["status"] == "rejected":
        status, failure = "failed", event.get("error") or "Validation rejected this reading"
        explanation = "Rejected events stay in the trace. No sample is invented."
    elif stage_id == "analysis":
        if analysis is None:
            status, failure = "not-performed", "No NCP execution receipt is bound."
            explanation = STATUS_CODES["NP"]
        elif not linked:
            status, failure = "skipped", "Selected event is not a source of the retained result."
            explanation = "Analysis is present on the source, but this event is not linked."
        else:
            status, failure = "not-performed", "A result record exists, but no NCP execution receipt is bound."
            explanation = ("The event contributes to this declared result record. Execution is not claimed "
                           "without a receipt.")
    elif stage_id == "report":
        if analysis is None:
            status, failure = "unavailable", "No result or report evidence is bound."
            explanation = "Inspection continues. Missing analysis and report evidence stay visible."
        elif on_path:
            if model.get("source", {}).get("mode") == "synthetic":
                status = "fixture-declared"
                explanation = "Synthetic fixture declares this report path; it is not evidence of a physical run."
            else:
                status, explanation = "completed", "Read-only inspection of retained records."
        else:
            status = "skipped"
    elif on_path:
        if model.get("source", {}).get("mode") == "synthetic":
            status = "fixture-declared"
            explanation = "Synthetic fixture declares this path; it is not evidence of a physical run."
        else:
            status = "completed"
            explanation = "This stage is on the selected event’s evidenced path."
    elif event["status"] in {"rejected", "interrupted", "unlinked"}:
        explanation = "Earlier failure or missing link skipped this stage."
    if model.get("source", {}).get("mode") == "synthetic" and status == "failed":
        status = "fixture-declared-failure"
        explanation = "Synthetic fault fixture declares this failure; retained observations were not changed."
    inputs, outputs, identifiers = _stage_fields(model, event, stage_id)
    return {
        "id": stage_id, "label": meta["label"], "detail": meta["detail"],
        "status": status, "failureReason": failure, "onSelectedPath": on_path,
        "inputs": [{"label": label, "value": value} for label, value in inputs],
        "outputs": [{"label": label, "value": value} for label, value in outputs],
        "identifiers": [{"label": label, "value": value} for label, value in identifiers],
        "explanation": explanation,
    }


def all_stage_inspections(model: dict[str, Any], event: dict[str, Any] | None
                          ) -> list[dict[str, Any]]:
    return [stage_inspection(model, event, stage_id) for stage_id in STAGE_IDS]


def fault_demo_source(workspace: dict[str, Any], current_id: str | None) -> dict[str, Any]:
    """Name a synthetic fault fixture. Records are not mutated."""
    rows = [row for row in workspace.get("catalog") or []
            if row.get("title") in FAULT_DEMO_TITLES and row.get("unavailable") is not True]
    rows.sort(key=lambda row: FAULT_DEMO_TITLES.index(row["title"]))
    if not rows:
        return {"sourceId": None, "available": False,
                "reason": "No synthetic fault fixture is in this catalog."}
    chosen = next((row for row in rows if row["id"] != current_id), rows[0])
    return {
        "sourceId": chosen["id"],
        "available": True,
        "title": chosen.get("title"),
        "reason": "Loads a synthetic fault fixture. Retained observations are not altered.",
    }


def graph_node_inspection(model: dict[str, Any], node_id: str | None) -> dict[str, Any]:
    graph = model.get("graph")
    if graph is None or node_id is None:
        return {"selectedNodeId": node_id, "found": False, "node": None,
                "ancestors": [], "descendants": [],
                "explanation": "No provenance node is selected."}
    view = neighborhood(graph, node_id)
    node = next((row for row in graph["nodes"] if row["id"] == node_id), None)
    return {
        "selectedNodeId": node_id,
        "found": view["found"],
        "node": None if node is None else {
            "id": node["id"], "kind": node.get("kind"), "label": node.get("label"),
            "status": node.get("status"), "needsReview": bool(node.get("needsReview")),
        },
        "ancestors": view["ancestors"],
        "descendants": view["descendants"],
        "explanation": ("Selecting a result names contributing observations, the correction "
                        "profile, and downstream dependants. Values are not recomputed."),
    }


def authoritative_selection(model: dict[str, Any], playback: dict[str, Any],
                            view: dict[str, Any]) -> dict[str, Any]:
    event = None if view.get("selectedIndex") is None else model["events"][view["selectedIndex"]]
    start, end = view["trace"]["start"], view["trace"]["end"]
    return {
        "sourceId": model["source"]["runId"],
        "sessionId": model["source"]["runId"],
        "sourceMode": model["source"]["mode"],
        "eventId": None if event is None else event["id"],
        "channel": (model.get("profile") or {}).get("channelId"),
        "playbackIndex": playback["index"],
        "playing": playback["playing"],
        "visibleStart": start,
        "visibleEnd": end,
        "visibleRange": f"{start + 1}–{end}" if end else "0–0",
        "eventCount": playback["eventCount"],
    }
