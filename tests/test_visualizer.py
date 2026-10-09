"""Offline tests for the read-only GaugeLink projection."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

from gaugelink import visualizer


def embedded(raw: bytes) -> dict:
    start = raw.index(b'<script id="view-model" type="application/json">')
    start = raw.index(b">", start) + 1
    end = raw.index(b"</script>", start)
    return json.loads(raw[start:end])


@pytest.mark.parametrize("scenario", visualizer.SCENARIOS)
def test_synthetic_scenarios_are_deterministic_and_explicit(scenario):
    first = visualizer.render(visualizer.synthetic_model(scenario))
    second = visualizer.render(visualizer.synthetic_model(scenario))
    assert first == second
    model = embedded(first)
    assert model["source"]["label"] == "SYNTHETIC DEMONSTRATION"
    assert model["source"]["live"] is False and model["source"]["replay"] is True
    assert model["authority"] == {
        "readOnly": True, "acquisition": False, "reconnect": False,
        "transmit": False, "analysisExecution": False,
    }
    assert model["health"]["physicalQualification"] == "NOT_ESTABLISHED"
    assert model["summary"]["recordedTimestampBasis"] != model["summary"]["animationTiming"]


def test_normal_events_and_result_share_stable_evidence_ids():
    model = visualizer.synthetic_model("normal")
    assert model["analysis"]["sourceEventIds"] == [row["id"] for row in model["events"]]
    assert all(row["analysisResultIds"] == [model["analysis"]["id"]] for row in model["events"])
    assert all(set(row["path"]) == {stage["id"] for stage in model["stages"]}
               for row in model["events"])
    assert model["analysis"]["uncertainty"] is None
    assert model["analysis"]["audit"] == "NOT_PERFORMED"
    assert model["analysis"]["transformation"].startswith("Synthetic fixture declaration")
    assert model["health"]["calibration"] == "UNKNOWN"
    assert all(type(row["recordedTick"]) is str for row in model["events"])
    assert [row["originalToken"] for row in model["events"]] == ["2.000", "2.020", "2.040", "2.060"]
    assert all(row["displayPrecisionDigits"] == 3 for row in model["events"])
    assert all(row["instrumentResolution"] is None for row in model["events"])
    assert all(row["timestampOrigin"] == "synthetic_fixture_sequence_not_recorded_time"
               for row in model["events"])
    assert all(row["recordedTime"].startswith("synthetic fixture sequence ")
               for row in model["events"])
    assert model["profile"]["configurationId"] == "synthetic-profile-v1"
    assert model["profile"]["calibrationApplicability"]["status"] == "NOT_ESTABLISHED"
    assert model["profile"]["declaredRecordFormat"] == "numeric_and_N_CRLF"
    assert b".toFixed(" not in visualizer.render(model)


def test_playback_contract_matches_the_neutral_shell(tmp_path):
    contract = json.loads((Path(__file__).parent / "playback-contract.json").read_text())
    state = visualizer.initial_playback(contract["eventCount"], visible_limit=contract["visibleLimit"])
    for step in contract["steps"]:
        if step["operation"] == "select":
            state = visualizer.select(state, step["argument"])
        elif step["operation"] == "zoom-in":
            state = visualizer.zoom(state, "in")
        elif step["operation"] == "zoom-out":
            state = visualizer.zoom(state, "out")
        elif step["operation"] == "advance":
            state = visualizer.advance(state)
        start, end = visualizer.visible_bounds(state)
        assert (state["index"], state["playing"], state["windowSize"], start, end) == (
            step["index"], step["playing"], step["windowSize"], step["start"], step["end"])
    completed = subprocess.run(["node", "tests/replay_contract.js"], capture_output=True, timeout=20)
    assert completed.returncode == 0, completed.stderr.decode()


def test_selection_synchronizes_views_without_mutating_evidence():
    model = visualizer.synthetic_model("interrupted")
    before = json.dumps(model["events"])
    playback = visualizer.select(visualizer.initial_playback(len(model["events"])), 3)
    projected = visualizer.project_selection(model, playback)
    assert projected["selectedEventId"] == "demo-interruption-004"
    assert projected["diagnosticEventId"] == "demo-interruption-004"
    assert projected["analysisLink"] is False
    assert projected["agentExecution"] == "NOT_RECORDED"
    assert projected["sourceMutated"] is False
    assert json.dumps(model["events"]) == before
    assert [row["kind"] for row in model["diagnostics"]] == ["interrupted", "recovered"]
    assert model["agentUse"]["confidenceAuthorizesAction"] is False
    agent_stages = {row["id"]: row["state"] for row in model["agentUse"]["stages"]}
    assert agent_stages["authorization"] == "NOT_AUTHORIZED"
    assert agent_stages["execution"] == "NOT_RECORDED"
    assert model["agentUse"]["records"]["executionReceiptId"] is None


def test_checked_in_samples_match_the_deterministic_models():
    samples = json.loads((Path(__file__).parents[1] / "src/gaugelink/fixtures/visualizer-samples.json").read_text())
    assert set(samples) == set(visualizer.SCENARIOS)
    assert all(samples[name] == visualizer.synthetic_model(name) for name in visualizer.SCENARIOS)


def test_figma_shell_uses_replaceable_tokens_and_components():
    raw = visualizer.render(visualizer.synthetic_model("normal"))
    assert b"--color-canvas" in raw and b"data-component=\"measurement-trace\"" in raw
    assert b"e.target instanceof Element" in raw
    assert b"data-component=\"diagnostic-timeline\"" in raw and b"data-component=\"agent-use\"" in raw
    assert b"#42d9d2" not in raw and b"radial-gradient" not in raw and b".toFixed(" not in raw
    assert b"--color-canvas:#e6ece3" in raw and b"data-shell=\"figma-instrument\"" in raw
    inventory = visualizer.component_inventory()
    assert inventory["shell"] == "figma-instrument" and "color-accent" in inventory["tokens"]
    assert inventory["figma"]["status"] == "ESTABLISHED"
    assert inventory["figma"]["authorizedFile"] == "vpN4lHkZGumNajkwex7H8V"
    assert inventory["figma"]["authorizedNode"] == "2:68"
    assert inventory["figma"]["workspaceNode"] == "8:15"
    assert inventory["figma"]["fonts"]["bundled"] is False
    assert inventory["figma"]["fonts"]["remote"] is False
    assert {item["id"] for item in inventory["components"]} >= {
        "source-selector", "primary-measurement", "measurement-trace", "event-timeline",
        "processing-map", "dependency-graph", "evidence-inspector", "correction-profile", "provenance",
        "diagnostic-timeline", "compare-panel", "evidence-export", "acquisition-hold",
        "agent-use"}
    assert b"data-component=\"source-selector\"" in raw
    assert b"data-component=\"acquisition-hold\"" in raw
    assert b"Capture" in raw and b"disabled" in raw


def test_large_retained_receipt_tick_remains_an_exact_string():
    event = visualizer._event("retained", 0, b"1 N\r\n", value=1.0, unit="N",
                              tick=2**53 + 1)
    assert event["recordedTick"] == "9007199254740993"
    assert event["timestampOrigin"] == "host_monotonic_chunk_receipt_not_sensor_sample"


def test_failure_and_empty_states_do_not_invent_analysis():
    malformed = visualizer.synthetic_model("malformed")
    assert [row["status"] for row in malformed["events"]] == ["accepted", "rejected"]
    assert malformed["events"][1]["rawText"] == "NOT_A_READING\r\n"
    assert malformed["events"][1]["originalToken"] is None
    assert "original_numeric_token_unknown" in malformed["events"][1]["qualityFlags"]
    assert "diagnostic_present" in malformed["events"][1]["qualityFlags"]
    assert malformed["analysis"] is None
    interrupted = visualizer.synthetic_model("interrupted")
    assert [row["status"] for row in interrupted["events"]][-2:] == ["interrupted", "recovered"]
    assert interrupted["health"]["transport"] == "FAULT"
    empty = visualizer.synthetic_model("empty")
    assert empty["events"] == [] and empty["analysis"] is None
    assert empty["summary"]["status"] == "NO_DATA"


def test_export_is_no_clobber_and_contains_no_remote_dependencies(tmp_path):
    output = tmp_path / "gaugelink.html"
    result = visualizer.export(output, scenario="normal")
    raw = output.read_bytes()
    assert result["new_acquisition"] is False and result["new_execution"] is False
    assert result["read_only"] is True and result["run_authorized"] is False
    assert b"https://" not in raw and b"http://" not in raw
    original = hashlib.sha256(raw).digest()
    with pytest.raises(FileExistsError):
        visualizer.export(output, scenario="empty")
    assert hashlib.sha256(output.read_bytes()).digest() == original


def test_script_embedding_cannot_be_terminated_by_untrusted_text():
    model = visualizer.synthetic_model("normal")
    model["events"][0]["rawText"] = "</script><script>alert(1)</script>"
    model["events"][0]["id"] = '"><img src=x onerror=alert(2)>'
    model["analysis"]["sourceEventIds"][0] = model["events"][0]["id"]
    model["graph"] = visualizer.build_provenance_graph(
        model["events"], model["analysis"], model["profile"], mode="synthetic", scenario="normal")
    raw = visualizer.render(model)
    assert raw.count(b"</script>") == 4  # workspace, view-model, replay core, and shell
    assert b"</script><script>alert" not in raw
    model["events"][0]["rawText"] = "__REPLAY__"
    assert b'"rawText":"__REPLAY__"' in visualizer.render(model)
    assert b"Deterministic software demonstration" in visualizer.render(visualizer.synthetic_model("normal"))
    assert embedded(raw)["events"][0]["rawText"].startswith("</script>")
    assert b"function esc(v)" in raw and b"&amp;" in raw and b"&#39;" in raw


def test_symlinked_output_parent_cannot_write_inside_retained_run(tmp_path):
    retained = tmp_path / "retained"
    retained.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(retained, target_is_directory=True)
    with pytest.raises(ValueError, match="outside"):
        visualizer.export(alias / "projection.html", directory=retained)
    assert not (retained / "projection.html").exists()


def test_long_projection_uses_bounded_rendering_without_dropping_model_events():
    model = visualizer.synthetic_model("normal")
    template = deepcopy(model["events"][0])
    model["events"] = []
    for index in range(2000):
        row = deepcopy(template)
        row.update(id=f"long-{index:04}", index=index, value=float(index % 17))
        model["events"].append(row)
    model["analysis"]["sourceEventIds"] = [row["id"] for row in model["events"]]
    model["graph"] = visualizer.build_provenance_graph(
        model["events"], model["analysis"], model["profile"], mode="synthetic", scenario="normal")
    model["summary"]["events"] = len(model["events"])
    model["rendering"]["retainedEventCount"] = len(model["events"])
    projected = embedded(visualizer.render(model))
    assert len(projected["events"]) == 2000
    assert projected["rendering"]["visibleWindow"] == 240
    assert projected["rendering"]["sourceDataAltered"] is False


def test_cli_exports_all_synthetic_states(tmp_path):
    for scenario in visualizer.SCENARIOS:
        output = tmp_path / f"{scenario}.html"
        completed = subprocess.run(
            [sys.executable, "-m", "gaugelink", "station", "visualize",
             "--demo-scenario", scenario, "--output", str(output)],
            capture_output=True, timeout=30,
        )
        assert completed.returncode == 0, completed.stderr.decode()
        result = json.loads(completed.stdout)
        assert result["status"] == "VISUALIZER_READY"
        assert embedded(output.read_bytes())["source"]["scenario"] == scenario


def test_exactly_one_source_is_required(tmp_path):
    with pytest.raises(ValueError, match="exactly one"):
        visualizer.export(tmp_path / "none.html")
    with pytest.raises(ValueError, match="exactly one"):
        visualizer.export(tmp_path / "both.html", directory=tmp_path, scenario="normal")
