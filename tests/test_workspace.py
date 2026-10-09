"""Instrument workspace journeys stay outside the visual shell."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

import pytest

from gaugelink import visualizer
from gaugelink.visualizer.workspace import failed_entry, validate_workspace


def test_stale_source_opens_on_calibration_review():
    workspace = visualizer.build_workspace(
        [visualizer.synthetic_model("stale")], selected_id="synthetic-stale-v1")
    session = visualizer.initial_session(workspace)
    assert session["graphFocus"] == "calibration-review"
    view = visualizer.project_workspace(workspace, session)
    assert view["reviewImpact"]["reviewRequired"] is True


def test_workspace_rejects_forged_figma_binding():
    workspace = visualizer.synthetic_workspace()
    workspace["figma"] = {**workspace["figma"], "authorizedFile": "not-the-console"}
    with pytest.raises(ValueError, match="authorized instrument console"):
        validate_workspace(workspace)


def test_workspace_catalog_covers_required_states():
    workspace = visualizer.synthetic_workspace()
    assert workspace["schema"] == visualizer.WORKSPACE_SCHEMA
    assert workspace["liveSupported"] is False
    assert workspace["acquisitionAvailable"] is False
    assert workspace["figma"]["status"] == "ESTABLISHED"
    assert workspace["figma"]["authorizedFile"] == "vpN4lHkZGumNajkwex7H8V"
    assert workspace["figma"]["authorizedNode"] == "2:68"
    assert workspace["figma"]["workspaceNode"] == "8:15"
    titles = {row["title"] for row in workspace["catalog"]}
    assert titles == set(visualizer.SCENARIOS)
    assert all(row["live"] is False and row["substituted"] is False for row in workspace["catalog"])
    assert {row["kind"] for row in workspace["catalog"]} == {"SIMULATION"}


def test_journeys_preserve_selection_and_do_not_grant_authority():
    workspace = visualizer.synthetic_workspace()
    session = visualizer.initial_session(workspace)
    session["playbackBySource"]["synthetic-normal-v1"] = visualizer.select(
        session["playbackBySource"]["synthetic-normal-v1"], 2)
    session = visualizer.switch_journey(session, "compare")
    view = visualizer.project_workspace(workspace, session)
    assert view["journey"] == "compare"
    assert view["selectedEventId"] == "demo-reading-003"
    assert view["sourceMutated"] is False
    session = visualizer.switch_source(session, workspace, "synthetic-malformed-v1")
    other = visualizer.project_workspace(workspace, session)
    assert other["sourceId"] == "synthetic-malformed-v1"
    session = visualizer.switch_source(session, workspace, "synthetic-normal-v1")
    restored = visualizer.project_workspace(workspace, session)
    assert restored["selectedEventId"] == "demo-reading-001"
    session["graphFocus"] = "calibration-review"
    session = visualizer.switch_source(session, workspace, "synthetic-out-of-range-v1")
    switched = visualizer.project_workspace(workspace, session)
    assert switched["graphFocus"] == "selection"
    session = visualizer.switch_source(session, workspace, "synthetic-stale-v1")
    stale = visualizer.project_workspace(workspace, session)
    assert stale["graphFocus"] == "calibration-review"
    assert stale["reviewImpact"]["reviewRequired"] is True


def test_compare_does_not_compute_accuracy_or_merge_series():
    left = visualizer.synthetic_model("normal")
    right = visualizer.synthetic_model("stale")
    table = visualizer.compare_sources(left, right)
    assert table["computedAccuracy"] is False
    assert table["merged"] is False
    assert table["substituted"] is False
    by_id = {row["id"]: row for row in table["fields"]}
    assert by_id["health.physicalQualification"]["left"] == "NOT_ESTABLISHED"
    assert by_id["health.physicalQualification"]["same"] is True
    assert by_id["calibration.status"]["left"] == "NOT_ESTABLISHED"
    assert by_id["calibration.status"]["right"] == "REFUSED"
    assert by_id["calibration.status"]["same"] is False
    assert table["calibrationChanged"] is True
    assert [row["kind"] for row in table["rightNeedsReview"]] == ["covariance", "analysis", "audit"]
    same = visualizer.compare_sources(left, visualizer.synthetic_model("recovered"))
    assert same["calibrationChanged"] is False


def test_out_of_range_indication_is_refused_without_changing_records():
    model = visualizer.synthetic_model("out-of-range")
    before = json.dumps(model["events"])
    inside = visualizer.indicated_applicability(model, model["events"][0])
    outside = visualizer.indicated_applicability(model, model["events"][2])
    assert inside["indicatedInRange"] is True
    assert outside["indicatedInRange"] is False
    assert outside["status"] == "REFUSED"
    assert any("outside" in reason.lower() for reason in outside["reasons"])
    assert model["health"]["dataQuality"] == "OUT_OF_DOMAIN"
    assert model["analysis"]["sourceEventIds"] == ["demo-reading-001", "demo-reading-002"]
    assert json.dumps(model["events"]) == before


def test_failed_retained_source_is_not_replaced_with_synthetic():
    workspace = visualizer.build_workspace(
        [visualizer.synthetic_model("normal")],
        failed=[failed_entry("investigation-001", "Retained manifest could not be read")],
    )
    session = visualizer.initial_session(workspace)
    session = visualizer.switch_source(session, workspace, "investigation-001")
    view = visualizer.project_workspace(workspace, session)
    assert view["unavailable"] is True
    assert view["substituted"] is False
    assert "could not be read" in view["reason"]
    assert workspace["models"]["synthetic-normal-v1"]["source"]["mode"] == "synthetic"


def test_export_package_is_not_a_new_ledger():
    model = visualizer.synthetic_model("normal")
    playback = visualizer.select(visualizer.initial_playback(len(model["events"])), 1)
    view = visualizer.project_selection(model, playback)
    selected = visualizer.evidence_export(model, view, scope="selected-event")
    whole = visualizer.evidence_export(model, view, scope="current-source")
    assert selected["newEvidenceLedger"] is False
    assert selected["sourceMutated"] is False
    assert selected["authority"]["acquisition"] is False
    assert selected["event"]["id"] == "demo-reading-002"
    assert selected["identifiers"]["selectedNodeId"] == "raw:demo-reading-002"
    assert "analysis:demo-result-mean" in selected["identifiers"]["relatedNodeIds"]
    assert selected["identifiers"]["needsReviewIds"] == [
        "covariance", "analysis:demo-result-mean", "audit"]
    assert selected["graph"]["recomputed"] is False
    assert whole["eventCount"] == 4
    assert "demo-reading-001" in whole["eventIds"]
    assert len(whole["events"]) == 4
    assert whole["events"][1]["rawHex"] == "32 2e 30 32 30 20 4e 0d 0a"
    assert whole["events"][1]["validationStatus"] == "accepted"
    assert whole["analysisRecord"]["executionClaim"] == "NOT_CLAIMED"


def test_workspace_page_keeps_acquisition_held_and_exports_from_cli(tmp_path):
    output = tmp_path / "workspace.html"
    completed = subprocess.run(
        [sys.executable, "-m", "gaugelink", "station", "visualize",
         "--workspace", "--output", str(output)],
        capture_output=True, timeout=30,
    )
    assert completed.returncode == 0, completed.stderr.decode()
    result = json.loads(completed.stdout)
    assert result["mode"] == "workspace"
    assert result["sources"] == len(visualizer.SCENARIOS)
    assert result["new_acquisition"] is False
    raw = output.read_bytes()
    assert b"data-component=\"compare-panel\"" in raw
    assert b"data-component=\"dependency-graph\"" in raw
    assert b"data-component=\"evidence-export\"" in raw
    assert b"Highlight review if correction changes" in raw
    assert b"Acquisition hold" in raw
    assert b"does not compute accuracy" in raw
    assert b"data-shell=\"figma-instrument\"" in raw
    assert b"https://" not in raw


def test_python_and_js_compare_and_export_contracts():
    completed = subprocess.run(["node", "tests/workspace_contract.js"], capture_output=True, timeout=20)
    assert completed.returncode == 0, completed.stderr.decode() + completed.stdout.decode()
