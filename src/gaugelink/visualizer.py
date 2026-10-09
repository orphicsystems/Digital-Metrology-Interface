"""Read-only GaugeLink/NCP measurement journey visualizer.

The exported HTML is a projection of validated retained evidence, never a new
measurement store or analysis engine. Synthetic scenarios are deterministic,
clearly labelled, and do not touch an instrument or retained run.
"""
from __future__ import annotations

import html
import json
import math
import os
from pathlib import Path
from typing import Any

from .cli import write_new

SCHEMA = "gaugelink.behind-the-wires.v1"
SCENARIOS = ("normal", "malformed", "interrupted", "empty")
MAX_EVENTS = 4096

STAGES = (
    ("instrument", "Instrument", "Read-only source"),
    ("interface", "GaugeLink interface", "Bounded receive"),
    ("bytes", "Received bytes", "Original evidence"),
    ("decode", "Decode", "Declared parser"),
    ("validate", "Validation", "Accept or reject"),
    ("retain", "Retained measurement", "Immutable record"),
    ("analysis", "NCP analysis", "Declared operations"),
    ("report", "Report + inspection", "Read-only output"),
)


def _display_precision(token: str | None) -> int | None:
    if token is None or "e" in token.lower() or "." not in token:
        return 0 if token is not None else None
    return len(token.rsplit(".", 1)[1])


def _event(event_id: str, index: int, raw: bytes, *, value: float | None = None,
           unit: str | None = None, status: str = "accepted", tick: int | None = None,
           error: str | None = None, path: tuple[str, ...] | None = None,
           original_token: str | None = None,
           original_token_source: str | None = None,
           timestamp_origin: str = "host_monotonic_chunk_receipt_not_sensor_sample") -> dict[str, Any]:
    if path is None:
        path = tuple(stage[0] for stage in STAGES)
        if status != "accepted":
            path = path[:5]
    return {
        "id": event_id,
        "index": index,
        "rawHex": raw.hex(" "),
        "rawText": raw.decode("utf-8", "backslashreplace"),
        "byteCount": len(raw),
        "value": value,
        "unit": unit,
        "originalToken": original_token,
        "originalTokenSource": original_token_source,
        "displayPrecisionDigits": _display_precision(original_token),
        "instrumentResolution": None,
        "status": status,
        "recordedTime": (None if tick is None else
                         f"synthetic fixture sequence {tick}" if timestamp_origin.startswith("synthetic_")
                         else f"host receipt tick {tick}"),
        # Host ticks routinely exceed JavaScript's safe integer range.
        "recordedTick": None if tick is None else str(tick),
        "timestampOrigin": timestamp_origin,
        "acquisitionTime": None,
        "error": error,
        "path": list(path),
        "sourceLink": "explicit" if tick is not None else "synthetic fixture mapping",
        "qualityFlags": [status, "instrument_resolution_unknown"],
        "analysisResultIds": [],
    }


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
            events.append(_event(f"demo-reading-{index + 1:03}", index,
                                 f"{token} N\r\n".encode(), value=value, unit="N",
                                 tick=index + 1, original_token=token,
                                 original_token_source="synthetic fixture declaration",
                                 timestamp_origin="synthetic_fixture_sequence_not_recorded_time"))
        analysis = {"id": "demo-result-mean", "label": "Arithmetic mean", "value": 2.03, "unit": "N",
                    "sourceEventIds": [row["id"] for row in events],
                    "transformation": "NCP retained arithmetic mean", "algorithmVersion": "synthetic-declaration-v1",
                    "uncertainty": None, "nominalComparison": "WITHIN", "audit": "PASS"}
    elif scenario == "malformed":
        events = [
            _event("demo-reading-001", 0, b"2.000 N\r\n", value=2.0, unit="N",
                   tick=1, original_token="2.000",
                   original_token_source="synthetic fixture declaration",
                   timestamp_origin="synthetic_fixture_sequence_not_recorded_time"),
            _event("demo-reading-002", 1, b"NOT_A_READING\r\n", status="rejected",
                   tick=2, error="Malformed reading; retained but not analysed",
                   timestamp_origin="synthetic_fixture_sequence_not_recorded_time"),
        ]
        state = "ANALYSIS_INCOMPLETE"
    elif scenario == "interrupted":
        for index, value in enumerate((2.000, 2.020, 2.040)):
            token = f"{value:.3f}"
            events.append(_event(f"demo-reading-{index + 1:03}", index,
                                 f"{token} N\r\n".encode(), value=value, unit="N",
                                 tick=index + 1, original_token=token,
                                 original_token_source="synthetic fixture declaration",
                                 timestamp_origin="synthetic_fixture_sequence_not_recorded_time"))
        events.append(_event("demo-interruption-004", 3, b"", status="interrupted",
                             tick=4, error="Illustrative synthetic transport interruption",
                             path=("instrument", "interface", "bytes"),
                             timestamp_origin="synthetic_fixture_sequence_not_recorded_time"))
        events.append(_event("demo-recovery-005", 4, b"2.060 N\r\n", value=2.06, unit="N",
                             status="recovered", tick=5,
                             path=tuple(stage[0] for stage in STAGES), original_token="2.060",
                             original_token_source="synthetic fixture declaration",
                             timestamp_origin="synthetic_fixture_sequence_not_recorded_time"))
        termination = "DISCONNECTED_OR_READ_ERROR"
        transport = "FAULT"
        analysis = {"id": "demo-result-mean", "label": "Arithmetic mean", "value": 2.03, "unit": "N",
                    "sourceEventIds": [row["id"] for row in events if row["value"] is not None],
                    "transformation": "Synthetic declared recovery example; not a physical test",
                    "algorithmVersion": "synthetic-declaration-v1", "uncertainty": None,
                    "nominalComparison": "UNKNOWN", "audit": "PASS"}
    else:
        termination = "DURATION_BOUND_REACHED"
        state = "NO_DATA"
    return _model(
        mode="synthetic", scenario=scenario, run_id=f"synthetic-{scenario}-v1",
        manifest_id=None, status=state, termination=termination, transport=transport,
        events=events, analysis=analysis,
        profile={"instrument": "SYNTHETIC-SERIES5", "procedureRef": "synthetic-fixture-v1",
                 "calibrationRef": None, "sampleRef": "DEMO-COUPON-001",
                 "configurationId": "synthetic-profile-v1", "channelId": "CH0",
                 "quantity": "force", "unit": "N", "declaredRecordFormat": "numeric_and_N_CRLF",
                 "interfaceSoftware": "synthetic-declaration-v1",
                 "runtimeIdentity": "synthetic-declaration-v1"},
        notes=["Deterministic software demonstration", "No physical instrument, calibration, or qualification"],
    )


def _model(*, mode: str, scenario: str | None, run_id: str, manifest_id: str | None,
           status: str, termination: str, transport: str, events: list[dict[str, Any]],
           analysis: dict[str, Any] | None, profile: dict[str, Any],
           notes: list[str]) -> dict[str, Any]:
    if len(events) > MAX_EVENTS:
        raise ValueError(f"Visualizer event budget exceeded ({MAX_EVENTS})")
    accepted = sum(row["status"] in {"accepted", "recovered"} for row in events)
    rejected = sum(row["status"] == "rejected" for row in events)
    linked = set(analysis["sourceEventIds"]) if analysis is not None else set()
    for row in events:
        if analysis is not None:
            if row["id"] in linked:
                row["analysisResultIds"] = [analysis["id"]]
        if row["originalToken"] is None:
            row["qualityFlags"].append("original_numeric_token_unknown")
        if row["acquisitionTime"] is None:
            row["qualityFlags"].append("sensor_timestamp_unknown")
        else:
            row["qualityFlags"].append("sensor_timestamp_recorded")
        if "unresolved" in row["sourceLink"] or "spans unknown" in row["sourceLink"]:
            row["qualityFlags"].append("raw_reading_link_unresolved")
        if row["error"] is not None:
            row["qualityFlags"].append("diagnostic_present")
        row["qualityFlags"] = list(dict.fromkeys(row["qualityFlags"]))
    return {
        "schema": SCHEMA,
        "source": {
            "mode": mode,
            "label": "SYNTHETIC DEMONSTRATION" if mode == "synthetic" else "RETAINED RUN · READ-ONLY",
            "scenario": scenario,
            "runId": run_id,
            "manifestId": manifest_id,
            "replay": True,
            "live": False,
        },
        "summary": {
            "status": status,
            "termination": termination,
            "events": len(events),
            "accepted": accepted,
            "rejected": rejected,
            "unresolved": sum(row["status"] == "unlinked" for row in events),
            "recordedTimestampBasis": ("synthetic fixture sequence, not recorded time"
                                       if mode == "synthetic"
                                       else "host receipt tick, not sensor acquisition time"),
            "animationTiming": "illustrative playback only",
        },
        "stages": [{"id": key, "label": label, "detail": detail} for key, label, detail in STAGES],
        "events": events,
        "analysis": analysis,
        "profile": profile,
        "health": {
            "transport": transport,
            "dataCompleteness": "NOT_ESTABLISHED" if events else "NO_DATA",
            "analysis": "AVAILABLE" if analysis else "UNAVAILABLE",
            "physicalQualification": "NOT_ESTABLISHED",
            "calibration": "REFERENCED" if profile.get("calibrationRef") else "UNKNOWN",
        },
        "notes": notes,
        "rendering": {"visibleWindow": 240, "retainedEventCount": len(events), "sourceDataAltered": False},
        "authority": {"readOnly": True, "acquisition": False, "reconnect": False,
                      "transmit": False, "analysisExecution": False},
    }


def _retained_events(root: Path, status: str) -> tuple[list[dict[str, Any]], dict[str, Any] | None, dict[str, Any]]:
    from . import station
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
    unlinked_observations: list[tuple[int, dict[str, Any]]] = []
    for observation_index, observation in enumerate(observations):
        tick = observation.get("receipt_tick")
        if type(tick) is int:
            observations_by_tick.setdefault(tick, []).append((observation_index, observation))
        else:
            unlinked_observations.append((observation_index, observation))
    for tick, linked in by_tick.items():
        sources = observations_by_tick.pop(tick, [])
        if len(sources) == 1:
            observation_index, observation = sources[0]
            raw = c.unpack(observation["raw"], c.MAX_RAW)
            for decoded_index, row in enumerate(linked):
                value = row.get("value")
                if type(value) is bool or not isinstance(value, (int, float)) or not math.isfinite(value):
                    value = None
                event = _event(
                    str(row.get("id") or f"retained-{observation_index:04}-{decoded_index:02}"),
                    len(events), raw, value=value, unit=row.get("unit"), tick=tick,
                    original_token=(row.get("original_token")
                                    if type(row.get("original_token")) is str else None),
                    original_token_source=("NCP decoded row"
                                           if type(row.get("original_token")) is str else None),
                )
                event["acquisitionTime"] = row.get("acquired_at")
                event["sourceLink"] = (
                    "NCP receipt_tick; exact reading byte span linked"
                    if len(linked) == 1 else
                    f"NCP receipt_tick; {len(linked)} readings share this byte chunk, exact spans unknown"
                )
                events.append(event)
        else:
            for row in linked:
                events.append(_event(
                    str(row.get("id") or f"unlinked-decoded-{len(events):04}"), len(events), b"",
                    value=row.get("value") if isinstance(row.get("value"), (int, float)) else None,
                    unit=row.get("unit"), status="unlinked", tick=tick,
                    error=("Decoded measurement cannot be uniquely linked to retained bytes: "
                           f"{len(sources)} chunks share this receipt tick"),
                    path=("decode", "validate", "retain", "analysis", "report"),
                    original_token=(row.get("original_token")
                                    if type(row.get("original_token")) is str else None),
                    original_token_source=("NCP decoded row"
                                           if type(row.get("original_token")) is str else None),
                ))
                events[-1]["sourceLink"] = "unresolved receipt-tick linkage"
                events[-1]["acquisitionTime"] = row.get("acquired_at")
    for rows in observations_by_tick.values():
        unlinked_observations.extend(rows)
    for observation_index, observation in unlinked_observations:
        raw = c.unpack(observation["raw"], c.MAX_RAW)
        tick = observation.get("receipt_tick")
        events.append(_event(
            f"retained-chunk-{observation_index:04}", len(events), raw, status="unlinked",
            tick=tick, error="Retained byte chunk has no uniquely linked decoded measurement",
            path=("instrument", "interface", "bytes"),
        ))
        events[-1]["sourceLink"] = "unresolved receipt-tick linkage"
    for row in decoded_rows:
        if type(row.get("receipt_tick")) is not int:
            events.append(_event(
                str(row.get("id") or f"unlinked-decoded-{len(events):04}"), len(events), b"",
                value=row.get("value") if isinstance(row.get("value"), (int, float)) else None,
                unit=row.get("unit"), status="unlinked", tick=None,
                error="Decoded measurement has no receipt tick for byte linkage",
                path=("decode", "validate", "retain", "analysis", "report"),
                original_token=(row.get("original_token")
                                if type(row.get("original_token")) is str else None),
                original_token_source=("NCP decoded row"
                                       if type(row.get("original_token")) is str else None),
            ))
            events[-1]["sourceLink"] = "unresolved: receipt tick absent"
            events[-1]["acquisitionTime"] = row.get("acquired_at")

    result = None
    if status == "COMPLETE":
        model = native["results"][study.OPS[2]]["data"]
        audit = native["results"][study.OPS[3]]["data"]
        bundle = exchange.load(root / "analysis/measurements.json")
        result = {
            "id": bundle["bundle_id"],
            "label": "Retained analysis result",
            "value": model.get("mean"),
            "unit": model.get("unit"),
            "sourceEventIds": [row["id"] for row in events if row["value"] is not None],
            "transformation": "NCP retained declared measurement model",
            "algorithmVersion": native.get("application_ref") or native.get("evidence_id") or "recorded in retained study",
            "uncertainty": model.get("standard_uncertainty"),
            "nominalComparison": model.get("nominal_comparison"),
            "audit": audit.get("status"),
        }
    manifest = profile["manifest"]
    channel = manifest["channels"][0]
    context = profile.get("context", {})
    return events, result, {
        "instrument": manifest.get("instrument_id") or manifest.get("device_id") or "recorded instrument",
        "procedureRef": profile.get("procedure", {}).get("sha256"),
        "calibrationRef": next((row.get("calibration_ref") for row in observations
                               if row.get("calibration_ref") is not None), None),
        "sampleRef": context.get("sample_id"),
        "configurationId": profile.get("profile_id"),
        "channelId": channel.get("id"),
        "quantity": channel.get("quantity"),
        "unit": channel.get("unit"),
        "declaredRecordFormat": profile.get("instrument_declaration", {}).get("format"),
        "interfaceSoftware": manifest.get("firmware", {}).get("version"),
        "interfaceSoftwareRef": manifest.get("firmware", {}).get("content_ref"),
        "runtimeIdentity": c.content_identity(profile.get("net_runtime")),
    }


def retained_model(directory: str | Path) -> dict[str, Any]:
    """Project a validated Station run without mutating or executing it."""
    from . import station
    root = Path(directory)
    result = station.inspect(root)
    before = station._inventory(root)
    events, analysis, profile = _retained_events(root, result["status"])
    if station._inventory(root) != before:
        raise RuntimeError("Retained run changed during visualizer projection")
    return _model(
        mode="retained", scenario=None, run_id=result["run_id"],
        manifest_id=result["manifest_id"], status=result["status"],
        termination=result["capture_termination"],
        transport=result["transport_health"]["status"],
        events=events, analysis=analysis, profile=profile,
        notes=["Validated Station manifest and retained NCP evidence",
               "Projection only: no acquisition, reconnection, or analysis execution"],
    )


def _json_for_script(value: dict[str, Any]) -> str:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def render(model: dict[str, Any]) -> bytes:
    """Render deterministic, self-contained HTML from a bounded view model."""
    if model.get("schema") != SCHEMA or type(model.get("events")) is not list:
        raise ValueError("Unsupported visualizer model")
    title = f"Behind the Wires — {model['source']['label']}"
    return _HTML.replace("__TITLE__", html.escape(title)).replace("__MODEL__", _json_for_script(model)).encode("utf-8")


def export(output: str | Path, *, directory: str | Path | None = None,
           scenario: str | None = None) -> dict[str, Any]:
    """Write one no-clobber visualizer outside any retained source run."""
    if (directory is None) == (scenario is None):
        raise ValueError("Choose exactly one retained run or synthetic demonstration")
    destination = Path(output)
    if directory is not None:
        root = Path(directory).resolve(strict=True)
        resolved_destination = destination.parent.resolve(strict=True) / destination.name
        if resolved_destination.is_relative_to(root):
            raise ValueError("Choose a visualizer output outside the retained run")
        model = retained_model(directory)
    else:
        model = synthetic_model(str(scenario))
    write_new(destination, render(model))
    os.chmod(destination, 0o600)
    return {
        "status": "VISUALIZER_READY",
        "output": str(destination),
        "mode": model["source"]["mode"],
        "scenario": model["source"]["scenario"],
        "events": len(model["events"]),
        "new_acquisition": False,
        "new_execution": False,
        "read_only": True,
        "run_authorized": False,
    }


_HTML = r"""<!doctype html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark light"><title>__TITLE__</title>
<style>
:root{--bg:#080d11;--panel:#10171d;--panel2:#151e25;--line:#283640;--text:#eef6f7;--muted:#8da2aa;--cyan:#42d9d2;--cyan2:#168c8d;--amber:#f3b75f;--red:#ff786e;--ok:#75d8ae;--shadow:0 24px 80px #0008}
@media(prefers-color-scheme:light){:root{--bg:#e8f0f1;--panel:#f9fcfc;--panel2:#edf4f5;--line:#c3d3d6;--text:#132126;--muted:#526970;--cyan:#007d7e;--cyan2:#1da6a4;--amber:#9b5a00;--red:#b22d28;--ok:#167352;--shadow:0 24px 80px #58707822}}
*{box-sizing:border-box}html,body{margin:0;min-height:100%;background:var(--bg);color:var(--text);font:14px/1.45 Inter,ui-sans-serif,system-ui,-apple-system,sans-serif}body{background-image:radial-gradient(circle at 75% -10%,#1b5a6040,transparent 35%)}button,input{font:inherit}button{color:inherit}
.shell{max-width:1680px;margin:auto;padding:26px}.top{display:flex;align-items:flex-start;justify-content:space-between;gap:24px;margin-bottom:22px}.eyebrow{color:var(--cyan);font:700 11px/1.2 monospace;letter-spacing:.16em;text-transform:uppercase}.title{font-size:clamp(26px,3vw,44px);letter-spacing:-.045em;margin:7px 0 4px}.sub{color:var(--muted);max-width:720px}.badge{border:1px solid var(--cyan2);background:#168c8d18;color:var(--cyan);border-radius:999px;padding:8px 12px;font:700 11px monospace;letter-spacing:.08em;white-space:nowrap}.badge.warn{border-color:var(--amber);color:var(--amber);background:#f3b75f12}
.facts{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:16px}.fact,.card{background:color-mix(in srgb,var(--panel) 94%,transparent);border:1px solid var(--line);border-radius:13px;box-shadow:var(--shadow)}.fact{padding:14px 16px;min-width:0}.fact b{display:block;font:650 18px monospace;margin-top:3px;overflow-wrap:anywhere}.label{color:var(--muted);font:700 10px monospace;letter-spacing:.12em;text-transform:uppercase}
.workspace{display:grid;grid-template-columns:minmax(0,1.65fr) minmax(330px,.75fr);gap:14px}.card{overflow:hidden}.card-head{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:15px 17px;border-bottom:1px solid var(--line)}.card-head h2{font-size:13px;letter-spacing:.02em;margin:0}.card-head small{color:var(--muted)}.trace-card{min-height:420px}.trace-wrap{position:relative;padding:14px 14px 0}.trace{width:100%;height:245px;display:block;background:linear-gradient(var(--panel2),var(--panel));border:1px solid var(--line);border-radius:9px;touch-action:none}.trace .grid{stroke:var(--line);stroke-width:1}.trace .line{fill:none;stroke:var(--cyan);stroke-width:2.5}.trace .gap{fill:none;stroke:var(--amber);stroke-width:2;stroke-dasharray:5 5}.trace .point{fill:var(--panel);stroke:var(--cyan);stroke-width:2;cursor:pointer}.trace .point.bad{stroke:var(--red)}.trace .point.selected{fill:var(--cyan);stroke:var(--text);stroke-width:3}.empty{height:245px;display:grid;place-items:center;color:var(--muted);border:1px dashed var(--line);border-radius:9px;text-align:center}.controls{display:grid;grid-template-columns:auto auto minmax(120px,1fr) auto auto;align-items:center;gap:9px;padding:13px 2px}.control{border:1px solid var(--line);background:var(--panel2);border-radius:7px;padding:7px 10px;cursor:pointer}.control:hover,.control:focus-visible{border-color:var(--cyan);outline:none}.scrub{accent-color:var(--cyan);width:100%}.window-note{padding:0 16px 14px;color:var(--muted);font-size:12px}
.pipeline{grid-column:1/-1}.stages{display:grid;grid-template-columns:repeat(8,minmax(110px,1fr));gap:18px;padding:20px;overflow:auto}.stage{position:relative;min-height:94px;padding:13px;border:1px solid var(--line);background:var(--panel2);border-radius:9px}.stage:not(:last-child):after{content:"";position:absolute;left:100%;top:45px;width:19px;border-top:1px solid var(--line)}.stage.active{border-color:var(--cyan);box-shadow:inset 0 0 0 1px var(--cyan2),0 0 22px #42d9d219}.stage.blocked{border-color:var(--red)}.stage-num{font:700 10px monospace;color:var(--cyan)}.stage b{display:block;font-size:12px;margin:9px 0 4px}.stage small{color:var(--muted)}.pulse{position:absolute;width:7px;height:7px;border-radius:50%;background:var(--cyan);right:-13px;top:42px;opacity:0}.playing .stage.active:not(:last-child) .pulse{animation:travel .8s ease infinite}@keyframes travel{0%{transform:translateX(-8px);opacity:0}50%{opacity:1}100%{transform:translateX(9px);opacity:0}}
.side{display:grid;gap:14px;align-content:start}.details{padding:16px}.reading{display:flex;align-items:baseline;gap:8px;margin:2px 0 18px}.reading strong{font:650 34px monospace;letter-spacing:-.05em}.reading span{color:var(--muted)}.kv{display:grid;grid-template-columns:130px minmax(0,1fr);gap:8px 12px;border-top:1px solid var(--line);padding:11px 0}.kv dt{color:var(--muted)}.kv dd{margin:0;font-family:ui-monospace,monospace;overflow-wrap:anywhere}.raw{padding:12px;background:#05090c;color:#a8f3ed;border:1px solid var(--line);border-radius:7px;font:12px/1.7 ui-monospace,monospace;white-space:pre-wrap;overflow:auto;max-height:130px}.status{font:700 10px monospace;letter-spacing:.08em}.status.ok{color:var(--ok)}.status.warn{color:var(--amber)}.status.bad{color:var(--red)}.health-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px;padding:14px}.health{padding:11px;border:1px solid var(--line);border-radius:8px;background:var(--panel2)}.health b{display:block;margin-top:6px;font:700 11px monospace}.callout{margin:0 14px 14px;padding:11px;border-left:3px solid var(--amber);background:#f3b75f0e;color:var(--muted)}
.footer{display:flex;justify-content:space-between;gap:20px;color:var(--muted);font-size:11px;padding:16px 2px}.sr{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
@media(max-width:980px){.workspace{grid-template-columns:1fr}.side{grid-template-columns:1fr 1fr}.facts{grid-template-columns:1fr 1fr}.stages{grid-template-columns:repeat(8,150px)}}@media(max-width:650px){.shell{padding:16px}.top{display:block}.badge{display:inline-block;margin-top:14px}.side{grid-template-columns:1fr}.facts{grid-template-columns:1fr}.fact{padding:11px}.controls{grid-template-columns:auto auto 1fr}.controls .zoom{display:none}.trace{height:220px}.footer{display:block}.footer span{display:block;margin:5px 0}}
@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important;animation:none!important;transition:none!important}}
</style></head>
<body><main class="shell" id="app">
<header class="top"><div><div class="eyebrow">GaugeLink × NCP · Evidence Journey</div><h1 class="title">Behind the Wires</h1><div class="sub">Follow retained bytes into validated measurements and declared analysis. This is logical data flow—not an electrical waveform or a live instrument feed.</div></div><div id="modeBadge" class="badge"></div></header>
<section class="facts" aria-label="Run summary">
<div class="fact"><span class="label">Run state</span><b id="runState"></b></div>
<div class="fact"><span class="label">Retained events</span><b id="eventCount"></b></div>
<div class="fact"><span class="label">Capture stop</span><b id="captureStop"></b></div>
<div class="fact"><span class="label">Physical qualification</span><b id="qualification"></b></div>
</section>
<div class="workspace">
<section class="card trace-card"><div class="card-head"><div><h2>Measurement trace</h2><small id="traceBasis"></small></div><small id="position"></small></div><div class="trace-wrap"><div id="traceHost"></div>
<div class="controls"><button class="control" id="prev" aria-label="Previous event">←</button><button class="control" id="play" aria-label="Play illustrative replay">Play</button><input class="scrub" id="scrub" type="range" min="0" value="0" aria-label="Select recorded event"><button class="control zoom" id="zoomOut">− Zoom</button><button class="control zoom" id="zoomIn">+ Zoom</button></div></div><div class="window-note" id="windowNote"></div></section>
<aside class="side">
<section class="card"><div class="card-head"><h2>Raw evidence</h2><span id="eventStatus"></span></div><div class="details"><div class="reading"><strong id="reading"></strong><span id="unit"></span></div><dl id="evidence"></dl><pre class="raw" id="raw"></pre></div></section>
<section class="card"><div class="card-head"><h2>Analysis & provenance</h2><small>declared links</small></div><div class="details" id="analysis"></div></section>
</aside>
<section class="card pipeline"><div class="card-head"><div><h2>Processing map</h2><small>Selected event path</small></div><small>logical stages · illustrative motion</small></div><div class="stages" id="stages"></div></section>
<section class="card pipeline"><div class="card-head"><h2>Run health</h2><small>software success ≠ physical qualification</small></div><div class="health-grid" id="health"></div><p class="callout">Calibration, electrical safety and EMC remain unknown unless separately established and recorded. Missing evidence is never treated as zero.</p></section>
</div><footer class="footer"><span id="sourceRef"></span><span>Read-only replay · no reconnect · no transmit · no new execution</span></footer><div class="sr" aria-live="polite" id="announce"></div>
</main>
<script id="view-model" type="application/json">__MODEL__</script>
<script>
(()=>{"use strict";const m=JSON.parse(document.getElementById("view-model").textContent),$=id=>document.getElementById(id);
let selected=0,playing=false,timer=null,windowSize=Math.min(m.rendering.visibleWindow,240);
const text=(id,v)=>$(id).textContent=v??"Unknown", statusClass=v=>/FAULT|REJECT|ERROR|INTERRUPT|UNAVAILABLE/.test(v)?"bad":/UNKNOWN|NOT_|INCOMPLETE|HELD/.test(v)?"warn":"ok";
text("modeBadge",m.source.label);$("modeBadge").classList.toggle("warn",m.source.mode==="synthetic");text("runState",m.summary.status);text("eventCount",String(m.summary.events));text("captureStop",m.summary.termination);text("qualification",m.health.physicalQualification);text("traceBasis",m.summary.recordedTimestampBasis);text("sourceRef",`${m.source.runId} · ${m.source.manifestId||"no retained manifest (synthetic)"}`);
$("scrub").max=Math.max(0,m.events.length-1);$("scrub").disabled=!m.events.length;["prev","play","zoomIn","zoomOut"].forEach(id=>$(id).disabled=!m.events.length);
function esc(v){return String(v??"Unknown").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}function kv(rows){return rows.map(([a,b])=>`<div class="kv"><dt>${esc(a)}</dt><dd>${esc(b)}</dd></div>`).join("")}
function visible(){if(m.events.length<=windowSize)return [0,m.events.length];const half=Math.floor(windowSize/2);let a=Math.max(0,selected-half),b=Math.min(m.events.length,a+windowSize);a=Math.max(0,b-windowSize);return[a,b]}
function trace(){const host=$("traceHost");if(!m.events.length){host.innerHTML='<div class="empty"><div><b>No retained readings</b><br>Empty is a valid, explicit run state.</div></div>';return}
 const [a,b]=visible(),rows=m.events.slice(a,b),values=rows.map(e=>e.value).filter(Number.isFinite);let lo=Math.min(...values),hi=Math.max(...values);if(!values.length){lo=0;hi=1}if(lo===hi){lo-=.5;hi+=.5}const W=900,H=245,p=34,x=i=>p+(i-a)*((W-p*2)/Math.max(1,b-a-1)),y=v=>H-p-(v-lo)*((H-p*2)/(hi-lo));
 let grid="";for(let i=0;i<5;i++){const yy=p+i*(H-p*2)/4;grid+=`<line class="grid" x1="${p}" x2="${W-p}" y1="${yy}" y2="${yy}"/>`}
 const points=rows.map((e,i)=>{const xx=x(a+i),yy=Number.isFinite(e.value)?y(e.value):H-p;return `<circle tabindex="0" role="button" aria-label="Select ${esc(e.id)}" data-i="${a+i}" class="point ${e.status==="rejected"||e.status==="interrupted"||e.status==="unlinked"?"bad":""} ${a+i===selected?"selected":""}" cx="${xx}" cy="${yy}" r="${a+i===selected?6:4}"/>`}).join("");
 const segments=[];let segment=[];rows.forEach((e,i)=>{if(Number.isFinite(e.value))segment.push(`${x(a+i)},${y(e.value)}`);else{if(segment.length)segments.push(segment);segment=[]}});if(segment.length)segments.push(segment);
 const lines=segments.map(points=>`<polyline class="${points.length>1?"line":"gap"}" points="${points.join(" ")}"/>`).join("");
 host.innerHTML=`<svg class="trace" viewBox="0 0 ${W} ${H}" aria-label="Force trace"><g>${grid}</g>${lines}${points}<text x="${p}" y="18" fill="var(--muted)" font-size="11">${esc(m.events.find(e=>e.unit)?.unit||"value unknown")}</text></svg>`;
 host.querySelectorAll(".point").forEach(el=>{el.onclick=()=>select(+el.dataset.i);el.onkeydown=e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();select(+el.dataset.i)}}});
 text("windowNote",m.events.length>windowSize?`Rendering events ${a+1}–${b} of ${m.events.length}; retained source is unchanged.`:`All ${m.events.length} retained event${m.events.length===1?"":"s"} shown.`)}
function detail(){const e=m.events[selected];if(!e){text("position","0 / 0");text("reading","—");text("unit","");text("eventStatus","NO DATA");$("evidence").innerHTML=kv([["Linkage","No evidence to link"],["Recorded time","Unknown"]]);text("raw","No bytes retained.");return}
 text("position",`${selected+1} / ${m.events.length}`);text("reading",Number.isFinite(e.value)?String(e.value):"—");text("unit",e.unit||"value unavailable");text("eventStatus",e.status.toUpperCase());$("eventStatus").className=`status ${statusClass(e.status.toUpperCase())}`;
 $("evidence").innerHTML=kv([["Event ID",e.id],["Original numeric token",e.originalToken??"Unknown"],["Display precision",e.displayPrecisionDigits===null?"Unknown":`${e.displayPrecisionDigits} decimal digits`],["Instrument resolution",e.instrumentResolution??"Unknown"],["Recorded time",e.recordedTime||"Unknown"],["Timestamp origin",e.timestampOrigin],["Sensor time",e.acquisitionTime||"Unknown"],["Byte count",e.byteCount],["Evidence link",e.sourceLink],["Quality flags",e.qualityFlags.join(", ")],["Analysis links",e.analysisResultIds.join(", ")||"None"],["Error",e.error||"None recorded"]]);text("raw",`HEX  ${e.rawHex||"(empty)"}\nTEXT ${e.rawText||"(empty)"}`)}
function provenance(){const r=m.analysis,e=m.events[selected],linked=r&&e&&r.sourceEventIds.includes(e.id);if(!r){$("analysis").innerHTML=`<div class="status warn">ANALYSIS UNAVAILABLE</div>${kv([["Reason","No completed retained result"],["Configuration ID",m.profile.configurationId??"Unknown"],["NCP runtime identity",m.profile.runtimeIdentity??"Unknown"],["Record format",m.profile.declaredRecordFormat??"Unknown"],["Interface software",m.profile.interfaceSoftware??"Unknown"],["Sample / specimen",m.profile.sampleRef??"Unknown"],["Procedure ref",m.profile.procedureRef??"Unknown"],["Uncertainty","Unknown"],["Calibration",m.health.calibration]])}`;return}
 $("analysis").innerHTML=`<div class="reading"><strong>${Number.isFinite(r.value)?String(r.value):"—"}</strong><span>${esc(r.unit)}</span></div><div class="status ${linked?"ok":"warn"}">${linked?"SELECTED EVENT CONTRIBUTES":"SELECTED EVENT NOT LINKED"}</div>${kv([["Result ID",r.id],["Transformation",r.transformation],["Algorithm",r.algorithmVersion],["Source readings",r.sourceEventIds.length],["Uncertainty",r.uncertainty??"Unknown"],["Nominal",r.nominalComparison??"Unknown"],["Arithmetic audit",r.audit??"Unknown"],["Configuration ID",m.profile.configurationId??"Unknown"],["NCP runtime identity",m.profile.runtimeIdentity??"Unknown"],["Record format",m.profile.declaredRecordFormat??"Unknown"],["Interface software",m.profile.interfaceSoftware??"Unknown"],["Channel / quantity",`${m.profile.channelId??"Unknown"} / ${m.profile.quantity??"Unknown"}`],["Sample / specimen",m.profile.sampleRef??"Unknown"],["Procedure ref",m.profile.procedureRef??"Unknown"],["Calibration ref",m.profile.calibrationRef??"Unknown"]])}`;}
function pipeline(){const e=m.events[selected],path=e?e.path:[];$("stages").innerHTML=m.stages.map((s,i)=>`<div class="stage ${path.includes(s.id)?"active":""} ${e&&e.status==="rejected"&&s.id==="validate"?"blocked":""}"><span class="stage-num">0${i+1}</span><b>${esc(s.label)}</b><small>${esc(s.detail)}</small><i class="pulse"></i></div>`).join("");$("app").classList.toggle("playing",playing)}
function health(){const labels={transport:"Transport health",dataCompleteness:"Data completeness",analysis:"Analysis availability",physicalQualification:"Physical qualification",calibration:"Calibration evidence"};$("health").innerHTML=Object.entries(m.health).map(([k,v])=>`<div class="health"><span class="label">${esc(labels[k]||k)}</span><b class="${statusClass(v)}">${esc(v)}</b></div>`).join("")}
function draw(){trace();detail();provenance();pipeline();$("scrub").value=selected}
function select(i,announce=true){selected=Math.max(0,Math.min(m.events.length-1,i));draw();if(announce&&m.events[selected])text("announce",`Selected ${m.events[selected].id}`)}
function stop(){playing=false;clearInterval(timer);timer=null;text("play","Play");pipeline()}function play(){if(playing){stop();return}playing=true;text("play","Pause");pipeline();timer=setInterval(()=>{if(selected>=m.events.length-1){stop();return}select(selected+1,false)},650)}
$("prev").onclick=()=>select(selected-1);$("play").onclick=play;$("scrub").oninput=e=>select(+e.target.value);$("zoomIn").onclick=()=>{windowSize=Math.max(12,Math.floor(windowSize/1.6));trace()};$("zoomOut").onclick=()=>{windowSize=Math.min(m.rendering.visibleWindow,Math.ceil(windowSize*1.6));trace()};
document.addEventListener("keydown",e=>{if(e.target.closest("button,input,a,select,textarea"))return;if(e.key==="ArrowRight")select(selected+1);else if(e.key==="ArrowLeft")select(selected-1);else if(e.key==="Home")select(0);else if(e.key==="End")select(m.events.length-1);else if(e.key===" "){e.preventDefault();play()}});
health();draw()})();
</script></body></html>
"""
