"""Work-order acceptance: one selection drives replay, evidence, and export."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess

import pytest

from gaugelink import visualizer
from gaugelink.visualizer.workspace import failed_entry, switch_journey, switch_source


def _view(workspace, session):
    return visualizer.project_workspace(workspace, session)


def test_acceptance_journey_select_replay_inspect_diagnose_export():
    workspace = visualizer.synthetic_workspace()
    session = visualizer.initial_session(workspace)
    assert session["sourceId"] == "synthetic-normal-v1"
    view = _view(workspace, session)
    assert view["kind"] == "SIMULATION"
    assert view["primary"]["token"] == "2.000"
    assert view["unavailable"] is False

    session["playbackBySource"]["synthetic-normal-v1"] = visualizer.select(
        session["playbackBySource"]["synthetic-normal-v1"], 1)
    view = _view(workspace, session)
    model = workspace["models"][session["sourceId"]]
    event = model["events"][view["selectedIndex"]]
    play = session["playbackBySource"][session["sourceId"]]
    selection = visualizer.authoritative_selection(model, play, view)
    assert selection == {
        "sourceId": "synthetic-normal-v1", "sourceMode": "synthetic",
        "sessionId": "synthetic-normal-v1",
        "eventId": "demo-reading-002", "channel": "CH0",
        "playbackIndex": 1, "playing": False,
        "visibleStart": 0, "visibleEnd": 4, "visibleRange": "1–4", "eventCount": 4,
    }
    gauge = visualizer.gauge_state(model, event)
    assert gauge["display"] == "2.020" and gauge["parsedValue"] == 2.02
    assert event["displayPrecisionDigits"] == 3
    assert event["instrumentResolution"] is None
    assert event["acquisitionTime"] is None
    assert "sensor_timestamp_unknown" in event["qualityFlags"]
    stages = visualizer.all_stage_inspections(model, event)
    assert [row["status"] for row in stages] == [
        "fixture-declared"] * 6 + ["not-performed", "fixture-declared"]
    decode = next(row for row in stages if row["id"] == "decode")
    assert decode["outputs"][0]["value"] == "2.020"
    graph = visualizer.graph_node_inspection(model, "analysis:demo-result-mean")
    assert graph["found"] is True
    assert "raw:demo-reading-002" in graph["ancestors"]
    assert "audit" in graph["descendants"]

    session = switch_journey(session, "diagnose")
    view = _view(workspace, session)
    assert view["selectedEventId"] == "demo-reading-002"

    session = switch_source(session, workspace, "synthetic-malformed-v1")
    view = _view(workspace, session)
    assert view["sourceId"] == "synthetic-malformed-v1"
    assert view["stageId"] is None and view["graphNodeId"] is None
    rejected = workspace["models"]["synthetic-malformed-v1"]["events"][1]
    assert rejected["status"] == "rejected"
    assert visualizer.stage_inspection(
        workspace["models"]["synthetic-malformed-v1"], rejected, "decode")["status"] == "fixture-declared-failure"

    session = switch_source(session, workspace, "synthetic-normal-v1")
    session["playbackBySource"]["synthetic-normal-v1"] = visualizer.select(
        session["playbackBySource"]["synthetic-normal-v1"], 1)
    session = switch_journey(session, "export")
    view = _view(workspace, session)
    exported = view["export"]
    assert exported["newEvidenceLedger"] is False
    assert exported["authority"]["acquisition"] is False
    assert exported["event"]["id"] == "demo-reading-002"
    assert exported["event"]["originalToken"] == "2.020"
    assert exported["event"]["rawHex"] == "32 2e 30 32 30 20 4e 0d 0a"
    assert exported["event"]["validationStatus"] == "accepted"
    assert exported["analysisRecord"]["executionClaim"] == "NOT_CLAIMED"


def test_acceptance_edge_states_stay_explicit_and_unfilled():
    empty = visualizer.synthetic_model("empty")
    assert empty["events"] == []
    assert visualizer.gauge_state(empty, None)["state"] == "empty"
    assert all(row["fill"] is None for row in visualizer.status_meters(empty))
    assert empty["agentUse"]["confidenceAuthorizesAction"] is False
    empty_agent = {row["id"]: row["state"] for row in empty["agentUse"]["stages"]}
    assert empty_agent["authorization"] == "NOT_AUTHORIZED"
    assert empty_agent["execution"] == "NOT_RECORDED"
    assert visualizer.status_pills(empty)[-1]["code"] == "NA"

    malformed = visualizer.synthetic_model("malformed")
    rejected = malformed["events"][1]
    assert rejected["originalToken"] is None
    assert rejected["acquisitionTime"] is None
    assert visualizer.gauge_state(malformed, rejected)["state"] == "invalid"
    assert visualizer.status_pills(malformed)[0]["code"] == "NP"

    stale = visualizer.synthetic_model("stale")
    assert stale["profile"]["calibrationApplicability"]["status"] == "REFUSED"
    assert stale["health"]["calibration"] == "REFERENCED"
    assert visualizer.status_pills(stale, stale["events"][1])[1]["code"] == "REF"
    assert visualizer.default_graph_focus(stale) == "calibration-review"
    stale_gauge = visualizer.gauge_state(stale, stale["events"][1])
    assert stale_gauge["display"] == "2.020"
    assert stale_gauge["range"] == [1.0, 4.0]
    assert stale_gauge["applicability"] == "REFUSED"
    assert stale_gauge["needle"] is None
    assert stale_gauge["state"] == "range-not-applicable"
    assert stale_gauge["clamped"] is False

    interrupted = visualizer.synthetic_model("interrupted")
    gap = interrupted["events"][3]
    assert gap["status"] == "interrupted" and gap["value"] is None
    assert visualizer.stage_inspection(interrupted, gap, "bytes")["status"] == "fixture-declared-failure"

    denied = visualizer.synthetic_workspace()
    agent = denied["models"]["synthetic-normal-v1"]["agentUse"]
    states = {row["id"]: row["state"] for row in agent["stages"]}
    assert states["proposal"] == "NOT_RECORDED"
    assert states["checks"] == "NOT_RECORDED"
    assert states["authorization"] == "NOT_AUTHORIZED"
    assert states["execution"] == "NOT_RECORDED"
    assert states["result"] == "RESULT_RECORD_AVAILABLE"
    assert agent["records"]["executionReceiptId"] is None
    assert visualizer.STATUS_CODES["NA"].startswith("Not applicable")


def test_rapid_source_switch_clears_selection_and_inspectors():
    workspace = visualizer.synthetic_workspace()
    session = visualizer.initial_session(workspace)
    session["playbackBySource"]["synthetic-normal-v1"] = visualizer.select(
        session["playbackBySource"]["synthetic-normal-v1"], 2)
    session["stageId"] = "decode"
    session["graphNodeId"] = "raw:demo-reading-003"
    before = json.dumps(workspace["models"]["synthetic-normal-v1"]["events"])
    for source_id in ("synthetic-empty-v1", "synthetic-stale-v1", "synthetic-out-of-range-v1"):
        session = switch_source(session, workspace, source_id)
        view = _view(workspace, session)
        assert view["sourceId"] == source_id
        assert view["stageId"] is None
        assert view["graphNodeId"] is None
    session = switch_source(session, workspace, "synthetic-normal-v1")
    restored = _view(workspace, session)
    assert restored["selectedEventId"] == "demo-reading-001"
    assert json.dumps(workspace["models"]["synthetic-normal-v1"]["events"]) == before


def test_end_of_replay_stops_without_inventing_samples():
    model = visualizer.synthetic_model("normal")
    play = visualizer.select(visualizer.initial_playback(len(model["events"])), 3)
    play = {**play, "playing": True}
    stopped = visualizer.advance(play)
    assert stopped["index"] == 3
    assert stopped["playing"] is False
    assert visualizer.project_selection(model, stopped)["selectedEventId"] == "demo-reading-004"
    empty = visualizer.advance(visualizer.initial_playback(0))
    assert empty["playing"] is False and empty["index"] == 0


def test_failed_source_is_not_replaced_and_capture_stays_held():
    workspace = visualizer.build_workspace(
        [visualizer.synthetic_model("normal")],
        failed=[failed_entry("investigation-001", "Retained manifest could not be read")],
    )
    session = switch_source(visualizer.initial_session(workspace), workspace, "investigation-001")
    view = _view(workspace, session)
    assert view["unavailable"] is True
    assert view["substituted"] is False
    raw = visualizer.render_workspace(workspace)
    assert b"Capture" in raw and b"disabled" in raw
    assert b"Replay cannot initiate capture" in raw
    assert b"data-fill=\"none\"" in raw


def _chrome_bin() -> str | None:
    for name in ("google-chrome-stable", "google-chrome", "chromium-browser", "chromium"):
        found = shutil.which(name)
        if found:
            return found
    return None


def _puppeteer_loader() -> Path | None:
    here = Path(__file__).resolve().parents[1]
    candidates = [
        Path("/tmp/gaugelink-verify/node_modules/puppeteer-core"),
        here / "node_modules" / "puppeteer-core",
    ]
    for path in candidates:
        if path.is_dir():
            return path.parent
    return None


@pytest.mark.skipif(_chrome_bin() is None or _puppeteer_loader() is None,
                    reason="Chrome and puppeteer-core are required for browser acceptance")
def test_browser_acceptance_journey(tmp_path):
    output = tmp_path / "workspace.html"
    visualizer.export(output, workspace=True)
    env = dict(**__import__("os").environ)
    env["GAUGELINK_ACCEPTANCE_HTML"] = str(output)
    env["GAUGELINK_CHROME"] = _chrome_bin()
    env["NODE_PATH"] = str(_puppeteer_loader())
    completed = subprocess.run(
        ["node", str(Path(__file__).with_name("console_acceptance.mjs"))],
        capture_output=True, timeout=60, env=env,
    )
    assert completed.returncode == 0, completed.stderr.decode() + completed.stdout.decode()
