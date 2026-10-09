"""Provenance graph stays computational and tracks calibration review impact."""
from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
import subprocess

from gaugelink import visualizer


def test_selected_measurement_reveals_retained_neighborhood():
    model = visualizer.synthetic_model("normal")
    graph = model["graph"]
    assert graph["schema"] == visualizer.GRAPH_SCHEMA
    assert graph["recomputed"] is False
    assert graph["ncpArtifactGraph"] == "NOT_BOUND"
    assert graph["relationKinds"]["physicalCoupling"] == "NOT_ESTABLISHED"
    assert graph["relationKinds"]["statisticalSimilarity"] == "NOT_USED_FOR_THIS_CHANNEL"
    playback = visualizer.select(visualizer.initial_playback(len(model["events"])), 1)
    view = visualizer.project_selection(model, playback)
    reveal = view["graphReveal"]
    assert reveal["selectedEventId"] == "demo-reading-002"
    assert reveal["found"] is True
    assert reveal["analysisLink"] is True
    assert reveal["relatedNodeIds"] == [
        "raw:demo-reading-002", "correction-profile", "covariance",
        "analysis:demo-result-mean", "audit",
    ]
    assert reveal["roles"]["rawSource"]["token"] == "2.020"
    assert reveal["roles"]["correctionProfile"]["status"] == "NOT_ESTABLISHED"
    assert reveal["roles"]["covariance"]["bound"] is False
    assert reveal["roles"]["analysis"]["id"] == "analysis:demo-result-mean"
    assert reveal["roles"]["audit"]["status"] == "NOT_PERFORMED"
    assert reveal["roles"]["claims"] == []
    assert reveal["physicalCoupling"] == "NOT_ESTABLISHED"


def test_unlinked_and_interrupted_events_do_not_inherit_analysis():
    out = visualizer.synthetic_model("out-of-range")
    outside = visualizer.project_selection(
        out, visualizer.select(visualizer.initial_playback(len(out["events"])), 2))
    assert outside["analysisLink"] is False
    assert outside["graphReveal"]["roles"]["analysis"] is None
    assert outside["graphReveal"]["relatedNodeIds"] == [
        "raw:demo-reading-003", "correction-profile", "covariance"]
    interrupted = visualizer.synthetic_model("interrupted")
    fault = visualizer.project_selection(
        interrupted, visualizer.select(visualizer.initial_playback(len(interrupted["events"])), 3))
    assert fault["selectedEventId"] == "demo-interruption-004"
    assert fault["graphReveal"]["relatedNodeIds"] == ["raw:demo-interruption-004"]
    assert fault["graphReveal"]["roles"]["correctionProfile"] is None


def test_calibration_change_names_exactly_the_downstream_results():
    model = visualizer.synthetic_model("stale")
    impact = visualizer.review_impact(model["graph"])
    assert impact["recomputed"] is False
    assert impact["relationKind"] == "provenance"
    assert [row["kind"] for row in impact["needsReview"]] == ["covariance", "analysis", "audit"]
    assert [row["id"] for row in impact["needsReview"]] == [
        "covariance", "analysis:demo-result-mean", "audit"]
    empty = visualizer.review_impact(visualizer.synthetic_model("empty")["graph"])
    assert [row["kind"] for row in empty["needsReview"]] == ["covariance"]
    malformed = visualizer.review_impact(visualizer.synthetic_model("malformed")["graph"])
    assert [row["kind"] for row in malformed["needsReview"]] == ["covariance"]


def test_provenance_graph_refuses_physical_or_statistical_claims():
    graph = deepcopy(visualizer.synthetic_model("normal")["graph"])
    graph["relationKinds"]["physicalCoupling"] = "sensor-cable"
    try:
        visualizer.validate_graph(graph)
        raise AssertionError("physical coupling must be refused")
    except ValueError as exc:
        assert "physical" in str(exc)
    graph = deepcopy(visualizer.synthetic_model("normal")["graph"])
    graph["relationKinds"]["statisticalSimilarity"] = "correlation"
    try:
        visualizer.validate_graph(graph)
        raise AssertionError("statistical similarity must stay out of provenance")
    except ValueError as exc:
        assert "Statistical" in str(exc)
    graph = deepcopy(visualizer.synthetic_model("normal")["graph"])
    graph["recomputed"] = True
    try:
        visualizer.validate_graph(graph)
        raise AssertionError("recomputed graphs must be refused")
    except ValueError as exc:
        assert "recompute" in str(exc)


def test_workspace_exposes_graph_focus_without_mutating_records():
    workspace = visualizer.synthetic_workspace()
    session = visualizer.initial_session(workspace)
    assert session["graphFocus"] == "selection"
    session["graphFocus"] = "calibration-review"
    before = json.dumps(workspace["models"]["synthetic-normal-v1"]["events"])
    view = visualizer.project_workspace(workspace, session)
    assert view["graphFocus"] == "calibration-review"
    assert [row["kind"] for row in view["reviewImpact"]["needsReview"]] == [
        "covariance", "analysis", "audit"]
    assert json.dumps(workspace["models"]["synthetic-normal-v1"]["events"]) == before


def test_python_and_js_graph_selection_match():
    completed = subprocess.run(
        ["node", "tests/graph_contract.js"], capture_output=True, timeout=20, text=True)
    assert completed.returncode == 0, completed.stderr + completed.stdout
    samples = json.loads(
        (Path(__file__).parents[1] / "src/gaugelink/fixtures/visualizer-samples.json").read_text())
    for name, expected in json.loads(completed.stdout.split("GRAPH_CONTRACT ")[1]).items():
        model = samples[name]
        playback = visualizer.select(visualizer.initial_playback(len(model["events"])), expected["index"])
        view = visualizer.project_selection(model, playback)
        assert view["graphReveal"]["relatedNodeIds"] == expected["relatedNodeIds"]
        assert [row["id"] for row in view["reviewImpact"]["needsReview"]] == expected["needsReview"]
        assert view["graphReveal"]["analysisLink"] == expected["analysisLink"]
