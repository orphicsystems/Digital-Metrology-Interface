"""Console projection stays truthful: no fake percentages, no clamped gauges."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess

from gaugelink import visualizer
from gaugelink.visualizer.workspace import switch_source


def test_reset_zoom_restores_the_full_event_range():
    state = visualizer.initial_playback(100, visible_limit=240)
    zoomed = visualizer.zoom(state, "in")
    assert zoomed["windowSize"] < 240
    restored = visualizer.reset_zoom(zoomed)
    assert restored["windowSize"] == 100
    assert restored["index"] == zoomed["index"]
    long_trace = visualizer.reset_zoom(visualizer.initial_playback(500, visible_limit=240))
    assert long_trace["windowSize"] == 500
    assert long_trace["displayLimit"] == 240


def test_unknown_status_bars_do_not_imply_percentages():
    model = visualizer.synthetic_model("normal")
    meters = {row["id"]: row for row in visualizer.status_meters(model)}
    assert all(row["fill"] is None for row in meters.values())
    assert all(row["numerator"] is None and row["denominator"] is None
               for row in meters.values())
    assert meters["completeness"]["fill"] is None
    assert meters["completeness"]["numerator"] is None
    assert meters["completeness"]["code"] == "UNK"
    assert meters["physical"]["fill"] is None
    assert meters["physical"]["value"] == "NOT_ESTABLISHED"
    assert "not a completeness percentage" in meters["completeness"]["explanation"]
    pills = {row["id"]: row for row in visualizer.status_pills(model, model["events"][0])}
    assert pills["analysis"]["code"] == "NP"
    assert "not executed" in pills["analysis"]["explanation"].lower()
    assert pills["calibration"]["code"] == "UNK"
    assert pills["agent"]["code"] == "NA"
    malformed = visualizer.synthetic_model("malformed")
    assert visualizer.status_pills(malformed)[0]["code"] == "NP"


def test_gauge_requires_a_declared_range_and_never_clamps():
    normal = visualizer.synthetic_model("normal")
    ready_token = visualizer.gauge_state(normal, normal["events"][1])
    assert ready_token["display"] == "2.020"
    assert ready_token["parsedValue"] == 2.02
    assert ready_token["state"] == "no-declared-range"
    assert ready_token["needle"] is None
    assert ready_token["clamped"] is False
    assert ready_token["fabricatedRange"] is False
    empty = visualizer.gauge_state(normal, None)
    assert empty["state"] == "empty" and empty["needle"] is None
    oor = visualizer.synthetic_model("out-of-range")
    inside = visualizer.gauge_state(oor, oor["events"][0])
    assert inside["state"] == "ready"
    assert inside["needle"] == 0.0
    assert inside["range"] == [1.0, 4.0]
    outside = visualizer.gauge_state(oor, oor["events"][2])
    assert outside["state"] == "out-of-range"
    assert outside["needle"] is None
    assert outside["clamped"] is False
    assert outside["display"] == "8.000"
    rejected = visualizer.synthetic_model("malformed")["events"][1]
    invalid = visualizer.gauge_state(visualizer.synthetic_model("malformed"), rejected)
    assert invalid["state"] == "invalid"
    assert invalid["needle"] is None
    stale = visualizer.synthetic_model("stale")
    stale_gauge = visualizer.gauge_state(stale, stale["events"][1])
    assert stale_gauge["state"] == "range-not-applicable"
    assert stale_gauge["range"] == [1.0, 4.0]
    assert stale_gauge["rangeApplicable"] is False
    assert stale_gauge["needle"] is None
    assert visualizer.status_pills(stale, stale["events"][1])[1]["code"] == "REF"


def test_stage_inspector_separates_failed_skipped_and_unavailable():
    malformed = visualizer.synthetic_model("malformed")
    rejected = malformed["events"][1]
    decode = visualizer.stage_inspection(malformed, rejected, "decode")
    retain = visualizer.stage_inspection(malformed, rejected, "retain")
    analysis = visualizer.stage_inspection(malformed, rejected, "analysis")
    assert decode["status"] == "fixture-declared-failure"
    assert retain["status"] == "skipped"
    assert analysis["status"] == "not-performed"
    assert analysis["failureReason"]
    interrupted = visualizer.synthetic_model("interrupted")
    fault = interrupted["events"][3]
    bytes_stage = visualizer.stage_inspection(interrupted, fault, "bytes")
    assert bytes_stage["status"] == "fixture-declared-failure"
    assert bytes_stage["onSelectedPath"] is True
    normal = visualizer.synthetic_model("normal")
    path = visualizer.all_stage_inspections(normal, normal["events"][1])
    assert [row["status"] for row in path] == [
        "fixture-declared"] * 6 + ["not-performed", "fixture-declared"]
    assert path[3]["outputs"][0]["value"] == "2.020"


def test_fault_demo_switches_source_without_mutating_records():
    workspace = visualizer.synthetic_workspace()
    before = json.dumps(workspace["models"]["synthetic-normal-v1"]["events"])
    demo = visualizer.fault_demo_source(workspace, "synthetic-normal-v1")
    assert demo["available"] is True
    assert demo["sourceId"] == "synthetic-malformed-v1"
    session = visualizer.initial_session(workspace)
    session["stageId"] = "decode"
    session["graphNodeId"] = "raw:demo-reading-001"
    session = switch_source(session, workspace, demo["sourceId"])
    assert session["sourceId"] == "synthetic-malformed-v1"
    assert session["stageId"] is None
    assert session["graphNodeId"] is None
    assert json.dumps(workspace["models"]["synthetic-normal-v1"]["events"]) == before
    assert json.dumps(workspace["models"]["synthetic-malformed-v1"]["events"]) != before


def test_console_page_keeps_truthful_controls_and_stays_offline():
    raw = visualizer.render(visualizer.synthetic_model("normal"))
    assert b"data-fill=\"none\"" in raw
    assert b"Load fault demo" in raw
    assert b"Full range" in raw
    assert b"Copy token" in raw
    assert b"Authoritative selection" in raw
    assert b"does not compute accuracy" in raw
    assert b"Highlight review if correction changes" in raw
    assert b"Acquisition hold" in raw
    assert b"data:font/woff2;base64," in raw
    assert b"__FONT_" not in raw
    assert b"https://" not in raw and b"http://" not in raw
    assert b"radial-gradient" not in raw and b".toFixed(" not in raw
    assert b"#42d9d2" not in raw
    assert raw.count(b"</script>") == 4


def test_python_and_js_console_contracts():
    completed = subprocess.run(["node", "tests/console_contract.js"], capture_output=True, timeout=20)
    assert completed.returncode == 0, completed.stderr.decode() + completed.stdout.decode()
    assert Path("tests/console_contract.js").is_file()
