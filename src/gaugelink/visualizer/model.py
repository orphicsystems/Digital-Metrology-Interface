"""Presentation-independent GaugeLink/NCP visualizer records.

The view model is a projection. It does not store evidence, parse a new
instrument protocol, or calculate a scientific result.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

SCHEMA = "gaugelink.visualizer.v1"
SCENARIOS = ("normal", "malformed", "interrupted", "empty", "recovered", "stale", "out-of-range")
MAX_EVENTS = 4096
DIAGNOSTIC_STATUSES = {"rejected", "interrupted", "recovered", "unlinked"}

STAGES = (
    ("instrument", "Instrument", "Read-only source"),
    ("interface", "GaugeLink interface", "Bounded receive"),
    ("bytes", "Received bytes", "Original evidence"),
    ("decode", "Decode", "Declared parser"),
    ("validate", "Validation", "Accept or reject"),
    ("retain", "Retained measurement", "Immutable record"),
    ("analysis", "NCP analysis", "Declared operations"),
    ("report", "Report and inspection", "Read-only output"),
)

AGENT_STAGES = (
    ("evidence", "Evidence selected"),
    ("proposal", "Operation proposed"),
    ("checks", "Deterministic checks"),
    ("authorization", "Permission grant"),
    ("execution", "Execution receipt"),
    ("result", "Retained result record"),
)


def _display_precision(token: str | None) -> int | None:
    if token is None or "e" in token.lower():
        return None
    if "." not in token:
        return 0
    return len(token.rsplit(".", 1)[1])


def _event(event_id: str, index: int, raw: bytes, *, value: float | None = None,
           unit: str | None = None, status: str = "accepted", tick: int | None = None,
           error: str | None = None, path: tuple[str, ...] | None = None,
           original_token: str | None = None, original_token_source: str | None = None,
           timestamp_origin: str = "host_monotonic_chunk_receipt_not_sensor_sample") -> dict[str, Any]:
    if path is None:
        path = tuple(stage[0] for stage in STAGES)
        if status != "accepted":
            path = path[:5]
    return {
        "id": event_id, "index": index, "rawHex": raw.hex(" "),
        "rawText": raw.decode("utf-8", "backslashreplace"), "byteCount": len(raw),
        "value": value, "unit": unit, "originalToken": original_token,
        "originalTokenSource": original_token_source,
        "displayPrecisionDigits": _display_precision(original_token),
        "instrumentResolution": None, "status": status,
        "recordedTime": (None if tick is None else
                         f"synthetic fixture sequence {tick}" if timestamp_origin.startswith("synthetic_")
                         else f"host receipt tick {tick}"),
        "recordedTick": None if tick is None else str(tick),
        "timestampOrigin": timestamp_origin, "acquisitionTime": None, "error": error,
        "path": list(path),
        "sourceLink": "explicit" if tick is not None else "synthetic fixture mapping",
        "qualityFlags": [status, "instrument_resolution_unknown"],
        "analysisResultIds": [],
    }


def _synthetic_event(event_id: str, index: int, raw: bytes, **kwargs: Any) -> dict[str, Any]:
    return _event(event_id, index, raw, timestamp_origin="synthetic_fixture_sequence_not_recorded_time", **kwargs)


def synthetic_model(scenario: str) -> dict[str, Any]:
    """Return one deterministic, unmistakably synthetic demonstration model."""
    if scenario not in SCENARIOS:
        raise ValueError("Unknown visualizer demonstration scenario")
    events: list[dict[str, Any]] = []
    termination = "DURATION_BOUND_REACHED"
    state = "COMPLETE"
    analysis: dict[str, Any] | None = None
    transport = "BOUNDED_STOP"
    if scenario == "normal":
        for index, value in enumerate((2.000, 2.020, 2.040, 2.060)):
            token = f"{value:.3f}"
            events.append(_synthetic_event(
                f"demo-reading-{index + 1:03}", index, f"{token} N\r\n".encode(),
                value=value, unit="N", tick=index + 1, original_token=token,
                original_token_source="synthetic fixture declaration"))
        analysis = _analysis("demo-result-mean", "Declared synthetic mean", 2.03, events,
                             "Synthetic fixture declaration; NCP was not executed", None)
    elif scenario == "malformed":
        events = [
            _synthetic_event("demo-reading-001", 0, b"2.000 N\r\n", value=2.0, unit="N",
                             tick=1, original_token="2.000",
                             original_token_source="synthetic fixture declaration"),
            _synthetic_event("demo-reading-002", 1, b"NOT_A_READING\r\n", status="rejected",
                             tick=2, error="Malformed reading; retained but not analysed"),
        ]
        state = "ANALYSIS_INCOMPLETE"
    elif scenario == "interrupted":
        for index, value in enumerate((2.000, 2.020, 2.040)):
            token = f"{value:.3f}"
            events.append(_synthetic_event(
                f"demo-reading-{index + 1:03}", index, f"{token} N\r\n".encode(),
                value=value, unit="N", tick=index + 1, original_token=token,
                original_token_source="synthetic fixture declaration"))
        events.append(_synthetic_event(
            "demo-interruption-004", 3, b"", status="interrupted", tick=4,
            error="Illustrative synthetic transport interruption",
            path=("instrument", "interface", "bytes")))
        events.append(_synthetic_event(
            "demo-recovery-005", 4, b"2.060 N\r\n", value=2.06, unit="N",
            status="recovered", tick=5, path=tuple(stage[0] for stage in STAGES),
            original_token="2.060", original_token_source="synthetic fixture declaration"))
        termination = "DISCONNECTED_OR_READ_ERROR"
        transport = "FAULT"
        analysis = _analysis("demo-result-mean", "Declared synthetic mean", 2.03,
                             [row for row in events if row["value"] is not None],
                             "Synthetic fixture declaration; NCP was not executed", None)
    elif scenario == "recovered":
        for index, value in enumerate((2.000, 2.020)):
            token = f"{value:.3f}"
            events.append(_synthetic_event(
                f"demo-reading-{index + 1:03}", index, f"{token} N\r\n".encode(),
                value=value, unit="N", tick=index + 1, original_token=token,
                original_token_source="synthetic fixture declaration"))
        events.append(_synthetic_event(
            "demo-recovery-003", 2, b"2.040 N\r\n", value=2.040, unit="N",
            status="recovered", tick=3, original_token="2.040",
            original_token_source="synthetic fixture declaration",
            error="Reading retained after an illustrative decode retry"))
        events.append(_synthetic_event(
            "demo-reading-004", 3, b"2.060 N\r\n", value=2.060, unit="N",
            tick=4, original_token="2.060",
            original_token_source="synthetic fixture declaration"))
        analysis = _analysis("demo-result-mean", "Declared synthetic mean", 2.03, events,
                             "Synthetic fixture declaration; NCP was not executed", None)
    elif scenario == "stale":
        for index, value in enumerate((2.000, 2.020, 2.040, 2.060)):
            token = f"{value:.3f}"
            events.append(_synthetic_event(
                f"demo-reading-{index + 1:03}", index, f"{token} N\r\n".encode(),
                value=value, unit="N", tick=index + 1, original_token=token,
                original_token_source="synthetic fixture declaration"))
        analysis = _analysis("demo-result-mean", "Declared synthetic mean", 2.03, events,
                             "Synthetic fixture declaration; NCP was not executed", None)
    elif scenario == "out-of-range":
        for index, value in enumerate((1.000, 2.000, 8.000, 9.000)):
            token = f"{value:.3f}"
            events.append(_synthetic_event(
                f"demo-reading-{index + 1:03}", index, f"{token} N\r\n".encode(),
                value=value, unit="N", tick=index + 1, original_token=token,
                original_token_source="synthetic fixture declaration"))
        analysis = _analysis("demo-result-mean", "Declared in-range synthetic mean", 1.5,
                             events[:2],
                             "Synthetic fixture declaration; out-of-range indications are not in the result", None)
    else:
        state = "NO_DATA"
    return _model(
        mode="synthetic", scenario=scenario, run_id=f"synthetic-{scenario}-v1",
        manifest_id=None, status=state, termination=termination, transport=transport,
        events=events, analysis=analysis,
        profile={"instrument": "SYNTHETIC-SERIES5", "procedureRef": "synthetic-fixture-v1",
                 "calibrationRef": "synthetic-stale-profile" if scenario == "stale" else None,
                 "sampleRef": "DEMO-COUPON-001",
                 "configurationId": "synthetic-profile-v1", "channelId": "CH0",
                 "quantity": "force", "unit": "N", "declaredRecordFormat": "numeric_and_N_CRLF",
                 "interfaceSoftware": "synthetic-declaration-v1",
                 "runtimeIdentity": "synthetic-declaration-v1",
                 "calibrationApplicability": _synthetic_applicability(scenario)},
        notes=["Deterministic software demonstration", "No physical instrument, calibration, or qualification"],
    )


def _analysis(result_id: str, label: str, value: float, events: list[dict[str, Any]],
              transformation: str, comparison: str | None) -> dict[str, Any]:
    return {"id": result_id, "label": label, "value": value, "unit": "N",
            "sourceEventIds": [row["id"] for row in events], "transformation": transformation,
            "algorithmVersion": "synthetic-declaration-v1", "uncertainty": None,
            "nominalComparison": comparison, "audit": "NOT_PERFORMED"}


def _diagnostics(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{"id": f"diagnostic-{row['id']}", "relatedEventId": row["id"], "index": row["index"],
             "kind": row["status"], "summary": row["error"] or row["status"]}
            for row in events if row["status"] in DIAGNOSTIC_STATUSES or row["error"] is not None]


def _agent_use(events: list[dict[str, Any]], analysis: dict[str, Any] | None, *, mode: str) -> dict[str, Any]:
    return {
        "status": "NOT_RECORDED",
        "reason": "No retained agent request, checks receipt, permission grant, or execution receipt",
        "confidenceAuthorizesAction": False,
        "records": {
            "proposalId": None,
            "checksReceiptId": None,
            "permissionGrantId": None,
            "executionReceiptId": None,
            "retainedResultId": None if analysis is None else analysis.get("id"),
            "retainedResultKind": ("SYNTHETIC_FIXTURE_DECLARATION" if analysis and mode == "synthetic"
                                   else "RETAINED_ANALYSIS_RECORD" if analysis else "UNAVAILABLE"),
        },
        "stages": [
            {"id": "evidence", "label": "Evidence selected", "state": "AVAILABLE" if events else "EMPTY"},
            {"id": "proposal", "label": "Operation proposed", "state": "NOT_RECORDED"},
            {"id": "checks", "label": "Deterministic checks", "state": "NOT_RECORDED"},
            {"id": "authorization", "label": "Permission grant", "state": "NOT_AUTHORIZED"},
            {"id": "execution", "label": "Execution receipt", "state": "NOT_RECORDED"},
            {"id": "result", "label": "Retained result record",
             "state": "RESULT_RECORD_AVAILABLE" if analysis else "UNAVAILABLE"},
        ],
    }


def _synthetic_applicability(scenario: str) -> dict[str, Any]:
    if scenario == "stale":
        return {
            "status": "REFUSED", "instrumentMatch": True, "validatedRange": [1.0, 4.0],
            "reasons": ["Profile status is NOT_VALIDATED",
                        "Correction profile is stale relative to this demonstration"],
        }
    if scenario == "out-of-range":
        return {
            "status": "DECLARED", "instrumentMatch": True, "validatedRange": [1.0, 4.0],
            "reasons": ["Synthetic operating range declared for demonstration; physical qualification is not established"],
        }
    return {
        "status": "NOT_ESTABLISHED", "instrumentMatch": None, "validatedRange": None,
        "reasons": ["No measured-reference calibration profile is bound"],
    }


def _data_quality(events: list[dict[str, Any]], status: str, profile: dict[str, Any]) -> str:
    if not events or status == "NO_DATA":
        return "NO_DATA"
    kinds = {row["status"] for row in events}
    if "interrupted" in kinds or "rejected" in kinds or "unlinked" in kinds:
        return "DEGRADED"
    bounds = (profile.get("calibrationApplicability") or {}).get("validatedRange")
    if type(bounds) is list and len(bounds) == 2:
        low, high = bounds[0], bounds[1]
        for row in events:
            value = row.get("value")
            if type(value) is float and math.isfinite(value) and not (low <= value <= high):
                return "OUT_OF_DOMAIN"
    if "recovered" in kinds:
        return "RECOVERED"
    return "RECORDED"


def _model(*, mode: str, scenario: str | None, run_id: str, manifest_id: str | None,
           status: str, termination: str, transport: str, events: list[dict[str, Any]],
           analysis: dict[str, Any] | None, profile: dict[str, Any], notes: list[str],
           ncp_native: dict[str, Any] | None = None) -> dict[str, Any]:
    if len(events) > MAX_EVENTS:
        raise ValueError(f"Visualizer event budget exceeded ({MAX_EVENTS})")
    profile.setdefault("calibrationApplicability", {
        "status": "NOT_ESTABLISHED", "instrumentMatch": None, "validatedRange": None,
        "reasons": ["No measured-reference calibration profile is bound"],
    })
    linked = set(analysis["sourceEventIds"]) if analysis else set()
    for row in events:
        if row["id"] in linked and analysis is not None:
            row["analysisResultIds"] = [analysis["id"]]
        if row["originalToken"] is None:
            row["qualityFlags"].append("original_numeric_token_unknown")
        row["qualityFlags"].append("sensor_timestamp_unknown" if row["acquisitionTime"] is None
                                   else "sensor_timestamp_recorded")
        if any(phrase in row["sourceLink"] for phrase in ("unresolved", "unknown", "not supplied")):
            row["qualityFlags"].append("raw_reading_link_unresolved")
        if row["error"] is not None:
            row["qualityFlags"].append("diagnostic_present")
        row["qualityFlags"] = list(dict.fromkeys(row["qualityFlags"]))
    model = {
        "schema": SCHEMA,
        "representations": {
            "retainedEvidence": "original bytes and retained records; this view does not rewrite them",
            "typedAnalysis": "existing NCP result when retained; otherwise unavailable",
            "agentContext": "not generated; a remembered hash is not replayable evidence",
        },
        "source": {"mode": mode, "label": "SYNTHETIC DEMONSTRATION" if mode == "synthetic" else "RETAINED RUN · READ-ONLY",
                   "scenario": scenario, "runId": run_id, "manifestId": manifest_id, "replay": True, "live": False},
        "summary": {"status": status, "termination": termination, "events": len(events),
                    "accepted": sum(row["status"] in {"accepted", "recovered"} for row in events),
                    "rejected": sum(row["status"] == "rejected" for row in events),
                    "unresolved": sum(row["status"] == "unlinked" for row in events),
                    "recordedTimestampBasis": ("synthetic fixture sequence, not recorded time" if mode == "synthetic"
                                               else "host receipt tick, not sensor acquisition time"),
                    "animationTiming": "illustrative playback only"},
        "stages": [{"id": key, "label": label, "detail": detail} for key, label, detail in STAGES],
        "events": events, "diagnostics": _diagnostics(events), "analysis": analysis, "profile": profile,
        "graph": _provenance_graph(events, analysis, profile, mode=mode, scenario=scenario,
                                  ncp_native=ncp_native),
        "agentUse": _agent_use(events, analysis, mode=mode),
        "health": {"transport": transport,
                   "dataQuality": _data_quality(events, status, profile),
                   "dataCompleteness": "NOT_ESTABLISHED" if events else "NO_DATA",
                   "analysis": "AVAILABLE" if analysis else "UNAVAILABLE",
                   "physicalQualification": "NOT_ESTABLISHED",
                   "calibration": "REFERENCED" if profile.get("calibrationRef") else "UNKNOWN"},
        "notes": notes,
        "rendering": {"visibleWindow": 240, "retainedEventCount": len(events), "sourceDataAltered": False},
        "authority": {"readOnly": True, "acquisition": False, "reconnect": False,
                      "transmit": False, "analysisExecution": False},
    }
    validate_model(model)
    return model


def validate_model(model: dict[str, Any]) -> dict[str, Any]:
    """Validate an untrusted projection before a shell may render it."""
    if type(model) is not dict or model.get("schema") != SCHEMA:
        raise ValueError("Unsupported visualizer model")
    source = model.get("source")
    if type(source) is not dict or source.get("live") is not False or source.get("replay") is not True:
        raise ValueError("Visualizer replay cannot be labelled live")
    if source.get("mode") not in {"synthetic", "retained"}:
        raise ValueError("Unknown visualizer source mode")
    authority = model.get("authority")
    if authority != {"readOnly": True, "acquisition": False, "reconnect": False,
                     "transmit": False, "analysisExecution": False}:
        raise ValueError("Visualizer projection cannot grant authority")
    events = model.get("events")
    if type(events) is not list or len(events) > MAX_EVENTS:
        raise ValueError("Invalid visualizer event list")
    identifiers = [row.get("id") for row in events]
    if any(type(item) is not str or not item for item in identifiers) or len(set(identifiers)) != len(identifiers):
        raise ValueError("Visualizer events require unique identifiers")
    if [row.get("index") for row in events] != list(range(len(events))):
        raise ValueError("Visualizer event order changed")
    for row in events:
        value = row.get("value")
        if type(value) is float and not math.isfinite(value):
            raise ValueError("Non-finite measurement values cannot be projected")
        if row.get("instrumentResolution") is not None and type(row.get("instrumentResolutionEvidence")) is not str:
            raise ValueError("Instrument resolution requires its recorded evidence")
    analysis = model.get("analysis")
    known = set(identifiers)
    if analysis is not None:
        if type(analysis.get("sourceEventIds")) is not list or not set(analysis["sourceEventIds"]) <= known:
            raise ValueError("Analysis cites an event absent from the projection")
    graph = model.get("graph")
    if graph is None:
        raise ValueError("Visualizer projection requires a provenance graph")
    from .graph import validate_graph
    validate_graph(graph)
    raw_ids = {f"raw:{row['id']}" for row in events}
    graph_raw = {row["id"] for row in graph.get("nodes") or [] if row.get("kind") == "raw-source"}
    if graph_raw != raw_ids:
        raise ValueError("Provenance graph does not match projected events")
    linked = set(analysis["sourceEventIds"]) if analysis else set()
    if set(graph.get("linkedEventIds") or []) != linked:
        raise ValueError("Provenance graph analysis links do not match the result")
    agent = model.get("agentUse")
    if type(agent) is not dict or agent.get("confidenceAuthorizesAction") is not False:
        raise ValueError("Agent confidence cannot authorize an action")
    if model.get("rendering", {}).get("sourceDataAltered") is not False:
        raise ValueError("A visualizer projection cannot alter source data")
    return model


def _provenance_graph(events: list[dict[str, Any]], analysis: dict[str, Any] | None,
                      profile: dict[str, Any], *, mode: str, scenario: str | None,
                      ncp_native: dict[str, Any] | None = None) -> dict[str, Any]:
    from .graph import build_provenance_graph
    return build_provenance_graph(events, analysis, profile, mode=mode, scenario=scenario,
                                  ncp_native=ncp_native)


def _finite(value: Any) -> float | None:
    if type(value) is bool or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return value


def _token(row: dict[str, Any]) -> tuple[str | None, str | None]:
    token = row.get("original_token")
    if type(token) is str:
        return token, "NCP decoded row"
    return None, None


def _retained_events(root: Path, status: str) -> tuple[list[dict[str, Any]], dict[str, Any] | None, dict[str, Any], dict[str, Any]]:
    from .. import station
    c, study, io, _, exchange, _, gateway, _, _, read_bytes = station._apis()
    request, raws = station._request(root)
    receipt = station._capture(root, request, raws)
    profile = c.loads(raws["profile.json"], 65536)
    observations: list[dict[str, Any]] = []
    if receipt["capture_available"]:
        capture = c.loads(read_bytes(root / "capture/capture.json", limit=study.MAX_BYTES), study.MAX_BYTES)
        observations = gateway.validate_capture(capture)["observations"]
    decoded_rows: list[dict[str, Any]] = []
    native: dict[str, Any] = {}
    if (root / "analysis/study").is_dir():
        native = io.inspect(root / "analysis/study")
        decoded_rows = native.get("results", {}).get(study.OPS[0], {}).get("data", {}).get("rows", [])
    by_tick: dict[int, list[dict[str, Any]]] = {}
    for row in decoded_rows:
        tick = row.get("receipt_tick")
        if type(tick) is int:
            by_tick.setdefault(tick, []).append(row)
    events: list[dict[str, Any]] = []
    observations_by_tick: dict[int, list[tuple[int, dict[str, Any]]]] = {}
    for observation_index, observation in enumerate(observations):
        tick = observation.get("receipt_tick")
        if type(tick) is int:
            observations_by_tick.setdefault(tick, []).append((observation_index, observation))
    consumed: set[int] = set()
    for observation_index, observation in enumerate(observations):
        tick = observation.get("receipt_tick")
        raw = c.unpack(observation["raw"], c.MAX_RAW)
        linked = by_tick.get(tick, []) if type(tick) is int else []
        sources = observations_by_tick.get(tick, []) if type(tick) is int else []
        if type(tick) is int and len(sources) == 1 and linked:
            consumed.add(tick)
            for decoded_index, row in enumerate(linked):
                token, token_source = _token(row)
                event = _event(str(row.get("id") or f"retained-{observation_index:04}-{decoded_index:02}"),
                               len(events), raw, value=_finite(row.get("value")), unit=row.get("unit"), tick=tick,
                               original_token=token, original_token_source=token_source)
                event["acquisitionTime"] = row.get("acquired_at")
                event["sourceLink"] = ("NCP receipt tick matches one retained chunk; intra-chunk byte span is not supplied"
                                       if len(linked) == 1 else
                                       f"NCP receipt tick matches one chunk shared by {len(linked)} readings; byte spans are unknown")
                events.append(event)
        else:
            events.append(_event(f"retained-chunk-{observation_index:04}", len(events), raw, status="unlinked",
                                 tick=tick if type(tick) is int else None,
                                 error="Retained byte chunk has no unique decoded measurement",
                                 path=("instrument", "interface", "bytes")))
            events[-1]["sourceLink"] = "unresolved receipt-tick linkage"
    for row in decoded_rows:
        tick = row.get("receipt_tick")
        if type(tick) is int and tick in consumed:
            continue
        token, token_source = _token(row)
        events.append(_event(str(row.get("id") or f"unlinked-decoded-{len(events):04}"), len(events), b"",
                             value=_finite(row.get("value")), unit=row.get("unit"), status="unlinked",
                             tick=tick if type(tick) is int else None,
                             error="Decoded measurement has no unique retained byte chunk",
                             path=("decode", "validate", "retain", "analysis", "report"),
                             original_token=token, original_token_source=token_source))
        events[-1]["sourceLink"] = "unresolved receipt-tick linkage"
        events[-1]["acquisitionTime"] = row.get("acquired_at")
    result = None
    if status == "COMPLETE":
        native_model = native["results"][study.OPS[2]]["data"]
        audit = native["results"][study.OPS[3]]["data"]
        bundle = exchange.load(root / "analysis/measurements.json")
        result = {"id": bundle["bundle_id"], "label": "Retained analysis result",
                  "value": native_model.get("mean"), "unit": native_model.get("unit"),
                  "sourceEventIds": [row["id"] for row in events
                                     if row["status"] in {"accepted", "recovered"} and row["value"] is not None],
                  "transformation": "NCP retained declared measurement model",
                  "algorithmVersion": native.get("application_ref") or native.get("evidence_id") or "recorded in retained study",
                  "uncertainty": native_model.get("standard_uncertainty"),
                  "nominalComparison": native_model.get("nominal_comparison"), "audit": audit.get("status")}
    manifest = profile["manifest"]
    channel = manifest["channels"][0]
    view = {
        "instrument": manifest.get("instrument_id") or manifest.get("device_id") or "recorded instrument",
        "procedureRef": profile.get("procedure", {}).get("sha256"),
        "calibrationRef": next((row.get("calibration_ref") for row in observations if row.get("calibration_ref") is not None), None),
        "sampleRef": profile.get("context", {}).get("sample_id"), "configurationId": profile.get("profile_id"),
        "channelId": channel.get("id"), "quantity": channel.get("quantity"), "unit": channel.get("unit"),
        "declaredRecordFormat": profile.get("instrument_declaration", {}).get("format"),
        "interfaceSoftware": manifest.get("firmware", {}).get("version"),
        "interfaceSoftwareRef": manifest.get("firmware", {}).get("content_ref"),
        "runtimeIdentity": c.content_identity(profile.get("net_runtime")),
    }
    view["calibrationApplicability"] = _retained_applicability(root, view)
    return events, result, view, native


def _retained_applicability(root: Path, profile: dict[str, Any]) -> dict[str, Any]:
    from ..calibration import applicability_from_spec
    from ..contracts import decode
    path = Path(root) / "analysis.json"
    if not path.is_file():
        return {"status": "UNKNOWN", "instrumentMatch": None, "validatedRange": None,
                "reasons": ["No analysis record is bound"]}
    return applicability_from_spec(
        decode(path.read_bytes()),
        instrument_id=profile.get("instrument"),
        configuration_id=profile.get("configurationId"),
    )


def retained_model(directory: str | Path) -> dict[str, Any]:
    """Project a validated Station run without mutating or executing it."""
    from .. import station
    root = Path(directory)
    result = station.inspect(root)
    before = station._inventory(root)
    events, analysis, profile, native = _retained_events(root, result["status"])
    if station._inventory(root) != before:
        raise RuntimeError("Retained run changed during visualizer projection")
    return _model(mode="retained", scenario=None, run_id=result["run_id"], manifest_id=result["manifest_id"],
                  status=result["status"], termination=result["capture_termination"],
                  transport=result["transport_health"]["status"], events=events, analysis=analysis,
                  profile=profile, notes=["Validated Station manifest and retained NCP evidence",
                                          "Projection only: no acquisition, reconnection, or analysis execution"],
                  ncp_native=native)
