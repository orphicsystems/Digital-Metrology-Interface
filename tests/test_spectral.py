"""Known-graph fixtures clarify Laplacian connectivity before any generalization."""
from __future__ import annotations

import math

from gaugelink import visualizer
from gaugelink.visualizer import spectral


def test_zero_second_eigenvalue_is_not_only_isolated_nodes():
    isolated = visualizer.fixture_report("isolated-node")
    groups = visualizer.fixture_report("two-groups")
    path = visualizer.fixture_report("path-4")
    assert isolated["disconnected"] is True
    assert isolated["isolatedNodes"] == ["c"]
    assert isolated["zeroEigenvalueMultiplicity"] == 2
    assert groups["disconnected"] is True
    assert groups["isolatedNodes"] == []
    assert groups["connectedComponents"] == 2
    assert groups["zeroEigenvalueMultiplicity"] == 2
    assert abs(groups["secondSmallestEigenvalue"]) <= spectral.ZERO
    assert path["disconnected"] is False
    assert path["isolatedNodes"] == []
    assert path["secondSmallestEigenvalue"] > spectral.ZERO
    assert "isolated nodes and also" in visualizer.SPECTRAL_MEANING
    assert "isolated_nodes_only" in groups["not"]
    assert groups["physicalCoupling"] == "NOT_ESTABLISHED"
    assert groups["calibration"] == "NOT_ESTABLISHED"
    assert groups["faultIdentification"] == "NOT_ESTABLISHED"
    assert groups["provenance"] == "NOT_THIS_DIAGNOSTIC"


def test_known_graph_fixtures_match_expected_connectivity():
    for name, fixture in spectral.load_fixtures().items():
        report = visualizer.fixture_report(name, fixture)
        expected = fixture["expected"]
        assert report["connectedComponents"] == expected["connectedComponents"]
        assert report["isolatedNodes"] == expected["isolatedNodes"]
        assert report["disconnected"] is expected["disconnected"]
        assert report["zeroEigenvalueMultiplicity"] == expected["zeroEigenvalueMultiplicity"]
        second = report["secondSmallestEigenvalue"]
        vanishes = expected["secondSmallestVanishes"]
        if second is None:
            assert vanishes is True
        else:
            assert (abs(second) <= spectral.ZERO) is vanishes
        if expected.get("notIsolatedNodesOnly"):
            assert report["isolatedNodes"] == []
            assert report["disconnected"] is True


def test_path_eigenvalues_match_the_closed_form():
    report = visualizer.fixture_report("path-4")
    expected = [2 - 2 * math.cos(math.pi * k / 4) for k in range(4)]
    for actual, value in zip(report["eigenvalues"], expected):
        assert abs(actual - value) < 1e-6


def test_bounded_multisensor_experiment_does_not_beat_the_covariance_baseline():
    report = visualizer.experiment_report()
    assert report["relationKind"] == "statistical_similarity"
    assert report["physicalCoupling"] == "NOT_ESTABLISHED"
    assert report["appliedToScalarForceChannel"] is False
    assert report["outperformsCovarianceBaseline"] is False
    assert report["withheldAgreement"] is True
    withheld = [row for row in report["runs"].values() if row["role"] == "withheld"]
    assert withheld
    assert all(row["agreeWithBaseline"] and row["agreeWithExpected"] and row["outperformsBaseline"] is False
               for row in withheld)
    two = report["runs"]["withheld-two-groups"]
    assert two["spectralConnectedComponents"] == 2
    assert two["isolatedNodes"] == ["ch2"] or two["spectralConnectedComponents"] == 2
    assert "same thresholded correlation graph" in two["note"]


def test_force_channel_graph_is_not_a_spectral_sensor_graph():
    graph = visualizer.synthetic_model("normal")["graph"]
    assert graph["relationKinds"]["statisticalSimilarity"] == "NOT_USED_FOR_THIS_CHANNEL"
    assert graph["schema"] != spectral.SCHEMA
    assert all(edge["relationKind"] == "provenance" for edge in graph["edges"])
